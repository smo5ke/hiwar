package com.hiwar.app

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.hiwar.app.security.OlmNetworkClient
import com.hiwar.app.security.Vault
import kotlinx.coroutines.*

/** Explicit, foreground-only developer preview; no production claim. */
@Composable internal fun OlmNetworkScreen(ar:Boolean,account:String,session:String,token:String,vault:Vault,pilotKey:String?=null,close:()->Unit) {
    fun tr(a:String,e:String)=if(ar)a else e
    var view by remember {mutableStateOf<OlmNetworkClient.View?>(null)}
    var username by remember {mutableStateOf("")}
    var expected by remember {mutableStateOf("")}
    var draft by remember {mutableStateOf("")}
    var found by remember {mutableStateOf(emptyList<String>())}
    var busy by remember {mutableStateOf(false)}
    var notice by remember {mutableStateOf("")}
    val scope=rememberCoroutineScope()
    fun run(action:(OlmNetworkClient)->OlmNetworkClient.View) {
        if(busy)return
        busy=true;notice=""
        scope.launch {
            try {
                view=withContext(Dispatchers.IO){action(OlmNetworkClient.open(BuildConfig.IDENTITY_ORIGIN,token,session,account,vault,pilotKey))}
                notice=tr("اكتملت العملية التجريبية.","Reference operation completed.")
            } catch(e:CancellationException){throw e} catch(_:Exception){notice=tr("تعذر إتمام العملية. تحقق من الخادم وهوية الجهاز أو أعد تحميل الحالة؛ لم يُستخدم تشفير بديل.","Operation failed. Check server and device identity or reload state; no fallback encryption was used.")}
            catch(_:LinkageError){notice=tr("المكتبة الأصلية غير متاحة.","Native library unavailable.")}
            finally {busy=false}
        }
    }
    BackHandler {if(!busy)close()}
    Column(Modifier.fillMaxSize().imePadding().verticalScroll(rememberScrollState()).padding(16.dp),verticalArrangement=Arrangement.spacedBy(10.dp)) {
        Text(tr("المحادثات الشبكية التجريبية","Network chat preview"),style=MaterialTheme.typography.headlineSmall)
        Text(tr("Olm v2 تجريبي • جهاز واحد وجهة اتصال واحدة • بيانات اختبارية فقط. لا تستخدم معلومات حساسة.","Experimental Olm v2 • one device/one contact • synthetic data only. Do not use sensitive information."),color=MaterialTheme.colorScheme.error)
        OutlinedButton(onClick={run{it.publish()}},enabled=!busy,modifier=Modifier.fillMaxWidth()){Text(tr("نشر الهوية ومفتاح المحادثة","Publish identity and prekey"))}
        OutlinedButton(onClick={run{it.current()}},enabled=!busy,modifier=Modifier.fillMaxWidth()){Text(tr("تحميل الحالة المحفوظة","Reload saved state"))}
        view?.let {v->
            Text(tr("بصمة المحادثة الخاصة بجهازك (قارنها مباشرة مع الطرف الآخر)","Your chat fingerprint (compare directly with your contact)"),style=MaterialTheme.typography.labelMedium)
            androidx.compose.foundation.text.selection.SelectionContainer {Text(v.fingerprint,style=MaterialTheme.typography.bodySmall)}
            if(v.peer==null) {
                OutlinedTextField(username,{username=it.take(32);found=emptyList()},label={Text(tr("اسم المستخدم","Username"))},enabled=!busy,singleLine=true,modifier=Modifier.fillMaxWidth())
                OutlinedButton(onClick={val name=username;busy=true;notice="";scope.launch {
                    try {found=withContext(Dispatchers.IO){OlmNetworkClient.open(BuildConfig.IDENTITY_ORIGIN,token,session,account,vault,pilotKey).lookup(name).map{it.device+"\n"+it.fingerprint()}};notice=tr("نتائج الدليل غير موثوقة حتى المقارنة المستقلة.","Directory results are untrusted until independently compared.")}
                    catch (e: CancellationException) { throw e }
                    catch (_: Exception) { notice = tr("تعذر البحث.", "Lookup failed.") }
                    finally { busy = false }
                }},enabled=!busy&&username.matches(Regex("[a-z][a-z0-9_]{2,31}"))){Text(tr("بحث","Search"))}
                found.forEach{Text(it,style=MaterialTheme.typography.bodySmall)}
                OutlinedTextField(expected,{expected=it.trim().lowercase().take(64)},label={Text(tr("بصمة حصلت عليها من الطرف الآخر مباشرة","Fingerprint obtained directly from peer"))},enabled=!busy,modifier=Modifier.fillMaxWidth())
                Button(onClick={val name=username;val fingerprint=expected;run{it.pin(name,fingerprint)}},enabled=!busy&&expected.matches(Regex("[0-9a-f]{64}"))&&username.matches(Regex("[a-z][a-z0-9_]{2,31}"))){Text(tr("تحقق وثبّت جهة الاتصال","Verify and pin contact"))}
            } else {
                Text("@${v.peer}",style=MaterialTheme.typography.titleLarge)
                Text(tr("الطرف الأول يرسل بعد نشر الطرفين للمفاتيح؛ الطرف الآخر يزامن ثم يرد.","After both publish keys, one side sends first; the other syncs then replies."),style=MaterialTheme.typography.bodySmall)
                OutlinedButton(onClick={run{it.sync()}},enabled=!busy){Text(tr("مزامنة الرسائل","Sync messages"))}
                v.history.forEach{msg->Card(Modifier.fillMaxWidth()){Text(msg,Modifier.padding(10.dp))}}
                if(v.pending) {
                    Text(tr("توجد رسالة محفوظة لم يؤكد الخادم قبولها.","A saved message is awaiting server acceptance."))
                    OutlinedButton(onClick={run{it.retry()}},enabled=!busy){Text(tr("إعادة محاولة الرسالة نفسها","Retry same message"))}
                }
                OutlinedTextField(draft,{if(it.toByteArray(Charsets.UTF_8).size<=4096)draft=it},label={Text(tr("رسالة اختبارية","Synthetic message"))},enabled=!busy&&!v.pending,minLines=1,maxLines=3,modifier=Modifier.fillMaxWidth())
                Button(onClick={val text=draft;draft="";run{it.send(text)}},enabled=!busy&&!v.pending&&draft.isNotBlank()&&v.history.size<100){Text(tr("إرسال مشفر تجريبي","Send encrypted test"))}
            }
        }
        if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
        if(notice.isNotEmpty())Text(notice)
        TextButton(onClick=close,enabled=!busy){Text(tr("رجوع","Back"))}
    }
}
