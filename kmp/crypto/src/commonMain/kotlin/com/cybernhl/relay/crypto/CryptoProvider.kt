package com.cybernhl.relay.crypto

/** Factory only; platform actuals supply primitives (JDK / Keystore / Secure Enclave / Rust core later). */
expect object CryptoProvider {
    fun newIdentityKeys(): IdentityKeys
    fun newKeyAgreement(): KeyAgreement
    /** HKDF-SHA256 derive directional keys from shared secret + transcript. */
    fun deriveSessionCiphers(sharedSecret: ByteArray, transcript: ByteArray, initiator: Boolean): Pair<SessionCipher, SessionCipher>
    fun sha256(data: ByteArray): ByteArray
    /** Processing-key body cipher; key held by target + server only, never client. */
    fun processingBodyCipher(key: ByteArray): ProcessingBodyCipher
}
