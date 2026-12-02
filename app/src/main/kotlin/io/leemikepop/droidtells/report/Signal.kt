package io.leemikepop.droidtells.report

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonPrimitive

/**
 * One collected value, as it appears under `signals` in the v1 report.
 *
 * `value` is set only for `present` and `error` only for `error`; use the companion factories
 * rather than the constructor so that rule holds.
 */
@Serializable
data class Signal(
    val status: String,
    val value: JsonElement? = null,
    val source: String,
    val error: String? = null,
) {
    init {
        require(status in STATUSES) { "unknown signal status: $status" }
        require(source in SOURCES) { "unknown signal source: $source" }
    }

    companion object {
        const val PRESENT = "present"
        const val ABSENT = "absent"
        const val ERROR = "error"

        val STATUSES = setOf(PRESENT, ABSENT, ERROR)
        val SOURCES = setOf("java", "native", "raw")

        private val EMPTY = JsonPrimitive("")

        /** A value that was read. An empty string is never a present value; use [ofProperty]. */
        fun present(value: JsonElement, source: String): Signal {
            require(value != EMPTY) { "a present signal cannot have an empty-string value" }
            return Signal(PRESENT, value = value, source = source)
        }

        fun absent(source: String): Signal = Signal(ABSENT, source = source)

        fun error(message: String, source: String): Signal = Signal(ERROR, source = source, error = message)

        /** A string property: missing (`null`) or empty means absent, anything else is present as-is. */
        fun ofProperty(raw: String?, source: String): Signal =
            if (raw.isNullOrEmpty()) absent(source) else present(JsonPrimitive(raw), source)
    }
}
