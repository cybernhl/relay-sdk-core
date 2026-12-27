"""Weird-response full-chain case generation (single responsibility).

Each case drives the whole chain:
  server KV request --AEAD prepared-request--> client reconstructs POST
  -> mock target returns weird wire response -> client KV-izes
  --AEAD process-response--> server processes --AEAD processed-response-->
  client extracts and compares with expectation.

Case fields:
  request:  {method,path,query,headers,body_b64} prepared by server
  response: {status,headers,body_b64} the mock target intends to send
  wire:     how the mock puts it on the wire:
            cl | chunked | chunked-ext | close | dup-cl | cl-plus-te |
            truncated | interim-100 | extra-junk | bad-chunk
  process:  none | add-header | json-mark   (processing.py modes)
  expect:   accept | reject
  reject_stage: client-read | client-validate | aead-process |
                aead-processed   (where the chain must stop)
  tamper:   None | process | processed  (flip transport ciphertext)
            | processing-body | wrong-processing-key
  body_encryption: processing (default; mock body AEAD-encrypted under
            processing key only target+server hold, client sees
            ciphertext and adds transport AEAD = double encryption)
            | none
"""
import base64, gzip, json

from .cases import build_cases as build_base_cases


def b64(b):
    if isinstance(b, str):
        b = b.encode()
    return base64.b64encode(b).decode()


_cases = []


def add(cat, response, request=None, wire="cl", process="add-header",
        expect="accept", reject_stage=None, tamper=None, note="",
        body_encryption="processing"):
    req = {"method": "POST", "path": "/echo", "query": [],
           "headers": [["Content-Type", "application/json"]],
           "body_b64": b64('{"ping":1}')}
    if request:
        req.update(request)
    resp = {"status": 200, "headers": [], "body_b64": ""}
    resp.update(response)
    c = {"id": f"chain-{cat}-{len(_cases)+1:03d}", "category": cat,
         "request": req, "response": resp, "wire": wire,
         "process": process, "expect": expect,
         "reject_stage": reject_stage, "tamper": tamper, "note": note,
         "body_encryption": body_encryption}
    _cases.append(c)
    return c


