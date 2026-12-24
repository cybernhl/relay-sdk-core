package com.cybernhl.relay.crypto

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class CryptoTest {
    @Test fun identitySignVerify() {
        val id = CryptoProvider.newIdentityKeys()
        val sig = id.sign("hello".encodeToByteArray())
        assertTrue(id.verify(id.publicKey, "hello".encodeToByteArray(), sig))
        assertFalse(id.verify(id.publicKey, "tampered".encodeToByteArray(), sig))
    }

    @Test fun x25519AgreementMatches() {
        val a = CryptoProvider.newKeyAgreement(); val b = CryptoProvider.newKeyAgreement()
        assertEquals(a.agree(b.publicKey).toList(), b.agree(a.publicKey).toList())
    }

    @Test fun aeadRoundTripAndTamperFails() {
        val a = CryptoProvider.newKeyAgreement(); val b = CryptoProvider.newKeyAgreement()
        val transcript = "match-1".encodeToByteArray()
        val (aSend, _) = CryptoProvider.deriveSessionCiphers(a.agree(b.publicKey), transcript, true)
        val (_, bRecv) = CryptoProvider.deriveSessionCiphers(b.agree(a.publicKey), transcript, false)
        val ad = "txn-1|prepared-request|1".encodeToByteArray()
        val ct = aSend.seal(1, ad, "secret".encodeToByteArray())
        assertEquals("secret", bRecv.open(1, ad, ct).decodeToString())
        val bad = ct.copyOf().also { it[0] = (it[0].toInt() xor 1).toByte() }
        assertFailsWith<CryptoFailure> { bRecv.open(2, ad, bad) }
        assertFailsWith<CryptoFailure> { bRecv.open(1, ad, ct) } // seq replay
    }
}
