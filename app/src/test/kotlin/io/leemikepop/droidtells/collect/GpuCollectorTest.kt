package io.leemikepop.droidtells.collect

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class GpuCollectorTest {
    @Test fun oneDeviceIsDecodedAndTheNameKeepsItsComma() {
        val s = GpuCollector.decodeVulkan(
            arrayOf("present", "", "llvmpipe (LLVM 21.1.2, 256 bits)", "4", "65541", "0", "1.3.255"),
        )
        assertEquals("present", s.status)
        val devices = s.value as JsonArray
        assertEquals(1, devices.size)
        val d = devices[0] as JsonObject
        assertEquals(JsonPrimitive("llvmpipe (LLVM 21.1.2, 256 bits)"), d["name"])
        assertEquals(JsonPrimitive(4), d["type"])
        assertEquals(JsonPrimitive(65541), d["vendor_id"])
        assertEquals(JsonPrimitive(0), d["device_id"])
        assertEquals(JsonPrimitive("1.3.255"), d["api_version"])
    }

    @Test fun absentStaysAbsent() {
        assertEquals("absent", GpuCollector.decodeVulkan(arrayOf("absent", "")).status)
    }

    @Test fun nativeErrorKeepsItsMessage() {
        val s = GpuCollector.decodeVulkan(arrayOf("error", "dlopen failed"))
        assertEquals("error", s.status)
        assertEquals("dlopen failed", s.error)
    }

    @Test fun raggedArrayIsAnError() {
        val s = GpuCollector.decodeVulkan(arrayOf("present", "", "gpu", "4", "1", "0"))
        assertEquals("error", s.status)
    }

    @Test fun nonNumericTypeIsAnError() {
        val s = GpuCollector.decodeVulkan(arrayOf("present", "", "gpu", "four", "1", "0", "1.0.0"))
        assertEquals("error", s.status)
    }

    @Test fun vulkanLoaderFailureIsAnErrorForItsKeyOnly() {
        val s = GpuCollector.collect(
            vulkanLoader = { throw UnsatisfiedLinkError("x") },
            glReader = { Triple("V", "R", "OpenGL ES 3.0") },
        )
        assertEquals("error", s["gpu.vulkan.devices"]!!.status)
        assertTrue(s["gpu.vulkan.devices"]!!.error!!.contains("UnsatisfiedLinkError"))
        assertEquals(JsonPrimitive("V"), s["gpu.gl.vendor"]!!.value)
        assertEquals(JsonPrimitive("R"), s["gpu.gl.renderer"]!!.value)
        assertEquals(JsonPrimitive("OpenGL ES 3.0"), s["gpu.gl.version"]!!.value)
    }

    @Test fun glReaderFailureMarksTheThreeGlKeysError() {
        val s = GpuCollector.collect(
            vulkanLoader = { arrayOf("absent", "") },
            glReader = { throw IllegalStateException("no display") },
        )
        for (k in listOf("gpu.gl.vendor", "gpu.gl.renderer", "gpu.gl.version")) {
            assertEquals(k, "error", s[k]!!.status)
        }
        assertEquals("absent", s["gpu.vulkan.devices"]!!.status)
    }

    @Test fun blankGlStringsAreAbsent() {
        val s = GpuCollector.collect(
            vulkanLoader = { arrayOf("absent", "") },
            glReader = { Triple("", null, "") },
        )
        for (k in listOf("gpu.gl.vendor", "gpu.gl.renderer", "gpu.gl.version")) {
            assertEquals(k, "absent", s[k]!!.status)
        }
    }
}
