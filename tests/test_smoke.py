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

def test_server_group_core():
    # SPEC 19: member certs, epoch fencing, KV/JSON canonical round-trip
    from relay_sdk_core.server_group import (
        EpochAuthority, EpochError, EpochFence, decode_envelope,
        encode_envelope, issue_member_certificate, make_kv_payload,
        make_switch_announcement, parse_kv_payload,
        verify_member_certificate)
    now, far = 1_800_000_000_000, 1_800_086_400_000
    market, srv = Identity("marketplace"), Identity("server-1")
    mpub = Identity.from_pub("marketplace", market.pub_b64)
    cert = issue_member_certificate(market, "seller-1", "server-1",
                                    srv.pub_b64, "primary", 0, "group-1",
                                    far, now_ms=now)
    assert verify_member_certificate(mpub, cert, now_ms=now) == (True, "ok")
    assert verify_member_certificate(mpub, None, now_ms=now)[0] is False
    forged = issue_member_certificate(srv, "seller-1", "server-1",
                                      srv.pub_b64, "primary", 0, "group-1",
                                      far, now_ms=now)
    assert verify_member_certificate(mpub, forged, now_ms=now)[0] is False
    auth = EpochAuthority(market)
    lease1 = auth.issue_epoch("group-1", "server-1", now_ms=now)
    lease2 = auth.issue_epoch("group-1", "server-1", now_ms=now)
    fence = EpochFence("group-1", mpub)
    spub = Identity.from_pub("server-1", srv.pub_b64)
    assert fence.accept_announcement(
        make_switch_announcement(srv, lease2, now_ms=now), spub, now_ms=now)
    try:
        fence.accept_announcement(
            make_switch_announcement(srv, lease1, now_ms=now), spub,
            now_ms=now)
        raise AssertionError("stale epoch accepted")
    except EpochError:
        pass
    kv = make_kv_payload("POST", "/x", headers=[["X-Dup", "1"], ["X-Dup", "2"]],
                         query=[["q", 'a"b\\c\n中文']], body=bytes(range(256)))
    parsed = parse_kv_payload(decode_envelope(encode_envelope(kv)))
    assert parsed["headers"] == [("X-Dup", "1"), ("X-Dup", "2")]
    assert parsed["body"] == bytes(range(256))

if __name__ == "__main__":
    test_camouflage_roundtrip(); test_sign_roundtrip(); test_server_group_core(); print("ok")
