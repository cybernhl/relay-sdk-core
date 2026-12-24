package com.cybernhl.relay.envelope

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * Processed request/response in KV form. Wire field names match the
 * Python PoC exactly: path (not url), body_b64 (not bodyB64).
 * Body is base64 (binary-safe); MD5 is a hash, never a transport encoding.
 */
@Serializable
data class KvPayload(
    val method: String = "",
    val path: String = "",
    val status: Int = 0,
    val headers: List<KvEntry> = emptyList(),
    val query: List<KvEntry> = emptyList(),
    @SerialName("body_b64") val bodyB64: String = "",
)
