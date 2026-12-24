package com.cybernhl.relay.crypto

/**
 * Any AEAD/tag/seq/signature failure. Policy (SPEC section 16): zero tolerance -
 * abort session, destroy keys, report, re-pair as a NEW match. Never continue.
 */
class CryptoFailure(message: String) : Exception(message)
