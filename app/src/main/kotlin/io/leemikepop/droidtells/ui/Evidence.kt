package io.leemikepop.droidtells.ui

import io.leemikepop.droidtells.report.Report
import io.leemikepop.droidtells.report.Signal
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonPrimitive

/** One family in `assets/families.json`: its title and the report keys the host scorer reads for it. */
@Serializable
data class FamilyDef(val title: String, val keys: List<String>)

/** The scorer's grouping: axes with their ordered families, and each family's keys. Data only, no scoring. */
@Serializable
data class FamilyIndex(val axes: Map<String, List<String>>, val families: Map<String, FamilyDef>) {
    companion object {
        private val JSON = Json { ignoreUnknownKeys = true }

        fun parse(text: String): FamilyIndex = JSON.decodeFromString(serializer(), text)
    }
}

/** `status` is one of [Signal.PRESENT], [Signal.ABSENT], [Signal.ERROR] or [MISSING] (not in the report). */
data class EvidenceRow(val key: String, val status: String, val value: String?)

data class FamilyEvidence(
    val id: String,
    val title: String,
    val rows: List<EvidenceRow>,
    val present: Int,
    val absent: Int,
    val error: Int,
    val missing: Int,
)

data class AxisEvidence(val axis: String, val families: List<FamilyEvidence>)

const val MISSING = "missing"
const val OTHER = "other"
const val MAX_VALUE_CHARS = 300

/**
 * Groups the report by the scorer's axes and families. A key several families read is a row in each. Keys
 * in no family go to a final `other` axis with one `other` family. Shows raw evidence only.
 */
fun groupEvidence(report: Report, families: FamilyIndex): List<AxisEvidence> {
    val axes = families.axes.map { (axis, ids) ->
        AxisEvidence(axis, ids.map { id ->
            val def = families.families.getValue(id)
            familyEvidence(id, def.title, def.keys, report)
        })
    }
    val known = families.families.values.flatMapTo(HashSet()) { it.keys }
    val unknown = report.signals.keys.filter { it !in known }.sorted()
    if (unknown.isEmpty()) return axes
    return axes + AxisEvidence(OTHER, listOf(familyEvidence(OTHER, "Other", unknown, report)))
}

private fun familyEvidence(id: String, title: String, keys: List<String>, report: Report): FamilyEvidence {
    val rows = keys.map { key ->
        val signal = report.signals[key]
        if (signal == null) EvidenceRow(key, MISSING, null) else EvidenceRow(key, signal.status, detail(signal))
    }
    fun count(status: String) = rows.count { it.status == status }
    return FamilyEvidence(id, title, rows, count(Signal.PRESENT), count(Signal.ABSENT), count(Signal.ERROR), count(MISSING))
}

private fun detail(signal: Signal): String? {
    val text = when (signal.status) {
        Signal.PRESENT -> signal.value?.let { if (it is JsonPrimitive && it.isString) it.content else it.toString() }
        Signal.ERROR -> signal.error
        else -> null
    } ?: return null
    return cut(text)
}

/** Cuts to [MAX_VALUE_CHARS] chars with `…`, never inside a surrogate pair. */
internal fun cut(text: String): String {
    if (text.length <= MAX_VALUE_CHARS) return text
    var end = MAX_VALUE_CHARS
    if (Character.isHighSurrogate(text[end - 1])) end--
    return text.substring(0, end) + "…"
}

/** Used when `families.json` cannot be read: every key in one group, sorted, so the app stays usable. */
fun fallbackEvidence(report: Report): List<AxisEvidence> =
    listOf(AxisEvidence(OTHER, listOf(familyEvidence(OTHER, "All signals", report.signals.keys.sorted(), report))))
