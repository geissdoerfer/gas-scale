package com.example.verolic

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.CompositionLocalProvider
import com.example.verolic.di.LocalAlertSettingsStore
import com.example.verolic.di.LocalDeviceRepository
import com.example.verolic.di.LocalLowGasAlerter
import com.example.verolic.ui.nav.VerolicNavHost
import com.example.verolic.ui.theme.VerolicTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        val app = application as VerolicApplication
        val deviceRepository = app.deviceRepository

        setContent {
            VerolicTheme {
                CompositionLocalProvider(
                    LocalDeviceRepository provides deviceRepository,
                    LocalAlertSettingsStore provides app.alertSettingsStore,
                    LocalLowGasAlerter provides app.lowGasAlerter
                ) {
                    VerolicNavHost(deviceRepository)
                }
            }
        }
    }
}
