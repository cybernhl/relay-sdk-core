"""Full weird-response chain harness (single responsibility).

Per case, the complete two-stage flow with real sockets + real AEAD:
  1. server KV request -> AEAD prepared-request -> client decrypts
  2. client validates + reconstructs HTTP -> raw mock target
     (mock captures request; must equal prepared KV)
  3. mock returns weird wire response -> client reads (http.client)
  4. client strict-checks framing/status, KV-izes response
     -> AEAD process-response -> server decrypts (fidelity check)
  5. server double-decrypts (transport, then processing key opens the
     target-encrypted body; client never held that key and only ever
     KV-ized ciphertext), processes plaintext (processing.py)
     -> KV -> AEAD processed-response
     -> client decrypts, extracts, compares with expected outcome
Reject cases must stop at their declared stage; tamper cases must raise
CryptoFailure (decrypt-failure zero tolerance, SPEC 16).
"""
import base64, hashlib, http.client, json, socket, threading

from relay_sdk_core.common import (CryptoFailure, decrypt_envelope,
                                   make_encrypted_envelope)
from relay_sdk_core.server_group import make_kv_payload, parse_kv_payload
from .harness import Transport, b64d, build_target
from .processing import process_response
from .processing_crypto import (HEADER as PROC_HEADER,
                                ProcessingBodyCipher,
                                ProcessingDecryptFailure, VALUE as PROC_VALUE,
                                test_processing_key, wrong_processing_key)
from .validate import Reject, strip_hop_by_hop, validate_case

FRAMING = {"content-length", "transfer-encoding"}


class ChainMock:
    """Raw mock target: captures request, serves weird wire response."""

    def __init__(self, case, processing_cipher=None):
        self.case = case
        self.processing_cipher = processing_cipher
        self.captured = None
        self.sock = socket.socket()
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        self.thread = threading.Thread(target=self._serve, daemon=True)

    def start(self):
        self.thread.start()
        return self

    def _serve(self):
        try:
            conn, _ = self.sock.accept()
            conn.settimeout(10)
            data = b""
            while b"\r\n\r\n" not in data:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                data += chunk
            head, _, rest = data.partition(b"\r\n\r\n")
            lines = head.split(b"\r\n")
            method, target, _ = lines[0].decode("latin-1").split(" ", 2)
            headers = []
            for line in lines[1:]:
                name, _, value = line.decode("latin-1").partition(":")
                headers.append((name,
                                value[1:] if value.startswith(" ") else value))
            length = 0
            for k, v in headers:
                if k.lower() == "content-length":
                    length = int(v)
            body = rest
            while len(body) < length:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                body += chunk
            self.captured = {"method": method, "target": target,
                             "headers": headers, "body": body[:length]}
            conn.sendall(self._wire_response())
            conn.close()
        except Exception:
            pass
        finally:
            self.sock.close()

    def _wire_response(self):
        c = self.case
        r = c["response"]
        body = b64d(r["body_b64"])
        wire = c["wire"]
        head = [f"HTTP/1.1 {r['status']} X".encode()]
        for k, v in strip_hop_by_hop([tuple(p) for p in r["headers"]]):
            head.append(f"{k}: {v}".encode("latin-1"))
        # Double encryption, layer 1: target encrypts body under the
        # processing key (target+server only).  Empty/204/304/HEAD
        # bodies carry no blob and no header.
        if c.get("body_encryption") == "processing" and body and \
                r["status"] not in (204, 304) and \
                c["request"]["method"] != "HEAD":
            cipher = self.processing_cipher
            if c.get("tamper") == "wrong-processing-key":
                cipher = ProcessingBodyCipher(wrong_processing_key())
            blob = cipher.encrypt(body, r["status"])
            if c.get("tamper") == "processing-body":
                blob = blob[:-1] + bytes([blob[-1] ^ 0xFF])
            body = blob
            head.append(f"{PROC_HEADER}: {PROC_VALUE}".encode())
        if wire == "interim-100":
            return (b"HTTP/1.1 100 Continue\r\n\r\n" +
                    b"\r\n".join(head + [f"Content-Length: {len(body)}".encode(),
                                         b"Connection: close"]) +
                    b"\r\n\r\n" + body)
        if wire in ("chunked", "chunked-ext", "bad-chunk", "cl-plus-te",
                    "chunked-trailer-cl", "chunk-overflow",
                    "chunk-uppercase"):
            head.append(b"Transfer-Encoding: chunked")
        if wire in ("cl", "bare-lf", "space-before-colon",
                    "interim-103", "leading-crlf"):
            head.append(f"Content-Length: {len(body)}".encode())
        elif wire == "dup-cl":
            head.append(f"Content-Length: {len(body)}".encode())
            head.append(f"Content-Length: {len(body)}".encode())
        elif wire == "cl-plus-te":
            head.append(f"Content-Length: {len(body)}".encode())
        elif wire == "truncated":
            head.append(f"Content-Length: {len(body) + 100}".encode())
        elif wire == "extra-junk":
            head.append(f"Content-Length: {len(body)}".encode())
        # wire == "close": no framing header at all
        head.append(b"Connection: close")
        raw_head = b"\r\n".join(head) + b"\r\n\r\n"
        if wire == "cl-plus-te":
            # body properly chunked so the parser succeeds; the strict
            # client-validate layer must be what rejects CL+TE
            return raw_head + b"%x\r\n%s\r\n0\r\n\r\n" % (len(body), body)
        if wire == "chunked":
            parts, i = [], 0
            while i < len(body):
                step = [1, 7, 64, 255][len(parts) % 4]
                chunk = body[i:i + step]
                parts.append(b"%x\r\n%s\r\n" % (len(chunk), chunk))
                i += len(chunk)
            parts.append(b"0\r\n\r\n")
            return raw_head + b"".join(parts)
        if wire == "chunked-ext":
            half = len(body) // 2
            return (raw_head +
                    b"%x; ext=1; foo=bar\r\n%s\r\n" % (half, body[:half]) +
                    b"%x\r\n%s\r\n" % (len(body) - half, body[half:]) +
                    b"0\r\nX-Trailer: t\r\n\r\n")
        if wire == "bad-chunk":
            return raw_head + b"ZZZ\r\n" + body + b"\r\n0\r\n\r\n"
        if wire == "chunked-trailer-cl":
            # trailer smuggles a framing field; parser must not let it
            # reframe the body, and trailers never enter KV
            return (raw_head + b"%x\r\n%s\r\n0\r\n"
                    b"Content-Length: 999\r\nX-Trailer: t\r\n\r\n"
                    % (len(body), body))
        if wire == "chunk-overflow":
            return raw_head + b"fffffffffffffffff\r\n" + body
        if wire == "chunk-uppercase":
            return (raw_head + b"%X\r\n%s\r\n0\r\n\r\n"
                    % (len(body), body))
        if wire == "bare-lf":
            lf_head = b"\n".join(head) + b"\n\n"
            return lf_head + body
        if wire == "space-before-colon":
            return (b"\r\n".join(head + [b"X-Bad : v"]) +
                    b"\r\n\r\n" + body)
        if wire == "interim-103":
            return (b"HTTP/1.1 103 Early Hints\r\nLink: </a>; rel=preload"
                    b"\r\n\r\n" + raw_head + body)
        if wire == "leading-crlf":
            return b"\r\n\r\n" + raw_head + body
        if wire == "extra-junk":
            return raw_head + body + b"JUNKJUNK"
        return raw_head + body


