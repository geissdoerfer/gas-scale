package com.example.verolic.data.repository

import android.util.Log
import com.example.verolic.data.local.PairState
import com.example.verolic.data.local.TokenStore
import com.example.verolic.data.model.ApiResult
import com.example.verolic.data.model.CylinderType
import com.example.verolic.data.model.DeviceHealth
import com.example.verolic.data.model.DeviceStatus
import com.example.verolic.data.model.PairingPayload
import com.example.verolic.data.model.parseServerTimestamp
import com.example.verolic.data.network.ApiService
import com.example.verolic.data.network.dto.CylinderUpdateRequestDto
import com.example.verolic.data.network.dto.DevicePairRequestDto
import com.example.verolic.data.network.dto.DeviceStatusResponseDto
import com.example.verolic.data.network.dto.ErrorResponseDto
import com.example.verolic.notifications.LowGasAlerter
import kotlinx.coroutines.flow.StateFlow
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import retrofit2.HttpException
import java.io.IOException

class DeviceRepository(
    private val apiService: ApiService,
    private val tokenStore: TokenStore,
    private val lowGasAlerter: LowGasAlerter
) {
    val pairState: StateFlow<PairState> = tokenStore.pairState

    suspend fun pair(payload: PairingPayload): ApiResult<Unit> = safeCall {
        val response = apiService.pairDevice(DevicePairRequestDto(payload.deviceId, payload.secret))
        tokenStore.save(response.deviceId, response.accessToken)
        lowGasAlerter.onPaired()
    }

    suspend fun setCylinder(type: CylinderType, tareKg: Double): ApiResult<DeviceStatus> = statusCall {
        apiService.setCylinder(CylinderUpdateRequestDto(type.apiValue, tareKg))
    }

    suspend fun getStatus(): ApiResult<DeviceStatus> = statusCall { apiService.getStatus() }

    /** Purely local: clears the stored token. See android/app_plan.md §3.3 for why no
     * server call is needed - the pairing secret is static and reusable. */
    fun unpair() {
        tokenStore.clear()
        lowGasAlerter.reset()
    }

    private suspend fun statusCall(block: suspend () -> DeviceStatusResponseDto): ApiResult<DeviceStatus> {
        val token = tokenStore.accessToken
        return safeCall {
            block().toDomain().also {
                // Unpaired while this was in flight: don't alert for a device we've dropped.
                if (tokenStore.accessToken == token) lowGasAlerter.onStatus(it)
            }
        }
    }

    private suspend fun <T> safeCall(block: suspend () -> T): ApiResult<T> {
        val token = tokenStore.accessToken
        return try {
            ApiResult.Success(block())
        } catch (e: HttpException) {
            // No refresh flow for a device token - if it's rejected, treat as unpaired. Not if
            // the token changed meanwhile, or if there was none (a wrong secret in pair()).
            val pairingLost = e.code() == 401 && token != null && tokenStore.accessToken == token
            if (pairingLost) unpair()
            ApiResult.Error(extractErrorMessage(e), pairingLost)
        } catch (e: IOException) {
            Log.w(TAG, "Request failed", e)
            ApiResult.Error("Couldn't reach the server. Check your connection and try again.")
        } catch (e: SerializationException) {
            Log.w(TAG, "Unexpected response body", e)
            ApiResult.Error("The server sent an unexpected response. Try again later.")
        }
    }

    private fun extractErrorMessage(e: HttpException): String {
        val body = e.response()?.errorBody()?.string()
        val detail = body?.let {
            runCatching { errorJson.decodeFromString(ErrorResponseDto.serializer(), it).detail }.getOrNull()
        }
        return detail ?: when (e.code()) {
            401 -> "Invalid device ID or pairing secret"
            404 -> "Device not found"
            else -> "Something went wrong (${e.code()})"
        }
    }

    private companion object {
        const val TAG = "DeviceRepository"
        val errorJson = Json { ignoreUnknownKeys = true }
    }
}

private fun DeviceStatusResponseDto.toDomain(): DeviceStatus = DeviceStatus(
    cylinderType = CylinderType.fromApiValue(cylinderType),
    tareKg = tareKg,
    percentageRemaining = percentageRemaining,
    batteryPercentage = batteryPercentage,
    batteryVoltage = batteryVoltage,
    lastUpdatedMillis = parseServerTimestamp(lastUpdated),
    health = when (status) {
        "ok" -> DeviceHealth.OK
        "low_battery" -> DeviceHealth.LOW_BATTERY
        "not_configured" -> DeviceHealth.NOT_CONFIGURED
        "no_data" -> DeviceHealth.NO_DATA
        else -> DeviceHealth.UNKNOWN
    }
)
