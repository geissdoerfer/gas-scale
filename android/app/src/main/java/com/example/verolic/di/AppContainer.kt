package com.example.verolic.di

import androidx.compose.runtime.staticCompositionLocalOf
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import com.example.verolic.data.local.AlertSettingsStore
import com.example.verolic.data.repository.DeviceRepository
import com.example.verolic.notifications.LowGasAlerter

val LocalDeviceRepository = staticCompositionLocalOf<DeviceRepository> {
    error("No DeviceRepository provided - wrap the app in CompositionLocalProvider(LocalDeviceRepository provides ...)")
}

val LocalAlertSettingsStore = staticCompositionLocalOf<AlertSettingsStore> {
    error("No AlertSettingsStore provided - wrap the app in CompositionLocalProvider(LocalAlertSettingsStore provides ...)")
}

val LocalLowGasAlerter = staticCompositionLocalOf<LowGasAlerter> {
    error("No LowGasAlerter provided - wrap the app in CompositionLocalProvider(LocalLowGasAlerter provides ...)")
}

/** One-off [ViewModelProvider.Factory] for a ViewModel with a non-trivial constructor. */
inline fun <VM : ViewModel> viewModelFactory(crossinline creator: () -> VM): ViewModelProvider.Factory =
    object : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T = creator() as T
    }
