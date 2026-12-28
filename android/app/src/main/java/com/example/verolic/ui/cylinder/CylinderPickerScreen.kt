package com.example.verolic.ui.cylinder

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.verolic.data.model.CylinderType
import com.example.verolic.data.model.MAX_TARE_KG
import com.example.verolic.di.LocalDeviceRepository
import com.example.verolic.di.viewModelFactory

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CylinderPickerScreen(
    onDone: () -> Unit,
    onUnpaired: () -> Unit,
    onBack: (() -> Unit)? = null
) {
    val deviceRepository = LocalDeviceRepository.current
    val viewModel: CylinderPickerViewModel =
        viewModel(factory = viewModelFactory { CylinderPickerViewModel(deviceRepository) })
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    LaunchedEffect(uiState) {
        when (uiState) {
            is CylinderPickerUiState.Saved -> onDone()
            is CylinderPickerUiState.Unpaired -> onUnpaired()
            else -> Unit
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Cylinder") },
                navigationIcon = {
                    onBack?.let { back -> TextButton(onClick = back) { Text("Back") } }
                }
            )
        }
    ) { padding ->
        when (val state = uiState) {
            is CylinderPickerUiState.Loading -> {
                Box(
                    modifier = Modifier.fillMaxSize().padding(padding),
                    contentAlignment = Alignment.Center
                ) { CircularProgressIndicator() }
            }

            is CylinderPickerUiState.Ready -> {
                Column(
                    modifier = Modifier.fillMaxSize().padding(padding).consumeWindowInsets(padding).imePadding()
                        .verticalScroll(rememberScrollState()).padding(24.dp)
                ) {
                    Text(
                        "How much gas does your cylinder hold when full?",
                        style = MaterialTheme.typography.titleMedium,
                        modifier = Modifier.padding(bottom = 8.dp)
                    )
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        CylinderType.entries.forEach { type ->
                            FilterChip(
                                selected = state.type == type,
                                enabled = !state.saving,
                                onClick = { viewModel.select(type) },
                                label = { Text(type.label, style = MaterialTheme.typography.titleMedium) }
                            )
                        }
                    }
                    Spacer(Modifier.height(24.dp))
                    val tareInvalid = state.tareInput.isNotBlank() && state.tareKg == null
                    OutlinedTextField(
                        value = state.tareInput,
                        onValueChange = viewModel::setTare,
                        label = { Text("Tare weight") },
                        suffix = { Text("kg") },
                        supportingText = {
                            Text(
                                if (tareInvalid) {
                                    "Enter a weight in kg, up to ${MAX_TARE_KG.toInt()}, e.g. 13.4"
                                } else {
                                    "The weight of the empty cylinder, usually stamped on it (T, TW or Tare)"
                                }
                            )
                        },
                        isError = tareInvalid,
                        enabled = !state.saving,
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(
                            keyboardType = KeyboardType.Decimal,
                            imeAction = ImeAction.Done
                        ),
                        modifier = Modifier.fillMaxWidth()
                    )
                    Spacer(Modifier.height(16.dp))
                    Button(
                        onClick = viewModel::save,
                        enabled = state.canSave,
                        modifier = Modifier.fillMaxWidth()
                    ) { Text("Save") }
                    if (state.saving) {
                        Spacer(Modifier.height(8.dp))
                        LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                    }
                    state.error?.let {
                        Spacer(Modifier.height(8.dp))
                        Text(it, color = MaterialTheme.colorScheme.error)
                    }
                }
            }

            else -> Unit // Saved/Unpaired - navigating away via LaunchedEffect above
        }
    }
}
