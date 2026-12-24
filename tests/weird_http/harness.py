"""Real reconstruction harness (single responsibility).

Flow per case, mirroring server->client prepared-request:
  KV payload -> signed AEAD envelope (SessionCrypto) -> decrypt/parse
  -> validate -> rebuild real HTTP via http.client -> raw-socket mock
  target captures method/path/headers/body exactly as received.
Response cases: mock target returns the KV status/headers/body, client
reads it back with http.client and compares (duplicates preserved).
"""
import base64, http.client, socket, sys, threading
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from relay_sdk_core.common import (Identity, SessionCrypto,
                                   decrypt_envelope, make_encrypted_envelope)
from relay_sdk_core.server_group import make_kv_payload, parse_kv_payload
from .validate import Reject, strip_hop_by_hop, validate_case


def b64d(s):
    return base64.b64decode(s or "")


class RawMock:
    """One-shot raw HTTP server; captures request or serves KV response."""

    def __init__(self, response_case=None):
        self.response_case = response_case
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
            headers.append((name, value[1:] if value.startswith(" ") else value))
        length = 0
        for k, v in headers:
            if k.lower() == "content-length":
                length = int(v)
        body = rest
        while len(body) < length:
            body += conn.recv(65536)
        self.captured = {"method": method, "target": target,
                         "headers": headers, "body": body[:length]}
        if self.response_case:
            c = self.response_case
            rbody = b64d(c["body_b64"])
            out = [f"HTTP/1.1 {c['status']} X".encode()]
            for k, v in strip_hop_by_hop([tuple(p) for p in c["headers"]]):
                out.append(f"{k}: {v}".encode("latin-1"))
            out.append(f"Content-Length: {len(rbody)}".encode())
            out.append(b"Connection: close")
            conn.sendall(b"\r\n".join(out) + b"\r\n\r\n" + rbody)
        else:
            conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n"
                         b"Connection: close\r\n\r\nok")
        conn.close()
        self.sock.close()


def build_target(case):
    target = case["path"]
    if case["query"]:
        qs = "&".join(f"{quote(k, safe='')}={quote(v, safe='')}"
                      for k, v in case["query"])
        target += "?" + qs
    return target


class Transport:
    """Server/client identity + session crypto pair (AEAD envelope)."""

    def __init__(self):
        self.server_id = Identity("server-1")
        self.client_id = Identity("client-1")
        self.server_crypto = SessionCrypto("server", "match-weird",
                                           "client-1", "server-1")
        self.client_crypto = SessionCrypto("client", "match-weird",
                                           "client-1", "server-1")
        transcript = {"match_id": "match-weird"}
        self.server_crypto.derive(self.client_crypto.eph_pub_b64, transcript)
        self.client_crypto.derive(self.server_crypto.eph_pub_b64, transcript)
        self.n = 0

    def roundtrip_kv(self, case):
        """KV -> AEAD envelope -> decrypt -> parsed KV. Returns parsed."""
        self.n += 1
        payload = make_kv_payload(
            case["method"], case["path"], headers=case["headers"],
            query=case["query"], body=b64d(case["body_b64"]),
            extra={"status": case["status"]})
        env = make_encrypted_envelope(
            self.server_id, self.server_crypto, f"txn-{self.n}",
            "prepared-request", "client-1", "server-1", payload)
        dec = decrypt_envelope(self.server_id, self.client_crypto, env,
                               "prepared-request")
        return parse_kv_payload(dec["payload"]), dec["payload"]


def run_case(transport, case):
    """Return (ok, detail)."""
    parsed, raw_payload = transport.roundtrip_kv(case)
    # KV fidelity first: pairs/order/duplicates/body must survive exactly
    if [list(p) for p in parsed["headers"]] != case["headers"]:
        return False, "header pairs changed in KV roundtrip"
    if [list(p) for p in parsed["query"]] != case["query"]:
        return False, "query pairs changed in KV roundtrip"
    if parsed["body"] != b64d(case["body_b64"]):
        return False, "body changed in KV roundtrip"
    if raw_payload.get("status") != case["status"]:
        return False, "status changed in KV roundtrip"
    try:
        validate_case(case)
    except Reject as e:
        if case["expect"] == "reject":
            return True, f"rejected as expected: {e}"
        return False, f"unexpected reject: {e}"
    if case["expect"] == "reject":
        return False, "expected reject but validation passed"
    # Real HTTP reconstruction
    if case["kind"] == "request":
        mock = RawMock().start()
        conn = http.client.HTTPConnection("127.0.0.1", mock.port, timeout=10)
        conn.putrequest(case["method"], build_target(case),
                        skip_host=True, skip_accept_encoding=True)
        sent = strip_hop_by_hop([tuple(p) for p in case["headers"]])
        for k, v in sent:
            conn.putheader(k, v)
        body = b64d(case["body_b64"])
        conn.putheader("Content-Length", str(len(body)))
        conn.endheaders(body)
        resp = conn.getresponse()
        resp.read()
        conn.close()
        mock.thread.join(5)
        cap = mock.captured
        if cap["method"] != case["method"]:
            return False, f"method {cap['method']} != {case['method']}"
        if cap["target"] != build_target(case):
            return False, f"target {cap['target']!r} != {build_target(case)!r}"
        got = [(k, v) for k, v in cap["headers"]
               if k.lower() != "content-length"]
        # http.client may strip trailing whitespace in values on the wire
        want = [(k, v.rstrip(" \t")) for k, v in sent]
        got = [(k, v.rstrip(" \t")) for k, v in got]
        if got != want:
            return False, f"wire headers {got!r} != {want!r}"
        if cap["body"] != body:
            return False, "wire body differs"
        return True, "reconstructed POST/request matches"
    else:
        mock = RawMock(response_case=case).start()
        conn = http.client.HTTPConnection("127.0.0.1", mock.port, timeout=10)
        conn.request("GET", "/")
        resp = conn.getresponse()
        rbody = resp.read()
        got_headers = resp.getheaders()
        conn.close()
        mock.thread.join(5)
        if resp.status != case["status"]:
            return False, f"status {resp.status} != {case['status']}"
        if rbody != b64d(case["body_b64"]):
            return False, "response body differs"
        want = strip_hop_by_hop([tuple(p) for p in case["headers"]])
        got = [(k, v) for k, v in got_headers
               if k.lower() not in ("content-length", "connection")]
        if got != [(k, v.rstrip(" \t")) for k, v in want]:
            return False, f"response headers {got!r} != {want!r}"
        return True, "response reconstructed matches"


def run_all(cases):
    transport = Transport()
    results = []
    for case in cases:
        try:
            ok, detail = run_case(transport, case)
        except Exception as e:  # noqa: BLE001 - report, don't crash suite
            ok, detail = False, f"{type(e).__name__}: {e}"
        results.append({"id": case["id"], "category": case["category"],
                        "expect": case["expect"], "ok": ok, "detail": detail})
    return results