def _tamper(env):
    env = dict(env)
    ct = bytearray(base64.b64decode(env["ciphertext"]))
    ct[0] ^= 0xFF
    env["ciphertext"] = base64.b64encode(bytes(ct)).decode()
    return env


def _norm(pairs):
    """Parser normalization: OWS trimmed from header values on the wire."""
    return [(k, v.strip(" \t")) for k, v in pairs]


def expected_processed(case, read_status, read_headers, read_body):
    """Independent expectation for the processed response the client
    extracts: status preserved, headers = read headers (framing/hop
    stripped) + processing additions, body per processing mode."""
    headers = [(k, v) for k, v in read_headers
               if k.lower() not in FRAMING
               and k.lower() != PROC_HEADER.lower()]
    headers = strip_hop_by_hop(headers)
    body = read_body
    if case["process"] in ("add-header", "json-mark"):
        headers = headers + [("X-Processed-By", "relay-server")]
    if case["process"] == "json-mark":
        try:
            obj = json.loads(body.decode("utf-8"))
        except Exception:
            obj = None
        if isinstance(obj, dict):
            obj["_processed"] = True
            body = json.dumps(obj, ensure_ascii=False,
                              separators=(",", ":"),
                              sort_keys=True).encode("utf-8")
    return read_status, headers, body


