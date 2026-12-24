"""Generate Kotlin对照 vectors for the weird-response full chain.
Each vector: request KV, mock response KV, wire/process/expect, and the
expected processed response (accept cases) computed by the Python spec.
Writes tests/vectors/ + KMP envelope test resources (same JSON)."""
import base64, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.weird_http.chain import expected_processed
from tests.weird_http.response_cases import build_chain_cases
from tests.weird_http.validate import strip_hop_by_hop

OUTS = [
    ROOT / "tests/vectors/weird-response-chain-vectors.json",
    ROOT / "kmp/envelope/src/commonTest/resources/weird-response-chain-vectors.json",
    ROOT / "kmp/envelope/src/jvmTest/resources/weird-response-chain-vectors.json",
]


def main():
    cases = build_chain_cases()
    vectors = []
    for c in cases:
        v = dict(c)
        if c["expect"] == "accept":
            r = c["response"]
            kv_headers = [(k, val.strip(" \t")) for k, val in
                          strip_hop_by_hop([tuple(p) for p in r["headers"]])]
            body = base64.b64decode(r["body_b64"] or "")
            status, headers, out_body = expected_processed(
                c, r["status"], kv_headers, body)
            v["expected_processed"] = {
                "status": status,
                "headers": [list(p) for p in headers],
                "body_b64": base64.b64encode(out_body).decode(),
            }
        else:
            v["expected_processed"] = None
        vectors.append(v)
    doc = {"version": 1, "count": len(vectors),
           "wire": "full chain: prepared-request -> mock weird response -> "
                   "process-response -> server processing -> "
                   "processed-response; headers/query pair arrays; body_b64",
           "cases": vectors}
    text = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    for out in OUTS:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    print(len(vectors), "chain vectors", len(text), "bytes",
          "sha256", hashlib.sha256(text.encode()).hexdigest()[:16])


if __name__ == "__main__":
    main()
