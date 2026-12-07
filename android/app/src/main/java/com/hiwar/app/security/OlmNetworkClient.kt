package com.hiwar.app.security

import com.hiwar.core.DeviceIdentity
import com.hiwar.core.IdentityTransport
import com.hiwar.core.OlmReferenceWire as Wire
import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID
import java.util.Base64

/** Opt-in reference client: one verified peer device per local account/device/origin. Synthetic data only. */
internal class OlmNetworkClient private constructor(
    private val api:IdentityTransport, private val token:String, private val session:String,
    private val account:String, private val device:String, private val signer:DeviceSigningKey, private val store:OlmVaultStore
) {
    data class View(val fingerprint:String,val peer:String?,val history:List<String>,val pending:Boolean)
    companion object {
        fun open(origin:String,token:String,session:String,account:String,vault:Vault,pilotKey:String?=null):OlmNetworkClient {
            check(NativeRatchetLab.available)
            val generation=vault.olmGeneration()
            val api=IdentityTransport(origin,true,pilotKey); val signer=DeviceSigningKey(account); val pub=signer.getOrCreate()
            val r=api.request("GET","/v1/crypto-devices",token);check(r.status==200)
            val rows=JSONObject(r.body).getJSONArray("devices")
            val device=(0 until rows.length()).map{rows.getJSONObject(it)}.single {
                it.getString("account_id")==account && it.isNull("revoked_at") && DeviceIdentity.decode(it.getString("public_key")).contentEquals(pub)
            }.getString("id")
            return OlmNetworkClient(api,token,session,account,device,signer,vault.olmStore(account,device,origin,generation))
        }
        private fun uid()=UUID.randomUUID().toString()
        private fun bundle(j:JSONObject):Wire.Bundle {
            require(j.getString("provider")==Wire.PROVIDER)
            return Wire.Bundle(j.getString("account_id"),j.getString("device_id"),j.getString("signing_key"),j.getString("curve"),j.getString("proof"))
        }
        private fun decode(s:String,max:Int):ByteArray {
            require(s.length<=((max+2)/3)*4 && s.matches(Regex("[A-Za-z0-9_-]+")))
            return Base64.getUrlDecoder().decode(s).also {require(it.size in 1..max && DeviceIdentity.encode(it)==s)}
        }
    }
    private fun sign(data:ByteArray)=DeviceIdentity.encode(signer.signOlm(data))
    private fun command(action:String,body:Map<String,Any> = emptyMap()):JSONObject {
        api.awaitReady()
        val json=Wire.signedRequest(session,device,uid(),System.currentTimeMillis()/1000,action,body,signer::signOlm)
        val r=api.request("POST","/v1/olm-reference/command",token,json)
        check(r.status==200) {"Reference operation refused"};return JSONObject(r.body)
    }
    private fun state():OlmVaultStore.Snapshot=store.load() ?: run {
        val native=NativeOlmEndpoint.call(JSONObject().put("op","init"))
        store.commit(null,JSONObject().put("native",native.getJSONObject("state")).put("curve",curve(native)).put("has_session",false).put("history",JSONArray()))
    }
    private fun curve(r:JSONObject)=DeviceIdentity.encode(NativeOlmEndpoint.bytes(r.getJSONArray("curve"),32))
    private fun native(s:OlmVaultStore.Snapshot,op:String,configure:(JSONObject)->Unit={}):JSONObject = NativeOlmEndpoint.call(JSONObject().put("op",op).put("state",s.data.getJSONObject("native")).also(configure))
    private fun update(s:OlmVaultStore.Snapshot,n:JSONObject):JSONObject {
        check(curve(n)==s.data.getString("curve"))
        return JSONObject(s.data.toString()).put("native",n.getJSONObject("state")).put("has_session",n.getBoolean("has_session"))
    }
    fun publish():View {
        var s=state(); val c=s.data.getString("curve"); val proof=sign(Wire.identity(device,c))
        check(command("publish",mapOf("curve" to c,"proof" to proof)).getBoolean("published"))
        if(!s.data.getBoolean("has_session")) {
            val n=native(s,"prepare");s=store.commit(s,update(s,n)) // private prekey durable before publication
            if(!n.isNull("prekey")) {
                val k=DeviceIdentity.encode(NativeOlmEndpoint.bytes(n.getJSONArray("prekey"),32))
                check(command("prekey",mapOf("public_key" to k,"proof" to sign(Wire.prekey(device,c,k)))).getBoolean("published"))
                s=store.commit(s,update(s,native(s,"mark")))
            }
        }
        return view(s)
    }
    private fun ownFingerprint(s:OlmVaultStore.Snapshot):String {
        val c=s.data.getString("curve");return Wire.Bundle(account,device,DeviceIdentity.encode(signer.getOrCreate()),c,sign(Wire.identity(device,c))).fingerprint()
    }
    private fun view(s:OlmVaultStore.Snapshot):View {
        val h=s.data.getJSONArray("history")
        return View(ownFingerprint(s),s.data.optString("peer_name").ifEmpty{null},(0 until h.length()).map{ i->val m=h.getJSONObject(i);(if(m.getBoolean("out")) "↑ " else "↓ ")+m.getString("text")},s.data.has("pending"))
    }
    fun current()=view(state())
    fun lookup(username:String):List<Wire.Bundle> {
        require(username.matches(Regex("[a-z][a-z0-9_]{2,31}")))
        val list=command("lookup",mapOf("username" to username)).getJSONArray("devices");require(list.length()<=8)
        return (0 until list.length()).map{bundle(list.getJSONObject(it))}.filter{it.device!=device}
    }
    fun pin(username:String,expected:String):View {
        require(expected.matches(Regex("[0-9a-f]{64}")))
        val p=lookup(username).single {it.verify(expected)};val s=state()
        if(s.data.has("peer")) { check(s.data.getString("peer_pin")==expected && s.data.getJSONObject("peer").getString("device_id")==p.device);return view(s) }
        val data=JSONObject(s.data.toString()).put("peer_name",username).put("peer_pin",expected).put("peer",JSONObject().put("account_id",p.account).put("device_id",p.device).put("signing_key",p.signing).put("curve",p.curve).put("proof",p.proof).put("provider",Wire.PROVIDER))
        return view(store.commit(s,data))
    }
    private fun peer(s:OlmVaultStore.Snapshot):Wire.Bundle {
        val expected=s.data.getString("peer_pin");val pinned=bundle(s.data.getJSONObject("peer"))
        // Never trust a changed/absent/revoked device, even for an existing session.
        return lookup(s.data.getString("peer_name")).single {it.device==pinned.device && it.account==pinned.account && it.verify(expected)}
    }
    private fun pendingBody(j:JSONObject):Map<String,Any> = mapOf("recipient_device_id" to j.getString("recipient_device_id"),"message_id" to j.getString("message_id"),"kind" to j.getInt("kind"),"ciphertext" to j.getString("ciphertext"),"provider" to j.getString("provider"),"envelope_signature" to j.getString("envelope_signature"))
    fun retry():View {
        val s=state(); if(!s.data.has("pending"))return view(s)
        val p=peer(s);val body=pendingBody(s.data.getJSONObject("pending"));check(body["recipient_device_id"]==p.device)
        val r=command("send",body);check(r.getString("message_id")==body["message_id"] && r.getString("status") in setOf("queued","acked"))
        val data=JSONObject(s.data.toString());data.remove("pending");return view(store.commit(s,data))
    }
    fun send(text:String):View {
        val bytes=text.toByteArray(Charsets.UTF_8);require(bytes.size in 1..4096)
        try {
            var s=state();check(!s.data.has("pending"));val p=peer(s);check(s.data.getJSONArray("history").length()<100)
            var key:String?=null
            if(!s.data.getBoolean("has_session")) {
                // Keep the claim id durable across lost HTTP replies or process restart.
                if(!s.data.has("claim_id")) s=store.commit(s,JSONObject(s.data.toString()).put("claim_id",uid()))
                val claim=command("claim",mapOf("recipient_device_id" to p.device,"claim_id" to s.data.getString("claim_id")))
                val b=bundle(claim.getJSONObject("bundle"));check(b.device==p.device && b.account==p.account)
                key=claim.getString("public_key");check(b.verifyPrekey(s.data.getString("peer_pin"),key,claim.getString("proof")))
            }
            val n=native(s,"send"){j->j.put("peer",NativeOlmEndpoint.array(decode(p.curve,32))).put("prekey",key?.let{NativeOlmEndpoint.array(decode(it,32))}?:JSONObject.NULL).put("text",NativeOlmEndpoint.array(bytes))}
            val env=Wire.Envelope(device,p.device,uid(),n.getInt("kind"),DeviceIdentity.encode(NativeOlmEndpoint.bytes(n.getJSONArray("ciphertext"),8192)))
            val data=update(s,n);data.remove("claim_id");data.put("pending",JSONObject(env.body()+("envelope_signature" to sign(env.bytes()))))
            data.getJSONArray("history").put(JSONObject().put("id",env.messageId).put("out",true).put("text",text))
            store.commit(s,data) // ratchet + exact signed outbox + text before any send
            return retry()
        } finally {bytes.fill(0)}
    }
    fun sync():View {
        var s=state();val p=peer(s);val expected=s.data.getString("peer_pin")
        val list=command("sync").getJSONArray("messages");require(list.length()<=50)
        for(i in 0 until list.length()) {
            val j=list.getJSONObject(i);if(j.getString("sender_device_id")!=p.device)continue
            require(j.getString("provider")==Wire.PROVIDER)
            val env=Wire.Envelope(p.device,j.getString("recipient_device_id"),j.getString("message_id"),j.getInt("kind"),j.getString("ciphertext"))
            val sig=j.getString("envelope_signature");check(env.verify(p,expected,device,sig))
            val digest=DeviceIdentity.fingerprint(env.bytes()+sig.toByteArray(Charsets.US_ASCII));val h=s.data.getJSONArray("history")
            val prior=(0 until h.length()).map{h.getJSONObject(it)}.firstOrNull{!it.getBoolean("out") && it.getString("id")==env.messageId}
            if(prior!=null) check(prior.getString("digest")==digest)
            else {
                check(h.length()<100)
                val n=native(s,"receive"){it.put("peer",NativeOlmEndpoint.array(decode(p.curve,32))).put("kind",env.kind).put("ciphertext",NativeOlmEndpoint.array(decode(env.ciphertext,8192)))}
                val data=update(s,n);val bytes=NativeOlmEndpoint.bytes(n.getJSONArray("text"),4096)
                try {data.getJSONArray("history").put(JSONObject().put("id",env.messageId).put("out",false).put("text",String(bytes,Charsets.UTF_8)).put("digest",digest))} finally{bytes.fill(0)}
                s=store.commit(s,data) // persist decryption and dedup record before ACK
            }
            check(command("ack",mapOf("delivery_id" to j.getString("delivery_id"))).getString("status")=="acked")
        }
        return view(s)
    }
}