class Chain:
    """One server/client pair; seq continues across cases (one session)."""

    def __init__(self):
        self.t = Transport()
        self.n = 0
        # Processing key: target + server only.  Client code paths in
        # this harness never receive it.
        self.processing_cipher = ProcessingBodyCipher(test_processing_key())

    def run_case(self, case):
        t = self.t
        self.n += 1
        txn = f"chain-{self.n}"
        req = case["request"]

        # 1. server -> client prepared-request (AEAD)
        payload = make_kv_payload(req["method"], req["path"],
                                  headers=req["headers"],
                                  query=req["query"],
                                  body=b64d(req["body_b64"]))
        env = make_encrypted_envelope(t.server_id, t.server_crypto, txn,
                                      "prepared-request", "client-1",
                                      "server-1", payload)
        dec = decrypt_envelope(t.server_id, t.client_crypto, env,
                               "prepared-request")
        parsed = parse_kv_payload(dec["payload"])
        if [list(p) for p in parsed["headers"]] != req["headers"] or \
                parsed["body"] != b64d(req["body_b64"]):
            return False, "prepared-request KV fidelity lost"

        # 2. client reconstructs -> mock target (weird wire response)
        mock = ChainMock(case, self.processing_cipher).start()
        conn = http.client.HTTPConnection("127.0.0.1", mock.port, timeout=10)
        target_case = {"path": req["path"], "query": req["query"]}
        conn.putrequest(req["method"], build_target(target_case),
                        skip_host=True, skip_accept_encoding=True)
        sent = strip_hop_by_hop([tuple(p) for p in req["headers"]])
        for k, v in sent:
            conn.putheader(k, v)
        req_body = b64d(req["body_b64"])
        conn.putheader("Content-Length", str(len(req_body)))
        conn.endheaders(req_body)

        # 3. client reads weird response
        stage = "client-read"
        try:
            resp = conn.getresponse()
            read_body = resp.read()
            read_status = resp.status
            read_headers = resp.getheaders()
        except Exception as e:
            conn.close()
            mock.thread.join(5)
            if case["expect"] == "reject" and \
                    case["reject_stage"] == "client-read":
                return True, f"rejected at client-read: {type(e).__name__}"
            return False, f"client-read raised {type(e).__name__}: {e}"
        conn.close()
        mock.thread.join(5)
        cap = mock.captured
        if cap is None or cap["method"] != req["method"] or \
                cap["target"] != build_target(target_case) or \
                cap["body"] != req_body:
            return False, "mock captured request != prepared KV"
        got_req = _norm([(k, v) for k, v in cap["headers"]
                         if k.lower() != "content-length"])
        if got_req != _norm(sent):
            return False, f"mock request headers {got_req!r} != {sent!r}"

        # 4. client strict-checks, then KV-izes
        stage = "client-validate"
        framing_seen = [k.lower() for k, _ in read_headers
                        if k.lower() in FRAMING]
        kv_headers = [(k, v) for k, v in read_headers
                      if k.lower() not in FRAMING
                      and k.lower() != "connection"]
        kv_headers = strip_hop_by_hop(kv_headers)
        reject_reason = None
        if len(framing_seen) != len(set(framing_seen)):
            reject_reason = f"duplicate framing {framing_seen}"
        elif set(framing_seen) == FRAMING:
            reject_reason = "Content-Length + Transfer-Encoding together"
        elif read_status in (204, 304) and \
                any(k.lower() == "content-length" and int(v) > 0
                    for k, v in read_headers):
            reject_reason = f"{read_status} with Content-Length > 0"
        if reject_reason is None:
            try:
                validate_case({"kind": "response", "status": read_status,
                               "headers": [list(p) for p in kv_headers],
                               "query": [],
                               "body_b64": base64.b64encode(
                                   read_body).decode()})
            except Reject as e:
                reject_reason = str(e)
        if reject_reason is not None:
            if case["expect"] == "reject" and \
                    case["reject_stage"] == "client-validate":
                return True, f"rejected at client-validate: {reject_reason}"
            return False, f"unexpected client-validate reject: {reject_reason}"
        if case["expect"] == "reject" and \
                case["reject_stage"] in ("client-read", "client-validate"):
            return False, f"expected reject at {case['reject_stage']}, " \
                          "chain continued"
        # client-read fidelity vs mock intent (accept cases)
        if read_status != case["response"]["status"]:
            return False, f"read status {read_status} != " \
                          f"{case['response']['status']}"
        plain_body = b64d(case["response"]["body_b64"])
        encrypted = case.get("body_encryption") == "processing" and \
            plain_body and read_status not in (204, 304) and \
            req["method"] != "HEAD"
        if encrypted:
            # Client blindness: what the client read/KV-izes must be
            # processing ciphertext, never plaintext.
            if read_body == plain_body:
                return False, "client read plaintext body (not encrypted)"
            if len(plain_body) >= 8 and plain_body in read_body:
                return False, "plaintext visible inside client-read body"
            if (PROC_HEADER, PROC_VALUE) not in kv_headers:
                return False, "processing encryption header missing in KV"
            try:
                ProcessingBodyCipher(hashlib.sha256(
                    b"client-has-no-processing-key").digest()).decrypt(
                    read_body, read_status)
                return False, "client-side wrong key decrypted body"
            except ProcessingDecryptFailure:
                pass
        elif read_body != plain_body:
            return False, "read body != mock body"
        want_headers = _norm(strip_hop_by_hop(
            [tuple(p) for p in case["response"]["headers"]]))
        if encrypted:
            want_headers = want_headers + [(PROC_HEADER, PROC_VALUE)]
        if _norm(kv_headers) != want_headers:
            return False, f"KV headers {_norm(kv_headers)!r} != {want_headers!r}"

        # 5. client -> server process-response (AEAD)
        stage = "aead-process"
        resp_payload = make_kv_payload(
            req["method"], req["path"],
            headers=[list(p) for p in kv_headers], query=[],
            body=read_body, extra={"status": read_status})
        env = make_encrypted_envelope(t.client_id, t.client_crypto, txn,
                                      "process-response", "client-1",
                                      "server-1", resp_payload)
        if case["tamper"] == "process":
            env = _tamper(env)
        try:
            dec = decrypt_envelope(t.client_id, t.server_crypto, env,
                                   "process-response")
        except CryptoFailure as e:
            if case["expect"] == "reject" and \
                    case["reject_stage"] == "aead-process":
                return True, f"rejected at aead-process: {e}"
            return False, f"unexpected CryptoFailure process: {e}"
        if case["tamper"] == "process":
            return False, "tampered process-response decrypted OK"
        srv = parse_kv_payload(dec["payload"])
        if dec["payload"].get("status") != read_status or \
                [list(p) for p in srv["headers"]] != \
                [list(p) for p in kv_headers] or srv["body"] != read_body:
            return False, "server-decrypted response KV fidelity lost"

        # 6. server double-decrypts: transport done above, now the
        # processing key opens the body; then process plaintext.
        stage = "processing-decrypt"
        srv_headers = [tuple(p) for p in srv["headers"]]
        srv_body = srv["body"]
        if (PROC_HEADER, PROC_VALUE) in srv_headers:
            try:
                srv_body = self.processing_cipher.decrypt(
                    srv_body, read_status)
            except ProcessingDecryptFailure as e:
                if case["expect"] == "reject" and \
                        case["reject_stage"] == "processing-decrypt":
                    return True, f"rejected at processing-decrypt: {e}"
                return False, f"unexpected processing-decrypt failure: {e}"
            if srv_body != plain_body:
                return False, "server processing-decrypted body != mock plaintext"
            srv_headers = [(k, v) for k, v in srv_headers
                           if k.lower() != PROC_HEADER.lower()]
        elif case.get("tamper") in ("processing-body",
                                    "wrong-processing-key"):
            return False, "processing tamper case had no encrypted body"
        if case["expect"] == "reject" and \
                case["reject_stage"] == "processing-decrypt":
            return False, "expected processing-decrypt reject, chain continued"
        stage = "aead-processed"
        p_status, p_headers, p_body = process_response(
            read_status, srv_headers, srv_body, case["process"])
        out_payload = make_kv_payload(
            req["method"], req["path"],
            headers=[list(p) for p in p_headers], query=[],
            body=p_body, extra={"status": p_status})
        env = make_encrypted_envelope(t.server_id, t.server_crypto, txn,
                                      "processed-response", "client-1",
                                      "server-1", out_payload)
        if case["tamper"] == "processed":
            env = _tamper(env)
        try:
            dec = decrypt_envelope(t.server_id, t.client_crypto, env,
                                   "processed-response")
        except CryptoFailure as e:
            if case["expect"] == "reject" and \
                    case["reject_stage"] == "aead-processed":
                return True, f"rejected at aead-processed: {e}"
            return False, f"unexpected CryptoFailure processed: {e}"
        if case["tamper"] == "processed":
            return False, "tampered processed-response decrypted OK"
        if case["expect"] == "reject":
            return False, f"expected reject at {case['reject_stage']}, " \
                          "chain completed"
        final = parse_kv_payload(dec["payload"])
        exp_status, exp_headers, exp_body = expected_processed(
            case, read_status, kv_headers, plain_body)
        if dec["payload"].get("status") != exp_status:
            return False, "final status != expected"
        if [list(p) for p in final["headers"]] != \
                [list(p) for p in exp_headers]:
            return False, f"final headers {final['headers']!r} != " \
                          f"{exp_headers!r}"
        if final["body"] != exp_body:
            return False, "final body != expected processed body"
        return True, "full chain ok"


def run_chain(cases):
    chain = Chain()
    results = []
    for case in cases:
        try:
            ok, detail = chain.run_case(case)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"{type(e).__name__}: {e}"
        results.append({"id": case["id"], "category": case["category"],
                        "expect": case["expect"], "ok": ok,
                        "detail": detail})
    return results
