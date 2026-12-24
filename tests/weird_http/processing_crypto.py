"""Processing-key body encryption (single responsibility).

Double-encryption model (Sit correction 2026-12-24): the target/mock
response body is itself AEAD-encrypted under a processing key held only
by the target and the server agent.  The client does not hold this key:
it KV-izes the ciphertext body and applies transport AEAD on top
(second encryption).  The server decrypts transport first, then uses
the processing key to decrypt the body, processes plaintext, and
returns plaintext processed KV to the client.

Wire body blob: nonce(12) || ChaCha20-Poly1305 ciphertext+tag.
AD binds the scheme header value + response status, so a blob cannot
be replayed under a different status.
"""
import hashlib, os

from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

HEADER = "X-Body-Encryption"
VALUE = "chacha20poly1305-processing-v1"


class ProcessingDecryptFailure(Exception):
    pass


def _ad(status):
    return f"relay-processing-body-v1:{VALUE}:{status}".encode()


class ProcessingBodyCipher:
    """Held by target + server only.  Never given to the client."""

    def __init__(self, key):
        assert len(key) == 32
        self._aead = ChaCha20Poly1305(key)

    def encrypt(self, plaintext, status, nonce=None):
        nonce = nonce or os.urandom(12)
        return nonce + self._aead.encrypt(nonce, plaintext, _ad(status))

    def decrypt(self, blob, status):
        if len(blob) < 12 + 16:
            raise ProcessingDecryptFailure("processing blob too short")
        try:
            return self._aead.decrypt(blob[:12], blob[12:], _ad(status))
        except Exception:
            raise ProcessingDecryptFailure(
                "processing body AEAD verify failed")


def test_processing_key():
    """Deterministic TEST-ONLY key so Kotlin vectors can decrypt the
    same blobs.  Production processing keys are provisioned per
    service and never appear in vectors/repos."""
    return hashlib.sha256(b"relay-test-processing-key").digest()


def wrong_processing_key():
    return hashlib.sha256(b"relay-wrong-processing-key").digest()
