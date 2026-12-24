package com.cybernhl.relay.platform

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class PlatformTest {
    @Test fun randomSize() { assertEquals(32, secureRandomBytes(32).size) }
    @Test fun clockPositive() { assertTrue(currentTimeMillis() > 0) }
}
