package com.cybernhl.relay.envelope

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject

/**
 * Canonical JSON for signing: sorted keys, compact separators, UTF-8.
 * Escaping is left to the serializer; never hand-roll it.
 */
object CanonicalJson {
    private val json = Json { encodeDefaults = true; explicitNulls = false }

    fun encode(element: JsonElement): String = write(element)

    fun encodeObject(obj: JsonObject): String = write(obj)

    fun parse(text: String): JsonObject = json.parseToJsonElement(text).jsonObject

    private fun write(element: JsonElement): String = when (element) {
        is JsonObject -> element.entries.sortedBy { it.key }
            .joinToString(",", "{", "}") { (k, v) -> "${quote(k)}:${write(v)}" }
        is kotlinx.serialization.json.JsonArray ->
            element.joinToString(",", "[", "]") { write(it) }
        is JsonPrimitive -> element.toString()
        else -> element.toString()
    }

    private fun quote(s: String): String = JsonPrimitive(s).toString()
}
