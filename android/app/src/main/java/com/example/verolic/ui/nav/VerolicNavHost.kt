package com.example.verolic.ui.nav

import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.navigation.NavController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.example.verolic.data.local.PairState
import com.example.verolic.data.repository.DeviceRepository
import com.example.verolic.ui.alerts.LowGasAlertScreen
import com.example.verolic.ui.cylinder.CylinderPickerScreen
import com.example.verolic.ui.main.MainScreen
import com.example.verolic.ui.pairing.PairingScreen

@Composable
fun VerolicNavHost(deviceRepository: DeviceRepository) {
    val navController = rememberNavController()

    // Read once, at cold start, rather than observed reactively: NavHost rebuilds its graph
    // (resetting the back stack) whenever this argument changes across recomposition, which
    // raced with PairingScreen's own explicit navigate() call the moment pairState flipped
    // mid-pair() - see PairState/DeviceRepository. All state transitions after this initial
    // read are driven by explicit navigate() calls from onPaired/onUnpaired callbacks below.
    val startDestination = remember {
        if (deviceRepository.pairState.value is PairState.Paired) Routes.MAIN else Routes.PAIRING
    }

    NavHost(navController = navController, startDestination = startDestination) {
        composable(Routes.PAIRING) {
            PairingScreen(
                onPaired = {
                    navController.navigate(Routes.CYLINDER_PICKER) {
                        popUpTo(Routes.PAIRING) { inclusive = true }
                    }
                }
            )
        }
        composable(Routes.CYLINDER_PICKER) {
            // This screen is reached two ways: right after pairing (no MAIN on the back
            // stack yet), or from MAIN's "change cylinder type" menu (MAIN already there).
            // Remembered, as the answer changes once this screen is popped but still animating out.
            val cameFromMain = remember {
                navController.previousBackStackEntry?.destination?.route == Routes.MAIN
            }

            CylinderPickerScreen(
                onDone = {
                    if (cameFromMain) {
                        navController.closeScreen(Routes.CYLINDER_PICKER)
                    } else {
                        navController.navigate(Routes.MAIN) {
                            popUpTo(Routes.CYLINDER_PICKER) { inclusive = true }
                        }
                    }
                },
                onUnpaired = { navController.navigateToPairingFresh() },
                onBack = if (cameFromMain) ({ navController.closeScreen(Routes.CYLINDER_PICKER) }) else null
            )
        }
        composable(Routes.MAIN) {
            MainScreen(
                onChangeCylinderType = { navController.navigate(Routes.CYLINDER_PICKER) },
                onLowGasAlert = { navController.navigate(Routes.LOW_GAS_ALERT) },
                onUnpaired = { navController.navigateToPairingFresh() }
            )
        }
        composable(Routes.LOW_GAS_ALERT) {
            LowGasAlertScreen(onBack = { navController.closeScreen(Routes.LOW_GAS_ALERT) })
        }
    }
}

/** Unlike a bare popBackStack(), a second tap while [route] animates out is a no-op rather
 * than popping the screen underneath as well. */
private fun NavController.closeScreen(route: String) {
    popBackStack(route, inclusive = true)
}

private fun NavController.navigateToPairingFresh() {
    navigate(Routes.PAIRING) {
        popUpTo(0) { inclusive = true }
    }
}
