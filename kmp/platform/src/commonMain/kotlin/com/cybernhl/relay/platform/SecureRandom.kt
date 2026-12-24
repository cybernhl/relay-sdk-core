package com.cybernhl.relay.platform

/** CSPRNG bytes only. */
expect fun secureRandomBytes(size: Int): ByteArray
