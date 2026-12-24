package com.cybernhl.relay.envelope

import kotlin.io.encoding.Base64
import kotlin.io.encoding.ExperimentalEncodingApi

/** Body <-> base64 only. */
@OptIn(ExperimentalEncodingApi::class)
object BodyBase64 {
    fun encode(bytes: ByteArray): String = Base64.encode(bytes)
    fun decode(text: String): ByteArray = Base64.decode(text)
}
