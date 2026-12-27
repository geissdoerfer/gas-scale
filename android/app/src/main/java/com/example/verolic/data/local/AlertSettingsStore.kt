package com.example.verolic.data.local

import android.content.Context
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

data class AlertSettings(val enabled: Boolean, val thresholdPercent: Int)

/**
 * Low-gas alert preferences. Nothing secret here, so plain SharedPreferences rather than
 * [TokenStore]'s encrypted ones.
 */
class AlertSettingsStore(context: Context) {

    private val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    private val _settings = MutableStateFlow(load())
    val settings: StateFlow<AlertSettings> = _settings.asStateFlow()

    /** Whether we've already notified for the current below-threshold episode. Re-armed once
     * the level is back at or above the threshold (i.e. the cylinder was swapped). */
    var alerted: Boolean
        get() = prefs.getBoolean(KEY_ALERTED, false)
        set(value) = prefs.edit().putBoolean(KEY_ALERTED, value).apply()

    /** Same, for the "sensor stopped reporting" notification. Re-armed by a fresh reading. */
    var staleAlerted: Boolean
        get() = prefs.getBoolean(KEY_STALE_ALERTED, false)
        set(value) = prefs.edit().putBoolean(KEY_STALE_ALERTED, value).apply()

    /** Same, for the low battery notification. Re-armed once the battery is charged. */
    var batteryAlerted: Boolean
        get() = prefs.getBoolean(KEY_BATTERY_ALERTED, false)
        set(value) = prefs.edit().putBoolean(KEY_BATTERY_ALERTED, value).apply()

    fun setEnabled(enabled: Boolean) {
        prefs.edit().putBoolean(KEY_ENABLED, enabled).apply()
        _settings.value = _settings.value.copy(enabled = enabled)
    }

    fun setThreshold(percent: Int) {
        val clamped = percent.coerceIn(MIN_THRESHOLD, MAX_THRESHOLD)
        prefs.edit().putInt(KEY_THRESHOLD, clamped).apply()
        _settings.value = _settings.value.copy(thresholdPercent = clamped)
    }

    private fun load() = AlertSettings(
        enabled = prefs.getBoolean(KEY_ENABLED, true),
        thresholdPercent = prefs.getInt(KEY_THRESHOLD, DEFAULT_THRESHOLD)
    )

    companion object {
        const val DEFAULT_THRESHOLD = 15
        const val MIN_THRESHOLD = 5
        const val MAX_THRESHOLD = 50
        const val THRESHOLD_STEP = 5

        private const val PREFS_NAME = "verolic_alert_prefs"
        private const val KEY_ENABLED = "low_gas_enabled"
        private const val KEY_THRESHOLD = "low_gas_threshold"
        private const val KEY_ALERTED = "low_gas_alerted"
        private const val KEY_BATTERY_ALERTED = "battery_alerted"
        private const val KEY_STALE_ALERTED = "stale_alerted"
    }
}
