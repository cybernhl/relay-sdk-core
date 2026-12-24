package com.cybernhl.relay.transport

import com.cybernhl.relay.envelope.KvEntry
import com.cybernhl.relay.envelope.KvPayload
import com.cybernhl.relay.envelope.KvValidation

/**
 * Framing checks only, before KV -> HTTP rebuild and before wire
 * response -> KV. Mirrors the 390/538-case weird-HTTP rules:
 * framing headers never come from KV, length is recomputed from body,
 * CL+TE / duplicate CL / 204-304-with-body / non-final status reject.
 */
object FramingGuard {
    private val framing = setOf("content-length", "transfer-encoding")
    /** Headers the HTTP engine owns; stripped on rebuild, never set from KV. */
    val engineOwned = KvValidation.hopByHop + framing + setOf("host")

    fun checkPreparedRequest(prepared: KvPayload) {
        KvValidation.validate("request", prepared)
    }

    /** Wire response headers: reject ambiguous framing, return KV-safe pairs. */
    fun checkWireResponse(status: Int, headers: List<KvEntry>, bodySize: Int): List<KvEntry> {
        if (status < 200 || status > 599) {
            throw KvValidation.Reject("status not a final response: $status")
        }
        val lengths = headers.filter { it.name.lowercase() == "content-length" }
        val encodings = headers.filter { it.name.lowercase() == "transfer-encoding" }
        if (lengths.size > 1) throw KvValidation.Reject("duplicate content-length")
        if (lengths.isNotEmpty() && encodings.isNotEmpty()) {
            throw KvValidation.Reject("content-length + transfer-encoding")
        }
        if ((status == 204 || status == 304) && bodySize > 0) {
            throw KvValidation.Reject("204/304 must not carry body")
        }
        // Framing/hop-by-hop are consumed by the engine and never enter KV;
        // everything else (incl. repeated Set-Cookie) is preserved as-is.
        val kept = headers.filter { it.name.lowercase() !in engineOwned }
        KvValidation.validateHeaders(kept)
        return kept
    }
}
