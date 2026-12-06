package io.leemikepop.droidtells.collect

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.double
import kotlinx.serialization.json.int
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

class SensorCollectorTest {
    private fun num(o: JsonObject, k: String) = (o[k] as JsonPrimitive)

    @Test fun identicalSamplesHaveOneDistinctValueAndZeroVariance() {
        val samples = List(200) { floatArrayOf(0.1f, 9.8f, 0.3f) }
        val ts = List(200) { it * 10_000_000L }
        val o = accelStats(samples, ts)
        assertEquals(200, num(o, "samples").int)
        for (a in listOf("x", "y", "z")) {
            assertEquals(1, num(o, "distinct_$a").int)
            assertEquals(0.0, num(o, "var_$a").double, 0.0)
        }
        assertEquals(10.0, num(o, "dt_mean_ms").double, 1e-9)
        assertEquals(0.0, num(o, "dt_sd_ms").double, 1e-9)
    }

    @Test fun noisySamplesHaveManyDistinctValues() {
        val rnd = Random(1)
        val samples = List(200) { floatArrayOf(rnd.nextFloat(), rnd.nextFloat(), rnd.nextFloat()) }
        val o = accelStats(samples, List(200) { it * 10_000_000L })
        assertTrue(num(o, "distinct_x").int > 1)
        assertTrue(num(o, "var_x").double > 0.0)
    }

    @Test fun fewerThanTwoTimestampsGiveZeroDt() {
        val o = accelStats(listOf(floatArrayOf(1f, 2f, 3f)), listOf(5L))
        assertEquals(0.0, num(o, "dt_mean_ms").double, 0.0)
        assertEquals(0.0, num(o, "dt_sd_ms").double, 0.0)
    }

    @Test(expected = IllegalStateException::class)
    fun nonFiniteStatsAreRejected() {
        accelStats(listOf(floatArrayOf(Float.NaN, 0f, 0f)), listOf(1L))
    }

    private class SilentSource : SensorSource {
        var stopped = 0
        override fun start(onEvent: (FloatArray, Long) -> Unit): Boolean = true
        override fun stop() { stopped++ }
    }

    private class BurstSource(val n: Int) : SensorSource {
        var stopped = 0
        override fun start(onEvent: (FloatArray, Long) -> Unit): Boolean {
            for (i in 0 until n) onEvent(floatArrayOf(i.toFloat(), 0f, 0f), i * 10_000_000L)
            return true
        }
        override fun stop() { stopped++ }
    }

    @Test fun silentSourceReturnsWithinTimeoutAndUnregisters() {
        val src = SilentSource()
        val t0 = System.nanoTime()
        val r = sampleAccelerometer(src, timeoutMs = 50)
        assertTrue((System.nanoTime() - t0) / 1_000_000 < 1000)
        assertTrue(r.samples.isEmpty())
        assertEquals(1, src.stopped)
    }

    private class RefusingSource : SensorSource {
        var stopped = 0
        override fun start(onEvent: (FloatArray, Long) -> Unit): Boolean = false
        override fun stop() { stopped++ }
    }

    private class ThrowingSource : SensorSource {
        var stopped = 0
        override fun start(onEvent: (FloatArray, Long) -> Unit): Boolean = throw IllegalStateException("boom")
        override fun stop() { stopped++ }
    }

    @Test fun refusedRegistrationReturnsNoSamplesAndStops() {
        val src = RefusingSource()
        assertTrue(sampleAccelerometer(src, timeoutMs = 5000).samples.isEmpty())
        assertEquals(1, src.stopped)
        val out = SensorCollector.collect(
            features = { emptyList() }, sensorList = { emptyList() }, accelSource = { RefusingSource() }, timeoutMs = 50,
        )
        assertEquals("absent", out["sensors.accel.stats"]!!.status)
    }

    @Test fun throwingStartStopsAndMapsToError() {
        val src = ThrowingSource()
        try {
            sampleAccelerometer(src, timeoutMs = 50)
            throw AssertionError("expected the start failure to propagate")
        } catch (e: IllegalStateException) {
            assertEquals("boom", e.message)
        }
        assertEquals(1, src.stopped)
        val out = SensorCollector.collect(
            features = { emptyList() }, sensorList = { emptyList() }, accelSource = { ThrowingSource() }, timeoutMs = 50,
        )
        assertEquals("error", out["sensors.accel.stats"]!!.status)
    }

