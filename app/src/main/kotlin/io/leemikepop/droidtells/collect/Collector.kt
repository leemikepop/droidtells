package io.leemikepop.droidtells.collect

import android.content.Context
import android.os.SystemClock
import io.leemikepop.droidtells.BuildConfig
import io.leemikepop.droidtells.report.AppInfo
import io.leemikepop.droidtells.report.Report
import io.leemikepop.droidtells.report.Signal
import java.time.Instant
import java.time.temporal.ChronoUnit

/** Runs every collector once and assembles the v1 [Report]. */
object Collector {
    fun run(context: Context): Report {
        val collectedAt = Instant.now().truncatedTo(ChronoUnit.SECONDS).toString()
        val start = SystemClock.elapsedRealtimeNanos()
        val signals = linkedMapOf<String, Signal>()
        signals.putAll(JavaCollector.collect())
        signals.putAll(NativeCollector.collect())
        signals.putAll(GpuCollector.collect())
        signals.putAll(SensorCollector.collect(context))
        signals.putAll(HardwareCollector.collect(context))
        val elapsedMs = (SystemClock.elapsedRealtimeNanos() - start) / 1_000_000

        return Report(
            app = AppInfo(
                packageName = context.packageName,
                versionName = BuildConfig.VERSION_NAME,
                versionCode = BuildConfig.VERSION_CODE.toLong(),
                flavor = BuildConfig.FLAVOR,
                buildType = BuildConfig.BUILD_TYPE,
            ),
            collectedAt = collectedAt,
            collectionMs = elapsedMs,
            signals = signals,
        )
    }
}
