package com.cybernhl.relay.platform

import java.security.SecureRandom

actual val platformName: String = "JVM"
actual fun currentTimeMillis(): Long = System.currentTimeMillis()
actual fun secureRandomBytes(size: Int): ByteArray = ByteArray(size).also { SecureRandom().nextBytes(it) }
