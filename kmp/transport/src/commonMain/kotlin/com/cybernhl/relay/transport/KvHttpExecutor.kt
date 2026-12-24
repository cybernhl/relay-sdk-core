package com.cybernhl.relay.transport

import com.cybernhl.relay.envelope.KvPayload

/**
 * Executes a processed (prepared) KV request against the target and
 * returns the raw target response KV-encoded for process-response.
 * SDK-internal automatic step: integrators never rebuild HTTP by hand.
 * The response body may itself be ciphertext (processing layer); the
 * executor transports it untouched and holds no processing key.
 */
interface KvHttpExecutor {
    suspend fun execute(origin: String, prepared: KvPayload): KvPayload
}
