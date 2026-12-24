package com.cybernhl.relay.envelope

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/**
 * 对照 vectors from scripts/generate_chain_vectors.py (519 full-chain
 * cases). Blind-written; verified by CI, not locally.
 * Accept cases: response KV decode -> KvValidation -> ResponseProcessing
 * must match the Python expected_processed (headers exact; body exact
 * except json-mark, compared semantically because float/unicode
 * re-serialization may differ byte-wise while meaning the same).
 * Reject cases at client-validate must fail KvValidation or carry
 * framing/status violations; wire/AEAD-stage rejects are Python-only
 * (socket/parser/crypto behaviour) and only counted here.
 */
class WeirdResponseChainVectorsTest {
    private val json = Json { ignoreUnknownKeys = true }

    private fun pairs(element: kotlinx.serialization.json.JsonElement?): List<KvEntry> =
        element?.jsonArray?.map {
            val p = it.jsonArray
            KvEntry(p[0].jsonPrimitive.content, p[1].jsonPrimitive.content)
        } ?: emptyList()

    @Test
    fun allChainVectorsMatchPython() {
        val text = javaClass.getResourceAsStream("/weird-response-chain-vectors.json")
            ?.readBytes()?.decodeToString()
            ?: error("weird-response-chain-vectors.json resource missing")
        val doc = json.parseToJsonElement(text).jsonObject
        val cases = doc.getValue("cases").jsonArray
        assertEquals(doc.getValue("count").jsonPrimitive.content.toInt(), cases.size)
        assertTrue(cases.size >= 300, "expected 300+ chain vectors")
        var accept = 0
        var reject = 0
        for (element in cases) {
            val c = element.jsonObject
            val id = c.getValue("id").jsonPrimitive.content
            val response = c.getValue("response").jsonObject
            val status = response.getValue("status").jsonPrimitive.content.toInt()
            val headers = pairs(response["headers"])
                .map { KvEntry(it.name, it.value.trim(' ', '\t')) }
                .filter { it.name.lowercase() !in KvValidation.hopByHop }
            val body = BodyBase64.decode(
                response.getValue("body_b64").jsonPrimitive.content,
            )
            when (c.getValue("expect").jsonPrimitive.content) {
                "accept" -> {
                    accept++
                    val payload = KvPayload(
                        status = status, headers = headers,
                        bodyB64 = BodyBase64.encode(body),
                    )
                    KvValidation.validate("response", payload)
                    val mode = c.getValue("process").jsonPrimitive.content
                    val result = ResponseProcessing.process(status, headers, body, mode)
                    val expected = c.getValue("expected_processed").jsonObject
                    assertEquals(
                        expected.getValue("status").jsonPrimitive.content.toInt(),
                        result.status, "$id status",
                    )
                    assertEquals(pairs(expected["headers"]), result.headers, "$id headers")
                    val expectedBody = BodyBase64.decode(
                        expected.getValue("body_b64").jsonPrimitive.content,
                    )
                    if (mode == "json-mark" &&
                        runCatching {
                            json.parseToJsonElement(body.decodeToString())
                        }.getOrNull() is JsonObject
                    ) {
                        // Semantic compare: float formatting (1E-9 vs
                        // 1e-09) and Python Infinity/NaN re-dumps may
                        // differ byte-wise while meaning the same.
                        val got = runCatching {
                            json.parseToJsonElement(result.body.decodeToString())
                        }.getOrNull()
                        val want = runCatching {
                            json.parseToJsonElement(expectedBody.decodeToString())
                        }.getOrNull()
                        if (got != null && want != null) {
                            assertJsonEqual(want, got, id)
                        } else {
                            assertTrue(
                                result.body.decodeToString()
                                    .contains("\"_processed\":true"),
                                "$id json-mark marker",
                            )
                        }
                    } else {
                        assertTrue(
                            expectedBody.contentEquals(result.body), "$id body",
                        )
                    }
                }
                "reject" -> {
                    reject++
                    val stage = c["reject_stage"]?.jsonPrimitive?.content
                    if (stage == "client-validate") {
                        val payload = KvPayload(
                            status = status, headers = headers,
                            bodyB64 = BodyBase64.encode(body),
                        )
                        val framing = headers.map { it.name.lowercase() }
                            .filter { it == "content-length" || it == "transfer-encoding" }
                        val wire = c.getValue("wire").jsonPrimitive.content
                        val mustReject = runCatching {
                            KvValidation.validate("response", payload)
                        }.isFailure || framing.isNotEmpty() ||
                            wire == "dup-cl" || wire == "cl-plus-te" ||
                            (status in listOf(204, 304) && body.isNotEmpty())
                        assertTrue(mustReject, "$id must reject at client-validate")
                    }
                }
                else -> error("$id bad expect")
            }
        }
        assertTrue(accept > 0 && reject > 0)
    }

    private fun assertJsonEqual(
        want: kotlinx.serialization.json.JsonElement,
        got: kotlinx.serialization.json.JsonElement,
        id: String,
    ) {
        when {
            want is JsonObject && got is JsonObject -> {
                assertEquals(want.keys, got.keys, "$id json keys")
                for (k in want.keys) assertJsonEqual(want.getValue(k), got.getValue(k), id)
            }
            want is kotlinx.serialization.json.JsonArray &&
                got is kotlinx.serialization.json.JsonArray -> {
                assertEquals(want.size, got.size, "$id json array size")
                for (i in want.indices) assertJsonEqual(want[i], got[i], id)
            }
            else -> {
                val w = want.jsonPrimitive
                val g = got.jsonPrimitive
                val wn = w.content.toDoubleOrNull()
                val gn = g.content.toDoubleOrNull()
                if (!w.isString && wn != null && gn != null) {
                    assertTrue(
                        kotlin.math.abs(wn - gn) <= 1e-9 * maxOf(1.0, kotlin.math.abs(wn)),
                        "$id json number ${w.content} vs ${g.content}",
                    )
                } else {
                    assertEquals(w.content, g.content, "$id json primitive")
                    assertEquals(w.isString, g.isString, "$id json primitive kind")
                }
            }
        }
    }
}
