package com.hiwar.core

import java.security.AlgorithmParameters
import java.security.interfaces.ECPublicKey
import java.security.spec.ECGenParameterSpec
import java.security.spec.ECParameterSpec
import java.security.KeyFactory
import java.security.MessageDigest
import java.security.PublicKey
import java.security.spec.X509EncodedKeySpec
import java.util.Base64

/** Wire format for the disabled-by-default reference relay. Not a cryptographic provider. */
object OlmReferenceWire {
    const val PROVIDER = "hiwar-olm-v2-reference"
    private val id = Regex("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
    private val safe = Regex("[A-Za-z0-9_-]+")
    private fun uuid(s:String):String = s.also { require(it.matches(id)) }
    private fun raw(s:String,min:Int,max:Int):ByteArray {
        require(s.length <= ((max+2)/3)*4 && s.matches(safe))
        return Base64.getUrlDecoder().decode(s).also { require(it.size in min..max && DeviceIdentity.encode(it)==s) }
    }
    private fun curve(s:String):String = s.also { require(raw(it,32,32).any { b -> b.toInt()!=0 }) }
    // This protocol only admits ASCII identifiers, base64url, and integers. Reject arbitrary JSON strings.
    private fun json(v:Any):String = when(v) {
        is String -> { require(v.matches(safe)); "\"$v\"" }
        is Int -> v.toString()
        is Long -> v.toString()
        is Map<*,*> -> v.entries.map { (k,value) -> require(k is String && value!=null); k to value }
            .sortedBy { it.first }.joinToString(",","{","}") { (k,value) -> json(k)+":"+json(value) }
        else -> error("Unsupported reference wire value")
    }
    private fun canonical(domain:String, values:Map<String,Any>):ByteArray = (domain+"\n"+json(values)).toByteArray(Charsets.US_ASCII)
    fun identity(device:String,curve:String) = canonical("HIWAR-2.1.4-IDENTITY",mapOf("device_id" to uuid(device),"curve" to curve(curve),"provider" to PROVIDER))
    fun prekey(device:String,curve:String,key:String) = canonical("HIWAR-2.1.4-PREKEY",mapOf("device_id" to uuid(device),"curve" to curve(curve),"public_key" to curve(key),"provider" to PROVIDER))
    fun command(session:String,device:String,nonce:String,stamp:Long,action:String,body:Map<String,Any>):ByteArray {
        require(stamp in 0..9007199254740991L && action in setOf("publish","prekey","lookup","claim","send","sync","ack","status"))
        return canonical("HIWAR-2.1.4-COMMAND",mapOf("session_id" to uuid(session),"device_id" to uuid(device),"nonce" to uuid(nonce),"timestamp" to stamp,"action" to action,"body" to body))
    }
    fun signedRequest(session:String,device:String,nonce:String,stamp:Long,action:String,body:Map<String,Any>,sign:(ByteArray)->ByteArray):String {
        val bytes=command(session,device,nonce,stamp,action,body)
        val sig=DeviceIdentity.encode(sign(bytes));raw(sig,1,80)
        return json(mapOf("device_id" to device,"nonce" to nonce,"timestamp" to stamp,"action" to action,"body" to body,"signature" to sig))
    }
    data class Bundle(val account:String,val device:String,val signing:String,val curve:String,val proof:String) {
        fun publicKey():PublicKey = KeyFactory.getInstance("EC").generatePublic(X509EncodedKeySpec(raw(signing,1,128))).also { val ec=it as ECPublicKey; val expected=AlgorithmParameters.getInstance("EC").apply { init(ECGenParameterSpec("secp256r1")) }.getParameterSpec(ECParameterSpec::class.java); require(ec.params.curve==expected.curve && ec.params.generator==expected.generator && ec.params.order==expected.order && ec.params.cofactor==expected.cofactor && it.encoded.contentEquals(raw(signing,1,128))) }
        fun fingerprint():String = DeviceIdentity.fingerprint(canonical("HIWAR-2.1.4-CONTACT",mapOf("account_id" to uuid(account),"device_id" to uuid(device),"signing_key" to signing,"curve" to curve(curve),"provider" to PROVIDER)))
        /** The expected fingerprint must arrive through an independent trusted channel, not from this server. */
        fun verify(expectedFingerprint:String):Boolean = try {
            expectedFingerprint.matches(Regex("[0-9a-f]{64}")) && MessageDigest.isEqual(fingerprint().toByteArray(Charsets.US_ASCII),expectedFingerprint.toByteArray(Charsets.US_ASCII)) && DeviceIdentity.verify(publicKey(),identity(device,curve),raw(proof,1,80))
        } catch(_:Exception){false}
        fun verifyPrekey(expectedFingerprint:String,key:String,signature:String):Boolean = try {
            verify(expectedFingerprint) && key!=curve && DeviceIdentity.verify(publicKey(),prekey(device,curve,key),raw(signature,1,80))
        } catch(_:Exception){false}
    }
    data class Envelope(val sender:String,val recipient:String,val messageId:String,val kind:Int,val ciphertext:String) {
        fun body():Map<String,Any> {
            require(kind in 0..1);raw(ciphertext,16,8192)
            return mapOf("recipient_device_id" to uuid(recipient),"message_id" to uuid(messageId),"kind" to kind,"ciphertext" to ciphertext,"provider" to PROVIDER)
        }
        fun bytes()=canonical("HIWAR-2.1.4-ENVELOPE",body()+("sender_device_id" to uuid(sender)))
        fun verify(peer:Bundle,expectedFingerprint:String,ownDevice:String,signature:String):Boolean = try {
            sender==peer.device && recipient==ownDevice && peer.verify(expectedFingerprint) && DeviceIdentity.verify(peer.publicKey(),bytes(),raw(signature,1,80))
        } catch(_:Exception){false}
    }
}
