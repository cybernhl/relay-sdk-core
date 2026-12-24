import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from relay_sdk_core.camouflage import encode, decode, wrap_obj, unwrap_obj
from relay_sdk_core.common import Identity, sign_obj, verify_obj
def test_camouflage_roundtrip():
    data = bytes(range(256))*4
    assert decode(encode(data)) == data
    assert unwrap_obj(wrap_obj({"data":[1,2,3]})) == {"data":[1,2,3]}
def test_sign_roundtrip():
    a = Identity("a")
    signed = sign_obj(a, {"y": 2})
    assert verify_obj(Identity.from_pub("a", a.pub_b64), signed)
    signed["y"] = 3
    assert not verify_obj(Identity.from_pub("a", a.pub_b64), signed)
if __name__ == "__main__":
    test_camouflage_roundtrip(); test_sign_roundtrip(); print("ok")
