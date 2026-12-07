package com.hiwar.core
import java.io.File
import java.security.KeyPairGenerator
import java.security.spec.ECGenParameterSpec
fun main(args:Array<String>) {
    var count=0
    fun test(name:String,ok:Boolean){check(ok){name};count++;println("PASS $name")}
    val (a,b,c,d)=(1..4).map { "00000000-0000-4000-8000-00000000000$it" }
    val k=DeviceIdentity.encode(ByteArray(32){(it+1).toByte()});val k2=DeviceIdentity.encode(ByteArray(32){(it+33).toByte()});val ct=DeviceIdentity.encode(ByteArray(16){it.toByte()})
    val v=File(args.single()).readLines();val w=OlmReferenceWire
    val e=OlmReferenceWire.Envelope(b,d,c,0,ct)
    test("Python command vector",DeviceIdentity.encode(w.command(a,b,c,1800000000,"claim",mapOf("recipient_device_id" to d,"claim_id" to c)))==v[0])
    test("Python identity vector",DeviceIdentity.encode(w.identity(b,k))==v[1]);test("Python prekey vector",DeviceIdentity.encode(w.prekey(b,k,k2))==v[2]);test("Python envelope vector",DeviceIdentity.encode(e.bytes())==v[3])
    val kp=KeyPairGenerator.getInstance("EC").apply{initialize(ECGenParameterSpec("secp256r1"))}.generateKeyPair()
    fun sign(data:ByteArray)=DeviceIdentity.encode(DeviceIdentity.sign(kp.private,data))
    val bundle=OlmReferenceWire.Bundle(a,b,DeviceIdentity.encode(kp.public.encoded),k,sign(w.identity(b,k)));val fp=bundle.fingerprint()
    test("trusted bundle",bundle.verify(fp));test("reject unknown fingerprint",!bundle.verify("0".repeat(64)));test("reject substituted curve",!bundle.copy(curve=k2).verify(fp))
    test("signed prekey",bundle.verifyPrekey(fp,k2,sign(w.prekey(b,k,k2))));test("reject altered prekey proof",!bundle.verifyPrekey(fp,k2,sign(w.identity(b,k))))
    val sig=sign(e.bytes());test("signed envelope",e.verify(bundle,fp,d,sig));test("reject wrong recipient",!e.verify(bundle,fp,c,sig));test("reject tampered message ID",!e.copy(messageId=a).verify(bundle,fp,d,sig))
    test("reject old transport by default",runCatching{IdentityTransport("https://localhost").request("POST","/v1/olm-reference/command","A".repeat(43),"{}")}.exceptionOrNull() is IllegalArgumentException)
    test("reject invalid wire values",runCatching{w.command(a,b,c,0,"sync",mapOf("unsafe" to "\n"))}.isFailure)
    println("$count checks passed; no native Olm operations performed")
}
