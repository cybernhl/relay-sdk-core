"""Weird HTTP request/response case generation (single responsibility).

Categories collected from RFC 9110/9112 edge cases and common real-world
API oddities.  Each case: KV payload fields + expect accept/reject.
Body is base64, headers/query are [key, value] pair arrays (order and
duplicates preserved) -- the SPEC 19.7 wire shape.
"""
import base64, gzip, json

def b64(b):
    if isinstance(b, str):
        b = b.encode()
    return base64.b64encode(b).decode()

_cases = []
def add(cat, kind="request", expect="accept", note="", **kw):
    c = {"id": f"{cat}-{len(_cases)+1:03d}", "category": cat, "kind": kind,
         "expect": expect, "note": note, "method": "POST", "path": "/echo",
         "status": 200, "headers": [], "query": [], "body_b64": ""}
    c.update(kw)
    _cases.append(c)
    return c

def build_cases():
    _cases.clear()
    # --- duplicate / case / empty headers ---
    for i in range(12):
        add("dup-header", headers=[["X-Dup", f"v{i}"], ["X-Dup", f"w{i}"],
                                   ["x-dup", f"z{i}"]], body_b64=b64(f"b{i}"))
    for name in ["X-CASE", "x-case", "X-CaSe", "CONTENT-TYPE", "content-type",
                 "X_Custom", "X.Custom", "X~Custom", "X`Custom", "X|Custom",
                 "X^Custom", "X!Custom", "X#Custom", "X$Custom", "X%Custom",
                 "X&Custom", "X'Custom", "X*Custom", "X+Custom"]:
        add("header-name", headers=[[name, "1"]])
    for v in ["", "a,b,c", "a;b;c", "a=b", '"quoted"',
              "a\\b", "a/b", "a:b", "a@b", "a(b)", "a[b]", "a{b}", "a<b>",
              "a?b", "a#b", "a%b", "a^b", "a|b", "a~b", "a`b", "a'b",
              "tab\there", "trailing-tab\t", "é", "café", "naïve", "ÿ",
              "a" * 500, "x" * 4000]:
        add("header-value", headers=[["X-V", v]])
    for v in [" ", "  padded  ", "line1\nline2", "line1\rline2", "a\r\nInjected: 1", "a\x00b",
              "a\x01b", "a\x08b", "a\x0bb", "a\x0cb", "a\x1bb", "a\x7fb",
              "中文", "emoji😀", "Ωμέγα", " fold", "\tfold", "a\n"]:
        add("header-value-reject", expect="reject", headers=[["X-V", v]])
    for name in ["X Bad", "X:Bad", "X\tBad", "", "X\x00Bad", "XéBad",
                 " X-Bad", "X-Bad ", "(X)", "X@Bad", "X/Bad", "X\\Bad"]:
        add("header-name-reject", expect="reject", headers=[[name, "1"]])
    # --- cookies ---
    for i in range(10):
        add("cookie", headers=[["Cookie", f"a={i}; b=x{i}; c="]])
    for i in range(10):
        add("set-cookie", kind="response", headers=[
            ["Set-Cookie", f"s={i}; Expires=Wed, 09 Jun 2027 10:18:14 GMT; Path=/"],
            ["Set-Cookie", f"t={i}; Max-Age=3600; HttpOnly"]],
            body_b64=b64("ok"))
    add("cookie", headers=[["Cookie", "a=1"], ["Cookie", "b=2"]])
    add("cookie", headers=[["Cookie", ""]])
    # --- query ---
    for i in range(15):
        add("dup-query", query=[["a", str(i)], ["a", str(i + 1)], ["b", ""]])
    for q in [[["q", "a b"]], [["q", "a+b"]], [["q", "a&b=c"]],
              [["q", "100%"]], [["q", "%2F%3F"]], [["q", "中文"]],
              [["q", "😀"]], [["", "v"]], [["k", ""]], [["k", "v=w"]],
              [["a.b", "1"]], [["a[b]", "1"]], [["a", "line\nbreak"]]]:
        exp = "reject" if any("\n" in v for _, v in q) else "accept"
        add("query", expect=exp, query=q)
    add("query", query=[[f"k{i}", str(i)] for i in range(100)])
    add("query", query=[["q", "x" * 3000]])
    # --- path / URL ---
    for p in ["/", "/a/b/c", "/a%20b", "/a%2Fb", "/%E4%B8%AD%E6%96%87",
              "/a;b", "/a,b", "/a:b", "/a@b", "/a+b", "/a~b", "/a_b-c.d",
              "/a//b", "/a/./b", "/a/../b", "/x" + "y" * 2000,
              "/" + "/".join(f"s{i}" for i in range(100))]:
        add("path", path=p)
    for p in ["/a b", "/中文", "/😀", "/a%2", "/a%zz", "/a%", "noslash",
              "/a\x00b", "/a\nb", "", "/a\tb"]:
        add("path-reject", expect="reject", path=p)
    # --- methods ---
    for m in ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS",
              "PROPFIND", "PURGE", "X-CUSTOM", "M-SEARCH"]:
        add("method", method=m, body_b64=b64("x") if m not in ("GET", "HEAD") else "")
    for m in ["get", "GE T", "", "G\x00ET"]:
        # lowercase method is a valid token; servers may 405 but transport ok
        add("method", method=m, expect="accept" if m == "get" else "reject")
    # --- bodies ---
    bodies = [b"", b"x", b"hello world", bytes(range(256)),
              bytes(range(256)) * 40, b"\x00" * 100, b"\xff\xfe\xfd",
              b"line1\r\nline2\nline3\r", b'{"a":1}', b"a=1&b=2",
              "中文😀".encode(), b"\x1f\x8b" + b"\x00" * 20,
              bytes((i * 37) % 256 for i in range(65536))]
    for b in bodies:
        add("body", body_b64=b64(b), headers=[["Content-Type", "application/octet-stream"]])
    add("body-gzip", body_b64=b64(gzip.compress(b"hello gzip" * 100)),
        headers=[["Content-Encoding", "gzip"]])
    # JSON oddities as body (transport must not parse/rewrite)
    for obj in ['{"a":1e400}', '{"a":9007199254740993}', '{"a":0.1}',
                '{"a":null}', '{"a":[1,[2,[3,[4]]]]}', '{"a":"\\uD83D\\uDE00"}',
                '{"a":"\\u0000"}', '{"dup":1,"dup":2}', '{"": "empty key"}',
                '{"a":1,}','not json at all', '{"big":"' + "x" * 5000 + '"}',
                '[1,2,3]', '"just a string"', '123', 'true', 'null',
                '{"a":NaN}', '{"a":Infinity}', '{"a":-0}', '{"a":1E-9}']:
        add("json-body", body_b64=b64(obj),
            headers=[["Content-Type", "application/json"]])
    # form / multipart
    for body in ["a=1&b=2", "a=&b", "a", "a=hello+world", "a=%E4%B8%AD",
                 "a=1&a=2&a=3", "a[b]=1", "a[]=1&a[]=2"]:
        add("form", body_b64=b64(body),
            headers=[["Content-Type", "application/x-www-form-urlencoded"]])
    mp = (b"--BOUND\r\nContent-Disposition: form-data; name=\"f\"; "
          b"filename=\"a.txt\"\r\nContent-Type: text/plain\r\n\r\n"
          b"file-content\r\n--BOUND--\r\n")
    add("multipart", body_b64=b64(mp),
        headers=[["Content-Type", "multipart/form-data; boundary=BOUND"]])
    mp2 = b"--B\r\nContent-Disposition: form-data; name=\"x\"\r\n\r\n" + bytes(range(256)) + b"\r\n--B--\r\n"
    add("multipart", body_b64=b64(mp2),
        headers=[["Content-Type", "multipart/form-data; boundary=B"]])
    # --- framing / hop-by-hop (smuggling class) ---
    add("framing-reject", expect="reject", headers=[["Content-Length", "5"]], body_b64=b64("hello"))
    add("framing-reject", expect="reject", headers=[["Content-Length", "5"], ["Content-Length", "6"]], body_b64=b64("hello"))
    add("framing-reject", expect="reject", headers=[["Content-Length", "5"], ["content-length", "5"]], body_b64=b64("hello"))
    add("framing-reject", expect="reject", headers=[["Transfer-Encoding", "chunked"]], body_b64=b64("hello"))
    add("framing-reject", expect="reject", headers=[["Content-Length", "5"], ["Transfer-Encoding", "chunked"]], body_b64=b64("hello"))
    add("framing-reject", expect="reject", headers=[["Transfer-Encoding", "gzip, chunked"]], body_b64=b64("hello"))
    add("hop-by-hop", headers=[["Connection", "keep-alive"], ["Keep-Alive", "timeout=5"],
                               ["X-Real", "1"]], note="hop-by-hop stripped on reconstruct")
    add("hop-by-hop", headers=[["Connection", "close"], ["Upgrade", "h2c"]])
    # chunked response from target is dechunked by http.client; KV carries body
    add("chunked-note", kind="response", body_b64=b64("dechunked-body"),
        note="target chunked response arrives dechunked; KV must not re-add TE")
    # --- response statuses ---
    for st in [200, 201, 202, 301, 302, 307, 308, 400, 401, 403, 404,
               405, 409, 410, 418, 422, 429, 500, 502, 503]:
        hdrs = [["Location", "/elsewhere"]] if st in (301, 302, 307, 308) else []
        add("status", kind="response", status=st, headers=hdrs,
            body_b64=b64(f"status-{st}"))
    add("status", kind="response", status=204, body_b64="")
    add("status", kind="response", status=304, body_b64="",
        headers=[["ETag", '"abc"']])
    add("status-reject", kind="response", status=204, expect="reject", body_b64=b64("nope"))
    add("status-reject", kind="response", status=304, expect="reject", body_b64=b64("nope"))
    add("status-reject", kind="response", status=100, expect="reject", body_b64="")
    add("status-reject", kind="response", status=999, expect="reject", body_b64="")
    # --- auth / misc real-world headers ---
    for v in ["Bearer abc.def.ghi", "Basic dXNlcjpwYXNz", "Bearer ",
              "Digest username=\"u\", response=\"abc\""]:
        add("auth", headers=[["Authorization", v]])
    add("auth", headers=[["WWW-Authenticate", 'Bearer realm="x"'],
                         ["WWW-Authenticate", 'Basic realm="y"']], kind="response", status=401)
    for i in range(20):
        add("mixed", method=["POST", "PUT", "PATCH"][i % 3],
            path=f"/api/v{i}/items/{i}",
            query=[["page", str(i)], ["tag", "a"], ["tag", "b"]],
            headers=[["Content-Type", "application/json"], ["X-Req-Id", f"r-{i}"],
                     ["Accept", "application/json"], ["Accept", "text/plain"]],
            body_b64=b64(json.dumps({"i": i, "s": "值" * (i + 1)})))
    for i in range(30):
        add("bulk-header", headers=[[f"X-H-{j}", f"v{j}-{i}"] for j in range(20)],
            body_b64=b64(f"bulk-{i}"))
    for i in range(30):
        add("bulk-response", kind="response", status=[200,201,202,203,205][i % 5],
            headers=[["X-R", str(i)], ["Set-Cookie", f"a={i}; Path=/"]],
            body_b64=b64(bytes((i + j) % 256 for j in range(200))))
    for i in range(40):
        add("fuzz-body", body_b64=b64(bytes((i * 31 + j * 17) % 256
                                           for j in range(i * 13 % 500))),
            headers=[["X-Fuzz", str(i)]])
    # --- extra weird formats (2026-12-28, web-researched) ---
    # TE/CL obfuscation (TE.TE / CL.TE / TE.CL / CL.0 family): any real
    # framing header from KV rejects; lookalike names are plain headers
    # at transport layer (downstream parsers may disagree -- documented).
    for hdrs in [[["Transfer-Encoding", "xchunked"]],
                 [["Transfer-Encoding", "chunked\x0b"]],
                 [["Transfer-Encoding", "chunked\x0c"]],
                 [["Transfer-Encoding", " chunked"]],
                 [["Transfer-Encoding", "chunked;"]],
                 [["Transfer-Encoding", "identity"],
                  ["Transfer-Encoding", "chunked"]],
                 [["Content-Length", "+5"]],
                 [["Content-Length", "0x5"]],
                 [["Content-Length", "5, 5"]],
                 [["Content-Length", "5 "]],
                 [["Content-Length", "99999999999999999999999999"]],
                 [["Content-Length", "-1"]],
                 [["Content-Length", ""]]]:
        add("smuggling-reject", expect="reject", headers=hdrs,
            body_b64=b64("hello"), note="framing ambiguity must reject")
    for name in ["Transfer-Encoding ", "Transfer-Encoding\x0b",
                 "Transfer-Encoding\x0c", "\x0bTransfer-Encoding",
                 "Content-Length:", "Transfer Encoding"]:
        add("smuggling-reject", expect="reject", headers=[[name, "chunked"]],
            note="obfuscated framing header name is not a token")
    for hdrs in [[["Transfer_Encoding", "chunked"]],
                 [["Content_Length", "5"]],
                 [["X-Transfer-Encoding", "chunked"]],
                 [["TE", "trailers"]]]:
        add("smuggling-lookalike", headers=hdrs, body_b64=b64("hello"),
            note="lookalike name: plain header here; some downstream "
                 "parsers normalize _/- (documented risk)")
    # header injection attempts
    for v in ["a\r\nSet-Cookie: evil=1", "a\nLocation: /evil",
              "a\rb", "a\u2028b", "a\u2029b", "a\u0085b",
              "a%0d%0aInjected: 1"]:
        exp = "accept" if "%0d" in v or "\u0085" in v else "reject"
        add("header-injection", expect=exp, headers=[["X-V", v]],
            note="CRLF/unicode line separators reject; %-encoded and "
                 "NEL obs-text are inert bytes")
    add("header-injection", expect="reject",
        headers=[["X\uff1aBad", "1"]], note="fullwidth colon in name")
    # unicode normalization: transport preserves, never normalizes
    for q in [[["q", "caf\u00e9"]], [["q", "cafe\u0301"]],
              [["q", "\u212a"]], [["q", "\u0130"]],
              [["q", "\ufb01"]], [["q", "\u00bd"]],
              [["\u212a", "kelvin-key"]]]:
        add("unicode-norm", query=q,
            note="NFC/NFD/Kelvin/ligature preserved byte-exact in KV")
    for p in ["/%e4%b8%ad", "/%c0%af", "/%c0%9f", "/a%252fb",
              "/%2e%2e/%2e%2e/etc", "/a%00b"]:
        add("unicode-norm", path=p,
            note="percent forms (incl overlong UTF-8) are opaque ASCII")
    add("unicode-norm", expect="reject", headers=[["X-V", "cafe\u0301"]],
        note="combining mark is non-latin-1 in header value")
    # compression: bytes preserved, SDK never decompresses (bomb-safe)
    bomb = gzip.compress(b"\x00" * 1_000_000)
    add("compression", body_b64=b64(bomb),
        headers=[["Content-Encoding", "gzip"]],
        note=f"gzip bomb shape: {len(bomb)}B expands to 1MB; "
             "transport carries compressed bytes only")
    add("compression", body_b64=b64(gzip.compress(gzip.compress(b"x" * 10000))),
        headers=[["Content-Encoding", "gzip, gzip"]],
        note="nested gzip, duplicate coding list")
    for enc, payload in [("br", b"\x1b\x03\x00fake-brotli"),
                         ("deflate", b"\x78\x9c\x63\x60\x60\x60\x00\x00"),
                         ("zstd", b"\x28\xb5\x2f\xfd\x00fake-zstd"),
                         ("identity", b"plain"), ("unknown-enc", b"???")]:
        add("compression", body_b64=b64(payload),
            headers=[["Content-Encoding", enc]],
            note="unknown/foreign coding: opaque bytes, no decode attempt")
    # huge numbers everywhere (transport must not parse them)
    for obj in ['{"a":1e9999}', '{"a":-1e9999}',
                '{"a":' + "9" * 200 + '}', '{"a":1e-9999}',
                '{"a":0.30000000000000004}', '[1e308,1e308]']:
        add("huge-number", body_b64=b64(obj),
            headers=[["Content-Type", "application/json"]])
    add("huge-number", headers=[["X-Num", "9" * 100]],
        query=[["n", "1" * 100]])
    # trailer / Expect / Upgrade
    add("trailer", headers=[["Trailer", "X-Checksum"],
                            ["X-Real", "1"]], body_b64=b64("x"),
        note="Trailer announcement is hop-by-hop, stripped on rebuild")
    add("trailer", kind="response",
        headers=[["Trailer", "Expires"], ["X-Real", "1"]],
        body_b64=b64("x"))
    for v in ["100-continue", "100-Continue", "banana"]:
        add("expect", headers=[["Expect", v]], body_b64=b64("x"),
            note="Expect forwarded as-is; unknown expectation may 417 "
                 "at target, transport does not decide")
    add("upgrade", headers=[["Upgrade", "websocket"],
                            ["Connection", "Upgrade"],
                            ["Sec-WebSocket-Key", "dGhlIHNhbXBsZSBub25jZQ=="],
                            ["Sec-WebSocket-Version", "13"]],
        note="Upgrade/Connection hop-by-hop stripped; no tunnel in KV")
    add("upgrade", headers=[["Upgrade", "h2c"],
                            ["HTTP2-Settings", "AAMAAABkAAQAAP__"]])
    add("upgrade", kind="response", status=101, expect="reject",
        body_b64="", note="101 Switching Protocols is not final here")
    # CONNECT / request-target forms
    add("connect-form", method="CONNECT", path="/echo", body_b64="",
        note="CONNECT token transports; authority-form target below")
    for p in ["example.com:443", "*", "http://example.com/echo",
              "https://user@example.com/echo"]:
        add("target-form-reject", expect="reject", path=p,
            note="authority/asterisk/absolute-form not in KV path shape; "
                 "origin-form only, reject rather than guess")
    for p in ["//example.com/echo", "/a#fragment", "/a\\b", "/a|b",
              "/a^b", "/a`b", "/a{b}", "/a<b>"]:
        add("target-form", path=p,
            note="opaque ASCII path preserved (fragment/backslash "
                 "semantics are target's problem, documented)")
    # obs-text header values (0x80-0xFF latin-1 range)
    for v in ["\x80\x81\x82", "\x9f", "\xa0nbsp", "\x85nel", "\xff\xfe"]:
        add("obs-text", headers=[["X-V", v]],
            note="obs-text bytes preserved as latin-1")
    # duplicate singleton headers: pair array preserves, target decides
    add("dup-singleton", headers=[["Content-Type", "text/plain"],
                                  ["Content-Type", "application/json"]],
        body_b64=b64("{}"), note="duplicate Content-Type preserved")
    add("dup-singleton", headers=[["Host", "a.example"],
                                  ["Host", "b.example"]],
        note="duplicate Host preserved; strict targets reject")
    add("dup-singleton", headers=[["Authorization", "Bearer a"],
                                  ["Authorization", "Bearer b"]])
    add("dup-singleton", kind="response",
        headers=[["Content-Type", "text/html"],
                 ["Content-Type", "application/json"]],
        body_b64=b64("{}"))
    add("dup-singleton", kind="response",
        headers=[["Content-Encoding", "gzip"],
                 ["Content-Encoding", "br"]],
        body_b64=b64("x"))
    return list(_cases)

if __name__ == "__main__":
    cs = build_cases()
    print(len(cs), "cases")
    from collections import Counter
    print(Counter(c["expect"] for c in cs))
    print(Counter(c["category"] for c in cs))
