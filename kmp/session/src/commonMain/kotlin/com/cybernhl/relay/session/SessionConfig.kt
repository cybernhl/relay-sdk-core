package com.cybernhl.relay.session

/** Session limits only. */
data class SessionConfig(
    val maxDurationMs: Long = 30 * 60_000,
    val idleTimeoutMs: Long = 5 * 60_000,
    val maxTxns: Int = 100,
    val maxConcurrentTxns: Int = 8,
)
