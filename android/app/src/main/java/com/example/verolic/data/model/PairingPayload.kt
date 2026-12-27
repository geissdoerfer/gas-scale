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

        // What generate_labels.py prints. Deliberately strict: anything that parses here is
        // sent to our server, and Wi-Fi codes ("WIFI:S:...;P:...") contain colons too.
        private val DEVICE_ID = Regex("[A-Za-z0-9._-]{1,50}")
        private val SECRET = Regex("[A-Za-z0-9]{16,64}")

        /** Split on the first ":" - secrets are alphanumeric, see generate_labels.py. */
        private fun parseColonSeparated(raw: String): PairingPayload? {
            val deviceId = raw.substringBefore(':', missingDelimiterValue = "").trim()
            val secret = raw.substringAfter(':', missingDelimiterValue = "").trim()
            if (!DEVICE_ID.matches(deviceId) || !SECRET.matches(secret)) return null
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
