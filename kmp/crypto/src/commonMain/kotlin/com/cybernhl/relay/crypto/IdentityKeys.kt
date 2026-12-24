package com.cybernhl.relay.crypto

/** Ed25519 identity signing only. No RSA anywhere in this SDK. */
interface IdentityKeys {
    val publicKey: ByteArray
    fun sign(message: ByteArray): ByteArray
    fun verify(publicKey: ByteArray, message: ByteArray, signature: ByteArray): Boolean
}
