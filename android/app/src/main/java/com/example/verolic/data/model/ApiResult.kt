package com.example.verolic.data.model

/** Result of a repository call to the web-api. */
sealed interface ApiResult<out T> {
    data class Success<T>(val data: T) : ApiResult<T>
    /** [pairingLost]: the server rejected our token, so this call cleared the pairing. */
    data class Error(val message: String, val pairingLost: Boolean = false) : ApiResult<Nothing>
}
