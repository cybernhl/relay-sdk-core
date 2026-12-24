package com.cybernhl.relay.envelope

/** Two-stage processing phases (SPEC: prepare/process, request/response). */
enum class Phase(val wire: String) {
    PREPARE_REQUEST("prepare-request"),
    PREPARED_REQUEST("prepared-request"),
    PROCESS_RESPONSE("process-response"),
    PROCESSED_RESPONSE("processed-response");

    companion object {
        fun fromWire(wire: String): Phase? = entries.firstOrNull { it.wire == wire }
    }
}
