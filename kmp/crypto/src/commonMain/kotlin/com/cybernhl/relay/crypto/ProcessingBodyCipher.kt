package com.cybernhl.relay.crypto

/**
 * Processing-key body cipher (double encryption): the target response
 * body is AEAD-encrypted under a key held only by target + server.
 * The client never holds it; it KV-izes ciphertext and adds transport
 * AEAD on top.  Server decrypts transport first, then this layer.
 * Wire blob: nonce(12) || ChaCha20-Poly1305 ciphertext+tag.
 * AD binds scheme + status, mirroring
 * tests/weird_http/processing_crypto.py exactly.
 */
interface ProcessingBodyCipher {
    fun encrypt(plaintext: ByteArray, status: Int, nonce: ByteArray): ByteArray
    /** @throws CryptoFailure on any tag/AD mismatch. */
    fun decrypt(blob: ByteArray, status: Int): ByteArray

    companion object {
        const val HEADER = "X-Body-Encryption"
        const val VALUE = "chacha20poly1305-processing-v1"
        fun associatedData(status: Int): ByteArray =
            "relay-processing-body-v1:$VALUE:$status".encodeToByteArray()
    }
}
