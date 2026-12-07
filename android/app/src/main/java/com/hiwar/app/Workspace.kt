package com.hiwar.app

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.window.SecureFlagPolicy
import com.hiwar.core.*

private enum class Tab { CHATS, CONTACTS, CALLS, SPACES }
private enum class Filter { ALL, PEOPLE, GROUPS, SAVED }
private enum class Sheet { GROUP, CHANNEL, CALL, VIDEO, MEDIA }

/** All synthetic UI samples are separate from authenticated network messaging. */
@Composable internal fun Workspace(s:DemoState,vm:HiwarViewModel,openAccount:()->Unit) {
    var tab by remember { mutableStateOf(Tab.CHATS) }
    var filter by remember { mutableStateOf(Filter.ALL) }
    var query by remember { mutableStateOf("") }
    var sheet by remember { mutableStateOf<Sheet?>(null) }
    BackHandler(tab!=Tab.CHATS) {tab=Tab.CHATS;query=""}
    sheet?.let { kind ->
        when(kind) {
            Sheet.GROUP, Sheet.CHANNEL -> SpaceDraft(s,kind==Sheet.CHANNEL){sheet=null}
            Sheet.CALL, Sheet.VIDEO -> CallPreview(s,kind==Sheet.VIDEO){sheet=null}
            Sheet.MEDIA -> AttachmentPreview(s){sheet=null}
        }
    }
    Column(Modifier.fillMaxSize()) {
        LazyColumn(Modifier.weight(1f).fillMaxWidth(),contentPadding=PaddingValues(16.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
            item {
                Text(when(tab){Tab.CHATS->s.tr("المحادثات","Chats");Tab.CONTACTS->s.tr("جهات الاتصال","Contacts");Tab.CALLS->s.tr("المكالمات","Calls");Tab.SPACES->s.tr("المجموعات والقنوات","Groups & channels")},style=MaterialTheme.typography.headlineSmall,fontWeight=FontWeight.Bold)
                Text(s.tr("معاينة محلية • لا يتم إرسال بيانات حقيقية","Local preview • no real data is sent"),style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
            }
            when(tab) {
                Tab.CHATS -> {
                    item {
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp),verticalAlignment=Alignment.CenterVertically){
                            OutlinedTextField(query,{query=it.take(100)},leadingIcon={Icon(Icons.Default.Search,null)},placeholder={Text(s.tr("بحث في المحادثات","Search chats"))},singleLine=true,modifier=Modifier.weight(1f),shape=RoundedCornerShape(18.dp))
                            FilledIconButton(onClick={tab=Tab.CONTACTS;query=""}){Icon(Icons.Default.Add,s.tr("محادثة جديدة","New chat"))}
                        }
                    }
                    item { LazyRow(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(6.dp)){
                        items(listOf(Filter.ALL to s.tr("الكل","All"),Filter.PEOPLE to s.tr("أفراد","People"),Filter.GROUPS to s.tr("مجموعات","Groups"),Filter.SAVED to s.tr("محفوظات","Saved"))){(id,label)->
                            FilterChip(selected=filter==id,onClick={filter=id},label={Text(label,maxLines=1)})
                        }
                    } }
                    val rows=s.search(query).filter { c->when(filter){Filter.ALL->true;Filter.PEOPLE->c.id==1||c.id==3;Filter.GROUPS->c.id==2;Filter.SAVED->c.id==4} }
                    if(rows.isEmpty())item{Text(s.tr("لا توجد نتائج","No matches"),color=MaterialTheme.colorScheme.onSurfaceVariant)}
                    items(rows,key={it.id}){chat->ChatPreviewRow(s,chat){vm.update{it.openChat(chat.id)}}}
                    item{OutlinedButton(onClick=openAccount,modifier=Modifier.fillMaxWidth()){Text(s.tr("الحساب والمحادثات الشبكية التجريبية","Account & network chat preview"))}}
                }
                Tab.CONTACTS -> {
                    item {OutlinedTextField(query,{query=it.take(100)},leadingIcon={Icon(Icons.Default.Search,null)},label={Text(s.tr("البحث عن جهة اتصال محلية","Find sample contact"))},singleLine=true,modifier=Modifier.fillMaxWidth())}
                    val contacts=s.search(query).filter{it.id==1||it.id==3}
                    if(contacts.isEmpty())item{Text(s.tr("لا توجد جهات اتصال مطابقة","No matching contacts"))}
                    items(contacts,key={it.id}){chat->ChatPreviewRow(s,chat){vm.update{it.openChat(chat.id)}}}
                    item { FeatureCard(s.tr("البحث عن مستخدم على الخادم","Find a server user"),s.tr("متاح فقط من مسار الحساب الشبكي التجريبي.","Available only through the experimental account flow."),s.tr("فتح الحساب","Open account"),openAccount) }
                }
                Tab.CALLS -> {
                    item { FeatureCard(s.tr("مكالمة صوتية","Voice call"),s.tr("معاينة شاشة المكالمة؛ لا يتم تشغيل الميكروفون أو الاتصال.","Call screen preview; no microphone or network call."),s.tr("عرض المعاينة","Open preview")){sheet=Sheet.CALL} }
                    item { FeatureCard(s.tr("مكالمة فيديو","Video call"),s.tr("معاينة واجهة الفيديو؛ لا يتم تشغيل الكاميرا.","Video interface preview; no camera access."),s.tr("عرض المعاينة","Open preview")){sheet=Sheet.VIDEO} }
                    item { Text(s.tr("سجل المكالمات الحقيقي غير متاح بعد.","Real call history is not available yet."),color=MaterialTheme.colorScheme.onSurfaceVariant) }
                }
                Tab.SPACES -> {
                    item { FeatureCard(s.tr("مجموعة جديدة","New group"),s.tr("تصميم شاشة إنشاء مجموعة خاصة وإضافة وصف.","Preview private group setup and description."),s.tr("معاينة الإنشاء","Preview creation")){sheet=Sheet.GROUP} }
                    item { FeatureCard(s.tr("قناة جديدة","New channel"),s.tr("تصميم شاشة إعداد قناة؛ النشر والاشتراك غير مفعّلين.","Channel setup; publishing and subscriptions are disabled."),s.tr("معاينة الإنشاء","Preview creation")){sheet=Sheet.CHANNEL} }
                    item {ChatPreviewRow(s,sampleChats.first{it.id==2}){vm.update{it.openChat(2)}}}
                    item {ChatPreviewRow(s,sampleChats.first{it.id==4}){vm.update{it.openChat(4)}}}
                    item {FeatureCard(s.tr("الوسائط والمرفقات","Media & files"),s.tr("معاينة أنواع الملفات دون الوصول إلى ملفات هاتفك.","Preview file types without accessing your device files."),s.tr("عرض الخيارات","View options")){sheet=Sheet.MEDIA}}
                }
            }
        }
        NavigationBar(windowInsets=WindowInsets(0,0,0,0)) {
            listOf(Tab.CHATS to s.tr("محادثات","Chats"),Tab.CONTACTS to s.tr("جهات","Contacts"),Tab.CALLS to s.tr("مكالمات","Calls"),Tab.SPACES to s.tr("مساحات","Spaces")).forEach{(id,label)->
                NavigationBarItem(selected=tab==id,onClick={tab=id;query=""},icon={Icon(when(id){Tab.CHATS->Icons.Default.Email;Tab.CONTACTS->Icons.Default.Person;Tab.CALLS->Icons.Default.Call;Tab.SPACES->Icons.Default.Menu},null)},label={Text(label,maxLines=1)})
            }
        }
    }
}
@Composable private fun ChatPreviewRow(s:DemoState,chat:Chat,onClick:()->Unit){
    Surface(shape=RoundedCornerShape(16.dp),color=MaterialTheme.colorScheme.surface,modifier=Modifier.fillMaxWidth().clickable(onClick=onClick)){
        Row(Modifier.padding(14.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
            Box(Modifier.size(48.dp).background(MaterialTheme.colorScheme.secondaryContainer,CircleShape),contentAlignment=Alignment.Center){Text(chat.initials,fontWeight=FontWeight.Bold,color=MaterialTheme.colorScheme.onSecondaryContainer)}
            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(5.dp)){
                Text(s.chatName(chat),style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.SemiBold,maxLines=1,overflow=TextOverflow.Ellipsis)
                Text(s.drafts[chat.id]?.lastOrNull()?.text?:s.sample(chat),style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant,maxLines=1,overflow=TextOverflow.Ellipsis)
            }
            Text(s.tr("محلي","Local"),style=MaterialTheme.typography.labelSmall,color=MaterialTheme.colorScheme.primary)
        }
    }
}
@Composable private fun FeatureCard(title:String,description:String,action:String,onClick:()->Unit){
    Card(Modifier.fillMaxWidth()) { Column(Modifier.padding(18.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
        Text(title,style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold)
        Text(description,style=MaterialTheme.typography.bodySmall)
        OutlinedButton(onClick=onClick,modifier=Modifier.fillMaxWidth()){Text(action)}
    } }
}
@Composable private fun SpaceDraft(s:DemoState,channel:Boolean,close:()->Unit){
    var name by remember{mutableStateOf("")};var description by remember{mutableStateOf("")}
    AlertDialog(properties=DialogProperties(securePolicy=SecureFlagPolicy.SecureOn),onDismissRequest=close,title={Text(if(channel)s.tr("إعداد قناة","Channel setup") else s.tr("إعداد مجموعة","Group setup"))},text={
        Column(Modifier.verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(10.dp)){
            Text(s.tr("مسودة تصميم مؤقتة. لن تُنشأ مساحة أو تُحفظ بيانات على الخادم.","Temporary design draft. No space is created and nothing is stored on the server."),style=MaterialTheme.typography.bodySmall)
            OutlinedTextField(name,{name=it.take(60)},label={Text(s.tr("الاسم","Name"))},singleLine=true,modifier=Modifier.fillMaxWidth())
            OutlinedTextField(description,{description=it.take(240)},label={Text(s.tr("الوصف","Description"))},minLines=2,maxLines=3,modifier=Modifier.fillMaxWidth())
            Text(s.tr("إدارة الأعضاء والصلاحيات والتشفير: غير مفعلة.","Membership, permissions and encryption: not enabled."),style=MaterialTheme.typography.labelMedium)
        }
    },confirmButton={TextButton(onClick=close){Text(s.tr("إغلاق المعاينة","Close preview"))}})
}
@Composable private fun CallPreview(s:DemoState,video:Boolean,close:()->Unit){
    AlertDialog(properties=DialogProperties(securePolicy=SecureFlagPolicy.SecureOn),onDismissRequest=close,title={Text(if(video)s.tr("مكالمة فيديو","Video call") else s.tr("مكالمة صوتية","Voice call"))},text={
        Column(Modifier.fillMaxWidth(),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(16.dp)){
            Box(Modifier.size(88.dp).background(MaterialTheme.colorScheme.secondaryContainer,CircleShape),contentAlignment=Alignment.Center){Icon(Icons.Default.Person,null,Modifier.size(44.dp))}
            Text(s.tr("أحمد — مثال","Ahmed — sample"),style=MaterialTheme.typography.titleLarge)
            Text(s.tr("معاينة فقط • غير متصل","Preview only • not connected"),color=MaterialTheme.colorScheme.onSurfaceVariant)
            Row(horizontalArrangement=Arrangement.spacedBy(12.dp)){
                OutlinedButton(onClick={},enabled=false){Text(s.tr("الميكروفون","Mic"))}
                if(video) OutlinedButton(onClick={},enabled=false){Text(s.tr("الكاميرا","Camera"))}
            }
        }
    },confirmButton={Button(onClick=close){Text(s.tr("إغلاق المعاينة","Close preview"))}})
}
@Composable internal fun AttachmentPreview(s:DemoState,close:()->Unit){
    AlertDialog(properties=DialogProperties(securePolicy=SecureFlagPolicy.SecureOn),onDismissRequest=close,title={Text(s.tr("إضافة مرفق","Add attachment"))},text={
        Column(Modifier.fillMaxWidth(),verticalArrangement=Arrangement.spacedBy(8.dp)){
            Text(s.tr("تصميم قائمة المرفقات فقط. لم يُفعّل تشفير الملفات أو رفعها.","Attachment menu preview only. File encryption and upload are not enabled."),style=MaterialTheme.typography.bodySmall)
            listOf(s.tr("الصور والفيديو","Photos & video"),s.tr("المستندات","Documents"),s.tr("رسالة صوتية","Voice message"),s.tr("ملصقات","Stickers")).forEach{label->OutlinedButton(onClick={},enabled=false,modifier=Modifier.fillMaxWidth()){Text(label)}}
        }
    },confirmButton={TextButton(onClick=close){Text(s.tr("إغلاق","Close"))}})
}
