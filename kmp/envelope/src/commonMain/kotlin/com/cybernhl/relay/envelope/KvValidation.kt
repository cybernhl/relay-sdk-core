package com.cybernhl.relay.envelope

/**
 * Reconstruction validation, mirroring tests/weird_http/validate.py.
 * KV transport preserves almost anything; rebuilding real HTTP from it
 * must reject framing ambiguity and injection (RFC 9110/9112 strict).
 */
object KvValidation {
    private val token = Regex("^[!#$%&'*+\\-.^_`|~0-9A-Za-z]+$")
    private val framing = setOf("content-length", "transfer-encoding")
    val hopByHop = setOf(
        "connection", "keep-alive", "proxy-connection", "te", "trailer",
        "trailers", "upgrade", "proxy-authorization", "proxy-authenticate",
    )

    class Reject(message: String) : IllegalArgumentException(message)

    private fun checkValue(v: String, what: String) {
        if (v.startsWith(" ") || v.startsWith("\t")) {
            throw Reject("$what: obs-fold/leading whitespace")
        }
        for (ch in v) {
            val o = ch.code
            if (o == 0x0d || o == 0x0a || o == 0x00) throw Reject("$what: CR/LF/NUL")
            if (o < 0x20 && ch != '\t') throw Reject("$what: control char")
            if (o == 0x7f) throw Reject("$what: DEL")
            if (o > 0xff) throw Reject("$what: non-latin-1 must be encoded")
        }
    }

    fun validateHeaders(pairs: List<KvEntry>) {
        for ((name, value) in pairs) {
            if (!token.matches(name)) throw Reject("bad header name")
            checkValue(value, "header $name")
            if (name.lowercase() in framing) {
                throw Reject("framing header from KV not allowed: $name")
            }
        }
    }

    fun validatePath(path: String) {
        if (!path.startsWith("/")) throw Reject("path must start with /")
        for (ch in path) {
            val o = ch.code
            if (o <= 0x20 || o == 0x7f || o > 0x7e) {
                throw Reject("path char must be percent-encoded")
            }
        }
        var i = 0
        while (i < path.length) {
            if (path[i] == '%') {
                val hex = path.substring(i + 1, minOf(i + 3, path.length))
                if (hex.length != 2 || hex.any { it !in "0123456789abcdefABCDEF" }) {
                    throw Reject("malformed percent-encoding in path")
                }
                i += 3
            } else i++
        }
    }

    /** kind: "request" or "response". Throws Reject when not reconstructable. */
    fun validate(kind: String, payload: KvPayload) {
        if (kind == "request") {
            if (!token.matches(payload.method)) throw Reject("bad method token")
            validatePath(payload.path)
        } else {
            if (payload.status < 200 || payload.status > 599) {
                throw Reject("status not a final response")
            }
            if ((payload.status == 204 || payload.status == 304) &&
                payload.bodyB64.isNotEmpty()
            ) throw Reject("204/304 must not carry body")
        }
        validateHeaders(payload.headers)
        for ((k, v) in payload.query) {
            for (s in listOf(k, v)) {
                if (s.any { it.code == 0x0d || it.code == 0x0a || it.code == 0x00 }) {
                    throw Reject("CR/LF/NUL in query")
                }
            }
        }
    }

    fun stripHopByHop(pairs: List<KvEntry>): List<KvEntry> =
        pairs.filter { it.name.lowercase() !in hopByHop }
}
