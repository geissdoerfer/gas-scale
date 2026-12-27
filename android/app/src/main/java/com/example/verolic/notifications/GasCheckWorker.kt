package com.example.verolic.notifications

import android.content.Context
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.example.verolic.VerolicApplication
import com.example.verolic.data.model.ApiResult
import java.util.concurrent.TimeUnit

/**
 * Background status poll so alerts fire while the app isn't open. The alerts themselves
 * are raised inside DeviceRepository.getStatus() - this worker just triggers the fetch.
 */
class GasCheckWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val app = applicationContext as VerolicApplication
        val result = app.deviceRepository.getStatus()
        // Losing the pairing also cancels this worker, so say so or alerts just silently stop.
        // No suspension point in between, so that cancellation can't pre-empt the notification.
        if (result is ApiResult.Error && result.pairingLost) app.lowGasAlerter.notifyPairingLost()
        // Other errors are fine to drop: the next period tries again, and gas levels move slowly.
        return Result.success()
    }

    companion object {
        private const val WORK_NAME = "gas_check"
        // WorkManager's minimum period (PeriodicWorkRequest.MIN_PERIODIC_INTERVAL_MILLIS).
        // Android may still defer runs further in Doze / for rarely-used apps.
        private const val INTERVAL_MINUTES = 15L

        /** UPDATE rather than KEEP, so an interval change here also reaches already-scheduled work. */
        fun schedule(context: Context) {
            val request = PeriodicWorkRequestBuilder<GasCheckWorker>(INTERVAL_MINUTES, TimeUnit.MINUTES)
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .build()
            WorkManager.getInstance(context)
                .enqueueUniquePeriodicWork(WORK_NAME, ExistingPeriodicWorkPolicy.UPDATE, request)
        }

        fun cancel(context: Context) {
            WorkManager.getInstance(context).cancelUniqueWork(WORK_NAME)
        }
    }
}
