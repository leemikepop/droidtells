package io.leemikepop.droidtells.report

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

@Serializable
data class AppInfo(
    @SerialName("package") val packageName: String,
    @SerialName("version_name") val versionName: String,
    @SerialName("version_code") val versionCode: Long,
    val flavor: String,
    @SerialName("build_type") val buildType: String,
)

/** A complete collection run, serialized by [toJson] as report schema v1. */
data class Report(
    val app: AppInfo,
    /** ISO-8601 UTC timestamp, for example `2026-12-01T10:00:00Z`. */
    val collectedAt: String,
    val collectionMs: Long,
    val signals: Map<String, Signal>,
) {
    fun toJson(): String = JSON.encodeToString(JsonObject.serializer(), toJsonObject())

    fun toJsonObject(): JsonObject = buildJsonObject {
        put("schema_version", SCHEMA_VERSION)
        put("app", JSON.encodeToJsonElement(AppInfo.serializer(), app))
        put("collected_at", collectedAt)
        put("collection_ms", collectionMs)
        put("signals", buildJsonObject {
            for ((key, signal) in signals.toSortedMap()) put(key, signal.toJsonObject())
        })
    }

    companion object {
        const val SCHEMA_VERSION = 1

        private val JSON = Json { prettyPrint = true }

        /** `value` only for present, `error` only for error, whatever the [Signal] was built with. */
        private fun Signal.toJsonObject(): JsonObject = buildJsonObject {
            put("status", status)
            if (status == Signal.PRESENT) value?.let { put("value", it) }
            put("source", source)
            if (status == Signal.ERROR) error?.let { put("error", it) }
        }
    }
}
