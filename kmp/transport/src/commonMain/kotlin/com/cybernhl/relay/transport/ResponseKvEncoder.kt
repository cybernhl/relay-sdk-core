package com.cybernhl.relay.transport

import com.cybernhl.relay.envelope.BodyBase64
import com.cybernhl.relay.envelope.KvEntry
import com.cybernhl.relay.envelope.KvPayload

/**
 * Wire response -> KV only. Headers stay a pair array (order and
 * duplicates preserved; Set-Cookie never comma-merged), body is
 * base64 of the exact bytes received — including processing-layer
 * ciphertext, which the client cannot and must not decrypt.
 */
object ResponseKvEncoder {
    fun encode(status: Int, headers: List<KvEntry>, body: ByteArray): KvPayload {
        val kept = FramingGuard.checkWireResponse(status, headers, body.size)
        return KvPayload(
            status = status,
            headers = kept,
            bodyB64 = if (body.isEmpty()) "" else BodyBase64.encode(body),
        )
    }
}
