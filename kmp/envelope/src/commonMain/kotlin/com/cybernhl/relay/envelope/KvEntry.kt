package com.cybernhl.relay.envelope

import kotlinx.serialization.KSerializer
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.builtins.serializer
import kotlinx.serialization.descriptors.SerialDescriptor
import kotlinx.serialization.encoding.Decoder
import kotlinx.serialization.encoding.Encoder

/**
 * One header/query entry. Wire form is a 2-element array ["name","value"]
 * (SPEC 19.7 pair arrays), NOT an object: lists of pairs preserve order
 * and duplicate keys, and match the Python PoC exactly.
 */
@Serializable(with = KvEntrySerializer::class)
data class KvEntry(val name: String, val value: String)

object KvEntrySerializer : KSerializer<KvEntry> {
    private val delegate = ListSerializer(String.serializer())
    override val descriptor: SerialDescriptor = delegate.descriptor
    override fun serialize(encoder: Encoder, value: KvEntry) =
        delegate.serialize(encoder, listOf(value.name, value.value))
    override fun deserialize(decoder: Decoder): KvEntry {
        val pair = delegate.deserialize(decoder)
        require(pair.size == 2) { "kv entry must be [key, value]" }
        return KvEntry(pair[0], pair[1])
    }
}
