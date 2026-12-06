package io.leemikepop.droidtells.collect

/** Welford's online mean and population variance. */
class RunningStats {
    var count: Long = 0
        private set
    var mean: Double = 0.0
        private set
    private var m2: Double = 0.0

    /** Population variance (divides by n); 0.0 for fewer than two values. */
    val variance: Double get() = if (count < 2) 0.0 else m2 / count

    fun add(x: Double) {
        count++
        val delta = x - mean
        mean += delta / count
        m2 += delta * (x - mean)
    }
}
