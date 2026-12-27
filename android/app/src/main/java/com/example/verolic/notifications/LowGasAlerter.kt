package com.example.verolic.notifications

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.example.verolic.MainActivity
import com.example.verolic.R
import com.example.verolic.data.local.AlertSettingsStore
import com.example.verolic.data.model.DeviceHealth
import com.example.verolic.data.model.DeviceStatus

/**
 * Posts a single notification when the fill level crosses below the user's threshold, and
 * stays quiet until it's back at or above it. The server already hysteresis-gates the fill
 * level, so a plain edge trigger here doesn't flap. Also notifies when low-gas alerts can no
 * longer be trusted: the sensor went silent, or the pairing was lost.
 * Low battery alerts work the same way, but have their own channel and ignore the low-gas switch.
 */
class LowGasAlerter(
    private val context: Context,
    private val settingsStore: AlertSettingsStore
) {

    fun createChannels() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val lowGas = NotificationChannel(LOW_GAS_CHANNEL_ID, "Low gas", NotificationManager.IMPORTANCE_DEFAULT).apply {
            description = "Alerts when the cylinder drops below your chosen level"
        }
        val lowBattery =
            NotificationChannel(LOW_BATTERY_CHANNEL_ID, "Low battery", NotificationManager.IMPORTANCE_DEFAULT).apply {
                description = "Alerts when the sensor's battery is nearly empty"
            }
        context.getSystemService(NotificationManager::class.java)
            .createNotificationChannels(listOf(lowGas, lowBattery))
    }

    fun onStatus(status: DeviceStatus) {
        checkStale(status)
        checkBattery(status)

        val percentage = status.percentageRemaining ?: return
        val settings = settingsStore.settings.value

        if (percentage >= settings.thresholdPercent) {
            settingsStore.alerted = false
            NotificationManagerCompat.from(context).cancel(LOW_GAS_NOTIFICATION_ID)
            return
        }
        if (!settings.enabled || settingsStore.alerted) return

        // Only mark as alerted if the notification actually went out, so granting the
        // permission later still gets the user one alert for the current episode.
        val posted = notify(
            LOW_GAS_NOTIFICATION_ID,
            "Gas running low",
            "$percentage% remaining - below your ${settings.thresholdPercent}% alert level."
        )
        if (posted) settingsStore.alerted = true
    }

    private fun checkStale(status: DeviceStatus) {
        if (!status.isStale()) {
            settingsStore.staleAlerted = false
            NotificationManagerCompat.from(context).cancel(STALE_NOTIFICATION_ID)
            return
        }
        if (!settingsStore.settings.value.enabled || settingsStore.staleAlerted) return

        val posted = notify(
            STALE_NOTIFICATION_ID,
            "Sensor not reporting",
            "No recent readings, so low gas alerts may not work. Check the sensor's battery and signal."
        )
        if (posted) settingsStore.staleAlerted = true
    }

    private fun checkBattery(status: DeviceStatus) {
        val percentage = status.batteryPercentage ?: return
        // The server decides what's low (LOW_BATTERY_VOLTAGE in web-api's cylinder_specs.py, 3.4 V),
        // so this always agrees with the badge on the main screen.
        if (status.health != DeviceHealth.LOW_BATTERY) {
            // The voltage wobbles with load and temperature, so hovering around the limit
            // mustn't notify over and over: only re-arm once it has clearly been charged.
            if (percentage >= BATTERY_REARM_PERCENT) {
                settingsStore.batteryAlerted = false
                NotificationManagerCompat.from(context).cancel(BATTERY_NOTIFICATION_ID)
            }
            return
        }
        if (settingsStore.batteryAlerted) return

        val posted = notify(
            BATTERY_NOTIFICATION_ID,
            "Sensor battery low",
            "$percentage% battery left. Charge it soon to keep monitoring your gas level.",
            LOW_BATTERY_CHANNEL_ID
        )
        if (posted) settingsStore.batteryAlerted = true
    }

    fun notifyPairingLost() {
        notify(
            PAIRING_NOTIFICATION_ID,
            "Alerts have stopped",
            "The connection to your device has expired. Open the app to pair it again."
        )
    }

    /** Called once the user is paired again, whichever way they got back into the app. */
    fun onPaired() {
        NotificationManagerCompat.from(context).cancel(PAIRING_NOTIFICATION_ID)
    }

    /** Forget the current episode, e.g. on unpair - a newly paired device starts fresh. */
    fun reset() {
        settingsStore.alerted = false
        settingsStore.staleAlerted = false
        settingsStore.batteryAlerted = false
        NotificationManagerCompat.from(context).cancel(BATTERY_NOTIFICATION_ID)
        NotificationManagerCompat.from(context).cancel(LOW_GAS_NOTIFICATION_ID)
        NotificationManagerCompat.from(context).cancel(STALE_NOTIFICATION_ID)
    }

    /** Covers the API 33+ runtime permission as well as the user blocking either the whole app
     * or just [channelId] in system settings - notify() silently drops in all those cases. */
    fun canNotify(channelId: String = LOW_GAS_CHANNEL_ID): Boolean {
        val manager = NotificationManagerCompat.from(context)
        return manager.areNotificationsEnabled() &&
            manager.getNotificationChannelCompat(channelId)?.importance != NotificationManagerCompat.IMPORTANCE_NONE
    }

    /** Returns whether the notification could be shown. */
    private fun notify(id: Int, title: String, text: String, channelId: String = LOW_GAS_CHANNEL_ID): Boolean {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) !=
            PackageManager.PERMISSION_GRANTED
        ) return false
        if (!canNotify(channelId)) return false

        val openApp = PendingIntent.getActivity(
            context,
            0,
            Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val notification = NotificationCompat.Builder(context, channelId)
            .setSmallIcon(R.drawable.ic_notification_gas)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setContentIntent(openApp)
            .setAutoCancel(true)
            .build()

        NotificationManagerCompat.from(context).notify(id, notification)
        return true
    }

    private companion object {
        const val LOW_GAS_CHANNEL_ID = "low_gas"
        const val LOW_BATTERY_CHANNEL_ID = "low_battery"
        const val BATTERY_REARM_PERCENT = 20 // 3.6 V on the server's discharge curve
        const val LOW_GAS_NOTIFICATION_ID = 1
        const val STALE_NOTIFICATION_ID = 2
        const val PAIRING_NOTIFICATION_ID = 3
        const val BATTERY_NOTIFICATION_ID = 4
    }
}
