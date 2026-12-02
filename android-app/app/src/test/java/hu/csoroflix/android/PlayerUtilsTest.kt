package hu.csoroflix.android

import org.junit.Assert.assertEquals
import org.junit.Test

class PlayerUtilsTest {
    @Test
    fun seekClampRespectsBounds() {
        val duration = 120_000L
        val cur = 5_000L
        val back = (cur - 10_000L).coerceAtLeast(0L)
        val fwd = (115_000L + 10_000L).coerceAtMost(duration - 500L)
        assertEquals(0L, back)
        assertEquals(119_500L, fwd)
    }
}
