"""Generate Kotlin对照 test vectors from the Python weird-http cases.
Writes the same JSON to tests/vectors/ and KMP envelope test resources."""
import hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.weird_http.cases import build_cases

OUTS = [
    ROOT / "tests/vectors/weird-http-vectors.json",
    ROOT / "kmp/envelope/src/commonTest/resources/weird-http-vectors.json",
    ROOT / "kmp/envelope/src/jvmTest/resources/weird-http-vectors.json",
]


def main():
    cases = build_cases()
    doc = {"version": 1, "count": len(cases),
           "wire": "headers/query are [key,value] pair arrays; body_b64; "
                   "path (not url); status in payload extra",
           "cases": cases}
    text = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    for out in OUTS:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    print(len(cases), "vectors", len(text), "bytes",
          "sha256", hashlib.sha256(text.encode()).hexdigest()[:16])


if __name__ == "__main__":
    main()
