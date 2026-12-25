package com.cybernhl.relay.transport

/** Neutral error codes mirrored from Python relay_sdk_core/errors.py.
 * Rule: never crash on weird input, never swallow silently — classify,
 * record in RelayErrorLog, surface code to caller/state machine. */
enum class RelayErrorCode(val wire: String) {
    InvalidInput("invalid_input"), DecodeFailed("decode_failed"),
    VerifyFailed("verify_failed"), CryptoFailed("crypto_failed"),
    TransportUnavailable("transport_unavailable"), Timeout("timeout"),
    PeerRejected("peer_rejected"), QuotaExceeded("quota_exceeded"),
    Internal("internal")
}

class RelayFailure(val code: RelayErrorCode, detail: String = "") :
    Exception("${code.wire}: $detail")

data class RelayErrorEntry(val where: String, val code: RelayErrorCode,
                           val type: String, val detail: String)

object RelayErrorLog {
    private const val CAP = 200
    private val entries = ArrayDeque<RelayErrorEntry>()
    fun record(where: String, e: Throwable): RelayErrorEntry {
        val entry = RelayErrorEntry(where, classify(e),
            e::class.simpleName ?: "Throwable", (e.message ?: "").take(200))
        synchronized(entries) {
            entries.addLast(entry)
            while (entries.size > CAP) entries.removeFirst()
        }
        println("[error] $where: ${entry.code.wire} ${entry.type}: ${entry.detail}")
        return entry
    }
    fun entries(): List<RelayErrorEntry> = synchronized(entries) { entries.toList() }
    fun clear() = synchronized(entries) { entries.clear() }
    fun classify(e: Throwable): RelayErrorCode = when (e) {
        is RelayFailure -> e.code
        is IllegalArgumentException -> RelayErrorCode.InvalidInput
        is RelayException.TransportUnavailable -> RelayErrorCode.TransportUnavailable
        is RelayException.MatchTimeout -> RelayErrorCode.Timeout
        is RelayException.PeerRejected -> RelayErrorCode.PeerRejected
        else -> RelayErrorCode.Internal
    }
}

/** Run block; on failure record + return default. Never silent, never crash.
 * Only where continuing is safe (callbacks, heartbeat, cleanup). */
inline fun <T> relayGuard(where: String, default: T, block: () -> T): T =
    try { block() } catch (e: Throwable) { RelayErrorLog.record(where, e); default }
