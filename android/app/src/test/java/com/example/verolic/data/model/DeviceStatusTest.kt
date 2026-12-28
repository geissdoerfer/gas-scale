package com.example.verolic.data.model

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class DeviceStatusTest {
    private val expected = 1_789_293_720_000L // 2026-09-13T10:02:00Z

    @Test
    fun parsesServerTimestamps() {
        listOf(
            "2026-09-13T10:02:00Z",
            "2026-09-13T10:02:00.123456Z",
            "2026-09-13T10:02:00.123456",
            "2026-09-13T10:02:00+00:00",
            "2026-09-13T12:02:00+02:00"
        ).forEach { assertEquals(it, expected, parseServerTimestamp(it)) }
    }

    @Test
    fun unparsableTimestampIsNull() {
        assertNull(parseServerTimestamp(null))
        assertNull(parseServerTimestamp("yesterday"))
    }

    @Test
    fun staleOnlyAfterLimit() {
        val status = DeviceStatus(null, null, 40, null, null, expected, DeviceHealth.OK)
        assertFalse(status.isStale(expected + DeviceStatus.STALE_AFTER_MILLIS))
        assertTrue(status.isStale(expected + DeviceStatus.STALE_AFTER_MILLIS + 1))
        assertFalse(status.copy(lastUpdatedMillis = null).isStale(expected))
    }

    @Test
    fun connectedNeedsARecentReading() {
        val status = DeviceStatus(null, null, 40, null, null, expected, DeviceHealth.OK)
        assertTrue(status.isConnected(expected))
        assertFalse(status.isConnected(expected + DeviceStatus.STALE_AFTER_MILLIS + 1))
        assertFalse(status.copy(lastUpdatedMillis = null).isConnected(expected))
    }
}
