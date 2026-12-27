@file:Suppress("DEPRECATION") // EncryptedSharedPreferences/MasterKey have no drop-in replacement yet.

package com.example.verolic.data.local

import android.content.Context
import android.content.SharedPreferences
import android.util.Log
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.io.IOException
import java.security.GeneralSecurityException

/** App-level state: unpaired, or paired to one device. Never more than one device at a time. */
sealed interface PairState {
    data object Unpaired : PairState
    data class Paired(val deviceId: String) : PairState
}

/**
 * Persists the paired device's id and device-scoped bearer token in EncryptedSharedPreferences.
 * There is no user account in this app - this token is the only credential, so it gets the
 * same encrypted-at-rest treatment a user JWT would.
 */
class TokenStore(context: Context) {

    private val prefs: SharedPreferences = try {
        openPrefs(context)
    } catch (e: GeneralSecurityException) {
        resetPrefs(context, e)
    } catch (e: IOException) {
        resetPrefs(context, e)
    }

    private val _pairState = MutableStateFlow(loadPairState())
    val pairState: StateFlow<PairState> = _pairState.asStateFlow()

    val accessToken: String?
        get() = prefs.getString(KEY_ACCESS_TOKEN, null)

    fun save(deviceId: String, accessToken: String) {
        prefs.edit()
            .putString(KEY_DEVICE_ID, deviceId)
            .putString(KEY_ACCESS_TOKEN, accessToken)
            .apply()
        _pairState.value = PairState.Paired(deviceId)
    }

    fun clear() {
        prefs.edit().clear().apply()
        _pairState.value = PairState.Unpaired
    }

    private fun loadPairState(): PairState {
        val deviceId = prefs.getString(KEY_DEVICE_ID, null)
        val token = prefs.getString(KEY_ACCESS_TOKEN, null)
        return if (deviceId != null && token != null) PairState.Paired(deviceId) else PairState.Unpaired
    }

    private fun openPrefs(context: Context): SharedPreferences {
        val masterKey = MasterKey.Builder(context)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build()

        return EncryptedSharedPreferences.create(
            context,
            PREFS_NAME,
            masterKey,
            EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
            EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
        )
    }

    /** The file can't be decrypted, e.g. it was restored from a backup without its Keystore
     * key. Start over unpaired: re-pairing is recoverable, crashing on every launch isn't. */
    private fun resetPrefs(context: Context, cause: Exception): SharedPreferences {
        Log.w(TAG, "Token store unreadable, resetting to unpaired", cause)
        context.deleteSharedPreferences(PREFS_NAME)
        return openPrefs(context)
    }

    private companion object {
        const val TAG = "TokenStore"

        // Also excluded from backups by name - see res/xml/backup_rules.xml.
        const val PREFS_NAME = "verolic_secure_prefs"
        const val KEY_DEVICE_ID = "device_id"
        const val KEY_ACCESS_TOKEN = "access_token"
    }
}
