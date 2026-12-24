package com.cybernhl.relay.crypto

/**
 * Directional AEAD session cipher (ChaCha20-Poly1305; AES-256-GCM may be
 * negotiated where hardware-accelerated). Seq is the nonce source and must
 * never repeat under one key. Associated data binds match/txn/phase/seq.
 */
interface SessionCipher {
    fun seal(seq: Long, associatedData: ByteArray, plaintext: ByteArray): ByteArray
    /** @throws CryptoFailure on any tag/seq/AD mismatch. */
    fun open(seq: Long, associatedData: ByteArray, ciphertext: ByteArray): ByteArray
    fun destroy()
}
