"""Full weird-response chain suite: prepared-request AEAD -> client
reconstructs POST -> mock weird wire response -> client KV-izes ->
process-response AEAD -> server processes -> processed-response AEAD ->
client extracts and compares.  Run: python tests/test_weird_response_chain.py
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.weird_http.chain import run_chain
from tests.weird_http.response_cases import build_chain_cases


def main():
    cases = build_chain_cases()
    results = run_chain(cases)
    bad = [r for r in results if not r["ok"]]
    print(f"weird-response-chain: {len(results) - len(bad)}/{len(results)} PASS "
          f"(accept={Counter(c['expect'] for c in cases)['accept']}, "
          f"reject={Counter(c['expect'] for c in cases)['reject']})")
    for r in bad:
        print("FAIL", r)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
