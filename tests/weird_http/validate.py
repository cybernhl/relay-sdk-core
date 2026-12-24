"""HTTP reconstruction validation rules (single responsibility).

KV transport preserves almost anything; the danger is rebuilding a real
HTTP message from it.  Rules follow RFC 9110/9112 strict choices:
- header names are tokens; values carry no CR/LF/NUL/other controls,
  no obs-fold (leading SP/HTAB), no non-latin-1 (must be encoded by caller)
- framing headers (Content-Length / Transfer-Encoding) are never taken
  from KV: duplicates or CL+TE are request-smuggling ambiguity -> reject
- path/query are percent-encoded ASCII only, no space/control/NUL
- 204/304 responses must not carry a body; 1xx is not a final response
"""
import re

TOKEN = re.compile(r"^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$")
HOP_BY_HOP = {"connection", "keep-alive", "proxy-connection", "te",
              "trailer", "trailers", "upgrade", "proxy-authorization",
              "proxy-authenticate"}
FRAMING = {"content-length", "transfer-encoding"}


class Reject(ValueError):
    pass


def _check_value(v, what):
    if v[:1] in (" ", "\t"):
        raise Reject(f"{what}: obs-fold/leading whitespace")
    for ch in v:
        o = ord(ch)
        if o in (0x0d, 0x0a, 0x00):
            raise Reject(f"{what}: CR/LF/NUL in value")
        if o < 0x20 and ch != "\t":
            raise Reject(f"{what}: control char U+{o:04X}")
        if o == 0x7f:
            raise Reject(f"{what}: DEL in value")
        if o > 0xff:
            raise Reject(f"{what}: non-latin-1 char U+{o:04X} must be encoded")


def validate_headers(pairs):
    seen_framing = []
    for name, value in pairs:
        if not TOKEN.match(name or ""):
            raise Reject(f"bad header name {name!r}")
        _check_value(value, f"header {name}")
        if name.lower() in FRAMING:
            seen_framing.append(name.lower())
    if seen_framing:
        raise Reject(f"framing header from KV not allowed: {seen_framing}")


def validate_path(path):
    if not path.startswith("/"):
        raise Reject("path must start with /")
    for ch in path:
        o = ord(ch)
        if o <= 0x20 or o == 0x7f or o > 0x7e:
            raise Reject(f"path char U+{o:04X} must be percent-encoded")
    # malformed percent escapes
    i = 0
    while i < len(path):
        if path[i] == "%":
            if not re.match(r"%[0-9A-Fa-f]{2}", path[i:i + 3]):
                raise Reject("malformed percent-encoding in path")
            i += 3
        else:
            i += 1


def validate_case(case):
    """Raise Reject if the KV case must not be reconstructed as HTTP."""
    if case["kind"] == "request":
        if not TOKEN.match(case.get("method") or ""):
            raise Reject("bad method token")
        validate_path(case["path"])
    else:
        status = case.get("status", 0)
        if status < 200 or status > 599:
            raise Reject(f"status {status} not a final response")
        if status in (204, 304) and case.get("body_b64"):
            raise Reject(f"{status} must not carry body")
    validate_headers([tuple(p) for p in case.get("headers", [])])
    for k, v in case.get("query", []):
        for s in (k, v):
            for ch in s:
                if ord(ch) in (0x0d, 0x0a, 0x00):
                    raise Reject("CR/LF/NUL in query")
    return True


def strip_hop_by_hop(pairs):
    return [(k, v) for k, v in pairs if k.lower() not in HOP_BY_HOP]
