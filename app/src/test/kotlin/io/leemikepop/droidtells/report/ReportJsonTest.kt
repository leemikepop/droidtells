package io.leemikepop.droidtells.report

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

fun sampleReport(): Report = Report(
    app = AppInfo(
        packageName = "io.leemikepop.droidtells.armonly",
        versionName = "0.1.0",
        versionCode = 1,
        flavor = "armOnly",
        buildType = "debug",
    ),
    collectedAt = "2026-12-01T10:00:00Z",
    collectionMs = 42,
    signals = mapOf(
        "native.compiled_abi" to Signal.present(JsonPrimitive("arm64-v8a"), "native"),
        "build.sdk_int" to Signal.present(JsonPrimitive(36), "java"),
        "build.supported_abis" to Signal.present(
            JsonArray(listOf(JsonPrimitive("x86_64"), JsonPrimitive("arm64-v8a"))), "java",
        ),
        "prop.ro.odm.build.fingerprint" to Signal.ofProperty("", "native"),
        "native.hwcap" to Signal.error("getauxval failed", "native"),
    ),
)

class ReportJsonTest {
    @Test fun jsonShapeMatchesSchemaV1() {
        val json = Json.parseToJsonElement(sampleReport().toJson()).jsonObject
        assertEquals(1, json["schema_version"]!!.jsonPrimitive.int)
        assertEquals("armOnly", json["app"]!!.jsonObject["flavor"]!!.jsonPrimitive.content)
        val absent = json["signals"]!!.jsonObject["prop.ro.odm.build.fingerprint"]!!.jsonObject
        assertFalse("value" in absent); assertFalse("error" in absent)
    }

    @Test fun topLevelAndAppKeysUseSchemaNames() {
        val json = Json.parseToJsonElement(sampleReport().toJson()).jsonObject
        assertEquals(setOf("schema_version", "app", "collected_at", "collection_ms", "signals"), json.keys)
        val app = json["app"]!!.jsonObject
        assertEquals(setOf("package", "version_name", "version_code", "flavor", "build_type"), app.keys)
        assertEquals("io.leemikepop.droidtells.armonly", app["package"]!!.jsonPrimitive.content)
        assertEquals(1L, app["version_code"]!!.jsonPrimitive.long)
        assertEquals("2026-12-01T10:00:00Z", json["collected_at"]!!.jsonPrimitive.content)
        assertEquals(42L, json["collection_ms"]!!.jsonPrimitive.long)
    }

    @Test fun signalsAreSortedByKey() {
        val signals = Json.parseToJsonElement(sampleReport().toJson()).jsonObject["signals"]!!.jsonObject
        assertEquals(signals.keys.sorted(), signals.keys.toList())
    }

    @Test fun presentKeepsTypedValueAndErrorKeepsMessage() {
        val signals = Json.parseToJsonElement(sampleReport().toJson()).jsonObject["signals"]!!.jsonObject
        val sdk = signals["build.sdk_int"]!!.jsonObject
        assertEquals(setOf("status", "value", "source"), sdk.keys)
        assertEquals(36, sdk["value"]!!.jsonPrimitive.int)
        assertFalse(sdk["value"]!!.jsonPrimitive.isString)
        val hwcap = signals["native.hwcap"]!!.jsonObject
        assertEquals(setOf("status", "source", "error"), hwcap.keys)
        assertEquals("getauxval failed", hwcap["error"]!!.jsonPrimitive.content)
    }
}
