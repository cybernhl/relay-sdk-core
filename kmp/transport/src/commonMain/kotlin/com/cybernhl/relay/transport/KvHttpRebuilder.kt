package com.cybernhl.relay.transport

import com.cybernhl.relay.envelope.BodyBase64
import com.cybernhl.relay.envelope.KvEntry
import com.cybernhl.relay.envelope.KvPayload

/** A rebuilt HTTP request, ready for any engine. Value type only. */
data class RebuiltRequest(
    val method: String,
    val url: String,
    val headers: List<KvEntry>,
    val body: ByteArray,
) {
    override fun equals(other: Any?): Boolean =
        other is RebuiltRequest && method == other.method && url == other.url &&
            headers == other.headers && body.contentEquals(other.body)
    override fun hashCode(): Int =
        31 * (31 * method.hashCode() + url.hashCode()) + body.contentHashCode()
}

/**
 * Prepared KV -> HTTP rebuild only: path is already percent-encoded
 * (validated), query pair-array is encoded preserving order/duplicates,
 * headers keep pair order, engine-owned headers are stripped, body is
 * base64-decoded bytes. No network access here.
 */
object KvHttpRebuilder {
    fun rebuild(origin: String, prepared: KvPayload): RebuiltRequest {
        FramingGuard.checkPreparedRequest(prepared)
        val base = origin.trimEnd('/')
        val query = QueryEncoding.buildQuery(prepared.query)
        val url = if (query.isEmpty()) "$base${prepared.path}" else "$base${prepared.path}?$query"
        val headers = prepared.headers.filter { it.name.lowercase() !in FramingGuard.engineOwned }
        val body = if (prepared.bodyB64.isEmpty()) ByteArray(0) else BodyBase64.decode(prepared.bodyB64)
        return RebuiltRequest(prepared.method, url, headers, body)
    }
}
