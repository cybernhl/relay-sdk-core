package com.cybernhl.relay.transport

import com.cybernhl.relay.envelope.KvEntry

/** Query pair-array -> query string only. Order and duplicates preserved. */
object QueryEncoding {
    private const val HEX = "0123456789ABCDEF"

    fun encodeComponent(raw: String): String {
        val out = StringBuilder()
        for (byte in raw.encodeToByteArray()) {
            val c = byte.toInt() and 0xff
            val ch = c.toChar()
            if (ch in 'A'..'Z' || ch in 'a'..'z' || ch in '0'..'9' ||
                ch == '-' || ch == '_' || ch == '.' || ch == '~'
            ) {
                out.append(ch)
            } else {
                out.append('%').append(HEX[c shr 4]).append(HEX[c and 0xf])
            }
        }
        return out.toString()
    }

    /** Flag without '=' in KV rebuilds as "a=" (known, documented). */
    fun buildQuery(pairs: List<KvEntry>): String =
        pairs.joinToString("&") { "${encodeComponent(it.name)}=${encodeComponent(it.value)}" }
}
