package com.example.verolic.ui.alerts

import android.Manifest
import android.content.Context
import android.content.Intent
import android.os.Build
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Slider
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.app.NotificationManagerCompat
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.verolic.data.local.AlertSettingsStore
import com.example.verolic.di.LocalAlertSettingsStore
import kotlin.math.roundToInt

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LowGasAlertScreen(onBack: () -> Unit) {
    val store = LocalAlertSettingsStore.current
    val settings by store.settings.collectAsStateWithLifecycle()
    val context = LocalContext.current

    // Re-checked on resume so returning from system settings updates the warning.
    var permissionGranted by remember { mutableStateOf(hasNotificationPermission(context)) }
    LifecycleResumeEffect(Unit) {
        permissionGranted = hasNotificationPermission(context)
        onPauseOrDispose { }
    }
    val permissionLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
        permissionGranted = it
    }

    // Local while dragging, persisted on release - avoids a prefs write per slider tick.
    var sliderValue by remember(settings.thresholdPercent) { mutableFloatStateOf(settings.thresholdPercent.toFloat()) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Low gas alert") },
                navigationIcon = { TextButton(onClick = onBack) { Text("Back") } }
            )
        }
    ) { padding ->
        Column(modifier = Modifier.fillMaxSize().padding(padding).padding(24.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Notify me when gas is low", modifier = Modifier.weight(1f))
                Switch(
                    checked = settings.enabled,
                    onCheckedChange = { enabled ->
                        store.setEnabled(enabled)
                        if (enabled && !permissionGranted && Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                            permissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
                        }
                    }
                )
            }

            Spacer(Modifier.height(24.dp))
            Text(
                "Alert below ${sliderValue.roundToInt()}%",
                style = MaterialTheme.typography.titleMedium,
                color = if (settings.enabled) MaterialTheme.colorScheme.onSurface
                else MaterialTheme.colorScheme.onSurfaceVariant
            )
            Slider(
                value = sliderValue,
                onValueChange = { sliderValue = it },
                onValueChangeFinished = { store.setThreshold(sliderValue.roundToInt()) },
                valueRange = AlertSettingsStore.MIN_THRESHOLD.toFloat()..AlertSettingsStore.MAX_THRESHOLD.toFloat(),
                steps = (AlertSettingsStore.MAX_THRESHOLD - AlertSettingsStore.MIN_THRESHOLD) /
                    AlertSettingsStore.THRESHOLD_STEP - 1,
                enabled = settings.enabled
            )
            Text(
                "Checked roughly once an hour in the background. You'll get one notification " +
                    "each time the level drops below this, until the cylinder is replaced.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            if (settings.enabled && !permissionGranted) {
                Spacer(Modifier.height(24.dp))
                Text(
                    "Notifications are blocked for Verolic, so you won't see this alert.",
                    color = MaterialTheme.colorScheme.error
                )
                TextButton(onClick = { context.startActivity(appNotificationSettingsIntent(context)) }) {
                    Text("Open notification settings")
                }
            }
        }
    }
}

/** Covers both the API 33+ runtime permission and the user blocking us in system settings. */
fun hasNotificationPermission(context: Context): Boolean =
    NotificationManagerCompat.from(context).areNotificationsEnabled()

private fun appNotificationSettingsIntent(context: Context): Intent =
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
            .putExtra(Settings.EXTRA_APP_PACKAGE, context.packageName)
    } else {
        Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS)
            .setData(android.net.Uri.fromParts("package", context.packageName, null))
    }
