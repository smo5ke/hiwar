package com.hiwar.app

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.hiwar.app.security.NativeRatchetLab
import com.hiwar.app.security.Vault
import com.hiwar.core.RatchetLabController

/** Fixed synthetic content only; both participants are simulated locally. No user messages. */
@Composable internal fun RatchetLabPanel(ar:Boolean,vault:Vault) {
    fun tr(a:String,e:String)=if(ar)a else e
    var status by remember { mutableStateOf("") }
    var confirm by remember { mutableStateOf(false) }
    val available=remember { BuildConfig.DEBUG && NativeRatchetLab.available }
    Card(Modifier.fillMaxWidth()) { Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(10.dp)) {
        Text(tr("مختبر Double Ratchet","Double Ratchet lab"),style=MaterialTheme.typography.titleMedium)
        Text(tr("طرفان تجريبيان على جهاز واحد. لا إرسال عبر الشبكة ولا بيانات حقيقية.","Two synthetic endpoints on one device. No network or real data."),style=MaterialTheme.typography.bodySmall)
        Text(if(available) tr("المكتبة الأصلية محملة؛ لم يعتمد التشفير للإنتاج.","Native library loaded; not production approved.") else tr("المكتبة الأصلية غير متاحة؛ الاختبار معطل.","Native library unavailable; lab disabled."))
        OutlinedButton(enabled=available && vault.isOpen,onClick={
            status=try {
                val n=RatchetLabController(vault.ratchetLabStore(),NativeRatchetLab).advance()
                tr("نجحت الجولة المحلية وحُفظت الجلسة: $n","Local round succeeded and session saved: $n")
            } catch(_:Exception){tr("فشل الاختبار؛ لا توجد آلية تشفير بديلة.","Lab failed; no fallback encryption.")}
            catch(_:LinkageError){tr("تعذر تحميل المحرك الأصلي.","Native engine unavailable.")}
        }) { Text(tr("تشغيل جولة محلية / استئناف الجلسة","Run local round / resume session")) }
        TextButton(onClick={confirm=true},enabled=vault.isOpen){Text(tr("حذف جلسة المختبر","Delete lab session"))}
        if(status.isNotEmpty())Text(status)
    } }
    if(confirm) AlertDialog(onDismissRequest={confirm=false},title={Text(tr("حذف جلسة الاختبار؟","Delete test session?"))},text={Text(tr("سيُحذف سجل جلسة المختبر المحلي، دون تغيير المحادثات الأخرى.","The local lab session record will be deleted; other conversations are unchanged."))},confirmButton={TextButton(onClick={confirm=false;status=try{vault.clearRatchetLab();tr("حُذف سجل المختبر.","Lab record deleted.")}catch(_:Exception){tr("تعذر الحذف.","Deletion failed.")}}){Text(tr("حذف","Delete"))}},dismissButton={TextButton(onClick={confirm=false}){Text(tr("إلغاء","Cancel"))}})
}
