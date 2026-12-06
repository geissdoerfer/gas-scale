package com.example.verolic.data.model

import android.net.Uri

/**
 * What's encoded in the QR code printed on a device's label (see web-api's POST
 * /devices/pair). Also what a manual-entry form produces directly.
 */
data class PairingPayload(val deviceId: String, val secret: String) {
    companion object {
        private const val SCHEME = "verolic"
        private const val HOST = "pair"

        /**
         * Accepts both formats in use: "<device_id>:<secret>", as printed on the labels by
         * labels/generate_labels.py, and "verolic://pair?device_id=...&secret=...", as
         * printed by server/register_device.py.
         */
        fun parse(raw: String): PairingPayload? {
            val trimmed = raw.trim()
            return if (trimmed.startsWith("$SCHEME://")) parseUri(trimmed) else parseColonSeparated(trimmed)
        }

        /** Split on the first ":" - secrets are alphanumeric, see generate_labels.py. */
        private fun parseColonSeparated(raw: String): PairingPayload? {
            val deviceId = raw.substringBefore(':', missingDelimiterValue = "").trim()
            val secret = raw.substringAfter(':', missingDelimiterValue = "").trim()
            if (deviceId.isEmpty() || secret.isEmpty()) return null
            return PairingPayload(deviceId, secret)
        }

        private fun parseUri(raw: String): PairingPayload? {
            val uri = runCatching { Uri.parse(raw) }.getOrNull() ?: return null
            if (uri.scheme != SCHEME || uri.host != HOST) return null
            val deviceId = uri.getQueryParameter("device_id")?.takeIf { it.isNotBlank() } ?: return null
            val secret = uri.getQueryParameter("secret")?.takeIf { it.isNotBlank() } ?: return null
            return PairingPayload(deviceId, secret)
        }
    }
}
