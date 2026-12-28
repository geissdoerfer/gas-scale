package com.example.verolic.data.model

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TareWeightTest {
    @Test
    fun acceptsBothDecimalSeparators() {
        mapOf("13.4" to 13.4, "13,4" to 13.4, " 14 " to 14.0, "14." to 14.0, "0.5" to 0.5, "100" to 100.0)
            .forEach { (input, expected) -> assertEquals(input, expected, parseTareKg(input)!!, 0.0) }
    }

    @Test
    fun rejectsAnythingElse() {
        listOf("", " ", "0", "0,0", "-5", "100.1", "1.2.3", "1,234.5", "13kg", ".", "NaN", "1e1")
            .forEach { assertNull(it, parseTareKg(it)) }
    }

    @Test
    fun formattedTareParsesBack() {
        mapOf(14.0 to "14", 13.4 to "13.4", 100.0 to "100").forEach { (tare, text) ->
            assertEquals(text, formatTareKg(tare))
            assertEquals(tare, parseTareKg(text)!!, 0.0)
        }
    }
}
