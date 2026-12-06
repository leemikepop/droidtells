package io.leemikepop.droidtells.collect

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.Handler
import android.os.HandlerThread
import io.leemikepop.droidtells.report.Signal
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.math.sqrt

/** One entry of `SensorManager.getSensorList(TYPE_ALL)`, copied so the mapping runs on the JVM. */
data class SensorInfo(
    val type: Int,
    val stringType: String,
    val name: String,
    val vendor: String,
    val version: Int,
    val maxRange: Float,
    val resolution: Float,
    val minDelayUs: Int,
)

/** The framework side of accelerometer sampling. Fakes stand in for it in unit tests. */
interface SensorSource {
    /** Starts delivering events (values copied, timestamp in ns); false when nothing could be registered. */
    fun start(onEvent: (FloatArray, Long) -> Unit): Boolean

    /** Unregisters and releases everything [start] set up. Called exactly once, even after a failure. */
    fun stop()
}

class AccelSamples(val samples: List<FloatArray>, val timestampsNs: List<Long>)

/**
 * Collects up to [maxSamples] events or waits at most [timeoutMs], whichever comes first, then always
 * stops the source. Returns whatever arrived (possibly nothing).
 */
fun sampleAccelerometer(source: SensorSource, timeoutMs: Long, maxSamples: Int = 200): AccelSamples {
    val values = ArrayList<FloatArray>(maxSamples)
    val stamps = ArrayList<Long>(maxSamples)
    val done = CountDownLatch(1)
    try {
        val started = source.start { v, t ->
            synchronized(values) {
                if (values.size < maxSamples) {
                    values.add(v)
                    stamps.add(t)
                    if (values.size >= maxSamples) done.countDown()
                }
            }
        }
        if (started) done.await(timeoutMs, TimeUnit.MILLISECONDS)
    } finally {
        source.stop()
    }
    return synchronized(values) { AccelSamples(values.toList(), stamps.toList()) }
}

/**
 * Per-axis distinct counts (raw float bits) and population variance, plus the mean and standard
 * deviation of the gaps between event timestamps in ms. Throws when a statistic is not finite, since
 * NaN and infinity are not JSON numbers.
 */
fun accelStats(samples: List<FloatArray>, timestampsNs: List<Long>): JsonObject {
    val distinct = List(3) { HashSet<Int>() }
    val stats = List(3) { RunningStats() }
    for (s in samples) {
        for (a in 0..2) {
            check(s[a].isFinite()) { "non-finite accelerometer value: ${s[a]}" }
            distinct[a].add(s[a].toRawBits())
            stats[a].add(s[a].toDouble())
        }
    }
    val dt = RunningStats()
    for (i in 1 until timestampsNs.size) dt.add((timestampsNs[i] - timestampsNs[i - 1]) / 1_000_000.0)
    val dtSd = sqrt(dt.variance)
    val out = linkedMapOf<String, JsonElement>(
        "samples" to JsonPrimitive(samples.size),
        "distinct_x" to JsonPrimitive(distinct[0].size),
        "distinct_y" to JsonPrimitive(distinct[1].size),
        "distinct_z" to JsonPrimitive(distinct[2].size),
        "var_x" to finite(stats[0].variance),
        "var_y" to finite(stats[1].variance),
        "var_z" to finite(stats[2].variance),
        "dt_mean_ms" to finite(dt.mean),
        "dt_sd_ms" to finite(dtSd),
    )
    return JsonObject(out)
}

private fun finite(x: Double): JsonPrimitive {
    check(x.isFinite()) { "non-finite statistic: $x" }
    return JsonPrimitive(x)
}

/**
 * Reads `sensors.features`, `sensors.list` and `sensors.accel.stats`. Names and vendors are collected
 * raw; nothing here interprets them. Each probe fails on its own into `error` for its key.
 */
object SensorCollector {
    private const val SOURCE = "java"
    private const val FEATURE_PREFIX = "android.hardware.sensor."
    const val PERIOD_US = 10_000
    const val TIMEOUT_MS = 5_000L

