package com.hiwar.app

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.hiwar.core.IdentityTransport
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.util.UUID

/** Separate account preview. Credentials and bearer tokens never persist to the local demo vault. */
@Composable internal fun AccountScreen(ar:Boolean, vault:com.hiwar.app.security.Vault, close:()->Unit) {
    fun tr(a:String,e:String)=if(ar) a else e
    var user by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var pilotKey by remember { mutableStateOf("") }
    var registering by remember { mutableStateOf(false) }
    var token by remember { mutableStateOf<String?>(null) }
    var accountId by remember { mutableStateOf("") }
    var sessionId by remember { mutableStateOf("") }
    var olmOpen by remember { mutableStateOf(false) }
    var devicesOpen by remember { mutableStateOf(false) }
    var account by remember { mutableStateOf("") }
    var sessionList by remember { mutableStateOf(emptyList<Pair<String,Boolean>>()) }
    var busy by remember { mutableStateOf(false) }
    var notice by remember { mutableStateOf("") }
    val origin=BuildConfig.IDENTITY_ORIGIN
    val hostedPilot=BuildConfig.INTERNET_PILOT_ENABLED && (origin.endsWith(".code.run") || origin.endsWith(".onrender.com"))
    val scope=rememberCoroutineScope()
    fun clear(){token=null;account="";accountId="";sessionId="";devicesOpen=false;olmOpen=false;sessionList=emptyList();password="";pilotKey=""}
    fun perform(method:String,path:String,json:String?=null) {
        if(busy || origin.isEmpty()) return
        busy=true;notice=""
        val auth=token
        val invitation=if(hostedPilot) pilotKey else null
        scope.launch {
            try {
                val reply=withContext(Dispatchers.IO){IdentityTransport(origin,pilotKey=invitation).let { api -> api.awaitReady(); api.request(method,path,auth,json) }}
                when {
                    reply.status==401 -> {clear();notice=tr("بيانات الدخول غير صحيحة أو انتهت الجلسة.","Invalid credentials or expired session.")}
                    reply.status==403 && hostedPilot -> notice=tr("رمز الاختبار غير مقبول. تحقق من الرمز.","Pilot access denied. Check invitation code.")
                    reply.status==429 -> notice=tr("تعذر إتمام الطلب. أعد المحاولة لاحقاً.","Request limited. Try later.")
                    reply.status==409 -> notice=tr("اسم المستخدم غير متاح.","Username unavailable.")
                    reply.status !in 200..299 -> notice=tr("لم ينجح الطلب.","Request failed.")
                    path.endsWith("/register") || path.endsWith("/login") -> {
                        val body=JSONObject(reply.body)
                        val newToken=body.getString("access_token")
                        require(newToken.matches(Regex("[A-Za-z0-9_-]{43}")))
                        accountId=UUID.fromString(body.getString("account_id")).toString(); sessionId=UUID.fromString(body.getString("session_id")).toString()
                        account=body.getString("username");token=newToken
                        notice=tr("تم إنشاء جلسة حساب فقط.","Account session established only.")
                    }
                    path=="/v1/auth/sessions" -> {
                        val rows=JSONObject(reply.body).getJSONArray("sessions")
                        require(rows.length()<=10)
                        sessionList=(0 until rows.length()).map { i -> rows.getJSONObject(i).let { row -> UUID.fromString(row.getString("id")).toString() to row.getBoolean("current") } }
                    }
                    path.endsWith("/logout") || path.endsWith("/logout-all") -> {clear();notice=tr("تم إنهاء الجلسة.","Session ended.")}
                    method=="DELETE" -> {sessionList=emptyList();notice=tr("تم إلغاء الجلسة. حدّث القائمة.","Session revoked. Refresh list.")}
                }
            } catch(e:CancellationException){throw e}
            catch(_:Exception){notice=tr("تعذر الاتصال الآمن. تحقق من الخادم وأعد المحاولة يدوياً بعد استيقاظه.","Secure connection failed. Check the server and retry manually after wake-up.")}
            finally {busy=false}
        }
    }
    if(olmOpen && token!=null) {
        OlmNetworkScreen(ar,accountId,sessionId,requireNotNull(token),vault,if(hostedPilot)pilotKey else null){olmOpen=false}
        return
    }
    BackHandler { if(!busy) {if(devicesOpen)devicesOpen=false else {clear();close()}} }
    Column(Modifier.fillMaxSize().imePadding().verticalScroll(rememberScrollState()).padding(24.dp),verticalArrangement=Arrangement.spacedBy(14.dp)) {
        Text(tr("الحساب والهوية","Account & identity"),style=MaterialTheme.typography.headlineMedium)
        Text(tr("اختبار الحسابات وهوية الأجهزة. استخدم بيانات تجريبية فقط.","Account and device identity testing. Synthetic data only."),style=MaterialTheme.typography.bodySmall)
        if(BuildConfig.INTERNET_PILOT_ENABLED) {
            Text(if(hostedPilot) tr("اختبار سحابي بدعوة خاصة • بيانات اختبارية فقط. قد يستغرق بدء الاتصال دقيقة.","Cloud invite-only pilot • synthetic data only. Initial connection may take a minute.") else tr("اختبار خاص عبر الإنترنت • اتصل بشبكة Tailscale الخاصة أولاً. استخدم بيانات اختبارية فقط.","Private internet pilot • connect to the private Tailscale network first. Synthetic data only."),color=MaterialTheme.colorScheme.error)
            Text(origin,style=MaterialTheme.typography.bodySmall)
        }
        if(origin.isEmpty()) Text(tr("لم يتم إعداد خادم HTTPS في هذه النسخة.","No HTTPS identity server configured in this build."),color=MaterialTheme.colorScheme.error)
        if(token==null) {
            if(hostedPilot) OutlinedTextField(pilotKey,{pilotKey=it.take(64)},label={Text(tr("رمز دعوة الاختبار (64 خانة)","Pilot invitation (64 characters)"))},singleLine=true,enabled=!busy,visualTransformation=PasswordVisualTransformation(),keyboardOptions=KeyboardOptions(keyboardType=KeyboardType.Password),modifier=Modifier.fillMaxWidth())
            OutlinedTextField(user,{user=it.take(32)},label={Text(tr("اسم المستخدم","Username"))},singleLine=true,enabled=!busy,modifier=Modifier.fillMaxWidth())
            OutlinedTextField(password,{if(it.length<=256) password=it},label={Text(tr("كلمة المرور (15 حرفاً فأكثر)","Password (15+ characters)"))},singleLine=true,enabled=!busy,visualTransformation=PasswordVisualTransformation(),keyboardOptions=KeyboardOptions(keyboardType=KeyboardType.Password),modifier=Modifier.fillMaxWidth())
            Button(onClick={val payload=JSONObject().put("username",user).put("password",password).toString();password="";perform("POST",if(registering) "/v1/auth/register" else "/v1/auth/login",payload)},enabled=!busy&&origin.isNotEmpty()&&(!hostedPilot||pilotKey.matches(Regex("[0-9a-f]{64}")))&&user.matches(Regex("[a-z][a-z0-9_]{2,31}"))&&password.codePointCount(0,password.length) in 15..128,modifier=Modifier.fillMaxWidth()){Text(if(registering) tr("إنشاء حساب","Create account") else tr("تسجيل الدخول","Sign in"))}
            TextButton(onClick={registering=!registering;password=""},enabled=!busy){Text(if(registering) tr("لدي حساب","I have an account") else tr("إنشاء حساب جديد","Create new account"))}
        } else if(devicesOpen) {
            DeviceScreen(ar,accountId,sessionId,requireNotNull(token),vault,if(hostedPilot)pilotKey else null){devicesOpen=false}
        } else {
            Text("@$account",style=MaterialTheme.typography.titleLarge)
            Text(tr("جلسة مؤقتة في الذاكرة؛ قفل التطبيق يمحو الرمز المحلي ولا يضمن إلغاءه على الخادم.","Temporary in-memory session; app lock drops the local token but does not guarantee server revocation."),style=MaterialTheme.typography.bodySmall)
            if(BuildConfig.OLM_REFERENCE_ENABLED) OutlinedButton(onClick={olmOpen=true},enabled=!busy,modifier=Modifier.fillMaxWidth()){Text(tr("المحادثات الشبكية التجريبية","Network chat preview"))}
            OutlinedButton(onClick={devicesOpen=true},enabled=!busy,modifier=Modifier.fillMaxWidth()){Text(tr("هوية الأجهزة","Device identity"))}
            OutlinedButton(onClick={perform("GET","/v1/auth/sessions")},enabled=!busy,modifier=Modifier.fillMaxWidth()){Text(tr("عرض / تحديث الجلسات","List / refresh sessions"))}
            sessionList.forEach { (id,current) ->
                Card(Modifier.fillMaxWidth()){Column(Modifier.padding(12.dp)){Text(id.take(8));if(current) Text(tr("الجلسة الحالية","Current session")) else TextButton(onClick={perform("DELETE","/v1/auth/sessions/$id")},enabled=!busy){Text(tr("إلغاء الجلسة","Revoke session"))}}}
            }
            OutlinedButton(onClick={perform("POST","/v1/auth/logout")},enabled=!busy,modifier=Modifier.fillMaxWidth()){Text(tr("تسجيل الخروج","Sign out"))}
            OutlinedButton(onClick={perform("POST","/v1/auth/logout-all")},enabled=!busy,modifier=Modifier.fillMaxWidth()){Text(tr("إنهاء جميع الجلسات","Sign out all sessions"))}
        }
        if(busy) LinearProgressIndicator(Modifier.fillMaxWidth())
        if(notice.isNotEmpty()) Text(notice,style=MaterialTheme.typography.bodyMedium)
        TextButton(onClick={clear();close()},enabled=!busy){Text(tr("رجوع للمعاينة المحلية","Return to local preview"))}
    }
}
