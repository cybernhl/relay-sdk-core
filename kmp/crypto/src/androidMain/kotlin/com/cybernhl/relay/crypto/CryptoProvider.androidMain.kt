package com.cybernhl.relay.crypto

/**
 * TODO(Phase 4): platform primitives - Android Keystore / iOS Secure Enclave,
 * or Rust core via UniFFI. Interface is final; do not add RSA.
 */
actual object CryptoProvider {
    actual fun newIdentityKeys(): IdentityKeys = TODO("platform crypto not yet wired")
    actual fun newKeyAgreement(): KeyAgreement = TODO("platform crypto not yet wired")
    actual fun deriveSessionCiphers(
        sharedSecret: ByteArray, transcript: ByteArray, initiator: Boolean,
    ): Pair<SessionCipher, SessionCipher> = TODO("platform crypto not yet wired")
    actual fun sha256(data: ByteArray): ByteArray = TODO("platform crypto not yet wired")
    actual fun processingBodyCipher(key: ByteArray): ProcessingBodyCipher = TODO("platform crypto not yet wired")
}
