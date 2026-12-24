package com.cybernhl.relay.transport

/** Neutral error surface only; no transport internals leak to integrators. */
sealed class RelayException(message: String) : Exception(message) {
    class TransportUnavailable(message: String = "transport unavailable") : RelayException(message)
    class SessionExpired(message: String = "session expired") : RelayException(message)
    class PeerRejected(message: String = "peer rejected") : RelayException(message)
    class MatchTimeout(message: String = "match timeout") : RelayException(message)
}
