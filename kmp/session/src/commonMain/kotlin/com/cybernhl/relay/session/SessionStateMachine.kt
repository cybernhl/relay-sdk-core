package com.cybernhl.relay.session

/**
 * State transitions only; no IO, no crypto. Illegal transitions throw so
 * bugs surface instead of silently corrupting a session.
 */
class SessionStateMachine {
    var state: SessionState = SessionState.IDLE
        private set

    private val allowed: Map<SessionState, Set<SessionState>> = mapOf(
        SessionState.IDLE to setOf(SessionState.MATCHING, SessionState.CLOSED),
        SessionState.MATCHING to setOf(SessionState.HANDSHAKING, SessionState.FAILED, SessionState.CLOSED),
        SessionState.HANDSHAKING to setOf(SessionState.ACTIVE, SessionState.FAILED, SessionState.CLOSED),
        SessionState.ACTIVE to setOf(SessionState.DRAINING, SessionState.FAILED, SessionState.CLOSED),
        SessionState.DRAINING to setOf(SessionState.CLOSED, SessionState.FAILED),
        SessionState.CLOSED to emptySet(),
        SessionState.FAILED to emptySet(),
    )

    fun transition(to: SessionState) {
        check(to in allowed.getValue(state)) { "illegal session transition $state -> $to" }
        state = to
    }

    val isActive: Boolean get() = state == SessionState.ACTIVE
}
