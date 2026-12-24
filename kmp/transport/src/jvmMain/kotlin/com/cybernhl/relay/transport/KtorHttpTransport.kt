package com.cybernhl.relay.transport

import io.ktor.client.HttpClient
import io.ktor.client.engine.cio.CIO
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.emptyFlow

/** JVM engine factory only; execution logic is common (KtorHttpExecutor). */
fun jvmKtorHttpExecutor(): KtorHttpExecutor =
    KtorHttpExecutor(HttpClient(CIO) { expectSuccess = false; followRedirects = false })

/** Placeholder channel transport; real channel wiring lands with gateway integration. */
class UnwiredTransport : Transport {
    override suspend fun connect(): Unit = throw RelayException.TransportUnavailable("not wired yet")
    override suspend fun send(channel: String, payload: ByteArray): Unit =
        throw RelayException.TransportUnavailable("not wired yet")
    override fun incoming(): Flow<TransportMessage> = emptyFlow()
    override suspend fun close() {}
}
