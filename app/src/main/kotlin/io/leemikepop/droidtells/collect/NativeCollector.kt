package io.leemikepop.droidtells.collect

import io.leemikepop.droidtells.report.Signal
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive

/**
 * Reads the `native.*` and `prop.*` signals through `libdroidtells.so`.
 *
 * The library returns flat triples `[key, status, value, ...]`; for `error` the third item is the
 * message. Under `armOnly` the library runs through the native bridge (or may fail to load), so
 * any loader failure turns every key into an `error` signal instead of aborting the report.
 */
object NativeCollector {
    private const val SOURCE = "native"
    private const val LIBRARY = "droidtells"

    val KEYS: List<String> = listOf(
        "native.compiled_abi",
        "native.uname.sysname",
        "native.uname.release",
        "native.uname.machine",
        "native.hwcap",
        "native.maps.translators",
        "native.device_api_level",
        "prop.ro.product.first_api_level",
        "prop.ro.product.cpu.abilist",
        "prop.ro.dalvik.vm.isa.arm",
        "prop.ro.dalvik.vm.isa.arm64",
        "prop.ro.enable.native.bridge.exec",
        "prop.ro.dalvik.vm.native.bridge",
        "prop.ro.build.fingerprint",
        "prop.ro.system.build.fingerprint",
        "prop.ro.vendor.build.fingerprint",
        "prop.ro.odm.build.fingerprint",
        "prop.ro.product.build.fingerprint",
        "prop.ro.system_ext.build.fingerprint",
        "prop.ro.vendor_dlkm.build.fingerprint",
        "prop.ro.odm_dlkm.build.fingerprint",
        "prop.ro.system_dlkm.build.fingerprint",
        "prop.ro.product.vendor.device",
        "prop.ro.product.odm.device",
        "prop.ro.system.build.id",
        "prop.ro.system_ext.build.id",
        "prop.ro.product.build.id",
        "prop.ro.vendor.build.version.release",
        "prop.ro.vendor.build.id",
        "prop.ro.board.api_level",
        "prop.ro.board.first_api_level",
        "prop.ro.vendor.api_level",
        "prop.ro.build.version.release_or_codename",
    )

    /** Comma-joined in the triples, a JSON array in the report (an empty string is `[]`). */
    val LIST_KEYS = setOf("native.maps.translators")

    /** Decimal in the triples, a JSON number in the report. */
    val INT_KEYS = setOf("native.device_api_level")

    /** Implemented in `jni_entry.cpp`. */
    external fun collectRaw(): Array<String>

    fun collect(loader: () -> Array<String> = ::loadAndCollect): Map<String, Signal> {
        val raw = try {
            loader()
        } catch (e: Throwable) {
            val message = describe(e)
            return KEYS.associateWithTo(linkedMapOf()) { Signal.error(message, SOURCE) }
        }

        val out = linkedMapOf<String, Signal>()
        val whole = raw.size - raw.size % 3
        for (i in 0 until whole step 3) {
            val key = raw[i]
            out[key] = decode(key, raw[i + 1], raw[i + 2])
        }
        for (key in KEYS) {
            out.getOrPut(key) { Signal.error("not reported by libdroidtells", SOURCE) }
        }
        return out
    }

    private fun loadAndCollect(): Array<String> {
        System.loadLibrary(LIBRARY)
        return collectRaw()
    }

    private fun decode(key: String, status: String, value: String): Signal = try {
        when (status) {
            Signal.ABSENT -> Signal.absent(SOURCE)
            Signal.ERROR -> Signal.error(value.ifEmpty { "unknown native error" }, SOURCE)
            Signal.PRESENT -> when (key) {
                in LIST_KEYS -> Signal.present(
                    JsonArray(value.split(',').filter { it.isNotEmpty() }.map(::JsonPrimitive)),
                    SOURCE,
                )
                in INT_KEYS -> Signal.present(JsonPrimitive(value.trim().toInt()), SOURCE)
                else -> Signal.ofProperty(value, SOURCE)
            }
            else -> Signal.error("unknown native status: $status", SOURCE)
        }
    } catch (e: Exception) {
        Signal.error(describe(e), SOURCE)
    }

    private fun describe(e: Throwable): String = "${e.javaClass.simpleName}: ${e.message}"
}
