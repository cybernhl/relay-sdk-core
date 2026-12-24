package com.cybernhl.relay.envelope

import kotlinx.serialization.Serializable

/** One header/query entry; lists of these preserve order and duplicate keys. */
@Serializable
data class KvEntry(val name: String, val value: String)
