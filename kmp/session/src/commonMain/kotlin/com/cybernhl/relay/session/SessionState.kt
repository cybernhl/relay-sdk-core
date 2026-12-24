package com.cybernhl.relay.session

/** Session lifecycle states only (persistent multi-txn session per match). */
enum class SessionState {
    IDLE, MATCHING, HANDSHAKING, ACTIVE, DRAINING, CLOSED, FAILED
}
