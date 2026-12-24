package com.cybernhl.relay.envelope

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Wire envelope. Serial names match Python PoC common.make_envelope. */
@Serializable
data class Envelope(
    val v: Int = 1,
    @SerialName("txn_id") val txnId: String,
    val phase: String,
    @SerialName("client_id") val clientId: String,
    @SerialName("server_id") val serverId: String,
    @SerialName("deadline_ms") val deadlineMs: Long,
    val ts: Long,
    val context: String? = null,
    val payload: KvPayload,
)
