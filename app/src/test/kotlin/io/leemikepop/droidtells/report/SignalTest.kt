package io.leemikepop.droidtells.report

import kotlinx.serialization.json.JsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test

class SignalTest {
    @Test fun emptyPropertyIsAbsent() { assertEquals("absent", Signal.ofProperty("", "native").status) }

    @Test fun nullPropertyIsAbsent() { assertEquals("absent", Signal.ofProperty(null, "native").status) }

    @Test fun zeroIsPresent() { assertEquals(JsonPrimitive("0"), Signal.ofProperty("0", "native").value) }

    @Test fun absentHasNoValueOrError() {
        val s = Signal.absent("java")
        assertNull(s.value)
        assertNull(s.error)
        assertEquals("java", s.source)
    }

    @Test fun errorCarriesMessage() {
        val s = Signal.error("boom", "native")
        assertEquals("error", s.status)
        assertEquals("boom", s.error)
        assertNull(s.value)
    }

    @Test fun presentRejectsEmptyString() {
        assertThrows(IllegalArgumentException::class.java) { Signal.present(JsonPrimitive(""), "java") }
    }

    @Test fun unknownSourceIsRejected() {
        assertThrows(IllegalArgumentException::class.java) { Signal.absent("kernel") }
    }
}
