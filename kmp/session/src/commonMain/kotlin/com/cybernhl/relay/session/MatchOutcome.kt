package com.cybernhl.relay.session

/** What the integrator sees: success or timeout-void. Ack/handshake/report stay internal. */
sealed interface MatchOutcome {
    data class Matched(val matchId: String) : MatchOutcome
    data class Voided(val reason: String) : MatchOutcome
}
