"""Server-side response processing example (single responsibility).

Mirrors the SPEC two-stage flow: server receives the raw target response
in KV form, processes it, returns processed KV.  Modes:
- "add-header": append X-Processed-By, body untouched (binary-safe)
- "json-mark":  add-header + if body is a JSON object, set
                "_processed": true and re-serialize canonically
- "none":       identity (fidelity baseline)
Status is always preserved.  Framing/hop-by-hop headers must already
have been stripped by the client before KV-izing (validate.py rules).
"""
import json


def process_response(status, headers, body, mode="add-header"):
    """Return (status, headers, body) after server processing."""
    out_headers = [tuple(p) for p in headers]
    out_body = body
    if mode in ("add-header", "json-mark"):
        out_headers.append(("X-Processed-By", "relay-server"))
    if mode == "json-mark":
        try:
            obj = json.loads(body.decode("utf-8"))
        except Exception:
            obj = None
        if isinstance(obj, dict):
            obj["_processed"] = True
            out_body = json.dumps(obj, ensure_ascii=False,
                                  separators=(",", ":"),
                                  sort_keys=True).encode("utf-8")
    return status, out_headers, out_body
