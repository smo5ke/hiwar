package com.hiwar.app.security

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyInfo
import android.security.keystore.KeyProperties
import android.security.keystore.StrongBoxUnavailableException
import com.hiwar.core.DeviceIdentity
import java.security.KeyFactory
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.PrivateKey
import java.security.spec.ECGenParameterSpec
import java.util.UUID

/** Account-specific non-exportable signing key. Existing keys are never silently replaced. */
class DeviceSigningKey(accountId:String) {
    private val alias="hiwar.device.sign.v1."+UUID.fromString(accountId).toString()
    private val store=KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
    @Synchronized fun getOrCreate():ByteArray {
        if(!store.containsAlias(alias)) {
            fun generate(strong:Boolean) {
                val spec=KeyGenParameterSpec.Builder(alias,KeyProperties.PURPOSE_SIGN)
                    .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
                    .setDigests(KeyProperties.DIGEST_SHA256).setIsStrongBoxBacked(strong).build()
                KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC,"AndroidKeyStore").apply { initialize(spec);generateKeyPair() }
            }
            try { generate(true) } catch(_:StrongBoxUnavailableException) { generate(false) }
        }
        checkedKey()
        return store.getCertificate(alias)?.publicKey?.encoded ?: error("Missing certificate")
    }
    private fun checkedKey():PrivateKey {
        val k=store.getKey(alias,null) as? PrivateKey ?: error("Missing device key")
        val info=KeyFactory.getInstance(k.algorithm,"AndroidKeyStore").getKeySpec(k,KeyInfo::class.java)
        check(info.securityLevel in setOf(KeyProperties.SECURITY_LEVEL_TRUSTED_ENVIRONMENT,KeyProperties.SECURITY_LEVEL_STRONGBOX)) { "Hardware signing key required" }
        return k
    }
    internal fun signOlm(data:ByteArray):ByteArray {
        require(data.size in 1..16384)
        val domain=String(data.copyOfRange(0,data.indexOf(10.toByte()).also {require(it in 1..64)}),Charsets.US_ASCII)
        require(domain in setOf("HIWAR-2.1.4-IDENTITY","HIWAR-2.1.4-PREKEY","HIWAR-2.1.4-COMMAND","HIWAR-2.1.4-ENVELOPE"))
        return DeviceIdentity.sign(checkedKey(),data)
    }
    fun signFirst(c:DeviceIdentity.Challenge,account:String,session:String,serverTranscript:String,now:Long):String {
        val publicKey=store.getCertificate(alias)?.publicKey?.encoded ?: error("Missing device key")
        c.validateFirst(account,session,publicKey,serverTranscript,now)
        return DeviceIdentity.encode(DeviceIdentity.sign(checkedKey(),c.bytes()))
    }
}
