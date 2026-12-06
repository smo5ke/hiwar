package com.hiwar.core

import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.PBEKeySpec
import javax.crypto.spec.SecretKeySpec

/** Local key wrapping only; not a messaging protocol. Fixed version 1 format. */
object PinEnvelope {
    const val MAX_ATTEMPTS = 10
    const val ITERATIONS = 600_000
    const val SIZE = 1 + 16 + 12 + 32 + 16
    private val rng = SecureRandom()
    private val aad = "HIWAR/local-pin/v1".toByteArray(Charsets.UTF_8)
    fun validPin(pin: CharArray): Boolean = pin.size in 8..12 && pin.all { it in '0'..'9' }
    fun acceptableNewPin(pin: CharArray): Boolean = validPin(pin) && pin.toSet().size >= 3 &&
        !pin.asList().zipWithNext().all { (a,b) -> (a-'0'+1)%10 == b-'0' } &&
        !pin.asList().zipWithNext().all { (a,b) -> (a-'0'+9)%10 == b-'0' }
    fun canAttempt(used: Int) = used in 0 until MAX_ATTEMPTS
    fun randomKey() = ByteArray(32).also(rng::nextBytes)
    private fun derive(pin: CharArray, salt: ByteArray): ByteArray {
        require(validPin(pin))
        val spec = PBEKeySpec(pin, salt, ITERATIONS, 256)
        return try { SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).encoded }
        finally { spec.clearPassword() }
    }
    private fun crypt(mode: Int, pin: CharArray, salt: ByteArray, nonce: ByteArray, input: ByteArray): ByteArray {
        val key = derive(pin,salt)
        return try {
            Cipher.getInstance("AES/GCM/NoPadding").run {
                init(mode, SecretKeySpec(key,"AES"), GCMParameterSpec(128,nonce)); updateAAD(aad); doFinal(input)
            }
        } finally { key.fill(0) }
    }
    fun wrap(pin: CharArray, key: ByteArray): ByteArray {
        require(acceptableNewPin(pin) && key.size == 32)
        val salt=ByteArray(16).also(rng::nextBytes); val nonce=ByteArray(12).also(rng::nextBytes)
        return byteArrayOf(1) + salt + nonce + crypt(Cipher.ENCRYPT_MODE,pin,salt,nonce,key)
    }
    fun unwrap(pin: CharArray, envelope: ByteArray): ByteArray {
        require(envelope.size == SIZE && envelope[0] == 1.toByte())
        return crypt(Cipher.DECRYPT_MODE,pin,envelope.copyOfRange(1,17),envelope.copyOfRange(17,29),envelope.copyOfRange(29,SIZE))
    }
}
