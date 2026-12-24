package com.cybernhl.relay.transport

import kotlinx.coroutines.flow.Flow

/**
 * Transport abstraction only. Public SDK surface must never expose the
 * underlying transport technology, endpoints, or channel names.
 */
interface Transport {
    suspend fun connect()
    suspend fun send(channel: String, payload: ByteArray)
    fun incoming(): Flow<TransportMessage>
    suspend fun close()
}

data class TransportMessage(val channel: String, val payload: ByteArray) {
    override fun equals(other: Any?): Boolean =
        other is TransportMessage && channel == other.channel && payload.contentEquals(other.payload)
    override fun hashCode(): Int = 31 * channel.hashCode() + payload.contentHashCode()
}
