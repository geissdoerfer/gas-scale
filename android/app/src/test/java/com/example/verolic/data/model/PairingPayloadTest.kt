package com.example.verolic.data.model

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PairingPayloadTest {
    @Test
    fun parsesPrintedLabel() {
        assertEquals(
            PairingPayload("eagle07", "AbCdEf2345678923"),
            PairingPayload.parse(" eagle07:AbCdEf2345678923\n")
        )
    }

    @Test
    fun rejectsOtherQrCodes() {
        listOf(
            "WIFI:S:HomeNetwork;T:WPA;P:hunter2hunter2hunter2;;",
            "https://example.com/some/long/path",
            "tel:+4915112345678",
            "mailto:someone.with.long.name@example.com",
            "eagle07",
            "eagle07:",
            ":AbCdEf2345678923",
            ""
        ).forEach { assertNull(it, PairingPayload.parse(it)) }
    }
}
