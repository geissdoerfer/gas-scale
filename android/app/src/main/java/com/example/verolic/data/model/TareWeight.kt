package com.example.verolic.data.model

import java.math.BigDecimal

/** Mirrors the upper bound of schemas.CylinderUpdateRequest.tare_kg in web-api. */
const val MAX_TARE_KG = 100.0

private val TARE = Regex("""\d{1,3}(?:[.,]\d{0,3})?""")

/** Parses a user-entered tare weight in kg, with either decimal separator. Null if it isn't
 * a number above 0 and up to [MAX_TARE_KG]. */
fun parseTareKg(input: String): Double? = input.trim()
    .takeIf(TARE::matches)
    ?.replace(',', '.')
    ?.toDoubleOrNull()
    ?.takeIf { it > 0 && it <= MAX_TARE_KG }

/** 14.0 -> "14", 13.4 -> "13.4". */
fun formatTareKg(tareKg: Double): String =
    BigDecimal(tareKg.toString()).stripTrailingZeros().toPlainString()
