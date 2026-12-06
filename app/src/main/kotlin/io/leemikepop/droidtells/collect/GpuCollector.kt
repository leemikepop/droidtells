package io.leemikepop.droidtells.collect

import android.opengl.EGL14
import android.opengl.EGLConfig
import android.opengl.EGLContext
import android.opengl.EGLDisplay
import android.opengl.EGLSurface
import android.opengl.GLES20
import io.leemikepop.droidtells.report.Signal
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/**
 * Reads `gpu.vulkan.devices` (native probe, `libvulkan.so` opened at run time) and the three
 * `gpu.gl.*` strings (an EGL pbuffer context). Names are collected raw; nothing here interprets them.
 *
 * Each probe fails on its own: a loader or driver failure becomes `error` for its keys only.
 */
object GpuCollector {
    private const val LIBRARY = "droidtells"
    private const val FIELDS = 5

    const val VULKAN_KEY = "gpu.vulkan.devices"
    val GL_KEYS = listOf("gpu.gl.vendor", "gpu.gl.renderer", "gpu.gl.version")
    val KEYS: List<String> = listOf(VULKAN_KEY) + GL_KEYS

    /** Implemented in `jni_entry.cpp`: `[status, message, (name, type, vendor_id, device_id, api_version) * n]`. */
    external fun collectVulkanRaw(): Array<String>

    fun collect(
        vulkanLoader: () -> Array<String> = ::loadAndCollectVulkan,
        glReader: () -> Triple<String?, String?, String?> = ::readGlStrings,
    ): Map<String, Signal> {
        val out = linkedMapOf<String, Signal>()
        out[VULKAN_KEY] = try {
            decodeVulkan(vulkanLoader())
        } catch (e: Throwable) {
            Signal.error(describe(e), "native")
        }
        try {
            val (vendor, renderer, version) = glReader()
            out[GL_KEYS[0]] = Signal.ofProperty(vendor?.trim(), "java")
            out[GL_KEYS[1]] = Signal.ofProperty(renderer?.trim(), "java")
            out[GL_KEYS[2]] = Signal.ofProperty(version?.trim(), "java")
        } catch (e: Throwable) {
            val message = describe(e)
            for (key in GL_KEYS) out[key] = Signal.error(message, "java")
        }
        return out
    }

    /** Pure: turns the JNI array into the `gpu.vulkan.devices` signal. */
    fun decodeVulkan(raw: Array<String>): Signal {
        if (raw.size < 2) return Signal.error("short Vulkan result (${raw.size} items)", "native")
        return when (raw[0]) {
            Signal.ABSENT -> Signal.absent("native")
            Signal.ERROR -> Signal.error(raw[1].ifEmpty { "unknown Vulkan error" }, "native")
            Signal.PRESENT -> decodeDevices(raw)
            else -> Signal.error("unknown Vulkan status: ${raw[0]}", "native")
        }
    }

    private fun decodeDevices(raw: Array<String>): Signal {
        val body = raw.size - 2
        if (body == 0 || body % FIELDS != 0) {
            return Signal.error("malformed Vulkan result: $body fields", "native")
        }
        return try {
            val devices = (2 until raw.size step FIELDS).map { i ->
                JsonObject(
                    mapOf(
                        "name" to JsonPrimitive(raw[i]),
                        "type" to JsonPrimitive(raw[i + 1].trim().toInt()),
                        "vendor_id" to JsonPrimitive(raw[i + 2].trim().toLong()),
                        "device_id" to JsonPrimitive(raw[i + 3].trim().toLong()),
                        "api_version" to JsonPrimitive(raw[i + 4]),
                    ),
                )
            }
            Signal.present(JsonArray(devices), "native")
        } catch (e: NumberFormatException) {
            Signal.error("malformed Vulkan number: ${e.message}", "native")
        }
    }

    private fun loadAndCollectVulkan(): Array<String> {
        System.loadLibrary(LIBRARY)
        return collectVulkanRaw()
    }

    /** Vendor, renderer and version from a throwaway 1x1 pbuffer context. Needs a device; not unit-tested. */
    private fun readGlStrings(): Triple<String?, String?, String?> {
        var display: EGLDisplay = EGL14.EGL_NO_DISPLAY
        var surface: EGLSurface = EGL14.EGL_NO_SURFACE
        var context: EGLContext = EGL14.EGL_NO_CONTEXT
        try {
            display = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY)
            check(display != EGL14.EGL_NO_DISPLAY) { "eglGetDisplay returned EGL_NO_DISPLAY" }
            val version = IntArray(2)
            check(EGL14.eglInitialize(display, version, 0, version, 1)) { "eglInitialize failed: ${EGL14.eglGetError()}" }

            val configAttribs = intArrayOf(
                EGL14.EGL_SURFACE_TYPE, EGL14.EGL_PBUFFER_BIT,
                EGL14.EGL_RENDERABLE_TYPE, EGL14.EGL_OPENGL_ES2_BIT,
                EGL14.EGL_NONE,
            )
            val configs = arrayOfNulls<EGLConfig>(1)
            val count = IntArray(1)
            check(EGL14.eglChooseConfig(display, configAttribs, 0, configs, 0, 1, count, 0) && count[0] > 0) {
                "no ES2 pbuffer config"
            }
            val config = configs[0]

            val surfaceAttribs = intArrayOf(EGL14.EGL_WIDTH, 1, EGL14.EGL_HEIGHT, 1, EGL14.EGL_NONE)
            surface = EGL14.eglCreatePbufferSurface(display, config, surfaceAttribs, 0)
            check(surface != EGL14.EGL_NO_SURFACE) { "eglCreatePbufferSurface failed: ${EGL14.eglGetError()}" }

            val contextAttribs = intArrayOf(EGL14.EGL_CONTEXT_CLIENT_VERSION, 2, EGL14.EGL_NONE)
            context = EGL14.eglCreateContext(display, config, EGL14.EGL_NO_CONTEXT, contextAttribs, 0)
            check(context != EGL14.EGL_NO_CONTEXT) { "eglCreateContext failed: ${EGL14.eglGetError()}" }
            check(EGL14.eglMakeCurrent(display, surface, surface, context)) {
                "eglMakeCurrent failed: ${EGL14.eglGetError()}"
            }
            return Triple(
                GLES20.glGetString(GLES20.GL_VENDOR),
                GLES20.glGetString(GLES20.GL_RENDERER),
                GLES20.glGetString(GLES20.GL_VERSION),
            )
        } finally {
            if (display != EGL14.EGL_NO_DISPLAY) {
                EGL14.eglMakeCurrent(display, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT)
                if (surface != EGL14.EGL_NO_SURFACE) EGL14.eglDestroySurface(display, surface)
                if (context != EGL14.EGL_NO_CONTEXT) EGL14.eglDestroyContext(display, context)
                EGL14.eglTerminate(display)
            }
        }
    }

    private fun describe(e: Throwable): String = "${e.javaClass.simpleName}: ${e.message}"
}
