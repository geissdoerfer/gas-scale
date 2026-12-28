package com.example.verolic.data.model

import java.text.ParseException
import java.text.SimpleDateFormat
import java.util.Locale
import java.util.concurrent.TimeUnit

/** Mirrors the `status` field of GET /devices/me/status. */
enum class DeviceHealth { OK, LOW_BATTERY, NOT_CONFIGURED, NO_DATA, UNKNOWN }

/** Domain-level view of a device's current status - percentage is always server-computed. */
data class DeviceStatus(
    val cylinderType: CylinderType?,
    val tareKg: Double?,
    val percentageRemaining: Int?,
    val batteryPercentage: Int?,
    val batteryVoltage: Double?,
    val lastUpdatedMillis: Long?,
    val health: DeviceHealth
) {
    /** The server keeps reporting the last known level after a sensor goes silent. */
    fun isStale(nowMillis: Long = System.currentTimeMillis()): Boolean =
        lastUpdatedMillis != null && nowMillis - lastUpdatedMillis > STALE_AFTER_MILLIS

    /** Whether the sensor has reported recently, i.e. there's a reading and it isn't stale. */
    fun isConnected(nowMillis: Long = System.currentTimeMillis()): Boolean =
        lastUpdatedMillis != null && !isStale(nowMillis)

    companion object {
        /** The firmware uploads every 10 min (firmware/Core/Src/send_task.c), so this is
         * about 12 missed uploads - more than a brief loss of mobile signal. */
        val STALE_AFTER_MILLIS: Long = TimeUnit.HOURS.toMillis(2)
    }
}

private val TIMESTAMP = Regex("""(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.\d+)?(Z|[+-]\d{2}:\d{2})?""")

/** Parses the server's ISO 8601 timestamps; no offset means UTC. Not java.time, which needs
 * API 26 or desugaring. Fractional seconds are dropped. */
fun parseServerTimestamp(value: String?): Long? {
    val (dateTime, offset) = value?.let(TIMESTAMP::matchEntire)?.destructured ?: return null
    return try {
        SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ssXXX", Locale.US).parse(dateTime + offset.ifEmpty { "Z" })?.time
    } catch (_: ParseException) {
        null
    }
}