    @Test fun samplingStopsAtTheLimit() {
        val src = BurstSource(300)
        val r = sampleAccelerometer(src, timeoutMs = 5000, maxSamples = 200)
        assertEquals(200, r.samples.size)
        assertEquals(200, r.timestampsNs.size)
        assertEquals(1, src.stopped)
    }

    private val info = SensorInfo(1, "android.sensor.accelerometer", "Accel, v2", "Vendor", 3, 19.6f, 0.0023f, 5000)

    @Test fun silentAccelerometerMapsToAbsent() {
        val out = SensorCollector.collect(
            features = { listOf("android.hardware.sensor.accelerometer") },
            sensorList = { listOf(info) },
            accelSource = { SilentSource() },
            timeoutMs = 50,
        )
        assertEquals("absent", out["sensors.accel.stats"]!!.status)
        assertEquals("present", out["sensors.list"]!!.status)
    }

    @Test fun noAccelerometerMapsToAbsent() {
        val out = SensorCollector.collect(
            features = { emptyList() }, sensorList = { emptyList() }, accelSource = { null }, timeoutMs = 50,
        )
        assertEquals("absent", out["sensors.accel.stats"]!!.status)
        assertEquals("absent", out["sensors.list"]!!.status)
        assertEquals("absent", out["sensors.features"]!!.status)
    }

    @Test fun featuresAreFilteredAndSorted() {
        val out = SensorCollector.collect(
            features = { listOf("android.hardware.wifi", "android.hardware.sensor.light", "android.hardware.sensor.accelerometer") },
            sensorList = { emptyList() }, accelSource = { null }, timeoutMs = 10,
        )
        val v = out["sensors.features"]!!.value as JsonArray
        assertEquals(
            listOf("android.hardware.sensor.accelerometer", "android.hardware.sensor.light"),
            v.map { (it as JsonPrimitive).content },
        )
    }

    @Test fun sensorListKeepsOrderAndFieldNames() {
        val out = SensorCollector.collect(
            features = { emptyList() }, sensorList = { listOf(info) }, accelSource = { null }, timeoutMs = 10,
        )
        val o = (out["sensors.list"]!!.value as JsonArray)[0] as JsonObject
        assertEquals(
            setOf("type", "string_type", "name", "vendor", "version", "max_range", "resolution", "min_delay_us"),
            o.keys,
        )
        assertEquals("Accel, v2", (o["name"] as JsonPrimitive).content)
        assertEquals(5000, num(o, "min_delay_us").int)
    }

    @Test fun nonFiniteSensorRangeIsAnErrorForTheListOnly() {
        val bad = info.copy(maxRange = Float.POSITIVE_INFINITY)
        val out = SensorCollector.collect(
            features = { listOf("android.hardware.sensor.light") },
            sensorList = { listOf(bad) }, accelSource = { null }, timeoutMs = 10,
        )
        assertEquals("error", out["sensors.list"]!!.status)
        assertEquals("present", out["sensors.features"]!!.status)
    }

    @Test fun sensorManagerFailureIsAnErrorForTheSensorKeysOnly() {
        val out = SensorCollector.collect(
            features = { throw SecurityException("no") },
            sensorList = { throw IllegalStateException("no manager") },
            accelSource = { throw IllegalStateException("no manager") },
            timeoutMs = 10,
        )
        assertEquals(setOf("sensors.features", "sensors.list", "sensors.accel.stats"), out.keys)
        assertTrue(out.values.all { it.status == "error" })
    }

    @Test fun oneFailingProbeDoesNotAffectTheOthers() {
        val out = SensorCollector.collect(
            features = { listOf("android.hardware.sensor.light") },
            sensorList = { throw IllegalStateException("x") },
            accelSource = { null }, timeoutMs = 10,
        )
        assertEquals("present", out["sensors.features"]!!.status)
        assertEquals("error", out["sensors.list"]!!.status)
        assertFalse(out["sensors.accel.stats"]!!.status == "error")
    }
}
