#!/usr/bin/env python3
"""SPEC 18.15 demo: plaintext -> sealed (AEAD) -> camouflage text ->
unwrap -> decrypt. Camouflage is not encryption; it only wraps the
sealed ciphertext so it looks like ordinary words on a plaintext broker.
Keys are generated in-memory and never printed.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

from relay_sdk_core.camouflage import decode, encode, expansion_ratio
from relay_sdk_core.common import Identity, b64e, open_sealed, seal_obj


def main():
    platform = Identity("platform")
    recipient_enc = X25519PrivateKey.generate()
    recipient_pub = b64e(recipient_enc.public_key().public_bytes_raw())

    plaintext = {"broker_real": "mqtts://broker.example:8883",
                 "topic_prefix": "relay/seat-1/match-1",
                 "note": "demo only, not a real credential"}
    sealed = seal_obj(platform, recipient_pub, "client-1", plaintext,
                      {"shop_order_id": "order-demo", "match_id": "match-demo"})
    sealed_bytes = json.dumps(sealed, sort_keys=True).encode()
    text = encode(sealed_bytes)

    print("== 1. plaintext (never sent) ==")
    print(json.dumps(plaintext, ensure_ascii=False))
    print("\n== 2. sealed envelope on the wire without camouflage ==")
    print(sealed_bytes.decode()[:160] + " ...")
    print(f"sealed bytes: {len(sealed_bytes)}")
    print("\n== 3. camouflage text (what a plaintext broker sees) ==")
    print(text)
    print(f"camouflage chars: {len(text)}  "
          f"expansion vs sealed: {expansion_ratio(sealed_bytes):.2f}x")

    restored = decode(text)
    assert restored == sealed_bytes
    opened = open_sealed(recipient_enc, "client-1",
                         json.loads(restored.decode()),
                         Identity.from_pub("platform", platform.pub_b64))
    print("\n== 4. unwrap + decrypt ==")
    print(json.dumps(opened, ensure_ascii=False))
    assert opened == plaintext
    print("\nOK: round-trip identical. Camouflage hid the shape only; "
          "the AEAD sealed envelope provided the security.")


if __name__ == "__main__":
    main()
