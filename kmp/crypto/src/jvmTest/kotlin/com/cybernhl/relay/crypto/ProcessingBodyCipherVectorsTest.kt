package com.cybernhl.relay.crypto

import com.cybernhl.relay.envelope.BodyBase64
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

/**
 * Double-encryption vectors from scripts/generate_chain_vectors.py.
 * Blind-written; verified by CI, not locally.
 * For every case with a processing-encrypted body blob: the server-side
 * processing key must decrypt it to the mock plaintext, a wrong key
 * (client position: no processing key) must fail, and a flipped byte
 * must fail.  The key in the vectors is test-only.
 */
class ProcessingBodyCipherVectorsTest {
    private val json = Json { ignoreUnknownKeys = true }

    @Test
    fun processingBlobsDecryptOnlyWithProcessingKey() {
        val text = javaClass.getResourceAsStream("/weird-response-chain-vectors.json")
            ?.readBytes()?.decodeToString()
            ?: error("weird-response-chain-vectors.json resource missing")
        val doc = json.parseToJsonElement(text).jsonObject
        val cases = doc.getValue("cases").jsonArray
        assertEquals(doc.getValue("count").jsonPrimitive.content.toInt(), cases.size)
        var encrypted = 0
        for (element in cases) {
            val c = element.jsonObject
            val blobB64 = c["encrypted_body_b64"]?.jsonPrimitive?.content ?: continue
            val id = c.getValue("id").jsonPrimitive.content
            val response = c.getValue("response").jsonObject
            val status = response.getValue("status").jsonPrimitive.content.toInt()
            val plain = BodyBase64.decode(
                response.getValue("body_b64").jsonPrimitive.content,
            )
            val blob = BodyBase64.decode(blobB64)
            val key = BodyBase64.decode(
                c.getValue("processing_key_b64").jsonPrimitive.content,
            )
            encrypted++
            // Server position: processing key opens the body.
            val opened = CryptoProvider.processingBodyCipher(key).decrypt(blob, status)
            assertTrue(plain.contentEquals(opened), "$id processing decrypt")
            // Client position: no processing key -> cannot open.
            val wrongKey = CryptoProvider.sha256("client-has-no-processing-key".encodeToByteArray())
            assertFailsWith<CryptoFailure>("$id wrong key must fail") {
                CryptoProvider.processingBodyCipher(wrongKey).decrypt(blob, status)
            }
            // Tampered blob must fail even with the right key.
            val tampered = blob.copyOf()
            tampered[tampered.lastIndex] = (tampered[tampered.lastIndex].toInt() xor 0xFF).toByte()
            assertFailsWith<CryptoFailure>("$id tamper must fail") {
                CryptoProvider.processingBodyCipher(key).decrypt(tampered, status)
            }
            // Status is bound in AD: replay under another status fails.
            assertFailsWith<CryptoFailure>("$id status AD must bind") {
                CryptoProvider.processingBodyCipher(key).decrypt(blob, status + 1)
            }
        }
        assertTrue(encrypted >= 300, "expected 300+ encrypted vectors, got $encrypted")
    }
}
