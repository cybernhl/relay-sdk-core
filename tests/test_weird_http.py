"""Weird HTTP KV transport suite: 390 cases through AEAD envelope ->
parse -> validate -> real HTTP reconstruction vs raw mock target.
Run: python tests/test_weird_http.py  (exit 1 on any failure)"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.weird_http.cases import build_cases
from tests.weird_http.harness import run_all


def main():
    cases = build_cases()
    results = run_all(cases)
    bad = [r for r in results if not r["ok"]]
    print(f"weird-http: {len(results) - len(bad)}/{len(results)} PASS "
          f"(accept={Counter(c['expect'] for c in cases)['accept']}, "
          f"reject={Counter(c['expect'] for c in cases)['reject']})")
    for r in bad:
        print("FAIL", r)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
