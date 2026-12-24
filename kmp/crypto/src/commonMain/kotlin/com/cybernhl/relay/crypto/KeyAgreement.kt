package com.cybernhl.relay.crypto

/** X25519 ephemeral key agreement only; fresh keypair per match/failover. */
interface KeyAgreement {
    val publicKey: ByteArray
    fun agree(peerPublicKey: ByteArray): ByteArray
}
