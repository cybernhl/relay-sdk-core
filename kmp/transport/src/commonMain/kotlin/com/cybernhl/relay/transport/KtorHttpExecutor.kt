package com.cybernhl.relay.transport

import com.cybernhl.relay.envelope.KvEntry
import com.cybernhl.relay.envelope.KvPayload
import io.ktor.client.HttpClient
import io.ktor.client.request.request
import io.ktor.client.request.setBody
import io.ktor.client.statement.bodyAsBytes
import io.ktor.http.HttpMethod

/**
 * Ktor execution only, cross-platform: the engine is injected
 * (CIO on JVM/Android, Darwin on iOS, Mock in tests), everything
 * else is common code. Redirects are not followed and error status
 * is not thrown: the raw response is KV-encoded for process-response,
 * exactly as received (pair-array headers, body bytes untouched).
 */
class KtorHttpExecutor(private val client: HttpClient) : KvHttpExecutor {
    override suspend fun execute(origin: String, prepared: KvPayload): KvPayload {
        val rebuilt = KvHttpRebuilder.rebuild(origin, prepared)
        val response = client.request(rebuilt.url) {
            method = HttpMethod.parse(rebuilt.method)
            for ((name, value) in rebuilt.headers) headers.append(name, value)
            if (rebuilt.body.isNotEmpty()) setBody(rebuilt.body)
        }
        val wireHeaders = response.headers.entries().flatMap { (name, values) ->
            values.map { KvEntry(name, it) }
        }
        return ResponseKvEncoder.encode(response.status.value, wireHeaders, response.bodyAsBytes())
    }

    fun close() = client.close()
}
