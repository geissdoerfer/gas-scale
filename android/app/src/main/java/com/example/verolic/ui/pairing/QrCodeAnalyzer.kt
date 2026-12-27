package com.example.verolic.ui.pairing

import android.annotation.SuppressLint
import androidx.camera.core.ExperimentalGetImage
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import com.google.mlkit.vision.barcode.BarcodeScanning
import com.google.mlkit.vision.common.InputImage

/**
 * Feeds camera frames to ML Kit's on-device barcode scanner and reports decoded values.
 * Frames are skipped while [isActive] is false, so a code held in view doesn't fire the
 * callback repeatedly while a pairing request is in flight.
 */
class QrCodeAnalyzer(
    private val isActive: () -> Boolean,
    private val onQrCodeDetected: (String) -> Unit
) : ImageAnalysis.Analyzer {

    private val scanner = BarcodeScanning.getClient()

    @SuppressLint("UnsafeOptInUsageError")
    @ExperimentalGetImage
    override fun analyze(imageProxy: ImageProxy) {
        val mediaImage = imageProxy.image
        if (!isActive() || mediaImage == null) {
            imageProxy.close()
            return
        }

        val image = InputImage.fromMediaImage(mediaImage, imageProxy.imageInfo.rotationDegrees)
        scanner.process(image)
            .addOnSuccessListener { barcodes ->
                if (isActive()) {
                    barcodes.firstNotNullOfOrNull { it.rawValue }?.let(onQrCodeDetected)
                }
            }
            .addOnCompleteListener {
                imageProxy.close()
            }
    }
}
