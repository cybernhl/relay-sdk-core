package com.cybernhl.relay.envelope

import kotlinx.serialization.Serializable

/** Wire envelope. Mirrors Python PoC common.make_envelope fields. */
@Serializable
data class Envelope(
    val v: Int = 1,
    val txnId: String,
    val phase: String,
    val clientId: String,
    val serverId: String,
    val deadlineMs: Long,
    val ts: Long,
    val context: String? = null,
    val payload: KvPayload,
)
