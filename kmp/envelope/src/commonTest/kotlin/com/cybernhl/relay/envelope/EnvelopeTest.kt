package com.cybernhl.relay.envelope

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class EnvelopeTest {
    @Test fun phaseRoundTrip() {
        assertEquals(Phase.PREPARED_REQUEST, Phase.fromWire("prepared-request"))
        assertNull(Phase.fromWire("nope"))
    }

    @Test fun duplicateHeadersPreserved() {
        val p = KvPayload(headers = listOf(KvEntry("X-A", "1"), KvEntry("X-A", "2")))
        assertEquals(listOf("1", "2"), p.headers.map { it.value })
    }

    @Test fun bodyBase64RoundTripAllBytes() {
        val all = ByteArray(256) { it.toByte() }
        assertEquals(all.toList(), BodyBase64.decode(BodyBase64.encode(all)).toList())
    }

    @Test fun canonicalJsonSortsKeysAndEscapes() {
        val obj = CanonicalJson.parse("""{"b":"x\"y\nz","a":1}""")
        assertEquals("""{"a":1,"b":"x\"y\nz"}""", CanonicalJson.encodeObject(obj))
    }
}
