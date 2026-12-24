package com.cybernhl.relay.transport

import com.cybernhl.relay.envelope.BodyBase64
import com.cybernhl.relay.envelope.KvEntry
import com.cybernhl.relay.envelope.KvPayload
import com.cybernhl.relay.envelope.KvValidation
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

class KvHttpRebuildTest {
    @Test
    fun rebuildPreservesDuplicatesAndEncodesQuery() {
        val prepared = KvPayload(
            method = "POST",
            path = "/a%20b",
            headers = listOf(
                KvEntry("X-Dup", "1"), KvEntry("X-Dup", "2"),
                KvEntry("Host", "evil.example"), KvEntry("Connection", "close"),
            ),
            query = listOf(KvEntry("q", "a b&c"), KvEntry("q", "2"), KvEntry("flag", "")),
            bodyB64 = BodyBase64.encode(byteArrayOf(0, 1, 2, -1)),
        )
        val rebuilt = KvHttpRebuilder.rebuild("https://api.example.com/", prepared)
        assertEquals("https://api.example.com/a%20b?q=a%20b%26c&q=2&flag=", rebuilt.url)
        assertEquals(listOf("1", "2"), rebuilt.headers.map { it.value })
        assertTrue(rebuilt.body.contentEquals(byteArrayOf(0, 1, 2, -1)))
    }

    @Test
    fun framingFromKvRejected() {
        val prepared = KvPayload(
            method = "POST", path = "/x",
            headers = listOf(KvEntry("Content-Length", "3")),
        )
        assertFailsWith<KvValidation.Reject> { KvHttpRebuilder.rebuild("https://h", prepared) }
    }

    @Test
    fun wireResponseKeepsSetCookiePairsAndStripsFraming() {
        val kv = ResponseKvEncoder.encode(
            200,
            listOf(
                KvEntry("Set-Cookie", "a=1; Expires=Wed, 21 Oct 2015 07:28:00 GMT"),
                KvEntry("Set-Cookie", "b=2"),
                KvEntry("Content-Length", "4"),
                KvEntry("Transfer-Encoding", "chunked"),
            ).filterNot { it.name == "Transfer-Encoding" },
            byteArrayOf(9, 8, 7),
        )
        assertEquals(2, kv.headers.count { it.name == "Set-Cookie" })
        assertTrue(kv.headers.none { it.name.equals("Content-Length", true) })
        assertTrue(BodyBase64.decode(kv.bodyB64).contentEquals(byteArrayOf(9, 8, 7)))
    }

    @Test
    fun ambiguousWireFramingRejected() {
        assertFailsWith<KvValidation.Reject> {
            ResponseKvEncoder.encode(
                200,
                listOf(KvEntry("Content-Length", "1"), KvEntry("Transfer-Encoding", "chunked")),
                byteArrayOf(1),
            )
        }
        assertFailsWith<KvValidation.Reject> {
            ResponseKvEncoder.encode(204, emptyList(), byteArrayOf(1))
        }
    }
}
