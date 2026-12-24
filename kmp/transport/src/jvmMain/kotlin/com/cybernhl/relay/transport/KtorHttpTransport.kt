package com.cybernhl.relay.transport

import io.ktor.client.HttpClient
import io.ktor.client.engine.cio.CIO
import io.ktor.client.request.get
import io.ktor.client.statement.bodyAsBytes
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.emptyFlow

/**
 * Ktor-based HTTP helper (JVM actual for now; Android/iOS engines plug in
 * behind the same interface). Used by the client SDK to execute the
 * processed request from its own network.
 */
class KtorHttpExecutor(private val client: HttpClient = HttpClient(CIO)) {
    suspend fun getBytes(url: String): ByteArray = client.get(url).bodyAsBytes()
    fun close() = client.close()
}

/** Placeholder channel transport; real channel wiring lands with gateway integration. */
class UnwiredTransport : Transport {
    override suspend fun connect(): Unit = throw RelayException.TransportUnavailable("not wired yet")
    override suspend fun send(channel: String, payload: ByteArray): Unit =
        throw RelayException.TransportUnavailable("not wired yet")
    override fun incoming(): Flow<TransportMessage> = emptyFlow()
    override suspend fun close() {}
}
