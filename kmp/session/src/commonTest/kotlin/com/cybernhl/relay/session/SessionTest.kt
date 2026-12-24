package com.cybernhl.relay.session

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class SessionTest {
    @Test fun happyPath() {
        val sm = SessionStateMachine()
        sm.transition(SessionState.MATCHING)
        sm.transition(SessionState.HANDSHAKING)
        sm.transition(SessionState.ACTIVE)
        assertTrue(sm.isActive)
        sm.transition(SessionState.DRAINING)
        sm.transition(SessionState.CLOSED)
        assertEquals(SessionState.CLOSED, sm.state)
    }

    @Test fun illegalTransitionThrows() {
        val sm = SessionStateMachine()
        assertFailsWith<IllegalStateException> { sm.transition(SessionState.ACTIVE) }
    }

    @Test fun dedupeClaimsOnce() {
        val d = TxnDedupe()
        assertTrue(d.claim("txn-1"))
        assertFalse(d.claim("txn-1"))
        assertTrue(d.claim("txn-2"))
    }
}
