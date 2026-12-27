package com.example.verolic.ui.pairing

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.verolic.data.model.ApiResult
import com.example.verolic.data.model.PairingPayload
import com.example.verolic.data.repository.DeviceRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface PairingUiState {
    data object Idle : PairingUiState
    data object Pairing : PairingUiState
    /** [pairingFailed]: an actual attempt was rejected, as opposed to an unrecognized QR code. */
    data class Error(val message: String, val pairingFailed: Boolean) : PairingUiState
    data object Success : PairingUiState
}

class PairingViewModel(private val deviceRepository: DeviceRepository) : ViewModel() {

    private val _uiState = MutableStateFlow<PairingUiState>(PairingUiState.Idle)
    val uiState: StateFlow<PairingUiState> = _uiState.asStateFlow()

    /**
     * Whether scanned codes should be acted on. After a failed attempt this stays false until
     * [reset], or a label held in view would be retried in a loop. Read straight from the state
     * per frame, not via recomposition, which can miss a Pairing state that fails instantly.
     */
    val acceptsScans: Boolean
        get() = when (val state = _uiState.value) {
            is PairingUiState.Idle -> true
            is PairingUiState.Error -> !state.pairingFailed
            is PairingUiState.Pairing, is PairingUiState.Success -> false
        }

    /** Dismisses an error, which lets scanning continue. */
    fun reset() {
        if (_uiState.value is PairingUiState.Error) _uiState.value = PairingUiState.Idle
    }

    /** For a scanned code that isn't a pairing payload. Scanning continues. */
    fun onUnrecognizedQrCode() {
        if (!acceptsScans) return
        _uiState.value = PairingUiState.Error("That QR code isn't a Verolic device label.", pairingFailed = false)
    }

    fun pair(payload: PairingPayload) {
        if (_uiState.value is PairingUiState.Pairing) return
        _uiState.value = PairingUiState.Pairing
        viewModelScope.launch {
            _uiState.value = when (val result = deviceRepository.pair(payload)) {
                is ApiResult.Success -> PairingUiState.Success
                is ApiResult.Error -> PairingUiState.Error(result.message, pairingFailed = true)
            }
        }
    }
}
