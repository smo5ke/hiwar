package com.hiwar.app

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.unit.dp
import com.google.zxing.BarcodeFormat
import com.google.zxing.qrcode.QRCodeWriter
import com.hiwar.app.security.DeviceSigningKey
import com.hiwar.core.DeviceIdentity
import com.hiwar.core.IdentityTransport
import kotlinx.coroutines.*
import org.json.JSONObject

/** First-device enrollment and read-only directory preview. Secondary approval API is not exposed here yet. */
@Composable internal fun DeviceScreen(ar:Boolean,account:String,session:String,token:String,vault:com.hiwar.app.security.Vault,pilotKey:String?=null,close:()->Unit) {
    fun tr(a:String,e:String)=if(ar)a else e
    var status by remember { mutableStateOf("") }
    var rows by remember { mutableStateOf(emptyList<String>()) }
    var code by remember { mutableStateOf("") }
    var contactCode by remember { mutableStateOf("") }
    var contactStatus by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    val scope=rememberCoroutineScope()
    fun run(enroll:Boolean) {
        if(busy)return
        busy=true;status="";code=""
        scope.launch {
            try {
                val result=withContext(Dispatchers.IO) {
                    val api=IdentityTransport(BuildConfig.IDENTITY_ORIGIN,pilotKey=pilotKey)
                    val signer=DeviceSigningKey(account)
                    fun call(method:String,path:String,body:JSONObject?=null):JSONObject {
                        val r=api.request(method,path,token,body?.toString());check(r.status==200);return JSONObject(r.body)
                    }
                    var devices=call("GET","/v1/crypto-devices").getJSONArray("devices")
                    val pub=if(enroll)signer.getOrCreate() else null
                    if(enroll && devices.length()==0 && pub!=null) {
                        val j=call("POST","/v1/crypto-devices/enroll-challenge",JSONObject().put("public_key",DeviceIdentity.encode(pub)))
                        val c=DeviceIdentity.Challenge(j.getString("purpose"),j.getString("id"),j.getString("account_id"),j.getString("session_id"),j.getString("target_id"),if(j.isNull("approver_id"))null else j.getString("approver_id"),j.getString("key_sha256"),j.getString("nonce"),j.getLong("expires_at"))
                        val sig=signer.signFirst(c,account,session,j.getString("transcript"),System.currentTimeMillis()/1000)
                        call("POST","/v1/crypto-devices/complete",JSONObject().put("challenge_id",c.id).put("candidate_signature",sig))
                        devices=call("GET","/v1/crypto-devices").getJSONArray("devices")
                    }
                    val items=mutableListOf<String>();var qr=""
                    for(i in 0 until devices.length()) {
                        val d=devices.getJSONObject(i);val der=DeviceIdentity.decode(d.getString("public_key"));val id=d.getString("id")
                        require(d.getString("account_id")==account && DeviceIdentity.fingerprint(der)==d.getString("fingerprint"))
                        items.add(id+"\n"+d.getString("fingerprint")+if(d.isNull("revoked_at")) "" else " [revoked]")
                        if(pub!=null && d.isNull("revoked_at") && pub.contentEquals(der))qr=DeviceIdentity.qrPayload(account,id,der)
                    }
                    items.toList() to qr
                }
                rows=result.first;code=result.second
                status=if(enroll && code.isEmpty())tr("الجهاز غير مسجل؛ يلزم تفويض جهاز سابق عبر API.","Device not enrolled; existing-device approval via API required.") else tr("تم تحديث السجل.","Registry refreshed.")
            } catch(e:CancellationException){throw e} catch(_:Exception){status=tr("تعذر إتمام العملية الآمنة.","Secure operation failed.")}
            finally{busy=false}
        }
    }
    fun verifyContact() {
        if(busy)return
        val submitted=contactCode.trim();contactStatus="";busy=true
        scope.launch {
            try {
                val parts=submitted.split(':');require(parts.size==4 && parts[0]=="HIWAR-VERIFY-V1")
                val contact=java.util.UUID.fromString(parts[1]).toString();val device=java.util.UUID.fromString(parts[2]).toString()
                require(parts[3].matches(Regex("[0-9a-f]{64}")))
                val der=withContext(Dispatchers.IO) {
                    val r=IdentityTransport(BuildConfig.IDENTITY_ORIGIN,pilotKey=pilotKey).request("GET","/v1/crypto-directory/$contact",token)
                    check(r.status==200);val ds=JSONObject(r.body).getJSONArray("devices")
                    (0 until ds.length()).map { ds.getJSONObject(it) }.singleOrNull { it.getString("id")==device && it.getString("account_id")==contact && it.isNull("revoked_at") }?.let { DeviceIdentity.decode(it.getString("public_key")) }
                }
                val pinned=vault.contactPin(account,contact,device)
                contactStatus=when {
                    der==null -> tr("تحذير: الجهاز غير موجود في الدليل أو ألغي.","Warning: device absent or revoked.")
                    pinned!=null && pinned!=DeviceIdentity.fingerprint(der) -> tr("تحذير: تغير المفتاح المثبت. لن يستبدل تلقائياً.","Warning: pinned key changed. It will not be replaced automatically.")
                    !DeviceIdentity.matchesContact(submitted,contact,device,der) -> tr("تحذير: الرمز لا يطابق المفتاح الحالي.","Warning: code does not match current key.")
                    vault.rememberContactPin(account,contact,device,DeviceIdentity.fingerprint(der)) -> tr("تطابق الرمز وحُفظت بصمة هذا الجهاز محلياً.","Code matched; this device fingerprint pinned locally.")
                    else -> tr("تحذير: تعارض بصمة محفوظة.","Warning: stored fingerprint conflict.")
                }
            } catch(e:CancellationException){throw e} catch(_:Exception){contactStatus=tr("تعذر التحقق. لا تعتبر الجهاز موثوقاً.","Verification failed. Do not trust this device.")}
            finally {busy=false}
        }
    }
    Column(verticalArrangement=Arrangement.spacedBy(12.dp)) {
        Text(tr("هوية الجهاز","Device identity"),style=MaterialTheme.typography.headlineSmall)
        Text(tr("مفاتيح توقيع فقط؛ لا تفعّل التشفير الطرفي. تسجيل الجهاز الأول تجريبي.","Signing keys only; no messaging E2EE. First-device enrollment is experimental."))
        OutlinedButton(onClick={run(false)},enabled=!busy){Text(tr("عرض الأجهزة","List devices"))}
        Button(onClick={run(true)},enabled=!busy){Text(tr("تسجيل الجهاز الأول / عرض رمزه","Enroll first device / show code"))}
        rows.forEach { Text(it,style=MaterialTheme.typography.bodySmall) }
        if(code.isNotEmpty()) {
            val matrix=remember(code){QRCodeWriter().encode(code,BarcodeFormat.QR_CODE,240,240)}
            Canvas(Modifier.size(240.dp)) {
                drawRect(Color.White);val x=size.width/matrix.width;val y=size.height/matrix.height
                for(r in 0 until matrix.height)for(c in 0 until matrix.width)if(matrix[c,r])drawRect(Color.Black,Offset(c*x,r*y),Size(x,y))
            }
            Text(code,style=MaterialTheme.typography.bodySmall)
            Text(tr("قارن الرمز مع الطرف الآخر عبر قناة مستقلة. لا يعني ظهوره أن الطرف الآخر موثوق.","Compare through an independent channel. Displaying this code does not verify a contact."))
        }
        HorizontalDivider()
        Text(tr("تحقق من جهة اتصال","Verify a contact"),style=MaterialTheme.typography.titleMedium)
        Text(tr("أدخل رمز QR النصي الذي حصلت عليه مباشرة من جهة الاتصال عبر قناة مستقلة، لا من الدليل نفسه.","Enter the text encoded in a QR received directly from the contact through an independent channel, not from the directory."),style=MaterialTheme.typography.bodySmall)
        OutlinedTextField(contactCode,{contactCode=it.take(160)},enabled=!busy,label={Text(tr("رمز جهة الاتصال","Contact code"))},modifier=Modifier.fillMaxWidth())
        OutlinedButton(onClick={verifyContact()},enabled=!busy && contactCode.isNotBlank()){Text(tr("قارن وثبّت البصمة","Compare and pin"))}
        if(contactStatus.isNotEmpty())Text(contactStatus)
        if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
        Text(status)
        TextButton(onClick=close,enabled=!busy){Text(tr("رجوع","Back"))}
    }
}
