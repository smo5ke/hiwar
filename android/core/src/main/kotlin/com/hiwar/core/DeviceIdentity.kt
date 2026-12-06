package com.hiwar.core

import java.security.MessageDigest
import java.security.Signature
import java.security.PrivateKey
import java.security.PublicKey
import java.util.Base64

/** Device signing only. No messaging encryption or account authentication. */
object DeviceIdentity {
    private val id = Regex("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
    private val hash = Regex("[0-9a-f]{64}")
    fun encode(data: ByteArray): String = Base64.getUrlEncoder().withoutPadding().encodeToString(data)
    fun decode(text: String): ByteArray {
        require(text.length in 1..2048 && text.matches(Regex("[A-Za-z0-9_-]+")))
        return Base64.getUrlDecoder().decode(text).also { require(encode(it)==text) }
    }
    fun fingerprint(spki: ByteArray): String = MessageDigest.getInstance("SHA-256").digest(spki).joinToString("") { "%02x".format(it.toInt() and 255) }
    data class Challenge(val purpose:String,val id:String,val accountId:String,val sessionId:String,val targetId:String,val approverId:String?,val keySha256:String,val nonce:String,val expiresAt:Long) {
        fun bytes():ByteArray {
            require(purpose in setOf("enroll","revoke") && listOf(id,accountId,sessionId,targetId).all { it.matches(DeviceIdentity.id) })
            require(approverId==null || approverId.matches(DeviceIdentity.id))
            require(purpose!="revoke" || approverId!=null)
            require(keySha256.matches(hash) && decode(nonce).size==32 && expiresAt>0)
            return (listOf("HIWAR-DEVICE-V1",purpose,id,accountId,sessionId,targetId,approverId?:"-",keySha256,nonce,expiresAt.toString()).joinToString("\n")+"\n").toByteArray(Charsets.US_ASCII)
        }
        fun validateFirst(account:String,session:String,publicKey:ByteArray,serverTranscript:String,now:Long) {
            require(purpose=="enroll" && approverId==null && accountId==account && sessionId==session)
            require(keySha256==fingerprint(publicKey) && expiresAt>now && expiresAt-now<=180)
            require(MessageDigest.isEqual(bytes(),decode(serverTranscript)))
        }
    }
    fun sign(privateKey: PrivateKey, data:ByteArray):ByteArray = Signature.getInstance("SHA256withECDSA").run { initSign(privateKey);update(data);sign() }
    fun verify(publicKey:PublicKey,data:ByteArray,signature:ByteArray):Boolean = try { Signature.getInstance("SHA256withECDSA").run { initVerify(publicKey);update(data);verify(signature) } } catch(_:java.security.GeneralSecurityException){false}
    fun qrPayload(account:String,device:String,spki:ByteArray):String {
        require(account.matches(id)&&device.matches(id));return "HIWAR-VERIFY-V1:$account:$device:${fingerprint(spki)}"
    }
    /** Compare a code obtained directly from the contact with independently retrieved public key. */
    fun matchesContact(code:String,account:String,device:String,spki:ByteArray):Boolean = try {
        MessageDigest.isEqual(qrPayload(account,device,spki).toByteArray(Charsets.US_ASCII),code.toByteArray(Charsets.UTF_8))
    } catch(_:IllegalArgumentException){false}
}
