package io.leemikepop.droidtells.collect

import android.content.Context
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.hardware.display.DisplayManager
import android.util.DisplayMetrics
import android.view.Display
import io.leemikepop.droidtells.report.Signal
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.File

data class DisplayInfo(val widthPx: Int, val heightPx: Int, val densityDpi: Int)

/** Width never above height, whatever the current rotation reported. */
fun normalizeDisplay(width: Int, height: Int, densityDpi: Int): DisplayInfo =
    DisplayInfo(minOf(width, height), maxOf(width, height), densityDpi)

/** `MemTotal` of `/proc/meminfo` in kB, or null when the line is missing or malformed. */
fun parseMemTotalKb(text: String): Long? {
    val line = text.lineSequence().firstOrNull { it.startsWith("MemTotal:") } ?: return null
    return line.removePrefix("MemTotal:").trim().removeSuffix("kB").trim().toLongOrNull()?.takeIf { it > 0 }
}

private const val MAX_CPUS = 4096

/** CPU ids of a `possible` list such as `0-3,6-7`; null when it does not parse. */
fun parsePossibleCpuIds(text: String): List<Int>? {
    val body = text.trim()
    if (body.isEmpty()) return null
    val ids = ArrayList<Int>()
    for (part in body.split(',')) {
        val bounds = part.trim().split('-')
        val lo = bounds.getOrNull(0)?.toIntOrNull() ?: return null
        val hi = if (bounds.size == 1) lo else bounds.getOrNull(1)?.toIntOrNull() ?: return null
        if (bounds.size > 2 || lo < 0 || hi < lo || ids.size + (hi - lo + 1) > MAX_CPUS) return null
        for (i in lo..hi) ids.add(i)
    }
    return ids
}

fun parsePossibleCpus(text: String): Int? = parsePossibleCpuIds(text)?.size

/** `CameraCharacteristics.LENS_FACING` value to its report name; null for an unknown value. */
fun facingName(lensFacing: Int): String? = when (lensFacing) {
    CameraCharacteristicsFacing.FRONT -> "front"
    CameraCharacteristicsFacing.BACK -> "back"
    CameraCharacteristicsFacing.EXTERNAL -> "external"
    else -> null
}

/** Mirrors the `CameraMetadata.LENS_FACING_*` constants so the mapping needs no framework class. */
private object CameraCharacteristicsFacing {
    const val FRONT = 0
    const val BACK = 1
    const val EXTERNAL = 2
}

/**
 * Reads the `hw.*` keys. Framework and file access are injected; each key is read in its own guarded
 * block so one failing read becomes `error` for that key only.
 */
object HardwareCollector {
    private const val SOURCE = "java"
    private const val MEMINFO = "/proc/meminfo"
    private const val CPU_DIR = "/sys/devices/system/cpu"

    fun collect(context: Context): Map<String, Signal> {
        val app = context.applicationContext
        return collect(
            readFile = { File(it).readText() },
            display = { defaultDisplay(app) },
            cameraFacings = { cameraFacings(app) },
        )
    }

    fun collect(
        readFile: (String) -> String,
        display: () -> DisplayInfo?,
        cameraFacings: () -> List<Int>,
    ): Map<String, Signal> {
        // Read once; the count and the frequencies both depend on it.
        val cpuIds = runCatching { parsePossibleCpuIds(readFile("$CPU_DIR/possible")) }
        return linkedMapOf(
            "hw.mem_total_kb" to guarded {
                val kb = parseMemTotalKb(readFile(MEMINFO))
                if (kb == null) Signal.absent(SOURCE) else Signal.present(JsonPrimitive(kb), SOURCE)
            },
            "hw.display" to guarded {
                val d = checkNotNull(display()) { "default display not readable" }
                Signal.present(
                    JsonObject(
                        linkedMapOf(
                            "width_px" to JsonPrimitive(d.widthPx),
                            "height_px" to JsonPrimitive(d.heightPx),
                            "density_dpi" to JsonPrimitive(d.densityDpi),
                        ),
                    ),
                    SOURCE,
                )
            },
            "hw.cpu.count" to guarded {
                val ids = cpuIds.getOrThrow()
                if (ids == null) Signal.absent(SOURCE) else Signal.present(JsonPrimitive(ids.size), SOURCE)
            },
            "hw.cpu.max_freq_khz" to guarded {
                val ids = cpuIds.getOrThrow()
                // Unreadable CPUs are skipped, so a list index is not the CPU id.
                val freqs = ids.orEmpty().mapNotNull { id ->
                    try {
                        readFile("$CPU_DIR/cpu$id/cpufreq/cpuinfo_max_freq").trim().toLongOrNull()
                    } catch (e: Exception) {
                        null
                    }
                }
                if (freqs.isEmpty()) Signal.absent(SOURCE)
                else Signal.present(JsonArray(freqs.map(::JsonPrimitive)), SOURCE)
            },
            "hw.camera.facing" to guarded {
                val facings = cameraFacings()
                if (facings.isEmpty()) {
                    Signal.absent(SOURCE)
                } else {
                    val names = facings.map { checkNotNull(facingName(it)) { "unknown lens facing: $it" } }
                    Signal.present(JsonArray(names.map(::JsonPrimitive)), SOURCE)
                }
            },
        )
    }

    /** Largest supported mode of the default display; density is the stable device density. */
    private fun defaultDisplay(context: Context): DisplayInfo? {
        val dm = context.getSystemService(DisplayManager::class.java) ?: return null
        val display = dm.getDisplay(Display.DEFAULT_DISPLAY) ?: return null
        val mode = display.supportedModes.maxByOrNull { it.physicalWidth.toLong() * it.physicalHeight } ?: return null
        return normalizeDisplay(mode.physicalWidth, mode.physicalHeight, DisplayMetrics.DENSITY_DEVICE_STABLE)
    }

    private fun cameraFacings(context: Context): List<Int> {
        val cm = checkNotNull(context.getSystemService(CameraManager::class.java)) { "no CameraManager" }
        return cm.cameraIdList.map { id ->
            checkNotNull(cm.getCameraCharacteristics(id).get(CameraCharacteristics.LENS_FACING)) {
                "camera $id reports no lens facing"
            }
        }
    }

    private inline fun guarded(block: () -> Signal): Signal = try {
        block()
    } catch (e: Exception) {
        Signal.error("${e.javaClass.simpleName}: ${e.message}", SOURCE)
    }
}
