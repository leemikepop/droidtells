package io.leemikepop.droidtells.ui

import io.leemikepop.droidtells.report.AppInfo
import io.leemikepop.droidtells.report.Report
import io.leemikepop.droidtells.report.Signal
import java.io.File
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

private val INDEX = FamilyIndex.parse(
    """
    {"axes": {"virtual": ["gpu", "sensors"], "identity": ["build_coherence"]},
     "families": {
       "gpu": {"title": "GPU", "keys": ["gpu.a", "gpu.b", "shared.k", "gpu.gone"]},
       "sensors": {"title": "Sensors", "keys": ["sensors.a", "shared.k"]},
       "build_coherence": {"title": "Build coherence", "keys": ["build.a"]}}}
    """.trimIndent(),
)

private fun report(signals: Map<String, Signal>) = Report(
    app = AppInfo("p", "0", 1, "universal", "debug"),
    collectedAt = "2026-12-06T00:00:00Z",
    collectionMs = 1,
    signals = signals,
)

class EvidenceTest {
    @Test fun groupsByAxisAndFamilyWithCounts() {
        val groups = groupEvidence(
            report(
                mapOf(
                    "gpu.a" to Signal.present(JsonPrimitive("x"), "java"),
                    "gpu.b" to Signal.absent("java"),
                    "shared.k" to Signal.error("boom", "native"),
                    "sensors.a" to Signal.present(JsonPrimitive(3), "java"),
                    "build.a" to Signal.present(JsonPrimitive("f"), "java"),
                    "zzz.unknown" to Signal.present(JsonPrimitive(true), "raw"),
                ),
            ),
            INDEX,
        )
        assertEquals(listOf("virtual", "identity", "other"), groups.map { it.axis })
        val gpu = groups[0].families[0]
        assertEquals("gpu", gpu.id)
        assertEquals("GPU", gpu.title)
        assertEquals(listOf("gpu.a", "gpu.b", "shared.k", "gpu.gone"), gpu.rows.map { it.key })
        assertEquals(listOf("present", "absent", "error", "missing"), gpu.rows.map { it.status })
        assertEquals(listOf(1, 1, 1, 1), listOf(gpu.present, gpu.absent, gpu.error, gpu.missing))
        assertEquals("x", gpu.rows[0].value)
        assertEquals("boom", gpu.rows[2].value)
        assertEquals(null, gpu.rows[3].value)
        // A key read by several families is a row in each.
        val sensors = groups[0].families[1]
        assertEquals(listOf("sensors.a", "shared.k"), sensors.rows.map { it.key })
        assertEquals("3", sensors.rows[0].value)
        assertEquals(1, sensors.error)
        val other = groups[2].families.single()
        assertEquals("other", other.id)
        assertEquals(listOf("zzz.unknown"), other.rows.map { it.key })
        assertEquals("true", other.rows[0].value)
    }

    @Test fun noOtherGroupWhenEveryKeyBelongsToAFamily() {
        val groups = groupEvidence(report(mapOf("build.a" to Signal.absent("java"))), INDEX)
        assertEquals(listOf("virtual", "identity"), groups.map { it.axis })
        assertEquals(1, groups[1].families.single().absent)
    }

    @Test fun longValuesAreCut() {
        val long = "a".repeat(400)
        val row = groupEvidence(report(mapOf("build.a" to Signal.present(JsonPrimitive(long), "java"))), INDEX)[1]
            .families.single().rows.single()
        assertEquals("a".repeat(300) + "…", row.value)
        val exact = groupEvidence(report(mapOf("build.a" to Signal.present(JsonPrimitive("b".repeat(300)), "java"))), INDEX)[1]
            .families.single().rows.single()
        assertEquals("b".repeat(300), exact.value)
    }

    @Test fun surrogatePairIsNotSplit() {
        val text = "a".repeat(299) + "\uD83D\uDE00" + "tail"
        assertTrue(Character.isHighSurrogate(text[299]))
        assertEquals("a".repeat(299) + "…", cut(text))
        assertEquals("a".repeat(300) + "…", cut("a".repeat(301)))
    }

    @Test(expected = Exception::class) fun garbageIndexThrows() {
        FamilyIndex.parse("not json")
    }

    @Test fun fallbackPutsEveryKeyInOneSortedGroup() {
        val groups = fallbackEvidence(
            report(mapOf("z.k" to Signal.absent("java"), "a.k" to Signal.present(JsonPrimitive(1), "java"))),
        )
        assertEquals(1, groups.size)
        assertEquals(listOf("a.k", "z.k"), groups[0].families.single().rows.map { it.key })
    }

    @Test fun realAssetParses() {
        val index = FamilyIndex.parse(File("src/main/assets/families.json").readText())
        assertEquals(listOf("virtual", "identity"), index.axes.keys.toList())
        for (families in index.axes.values) for (id in families) assertTrue(id, id in index.families)
        assertTrue(index.families.getValue("gpu").keys.contains("gpu.vulkan.devices"))
        assertTrue(index.families.getValue("gpu").keys.contains("gpu.gl.renderer"))
        assertEquals("GPU", index.families.getValue("gpu").title)
    }
}
