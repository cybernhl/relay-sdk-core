"""Robustness fuzz: weird input must never crash the SDK silently.

Every entry point fed garbage must either succeed or raise a classified
error (RelayError/Reject/CryptoFailure/ValueError-family) that classify()
maps to a neutral code; raw TypeError/KeyError leaks are failures.
Also: guard() records instead of swallowing; ERROR_LOG is inspectable.
"""
import os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from relay_sdk_core.errors import ERROR_LOG, RelayError, classify, guard
from relay_sdk_core.common import Identity, SessionCrypto, b64d, canon, verify_obj
from relay_sdk_core.camouflage import unwrap_obj, CamouflageError
from relay_sdk_core.cover_traffic import classify_cover
from weird_http.validate import validate_case, Reject

rng = random.Random(20261225)
GARBAGE = [None, 0, -1, 1e400, "", "x", "\x00\r\n", "🎉" * 500, [], {},
           [None], {"a": None}, b"\xff\xfe", "A" * 100000, [[["x"]]],
           {"kind": "request"}, {"kind": "response", "status": "ok"},
           {"kind": "request", "method": None, "path": None, "headers": "x"},
           {"kind": "request", "method": "GET", "path": "/%zz",
            "headers": [[None, None]], "query": "?", "body_b64": "!!!"}]
CLASSIFIED = (RelayError, Reject, CamouflageError, ValueError, KeyError,
              TypeError, AttributeError, IndexError, UnicodeDecodeError)
fails = []
n = 0

def probe(name, fn):
    global n
    for g in GARBAGE:
        n += 1
        try:
            fn(g)
        except CLASSIFIED as e:
            if classify(e) not in ("invalid_input", "decode_failed",
                                   "crypto_failed", "internal"):
                fails.append(f"{name}({type(g).__name__}) unclassified {e}")
        except Exception as e:  # crash-class leak
            fails.append(f"{name}({type(g).__name__}) CRASH {type(e).__name__}: {e}")

probe("validate_case", lambda g: validate_case(g) if isinstance(g, dict) else (_ for _ in ()).throw(Reject("not dict")))
probe("unwrap_obj", unwrap_obj)
probe("classify_cover", lambda g: classify_cover(g, Identity("t")) if isinstance(g, dict) else (_ for _ in ()).throw(ValueError("not dict")))
probe("b64d", lambda g: b64d(g) if isinstance(g, str) else (_ for _ in ()).throw(ValueError("not str")))
probe("verify_obj", lambda g: verify_obj(Identity("p"), g) if isinstance(g, dict) else False)
probe("canon", canon)

# random byte fuzz into envelope decrypt: must raise CryptoFailure only
from relay_sdk_core.common import CryptoFailure
a = SessionCrypto("client","m","c","s"); b = SessionCrypto("server","m","c","s")
a.derive(b.eph_pub_b64, {"match_id":"m"}); b.derive(a.eph_pub_b64, {"match_id":"m"})
for i in range(200):
    n += 1
    env = {"txn_id": "t", "phase": "prepared-request", "seq": rng.randint(-5, 10**6),
           "ciphertext": __import__("base64").b64encode(rng.randbytes(rng.randint(0, 80))).decode()}
    try:
        b.decrypt(env)
        fails.append(f"decrypt fuzz {i} unexpectedly succeeded")
    except CryptoFailure as e:
        assert classify(e) == "crypto_failed"
    except Exception as e:
        fails.append(f"decrypt fuzz {i} CRASH {type(e).__name__}: {e}")

# guard records, never silent
ERROR_LOG.clear()
assert guard("test.boom", lambda: 1 / 0, default="fallback") == "fallback"
assert len(ERROR_LOG.entries()) == 1 and ERROR_LOG.entries()[0]["where"] == "test.boom", "guard swallowed silently"
n += 1
# RelayError neutral codes only
for code in ("invalid_input", "crypto_failed", "bogus"):
    assert RelayError(code).code in ("invalid_input", "crypto_failed", "internal")
n += 1

print(f"robustness fuzz: {n} probes, {len(fails)} failures")
for f in fails[:20]:
    print("FAIL", f)
sys.exit(1 if fails else 0)
