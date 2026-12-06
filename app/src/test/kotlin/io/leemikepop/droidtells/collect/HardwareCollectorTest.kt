package io.leemikepop.droidtells.collect

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.int
import kotlinx.serialization.json.long
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class HardwareCollectorTest {
    @Test fun memTotalIsParsed() {
        val text = "MemTotal:        2531840 kB\nMemFree:          100 kB\n"
        assertEquals(2531840L, parseMemTotalKb(text))
    }

    @Test fun memTotalMissingIsNull() {
        assertNull(parseMemTotalKb("MemFree: 1 kB\n"))
        assertNull(parseMemTotalKb(""))
    }

    @Test fun possibleCpus() {
        assertEquals(8, parsePossibleCpus("0-7\n"))
        assertEquals(6, parsePossibleCpus("0-3,6-7"))
        assertEquals(1, parsePossibleCpus("0"))
        assertNull(parsePossibleCpus("garbage"))
        assertNull(parsePossibleCpus(""))
    }

    @Test fun displayIsNormalisedToWidthNotAboveHeight() {
        assertEquals(DisplayInfo(1080, 2400, 420), normalizeDisplay(2400, 1080, 420))
        assertEquals(DisplayInfo(1080, 2400, 420), normalizeDisplay(1080, 2400, 420))
    }

    @Test fun facingNames() {
        assertEquals("front", facingName(0))
        assertEquals("back", facingName(1))
        assertEquals("external", facingName(2))
        assertNull(facingName(7))
    }

    private fun collect(
        files: Map<String, String> = emptyMap(),
        display: () -> DisplayInfo? = { DisplayInfo(1080, 2400, 420) },
        cameras: () -> List<Int> = { listOf(1, 0) },
    ) = HardwareCollector.collect(
        readFile = { files[it] ?: throw java.io.FileNotFoundException(it) },
        display = display,
        cameraFacings = cameras,
    )

    private val goodFiles = mapOf(
        "/proc/meminfo" to "MemTotal:        2531840 kB\n",
        "/sys/devices/system/cpu/possible" to "0-3\n",
        "/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq" to "1800000\n",
        "/sys/devices/system/cpu/cpu1/cpufreq/cpuinfo_max_freq" to "1800000\n",
        "/sys/devices/system/cpu/cpu3/cpufreq/cpuinfo_max_freq" to "2400000\n",
    )

    @Test fun happyPath() {
        val out = collect(goodFiles)
        assertEquals(setOf("hw.mem_total_kb", "hw.display", "hw.cpu.count", "hw.cpu.max_freq_khz", "hw.camera.facing"), out.keys)
        assertEquals(JsonPrimitive(2531840L), out["hw.mem_total_kb"]!!.value)
        assertEquals(JsonPrimitive(4), out["hw.cpu.count"]!!.value)
        val d = out["hw.display"]!!.value as JsonObject
        assertEquals(1080, (d["width_px"] as JsonPrimitive).int)
        assertEquals(2400, (d["height_px"] as JsonPrimitive).int)
        assertEquals(420, (d["density_dpi"] as JsonPrimitive).int)
        val f = out["hw.cpu.max_freq_khz"]!!.value as JsonArray
        assertEquals(listOf(1800000L, 1800000L, 2400000L), f.map { (it as JsonPrimitive).long })
        val c = out["hw.camera.facing"]!!.value as JsonArray
        assertEquals(listOf("back", "front"), c.map { (it as JsonPrimitive).content })
        assertEquals("java", out["hw.display"]!!.source)
    }

    @Test fun unreadableFrequenciesAreAbsent() {
        val out = collect(goodFiles.filterKeys { !it.contains("cpuinfo_max_freq") })
        assertEquals("absent", out["hw.cpu.max_freq_khz"]!!.status)
        assertEquals("present", out["hw.cpu.count"]!!.status)
    }

    @Test fun displayFailureIsAnErrorForItsKeyOnly() {
        val out = collect(goodFiles, display = { throw IllegalStateException("no display") })
        assertEquals("error", out["hw.display"]!!.status)
        assertEquals("present", out["hw.mem_total_kb"]!!.status)
    }

    @Test fun nullDisplayIsAnError() {
        assertEquals("error", collect(goodFiles, display = { null })["hw.display"]!!.status)
    }

    @Test fun noCamerasIsAbsentAndFailureIsError() {
        assertEquals("absent", collect(goodFiles, cameras = { emptyList() })["hw.camera.facing"]!!.status)
        assertEquals("error", collect(goodFiles, cameras = { throw SecurityException("x") })["hw.camera.facing"]!!.status)
        assertEquals("error", collect(goodFiles, cameras = { listOf(9) })["hw.camera.facing"]!!.status)
    }

    @Test fun missingMeminfoIsAnErrorWhenUnreadableAndAbsentWhenNoMemTotal() {
        assertEquals("error", collect(goodFiles - "/proc/meminfo")["hw.mem_total_kb"]!!.status)
        assertEquals("absent", collect(goodFiles + ("/proc/meminfo" to "MemFree: 1 kB\n"))["hw.mem_total_kb"]!!.status)
    }
}
