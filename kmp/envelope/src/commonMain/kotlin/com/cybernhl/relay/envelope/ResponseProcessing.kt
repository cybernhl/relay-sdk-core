package com.cybernhl.relay.envelope

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject

/**
 * Server-side response processing example, mirroring
 * tests/weird_http/processing.py (SPEC two-stage flow).
 * Modes: "add-header" appends X-Processed-By, body untouched;
 * "json-mark" also sets "_processed": true on a JSON-object body and
 * re-serializes canonically (sorted keys, compact); "none" is identity.
 * Status is always preserved.
 */
object ResponseProcessing {
    private val json = Json { ignoreUnknownKeys = true }

    data class Result(val status: Int, val headers: List<KvEntry>, val body: ByteArray)

    fun process(status: Int, headers: List<KvEntry>, body: ByteArray, mode: String): Result {
        var outHeaders = headers
        var outBody = body
        if (mode == "add-header" || mode == "json-mark") {
            outHeaders = outHeaders + KvEntry("X-Processed-By", "relay-server")
        }
        if (mode == "json-mark") {
            val parsed = runCatching {
                json.parseToJsonElement(body.decodeToString())
            }.getOrNull()
            if (parsed is JsonObject) {
                val marked = buildJsonObject {
                    for ((k, v) in parsed) put(k, v)
                    put("_processed", JsonPrimitive(true))
                }
                outBody = canonical(marked).encodeToByteArray()
            }
        }
        return Result(status, outHeaders, outBody)
    }

    /** Canonical JSON: sorted object keys, compact separators. */
    fun canonical(element: JsonElement): String = when (element) {
        is JsonObject -> element.entries.sortedBy { it.key }
            .joinToString(",", "{", "}") {
                "${JsonPrimitive(it.key)}:${canonical(it.value)}"
            }
        is JsonArray -> element.joinToString(",", "[", "]") { canonical(it) }
        is JsonPrimitive -> element.toString()
    }
}
