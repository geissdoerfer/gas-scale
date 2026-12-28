package com.example.verolic.data.model

/** Gas capacity. Mirrors schemas.CylinderType in web-api - keep the apiValue set in sync with the server. */
enum class CylinderType(val apiValue: String, val label: String) {
    KG_3("3kg", "3 kg"),
    KG_5("5kg", "5 kg"),
    KG_6("6kg", "6 kg"),
    KG_7_5("7.5kg", "7.5 kg"),
    KG_12_5("12.5kg", "12.5 kg"),
    KG_50("50kg", "50 kg"),
    KG_60("60kg", "60 kg");

    companion object {
        fun fromApiValue(value: String?): CylinderType? = entries.find { it.apiValue == value }
    }
}
