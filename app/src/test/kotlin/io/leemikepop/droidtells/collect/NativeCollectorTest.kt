package io.leemikepop.droidtells.collect

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class NativeCollectorTest {
    @Test fun loaderFailureMarksAllNativeKeysError() {
        val s = NativeCollector.collect { throw UnsatisfiedLinkError("dlopen failed") }
        assertEquals(NativeCollector.KEYS.toSet(), s.keys)
        assertTrue(s.values.all { it.status == "error" && it.error!!.contains("UnsatisfiedLinkError") })
    }

    @Test fun triplesAreDecoded() {
        val s = NativeCollector.collect { arrayOf("native.maps.translators", "present", "libndk_translation.so",
            "native.device_api_level", "present", "36", "prop.ro.odm.build.fingerprint", "absent", "") }
        assertEquals(JsonArray(listOf(JsonPrimitive("libndk_translation.so"))), s["native.maps.translators"]!!.value)
        assertEquals(JsonPrimitive(36), s["native.device_api_level"]!!.value)
        assertEquals("absent", s["prop.ro.odm.build.fingerprint"]!!.status)
    }

    @Test fun emptyTranslatorListIsEmptyArray() {
        val s = NativeCollector.collect { arrayOf("native.maps.translators", "present", "") }
        assertEquals(JsonArray(emptyList()), s["native.maps.translators"]!!.value)
    }
}
