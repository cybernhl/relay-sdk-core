package com.cybernhl.relay.envelope

import kotlinx.serialization.Serializable

/**
 * Processed request/response in KV form. Body is base64 (binary-safe);
 * MD5 is a hash, never a transport encoding.
 */
@Serializable
data class KvPayload(
    val method: String = "",
    val url: String = "",
    val status: Int = 0,
    val headers: List<KvEntry> = emptyList(),
    val query: List<KvEntry> = emptyList(),
    val bodyB64: String = "",
)
