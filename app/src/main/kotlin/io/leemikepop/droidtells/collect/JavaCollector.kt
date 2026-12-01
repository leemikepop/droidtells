package io.leemikepop.droidtells.collect

import android.os.Build
import io.leemikepop.droidtells.report.Signal
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive

/** Reads the `build.*` signals from the Java API (`android.os.Build`). */
object JavaCollector {
    private const val SOURCE = "java"

    fun collect(): Map<String, Signal> = linkedMapOf(
        "build.fingerprint" to read { Build.FINGERPRINT },
        "build.brand" to read { Build.BRAND },
        "build.product" to read { Build.PRODUCT },
        "build.device" to read { Build.DEVICE },
        "build.model" to read { Build.MODEL },
        "build.manufacturer" to read { Build.MANUFACTURER },
        "build.board" to read { Build.BOARD },
        "build.id" to read { Build.ID },
        "build.incremental" to read { Build.VERSION.INCREMENTAL },
        "build.release" to read { Build.VERSION.RELEASE },
        "build.sdk_int" to guarded { Signal.present(JsonPrimitive(Build.VERSION.SDK_INT), SOURCE) },
        "build.type" to read { Build.TYPE },
        "build.tags" to read { Build.TAGS },
        "build.supported_abis" to guarded { abis(Build.SUPPORTED_ABIS) },
    )

    private fun abis(raw: Array<String>?): Signal {
        val list = raw?.filter { it.isNotEmpty() }.orEmpty()
        return if (list.isEmpty()) Signal.absent(SOURCE)
        else Signal.present(JsonArray(list.map(::JsonPrimitive)), SOURCE)
    }

    private inline fun read(crossinline field: () -> String?): Signal = guarded { Signal.ofProperty(field(), SOURCE) }

    private inline fun guarded(block: () -> Signal): Signal = try {
        block()
    } catch (e: Exception) {
        Signal.error("${e.javaClass.simpleName}: ${e.message}", SOURCE)
    }
}
