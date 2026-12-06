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
import com.example.verolic.data.model.DeviceStatus

/**
 * Posts a single notification when the fill level crosses below the user's threshold, and
 * stays quiet until it's back at or above it. The server already hysteresis-gates the fill
 * level, so a plain edge trigger here doesn't flap.
 */
class LowGasAlerter(
    private val context: Context,
    private val settingsStore: AlertSettingsStore
) {

    fun createChannel() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val channel = NotificationChannel(CHANNEL_ID, "Low gas", NotificationManager.IMPORTANCE_DEFAULT).apply {
            description = "Alerts when the cylinder drops below your chosen level"
        }
        context.getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
    }

    fun onStatus(status: DeviceStatus) {
        val percentage = status.percentageRemaining ?: return
        val settings = settingsStore.settings.value

        if (percentage >= settings.thresholdPercent) {
            settingsStore.alerted = false
            NotificationManagerCompat.from(context).cancel(NOTIFICATION_ID)
            return
        }
        if (!settings.enabled || settingsStore.alerted) return

        // Only mark as alerted if the notification actually went out, so granting the
        // permission later still gets the user one alert for the current episode.
        if (notify(percentage, settings.thresholdPercent)) settingsStore.alerted = true
    }

    /** Forget the current episode, e.g. on unpair - a newly paired device starts fresh. */
    fun reset() {
        settingsStore.alerted = false
        NotificationManagerCompat.from(context).cancel(NOTIFICATION_ID)
    }

    private fun notify(percentage: Int, threshold: Int): Boolean {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) !=
            PackageManager.PERMISSION_GRANTED
        ) return false

        val openApp = PendingIntent.getActivity(
            context,
            0,
            Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val notification = NotificationCompat.Builder(context, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_notification_gas)
            .setContentTitle("Gas running low")
            .setContentText("$percentage% remaining - below your $threshold% alert level.")
            .setContentIntent(openApp)
            .setAutoCancel(true)
            .build()

        NotificationManagerCompat.from(context).notify(NOTIFICATION_ID, notification)
        return true
    }

    private companion object {
        const val CHANNEL_ID = "low_gas"
        const val NOTIFICATION_ID = 1
    }
}
