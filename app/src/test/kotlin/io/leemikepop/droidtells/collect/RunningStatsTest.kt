package io.leemikepop.droidtells.collect

import org.junit.Assert.assertEquals
import org.junit.Test

class RunningStatsTest {
    @Test fun welfordMatchesTheKnownExample() {
        val s = RunningStats()
        listOf(2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0).forEach(s::add)
        assertEquals(8L, s.count)
        assertEquals(5.0, s.mean, 1e-12)
        assertEquals(4.0, s.variance, 1e-12)
    }

    @Test fun oneValueHasZeroVariance() {
        val s = RunningStats()
        s.add(3.5)
        assertEquals(3.5, s.mean, 0.0)
        assertEquals(0.0, s.variance, 0.0)
    }

    @Test fun emptyHasZeroCountAndVariance() {
        val s = RunningStats()
        assertEquals(0L, s.count)
        assertEquals(0.0, s.variance, 0.0)
    }
}