    fun collect(context: Context): Map<String, Signal> {
        val app = context.applicationContext
        return collect(
            features = { app.packageManager.systemAvailableFeatures.mapNotNull { it.name } },
            sensorList = { sensorList(manager(app)) },
            accelSource = { accelSource(manager(app)) },
            timeoutMs = TIMEOUT_MS,
        )
    }

    fun collect(
        features: () -> List<String>,
        sensorList: () -> List<SensorInfo>,
        accelSource: () -> SensorSource?,
        timeoutMs: Long,
    ): Map<String, Signal> = linkedMapOf(
        "sensors.features" to guarded { featuresSignal(features()) },
        "sensors.list" to guarded { listSignal(sensorList()) },
        "sensors.accel.stats" to guarded { accelSignal(accelSource(), timeoutMs) },
    )

    private fun featuresSignal(all: List<String>): Signal {
        val list = all.filter { it.startsWith(FEATURE_PREFIX) }.distinct().sorted()
        return if (list.isEmpty()) Signal.absent(SOURCE)
        else Signal.present(JsonArray(list.map(::JsonPrimitive)), SOURCE)
    }

    private fun listSignal(all: List<SensorInfo>): Signal {
        if (all.isEmpty()) return Signal.absent(SOURCE)
        val items = all.map { s ->
            JsonObject(
                linkedMapOf(
                    "type" to JsonPrimitive(s.type),
                    "string_type" to JsonPrimitive(s.stringType),
                    "name" to JsonPrimitive(s.name),
                    "vendor" to JsonPrimitive(s.vendor),
                    "version" to JsonPrimitive(s.version),
                    "max_range" to finite(s.maxRange.toDouble()),
                    "resolution" to finite(s.resolution.toDouble()),
                    "min_delay_us" to JsonPrimitive(s.minDelayUs),
                ),
            )
        }
        return Signal.present(JsonArray(items), SOURCE)
    }

    private fun accelSignal(source: SensorSource?, timeoutMs: Long): Signal {
        if (source == null) return Signal.absent(SOURCE)
        val r = sampleAccelerometer(source, timeoutMs)
        if (r.samples.isEmpty()) return Signal.absent(SOURCE)
        return Signal.present(accelStats(r.samples, r.timestampsNs), SOURCE)
    }

    private fun manager(context: Context): SensorManager =
        checkNotNull(context.getSystemService(SensorManager::class.java)) { "no SensorManager" }

    private fun sensorList(m: SensorManager): List<SensorInfo> =
        m.getSensorList(Sensor.TYPE_ALL).map {
            SensorInfo(it.type, it.stringType.orEmpty(), it.name.orEmpty(), it.vendor.orEmpty(), it.version,
                it.maximumRange, it.resolution, it.minDelay)
        }

    private fun accelSource(m: SensorManager): SensorSource? {
        val sensor = m.getDefaultSensor(Sensor.TYPE_ACCELEROMETER) ?: return null
        return object : SensorSource {
            private var thread: HandlerThread? = null
            private var listener: SensorEventListener? = null

            override fun start(onEvent: (FloatArray, Long) -> Unit): Boolean {
                val t = HandlerThread("droidtells-accel").also { it.start() }
                thread = t
                val l = object : SensorEventListener {
                    override fun onSensorChanged(event: SensorEvent) {
                        if (event.values.size >= 3) onEvent(event.values.copyOf(3), event.timestamp)
                    }

                    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit
                }
                listener = l
                return m.registerListener(l, sensor, PERIOD_US, Handler(t.looper))
            }

            override fun stop() {
                try {
                    listener?.let { m.unregisterListener(it) }
                } finally {
                    thread?.quitSafely()
                }
            }
        }
    }

    private inline fun guarded(block: () -> Signal): Signal = try {
        block()
    } catch (e: Exception) {
        Signal.error("${e.javaClass.simpleName}: ${e.message}", SOURCE)
    }
}