def build_chain_cases():
    _cases.clear()
    base = build_base_cases()

    # --- A: reuse existing response cases (wire = Content-Length) ---
    for c in base:
        if c["kind"] != "response":
            continue
        if c["status"] == 100:
            # interim 100 then final 200: client must skip interim
            add("reuse-interim", {"status": 200, "headers": [],
                                  "body_b64": b64("after-100")},
                wire="interim-100", note="100 Continue is interim, not final")
        elif c["expect"] == "reject":
            add("reuse-reject",
                {"status": c["status"], "headers": c["headers"],
                 "body_b64": c["body_b64"]},
                expect="reject", reject_stage="client-validate",
                note=c["note"] or "strict client rejects before KV-izing")
        else:
            add("reuse-response",
                {"status": c["status"], "headers": c["headers"],
                 "body_b64": c["body_b64"]})

    # --- B: request-side oddities turned into responses ---
    # headers/body that survived request reconstruction must also survive
    # the response direction (client read -> KV -> server -> back).
    skip_cats = {"framing-reject", "method", "path", "path-reject",
                 "query", "dup-query", "header-name-reject",
                 "header-value-reject"}
    n = 0
    for c in base:
        if c["kind"] != "request" or c["expect"] != "accept":
            continue
        if c["category"] in skip_cats:
            continue
        n += 1
        process = "json-mark" if c["category"] == "json-body" else "add-header"
        add(f"resp-{c['category']}",
            {"status": [200, 201, 202, 418, 500][n % 5],
             "headers": c["headers"], "body_b64": c["body_b64"]},
            process=process)
    # request variety: rotate prepared-request shapes on plain responses
    reqs = [c for c in base if c["kind"] == "request"
            and c["expect"] == "accept"
            and c["category"] in ("mixed", "dup-query", "path", "method",
                                  "bulk-header", "cookie", "auth")]
    for i, c in enumerate(reqs[:60]):
        add("req-variety",
            {"status": 200, "headers": [["X-Echo-Idx", str(i)]],
             "body_b64": b64(json.dumps({"i": i}))},
            request={"method": c["method"] if c["method"] != "HEAD" else "POST",
                     "path": c["path"], "query": c["query"],
                     "headers": [h for h in c["headers"]
                                 if h[0].lower() not in
                                 ("content-length", "transfer-encoding")],
                     "body_b64": c["body_b64"]},
            process="json-mark")

    # --- C: status sweep with weird bodies/headers ---
    for st in list(range(200, 209)) + [226, 300, 301, 302, 303, 304, 305,
                                       307, 308, 400, 401, 402, 403, 404,
                                       405, 406, 408, 409, 410, 411, 412,
                                       413, 414, 415, 416, 417, 418, 421,
                                       422, 423, 424, 425, 426, 428, 429,
                                       431, 451, 500, 501, 502, 503, 504,
                                       505, 507, 511, 599]:
        hdrs = []
        if st in (301, 302, 303, 305, 307, 308):
            hdrs.append(["Location", "/elsewhere?x=1&x=2"])
        if st == 401:
            hdrs += [["WWW-Authenticate", 'Bearer realm="a,b"'],
                     ["WWW-Authenticate", 'Basic realm="c"']]
        if st == 429:
            hdrs.append(["Retry-After", "120"])
        if st == 304:
            hdrs.append(["ETag", 'W/"weak-etag"'])
        body = "" if st in (204, 304) else b64(f"body-{st}-" + "x" * (st % 50))
        add("status-sweep", {"status": st, "headers": hdrs, "body_b64": body})
    for st in (600, 999, 199, 101):
        add("status-reject", {"status": st, "headers": [],
                              "body_b64": b64("nope") if st > 199 else ""},
            expect="reject", reject_stage="client-validate",
            note="non-final / out-of-range status must not enter KV")

    # --- D: wire framing oddities from the target ---
    for i in range(12):
        add("wire-chunked",
            {"status": 200, "headers": [["X-Chunk", str(i)]],
             "body_b64": b64(bytes((i + j) % 256 for j in range(300 + i)))},
            wire="chunked")
    for i in range(6):
        add("wire-chunked-ext",
            {"status": 200, "headers": [], "body_b64": b64(f"ext-{i}" * 20)},
            wire="chunked-ext", note="chunk extensions + trailer ignored")
    for i in range(8):
        add("wire-close",
            {"status": 200, "headers": [["X-Close", str(i)]],
             "body_b64": b64(f"close-delimited-{i}")},
            wire="close", note="no Content-Length; body until close")
    for i in range(8):
        add("wire-gzip",
            {"status": 200,
             "headers": [["Content-Encoding", "gzip"],
                         ["Content-Type", "application/json"]],
             "body_b64": b64(gzip.compress(
                 json.dumps({"i": i, "s": "值" * 50}).encode()))},
            note="gzip body stays compressed bytes through KV")
    for i in range(4):
        add("wire-dup-cl", {"status": 200, "headers": [],
                            "body_b64": b64("hello")},
            wire="dup-cl", expect="reject", reject_stage="client-validate",
            note="duplicate Content-Length = smuggling ambiguity")
    for i in range(4):
        add("wire-cl-plus-te", {"status": 200, "headers": [],
                                "body_b64": b64("hello")},
            wire="cl-plus-te", expect="reject",
            reject_stage="client-validate",
            note="CL + TE together must reject")
    for i in range(4):
        add("wire-truncated", {"status": 200, "headers": [],
                               "body_b64": b64("short")},
            wire="truncated", expect="reject", reject_stage="client-read",
            note="Content-Length larger than body then close")
    for i in range(3):
        add("wire-bad-chunk", {"status": 200, "headers": [],
                               "body_b64": b64("hello")},
            wire="bad-chunk", expect="reject", reject_stage="client-read",
            note="non-hex chunk size")
    for i in range(4):
        add("wire-extra-junk", {"status": 200, "headers": [],
                                "body_b64": b64("exact")},
            wire="extra-junk",
            note="bytes after CL body ignored, connection closes")
    add("wire-head", {"status": 200,
                      "headers": [["Content-Type", "text/html"]],
                      "body_b64": ""},
        request={"method": "HEAD", "body_b64": ""},
        note="HEAD response has no body")
    add("wire-204-cl", {"status": 204, "headers": [],
                        "body_b64": b64("must-not")},
        expect="reject", reject_stage="client-validate",
        note="204 with Content-Length > 0 rejected strictly")

    # --- E: real-world weird response headers ---
    weird_hdrs = [
        [["Set-Cookie", "a=1; Expires=Wed, 09 Jun 2027 10:18:14 GMT"],
         ["Set-Cookie", "b=2; Expires=Thu, 10 Jun 2027 10:18:14 GMT"],
         ["Set-Cookie", "c=3; Path=/; Secure; HttpOnly; SameSite=Lax"]],
        [["Link", '</a>; rel="next", </b>; rel="last"'],
         ["Link", '</c>; rel="prev"']],
        [["Cache-Control", "no-store, no-cache, must-revalidate"],
         ["Expires", "Wed, 09 Jun 2027 10:18:14 GMT"],
         ["ETag", '"686897696a7c876b7e"']],
        [["Warning", '299 - "Miscellaneous warning"'],
         ["Warning", '110 - "Response is stale"']],
        [["Content-Disposition", 'attachment; filename="résumé.pdf"']],
        [["Content-Disposition",
          "attachment; filename*=UTF-8''%E4%B8%AD%E6%96%87.pdf"]],
        [["X-RateLimit-Limit", "100"], ["X-RateLimit-Remaining", "0"],
         ["Retry-After", "Wed, 09 Jun 2027 10:18:14 GMT"]],
        [["Vary", "Accept-Encoding"], ["Vary", "Accept-Language"],
         ["Vary", "*"]],
        [["Access-Control-Allow-Origin", "*"],
         ["Access-Control-Expose-Headers", "X-A, X-B"]],
        [["Server", "nginx/1.25"], ["X-Powered-By", "PHP/8.2"],
         ["X-Request-Id", ""]],
        [["Content-Language", "zh-TW"], ["Content-Language", "en"],
         ["P3P", 'CP="NON DSP COR CURa"']],
        [["Refresh", '5; url=/next?a=1&b=2']],
        [["Alt-Svc", 'h3=":443"; ma=86400'],
         ["Strict-Transport-Security", "max-age=63072000; includeSubDomains"]],
        [["X-Custom", "é"], ["X-Custom2", "café"], ["X-Custom3", "ÿþ"]],
        [["X-Long", "y" * 4000]],
        [["X-Tab", "a\tb\tc"]],
        [[f"X-Many-{j}", str(j)] for j in range(50)],
    ]
    for i, hdrs in enumerate(weird_hdrs):
        add("weird-resp-header",
            {"status": [200, 301, 429][i % 3] if i % 3 != 1 else 200,
             "headers": hdrs,
             "body_b64": b64(json.dumps({"hdr": i}))},
            process="json-mark")
    for i in range(20):
        add("json-resp",
            {"status": 200,
             "headers": [["Content-Type", "application/json; charset=utf-8"]],
             "body_b64": b64(json.dumps(
                 {"i": i, "nested": {"a": [1, 2, {"b": "值"}]},
                  "f": 0.1 + i, "n": None, "big": 9007199254740993},
                 ensure_ascii=False))},
            process="json-mark")
    for i in range(15):
        add("binary-resp",
            {"status": 200,
             "headers": [["Content-Type", "application/octet-stream"]],
             "body_b64": b64(bytes((i * 13 + j * 7) % 256
                                   for j in range(1000 + i * 100)))},
            process="none")

    # --- F: AEAD tamper / replay on the response legs ---
    for i in range(6):
        add("tamper-process",
            {"status": 200, "headers": [], "body_b64": b64(f"t{i}")},
            expect="reject", reject_stage="aead-process", tamper="process",
            note="ciphertext flip on process-response: zero tolerance")
    for i in range(6):
        add("tamper-processed",
            {"status": 200, "headers": [], "body_b64": b64(f"t{i}")},
            expect="reject", reject_stage="aead-processed",
            tamper="processed",
            note="ciphertext flip on processed-response: zero tolerance")

    # --- G: processing-key (double encryption) failures + visibility ---
    for i in range(8):
        add("tamper-processing-body",
            {"status": 200, "headers": [["Content-Type", "application/json"]],
             "body_b64": b64(json.dumps({"secret": f"plain-{i}"}))},
            process="json-mark", expect="reject",
            reject_stage="processing-decrypt", tamper="processing-body",
            note="flip byte in processing ciphertext: server double-decrypt fails")
    for i in range(6):
        add("wrong-processing-key",
            {"status": 200, "headers": [], "body_b64": b64(f"secret-{i}")},
            expect="reject", reject_stage="processing-decrypt",
            tamper="wrong-processing-key",
            note="target encrypted under a key the server does not hold")
    for i in range(4):
        add("client-blind",
            {"status": 200,
             "headers": [["Content-Type", "application/json"]],
             "body_b64": b64(json.dumps(
                 {"token": f"TOPSECRET-{i}", "v": i}))},
            process="json-mark",
            note="client KV/transport layers contain ciphertext only; "
                 "plaintext appears only after server processing")
    add("body-encryption-none",
        {"status": 200, "headers": [], "body_b64": b64("plain-body")},
        body_encryption="none",
        note="unencrypted target body still chains (no processing header)")

    # --- H: extra wire oddities (2026-12-28) ---
    add("wire-trailer-cl",
        {"status": 200, "headers": [["X-A", "1"]],
         "body_b64": b64("trailer-body")},
        wire="chunked-trailer-cl",
        note="trailer Content-Length must not reframe; trailers not in KV")
    add("wire-chunk-overflow",
        {"status": 200, "headers": [], "body_b64": b64("hello")},
        wire="chunk-overflow", expect="reject",
        reject_stage="client-read",
        note="chunk size overflow must not hang or wrap")
    add("wire-chunk-uppercase",
        {"status": 200, "headers": [], "body_b64": b64("upper-hex")},
        wire="chunk-uppercase", note="uppercase hex chunk size")
    add("wire-bare-lf",
        {"status": 200, "headers": [["X-A", "1"]],
         "body_b64": b64("lf-body")},
        wire="bare-lf",
        note="bare LF line endings: parser leniency documented")
    add("wire-space-before-colon",
        {"status": 200, "headers": [["X-Bad", "v"]],
         "body_b64": b64("x")},
        wire="space-before-colon",
        note="whitespace before colon: http.client normalizes name to "
             "X-Bad before client-validate can see it (known parser "
             "leniency; KV-side name with space rejects in 390 suite)")
    add("wire-interim-103",
        {"status": 200, "headers": [], "body_b64": b64("after-103")},
        wire="interim-103", expect="reject",
        reject_stage="client-validate",
        note="103 Early Hints: http.client returns it as final, strict "
             "validate rejects non-final status (known gap: engine "
             "must skip interim 1xx; Ktor behaviour to verify)")
    add("wire-leading-crlf",
        {"status": 200, "headers": [], "body_b64": b64("lead")},
        wire="leading-crlf", expect="reject",
        reject_stage="client-read",
        note="leading blank lines: http.client BadStatusLine "
             "(RFC 9112 suggests ignoring one; strict reject here)")

    return list(_cases)


if __name__ == "__main__":
    cs = build_chain_cases()
    from collections import Counter
    print(len(cs), Counter(c["expect"] for c in cs))
    print(Counter(c["category"] for c in cs))
