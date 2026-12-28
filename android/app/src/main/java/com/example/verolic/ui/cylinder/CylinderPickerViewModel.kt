package com.example.verolic.ui.cylinder

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.verolic.data.local.PairState
import com.example.verolic.data.model.ApiResult
import com.example.verolic.data.model.CylinderType
import com.example.verolic.data.model.formatTareKg
import com.example.verolic.data.model.parseTareKg
import com.example.verolic.data.repository.DeviceRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface CylinderPickerUiState {
    data object Loading : CylinderPickerUiState
    data class Ready(
        val type: CylinderType? = null,
        val tareInput: String = "",
        val saving: Boolean = false,
        val error: String? = null
    ) : CylinderPickerUiState {
        val tareKg: Double? get() = parseTareKg(tareInput)
        val canSave: Boolean get() = type != null && tareKg != null && !saving
    }
    data object Saved : CylinderPickerUiState
    data object Unpaired : CylinderPickerUiState
}

class CylinderPickerViewModel(private val deviceRepository: DeviceRepository) : ViewModel() {

    private val _uiState = MutableStateFlow<CylinderPickerUiState>(CylinderPickerUiState.Loading)
    val uiState: StateFlow<CylinderPickerUiState> = _uiState.asStateFlow()

    private var savedTareInput = ""

    init {
        viewModelScope.launch {
            when (val result = deviceRepository.getStatus()) {
                is ApiResult.Success -> {
                    savedTareInput = result.data.tareKg?.let(::formatTareKg).orEmpty()
                    _uiState.value = CylinderPickerUiState.Ready(result.data.cylinderType, savedTareInput)
                }
                is ApiResult.Error -> {
                    // Not fatal for onboarding - the picker still works with nothing
                    // pre-selected even if the current-value lookup failed, unless the
                    // failure was because the device got unpaired (see DeviceRepository).
                    _uiState.value = if (deviceRepository.pairState.value is PairState.Unpaired) {
                        CylinderPickerUiState.Unpaired
                    } else {
                        CylinderPickerUiState.Ready()
                    }
                }
            }
        }
    }

    fun select(type: CylinderType) {
        updateReady {
            // A different size is a different cylinder, so the saved tare no longer applies.
            // Anything the user has typed since does.
            val tareIsOld = type != it.type && it.tareInput == savedTareInput
            it.copy(type = type, tareInput = if (tareIsOld) "" else it.tareInput, error = null)
        }
    }

    fun setTare(input: String) = updateReady { it.copy(tareInput = input, error = null) }

    private fun updateReady(change: (CylinderPickerUiState.Ready) -> CylinderPickerUiState.Ready) {
        val current = _uiState.value as? CylinderPickerUiState.Ready ?: return
        if (!current.saving) _uiState.value = change(current)
    }

    fun save() {
        val current = _uiState.value as? CylinderPickerUiState.Ready ?: return
        if (current.saving) return
        val type = current.type ?: return
        val tareKg = current.tareKg ?: return
        _uiState.value = current.copy(saving = true, error = null)
        viewModelScope.launch {
            when (val result = deviceRepository.setCylinder(type, tareKg)) {
                is ApiResult.Success -> _uiState.value = CylinderPickerUiState.Saved
                is ApiResult.Error -> {
                    _uiState.value = if (deviceRepository.pairState.value is PairState.Unpaired) {
                        CylinderPickerUiState.Unpaired
                    } else {
                        current.copy(saving = false, error = result.message)
                    }
                }
            }
        }
    }
}
