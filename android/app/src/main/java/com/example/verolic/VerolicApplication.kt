package com.example.verolic

import android.app.Application
import com.example.verolic.data.local.AlertSettingsStore
import com.example.verolic.data.local.PairState
import com.example.verolic.data.local.TokenStore
import com.example.verolic.data.network.NetworkModule
import com.example.verolic.data.repository.DeviceRepository
import com.example.verolic.notifications.GasCheckWorker
import com.example.verolic.notifications.LowGasAlerter
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.launch

/** Hand-rolled service locator - hosts the app-wide singletons across Activity recreation
 * (rotation etc). A real DI framework would be overkill at this size. */
class VerolicApplication : Application() {

    lateinit var deviceRepository: DeviceRepository
        private set
    lateinit var alertSettingsStore: AlertSettingsStore
        private set

    private val appScope = MainScope()

    override fun onCreate() {
        super.onCreate()
        val tokenStore = TokenStore(this)
        val apiService = NetworkModule.createApiService(tokenStore)
        alertSettingsStore = AlertSettingsStore(this)
        val lowGasAlerter = LowGasAlerter(this, alertSettingsStore).apply { createChannel() }
        deviceRepository = DeviceRepository(apiService, tokenStore, lowGasAlerter)

        // Background checks only make sense while paired with alerts on.
        appScope.launch {
            combine(tokenStore.pairState, alertSettingsStore.settings) { pair, settings ->
                pair is PairState.Paired && settings.enabled
            }.distinctUntilChanged().collect { shouldRun ->
                if (shouldRun) GasCheckWorker.schedule(this@VerolicApplication)
                else GasCheckWorker.cancel(this@VerolicApplication)
            }
        }
    }
}
