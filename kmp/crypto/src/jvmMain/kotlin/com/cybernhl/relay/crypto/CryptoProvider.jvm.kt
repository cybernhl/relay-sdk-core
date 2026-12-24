package com.cybernhl.relay.crypto

import java.security.KeyFactory
import java.security.KeyPairGenerator
import java.security.MessageDigest
import java.security.PrivateKey
import java.security.PublicKey
import java.security.Signature
import java.security.spec.NamedParameterSpec
import java.security.spec.PKCS8EncodedKeySpec
import java.security.spec.X509EncodedKeySpec
import javax.crypto.Cipher
import javax.crypto.KeyAgreement as JcaKeyAgreement
import javax.crypto.Mac
import javax.crypto.spec.ChaCha20ParameterSpec
import javax.crypto.spec.SecretKeySpec

/** JVM actual: JDK 17 built-ins (Ed25519, X25519, ChaCha20-Poly1305). No third-party crypto. */
actual object CryptoProvider {
    actual fun newIdentityKeys(): IdentityKeys = JvmIdentityKeys()
    actual fun newKeyAgreement(): KeyAgreement = JvmKeyAgreement()
    actual fun sha256(data: ByteArray): ByteArray = MessageDigest.getInstance("SHA-256").digest(data)

    actual fun deriveSessionCiphers(
        sharedSecret: ByteArray, transcript: ByteArray, initiator: Boolean,
    ): Pair<SessionCipher, SessionCipher> {
        val sendInfo = if (initiator) "relay c2s" else "relay s2c"
        val recvInfo = if (initiator) "relay s2c" else "relay c2s"
        val send = JvmSessionCipher(hkdf(sharedSecret, transcript, sendInfo.toByteArray()))
        val recv = JvmSessionCipher(hkdf(sharedSecret, transcript, recvInfo.toByteArray()))
        return send to recv
    }

    actual fun processingBodyCipher(key: ByteArray): ProcessingBodyCipher =
        JvmProcessingBodyCipher(key)

    internal fun hkdf(ikm: ByteArray, salt: ByteArray, info: ByteArray, length: Int = 32): ByteArray {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(if (salt.isEmpty()) ByteArray(32) else salt, "HmacSHA256"))
        val prk = mac.doFinal(ikm)
        var t = ByteArray(0); val out = mutableListOf<Byte>(); var counter = 1
        while (out.size < length) {
            mac.init(SecretKeySpec(prk, "HmacSHA256"))
            mac.update(t); mac.update(info); mac.update(counter.toByte())
            t = mac.doFinal(); out.addAll(t.toList()); counter++
        }
        return out.take(length).toByteArray()
    }
}

private class JvmIdentityKeys : IdentityKeys {
    private val pair = KeyPairGenerator.getInstance("Ed25519").generateKeyPair()
    override val publicKey: ByteArray get() = pair.public.encoded
    override fun sign(message: ByteArray): ByteArray =
        Signature.getInstance("Ed25519").apply { initSign(pair.private); update(message) }.sign()
    override fun verify(publicKey: ByteArray, message: ByteArray, signature: ByteArray): Boolean = try {
        val pub: PublicKey = KeyFactory.getInstance("Ed25519")
            .generatePublic(X509EncodedKeySpec(publicKey))
        Signature.getInstance("Ed25519").apply { initVerify(pub); update(message) }.verify(signature)
    } catch (e: Exception) { false }
}

private class JvmKeyAgreement : KeyAgreement {
    private val pair = KeyPairGenerator.getInstance("X25519").apply {
        initialize(NamedParameterSpec("X25519"))
    }.generateKeyPair()
    override val publicKey: ByteArray get() = pair.public.encoded
    override fun agree(peerPublicKey: ByteArray): ByteArray {
        val peer = KeyFactory.getInstance("X25519")
            .generatePublic(X509EncodedKeySpec(peerPublicKey))
        return JcaKeyAgreement.getInstance("X25519").apply {
            init(pair.private); doPhase(peer, true)
        }.generateSecret()
    }
}

private class JvmSessionCipher(key: ByteArray) : SessionCipher {
    private var keyBytes: ByteArray? = key.copyOf()
    private var lastOpenedSeq = -1L

    override fun seal(seq: Long, associatedData: ByteArray, plaintext: ByteArray): ByteArray {
        val cipher = Cipher.getInstance("ChaCha20-Poly1305")
        cipher.init(Cipher.ENCRYPT_MODE, SecretKeySpec(key(), "ChaCha20"),
            ChaCha20ParameterSpec(nonce(seq), 0))
        cipher.updateAAD(associatedData)
        return cipher.doFinal(plaintext)
    }

    override fun open(seq: Long, associatedData: ByteArray, ciphertext: ByteArray): ByteArray {
        if (seq <= lastOpenedSeq) throw CryptoFailure("seq replay: $seq <= $lastOpenedSeq")
        val cipher = Cipher.getInstance("ChaCha20-Poly1305")
        cipher.init(Cipher.DECRYPT_MODE, SecretKeySpec(key(), "ChaCha20"),
            ChaCha20ParameterSpec(nonce(seq), 0))
        cipher.updateAAD(associatedData)
        val plain = try { cipher.doFinal(ciphertext) }
            catch (e: Exception) { throw CryptoFailure("AEAD open failed") }
        lastOpenedSeq = seq
        return plain
    }

    override fun destroy() { keyBytes?.fill(0); keyBytes = null }
    private fun key(): ByteArray = keyBytes ?: throw CryptoFailure("cipher destroyed")
    private fun nonce(seq: Long): ByteArray {
        val n = ByteArray(12)
        for (i in 0 until 8) n[4 + i] = (seq ushr (8 * (7 - i))).toByte()
        return n
    }
}

private class JvmProcessingBodyCipher(key: ByteArray) : ProcessingBodyCipher {
    private val keyBytes = key.copyOf()
    init { require(keyBytes.size == 32) { "processing key must be 32 bytes" } }

    override fun encrypt(plaintext: ByteArray, status: Int, nonce: ByteArray): ByteArray {
        require(nonce.size == 12) { "nonce must be 12 bytes" }
        val cipher = Cipher.getInstance("ChaCha20-Poly1305")
        cipher.init(Cipher.ENCRYPT_MODE, SecretKeySpec(keyBytes, "ChaCha20"),
            ChaCha20ParameterSpec(nonce, 0))
        cipher.updateAAD(ProcessingBodyCipher.associatedData(status))
        return nonce + cipher.doFinal(plaintext)
    }

    override fun decrypt(blob: ByteArray, status: Int): ByteArray {
        if (blob.size < 12 + 16) throw CryptoFailure("processing blob too short")
        val cipher = Cipher.getInstance("ChaCha20-Poly1305")
        cipher.init(Cipher.DECRYPT_MODE, SecretKeySpec(keyBytes, "ChaCha20"),
            ChaCha20ParameterSpec(blob.copyOfRange(0, 12), 0))
        cipher.updateAAD(ProcessingBodyCipher.associatedData(status))
        return try { cipher.doFinal(blob.copyOfRange(12, blob.size)) }
        catch (e: Exception) { throw CryptoFailure("processing body AEAD verify failed") }
    }
}
