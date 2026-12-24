package com.cybernhl.relay.session

/**
 * QoS-1 duplicate guard only: a txn_id executes at most once.
 * Redelivery must never re-call the target API (non-idempotent safety).
 */
class TxnDedupe(private val capacity: Int = 4096) {
    private val seen = LinkedHashSet<String>()

    /** Returns true the first time a txn is claimed, false on redelivery. */
    fun claim(txnId: String): Boolean {
        if (!seen.add(txnId)) return false
        if (seen.size > capacity) seen.remove(seen.first())
        return true
    }
}
