package com.hiwar.app

import android.os.Bundle
import android.app.Application
import android.hardware.biometrics.BiometricManager
import android.hardware.biometrics.BiometricPrompt
import android.os.CancellationSignal
import android.os.Handler
import android.os.Looper
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.AndroidViewModel
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.KeyboardType
import com.hiwar.app.security.Vault
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.enableEdgeToEdge
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.window.SecureFlagPolicy
import androidx.compose.ui.unit.sp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.hiwar.core.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

class MainActivity : ComponentActivity() {
    private lateinit var vm: HiwarViewModel
    private var prompt: CancellationSignal? = null
    private var promptGeneration = 0L
    private val handler = Handler(Looper.getMainLooper())
    private val timeout = Runnable { lockNow() }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        // Use one Compose inset policy on both pre-35 and edge-to-edge Android.
        enableEdgeToEdge()
        vm = ViewModelProvider(this)[HiwarViewModel::class.java]
        setContent { HiwarApp(vm, ::biometric, ::lockNow) }
    }
    private fun armTimeout() { handler.removeCallbacks(timeout); handler.postDelayed(timeout,120_000L) }
    override fun onStart() { super.onStart(); armTimeout() }
    override fun onUserInteraction() { super.onUserInteraction(); armTimeout() }
    override fun onStop() { handler.removeCallbacks(timeout); lockNow(); super.onStop() }
    private fun lockNow() {
        promptGeneration++; prompt?.cancel(); prompt=null
        vm.lock()
    }
    private fun biometric(enroll: Boolean) {
        if(prompt!=null) return
        try {
            val manager=getSystemService(BiometricManager::class.java)
            if(manager?.canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG)!=BiometricManager.BIOMETRIC_SUCCESS) {
                vm.error="biometric"; return
            }
            val cipher=if(enroll) vm.vault.prepareBioEnrollment() else vm.vault.prepareBioUnlock()
            val generation=++promptGeneration
            val signal=CancellationSignal(); prompt=signal
            val ar=vm.state.language==Language.AR
            BiometricPrompt.Builder(this)
                .setTitle(if(ar) "التحقق البيومتري" else "Biometric verification")
                .setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG)
                .setNegativeButton(if(ar) "إلغاء" else "Cancel",mainExecutor){_,_->signal.cancel(); if(generation==promptGeneration){prompt=null; promptGeneration++}}
                .build().authenticate(BiometricPrompt.CryptoObject(cipher),signal,mainExecutor,object:BiometricPrompt.AuthenticationCallback(){
                    override fun onAuthenticationSucceeded(result:BiometricPrompt.AuthenticationResult) {
                        if(generation!=promptGeneration || signal.isCanceled) return
                        prompt=null; promptGeneration++
                        try {
                            val authorized=result.cryptoObject?.cipher ?: error("Missing crypto object")
                            if(enroll) { vm.vault.finishBioEnrollment(authorized); vm.refresh() }
                            else vm.acceptUnlocked(vm.vault.finishBioUnlock(authorized))
                            vm.error=null; armTimeout()
                        } catch(_:Exception){vm.error="biometric"}
                        catch(_:LinkageError){vm.error="storage"}
                    }
                    override fun onAuthenticationError(errorCode:Int, errString:CharSequence) {
                        if(generation==promptGeneration){prompt=null; promptGeneration++; vm.error="biometric"}
                    }
                })
        } catch(_:Exception){prompt?.cancel(); prompt=null; promptGeneration++; vm.error="biometric"}
    }
}
class HiwarViewModel(application: Application) : AndroidViewModel(application) {
    val vault by lazy { Vault(application) }
    var state by mutableStateOf(DemoState())
        private set
    var lockEpoch by mutableStateOf(0L)
        private set
    var unlocked by mutableStateOf(false)
        private set
    var configured by mutableStateOf(false)
        private set
    var bioEnabled by mutableStateOf(false)
        private set
    var pinExhausted by mutableStateOf(false)
        private set
    var unavailable by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)
    private var checkJob: Job? = null
    init { refresh() }
    fun refresh() {
        try { configured=vault.configured; bioEnabled=vault.bioEnabled; pinExhausted=vault.pinExhausted; unavailable=vault.interrupted }
        catch(_:Exception){unavailable=true}
    }
    fun acceptUnlocked(s:DemoState){state=s; unlocked=true; error=null; refresh()}
    fun submitPin(pin:CharArray) {
        if(unlocked || unavailable) { pin.fill('\u0000'); return }
        try { acceptUnlocked(if(configured) vault.unlock(pin) else vault.create(pin)) }
        catch(_:Exception){error="pin"; refresh()}
        catch(_:LinkageError){error="storage"; refresh()}
        finally { pin.fill('\u0000') }
    }
    fun switchLockedLanguage(){ if(!unlocked) state=state.copy(language=if(state.language==Language.AR) Language.EN else Language.AR) }
    fun update(change: (DemoState) -> DemoState) {
        if(!unlocked) return
        val next=change(state)
        try {
            if(next.copy(screen=state.screen,activeChat=state.activeChat,health=state.health)!=state) vault.save(next)
            state=next
        } catch(_:Exception){ lock(); error="storage" }
    }
    fun logout() { checkJob?.cancel(); try { if(unlocked) vault.clearRatchetLab(); update{it.logout()} } catch(_:Exception){error="storage"} finally { lock() } }
    fun disableBio(){try{vault.disableBio(); refresh(); error=null}catch(_:Exception){error="biometric"}}
    fun lock() {
        checkJob?.cancel(); unlocked=false; lockEpoch++
        state=DemoState(language=state.language,theme=state.theme)
        try { vault.close() } catch(_:Exception){error="storage"}
        refresh()
    }
    override fun onCleared(){lock(); super.onCleared()}
    fun checkHealth() {
        if (!unlocked || state.health == Health.CHECKING) return
        update { it.copy(health = Health.CHECKING) }
        checkJob = viewModelScope.launch {
            val result = withContext(Dispatchers.IO) {
                try {
                    val body = JSONObject(HealthTransport().fetch())
                    when {
                        body.optString("status") != "ok" -> Health.UNAVAILABLE
                        body.optString("mode") == "local-reference" -> Health.REFERENCE
                        body.optString("mode") == "rust-foundation" -> Health.FOUNDATION
                        else -> Health.UNAVAILABLE
                    }
                } catch (e: Exception) {
                    if (e is kotlinx.coroutines.CancellationException) throw e
                    Health.UNAVAILABLE
                }
            }
            update { it.copy(health = result) }
        }
    }
}
private val dark = darkColorScheme(primary=Color(0xFF75DDB7), onPrimary=Color(0xFF082D23), background=Color(0xFF0E1718), surface=Color(0xFF162223), surfaceVariant=Color(0xFF253635), onSurface=Color(0xFFE3EEEA), onSurfaceVariant=Color(0xFFADC2BC), secondaryContainer=Color(0xFF214D40), onSecondaryContainer=Color(0xFFE0F8EE))
private val light = lightColorScheme(primary=Color(0xFF006B50), onPrimary=Color.White, background=Color(0xFFF3F8F5), surface=Color(0xFFFFFFFF), surfaceVariant=Color(0xFFE4EDE8), onSurface=Color(0xFF172A25), onSurfaceVariant=Color(0xFF445D55), secondaryContainer=Color(0xFFC9F0DF), onSecondaryContainer=Color(0xFF123F31))
internal fun DemoState.tr(ar: String,en: String) = if(language == Language.AR) ar else en
internal fun DemoState.chatName(chat: Chat) = tr(chat.ar, chat.en)
internal fun DemoState.sample(chat: Chat) = tr(chat.sampleAr,chat.sampleEn)
@Composable private fun HiwarApp(vm: HiwarViewModel, biometric: (Boolean)->Unit, lockNow:()->Unit) {
    val s = vm.state
    CompositionLocalProvider(LocalLayoutDirection provides if(s.language==Language.AR) LayoutDirection.Rtl else LayoutDirection.Ltr) {
        MaterialTheme(colorScheme=if(s.theme==ThemeMode.DARK) dark else light) {
            if(!vm.unlocked) {
                Surface(Modifier.fillMaxSize()) { Box(Modifier.fillMaxSize().safeDrawingPadding()) { key(vm.lockEpoch) { LockScreen(vm,biometric) } } }
                return@MaterialTheme
            }
            var accountOpen by remember(vm.lockEpoch) { mutableStateOf(false) }
            if(accountOpen) { Surface(Modifier.fillMaxSize()) { Box(Modifier.fillMaxSize().safeDrawingPadding()) { AccountScreen(s.language==Language.AR,vm.vault) { accountOpen=false } } }; return@MaterialTheme }
            BackHandler(s.screen in setOf(Screen.PROFILE,Screen.THREAD,Screen.SETTINGS)) { vm.update { it.back() } }
            // Apply IME insets once, before Scaffold measures its bars and content.
            Scaffold(modifier=Modifier.fillMaxSize().imePadding(), containerColor=MaterialTheme.colorScheme.background,
                topBar={ if(s.screen!=Screen.WELCOME) Header(s,vm) },
                bottomBar={ if(s.screen!=Screen.THREAD) Surface(color=MaterialTheme.colorScheme.surfaceVariant, modifier=Modifier.fillMaxWidth().navigationBarsPadding()) {
                    Text(s.tr("نسخة تطويرية • بيانات تجريبية فقط", "DEVELOPER PREVIEW • SAMPLE DATA ONLY"), Modifier.fillMaxWidth().padding(10.dp), textAlign=TextAlign.Center, style=MaterialTheme.typography.labelSmall, color=MaterialTheme.colorScheme.onSurfaceVariant)
                } }) { padding ->
                Box(Modifier.fillMaxSize().padding(padding).consumeWindowInsets(padding)) {
                    when(s.screen) {
                        Screen.WELCOME -> Welcome(s,vm){accountOpen=true}
                        Screen.PROFILE -> Profile(s,vm)
                        Screen.CHATS -> Workspace(s,vm){accountOpen=true}
                        Screen.THREAD -> Thread(s,vm)
                        Screen.SETTINGS -> Settings(s,vm,biometric,lockNow){accountOpen=true}
                    }
                }
            }
        }
    }
}
@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun Header(s:DemoState,vm:HiwarViewModel) {
    val title = when(s.screen) {
        Screen.PROFILE -> s.tr("ملف تجريبي","Demo profile")
        Screen.CHATS -> s.tr("حوار","HIWAR")
        Screen.THREAD -> sampleChats.find { it.id==s.activeChat }?.let { s.chatName(it) }.orEmpty()
        Screen.SETTINGS -> s.tr("الإعدادات","Settings")
        else -> ""
    }
    TopAppBar(title={ Column { Text(title,fontWeight=FontWeight.Bold); if(s.screen==Screen.THREAD) Text(s.tr("محادثة محلية · غير مرسلة", "Local chat · not sent"),style=MaterialTheme.typography.labelSmall,color=MaterialTheme.colorScheme.onSurfaceVariant) } },
        navigationIcon={ if(s.screen!=Screen.CHATS) IconButton(onClick={vm.update{it.back()}}){Icon(Icons.AutoMirrored.Filled.ArrowBack,s.tr("رجوع","Back"))} else Image(painterResource(com.hiwar.app.R.drawable.ic_hiwar),null,Modifier.padding(8.dp).size(40.dp)) },
        actions={ if(s.screen==Screen.CHATS) IconButton(onClick={vm.update{it.openSettings()}}){Icon(Icons.Default.Settings,s.tr("الإعدادات","Settings"))} },
        colors=TopAppBarDefaults.topAppBarColors(containerColor=MaterialTheme.colorScheme.surface))
}
@Composable private fun Welcome(s:DemoState,vm:HiwarViewModel,openAccount:()->Unit) {
    Column(Modifier.fillMaxSize().padding(horizontal=28.dp,vertical=20.dp), horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.Center) {
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.End) { TextButton(onClick={vm.update{it.copy(language=if(it.language==Language.AR) Language.EN else Language.AR)}}){Text(s.tr("English","العربية"))} }
        Spacer(Modifier.weight(1f))
        Image(painterResource(R.drawable.ic_hiwar),null,Modifier.size(126.dp))
        Spacer(Modifier.height(20.dp))
        Text(s.tr("حوار","HIWAR"),fontSize=48.sp,fontWeight=FontWeight.Bold)
        Text(s.tr("مساحة خاصة للتواصل","A private space for conversation"),style=MaterialTheme.typography.titleMedium,color=MaterialTheme.colorScheme.primary,textAlign=TextAlign.Center)
        Spacer(Modifier.height(20.dp))
        Text(s.tr("استكشف الواجهة الأولية. توجد معاينة مستقلة للحسابات؛ المحادثات المشفرة غير فعّالة في هذه النسخة.","Explore the first interface. An isolated account preview is available; encrypted messaging is not active in this build."),color=MaterialTheme.colorScheme.onSurfaceVariant,textAlign=TextAlign.Center)
        Spacer(Modifier.weight(1f))
        Button(onClick={vm.update{it.openProfile()}},modifier=Modifier.fillMaxWidth().height(54.dp),shape=RoundedCornerShape(16.dp)){Text(s.tr("ابدأ التجربة","Explore preview"))}
        OutlinedButton(onClick=openAccount,modifier=Modifier.fillMaxWidth()){Text(s.tr("الحساب والهوية — تجريبي","Account & identity — preview"))}
        TextButton(onClick={vm.update{it.copy(theme=if(it.theme==ThemeMode.DARK) ThemeMode.LIGHT else ThemeMode.DARK)}}){Text(s.tr("تبديل المظهر","Switch appearance"))}
    }
}
@Composable private fun Profile(s:DemoState,vm:HiwarViewModel) {
    var name by remember { mutableStateOf("") }
    Column(Modifier.fillMaxSize().padding(24.dp),verticalArrangement=Arrangement.spacedBy(18.dp)) {
        Text(s.tr("مرحباً بك","Welcome"),style=MaterialTheme.typography.headlineLarge,fontWeight=FontWeight.Bold)
        Text(s.tr("اختر اسماً مستعاراً للمعاينة المحلية. لن يتم إنشاء حساب أو إرسال بيانات.","Choose a fictional display name. No account is created and nothing is uploaded."),color=MaterialTheme.colorScheme.onSurfaceVariant)
        OutlinedTextField(name,{if(it.length<=40) name=it},label={Text(s.tr("اسم تجريبي","Demo name"))},singleLine=true,modifier=Modifier.fillMaxWidth(),shape=RoundedCornerShape(14.dp))
        Button(onClick={vm.update{it.enter(name)}},enabled=name.trim().isNotEmpty() && name.none{it.isISOControl()},modifier=Modifier.fillMaxWidth().height(52.dp)){Text(s.tr("متابعة محلياً","Continue locally"))}
    }
}
@Composable private fun Thread(s:DemoState,vm:HiwarViewModel) {
    val chat=sampleChats.find{it.id==s.activeChat} ?: return
    var draft by remember(chat.id){mutableStateOf("")}
    var editing by remember(chat.id){mutableStateOf<Long?>(null)}
    var attachment by remember(chat.id){mutableStateOf(false)}
    var selected by remember(chat.id){mutableStateOf<Message?>(null)}
    val messages=s.drafts[chat.id].orEmpty()
    val submit={
        if(draft.isNotBlank() && (editing!=null || messages.size<100)) {
            val id=editing
            vm.update{ if(id==null) it.addLocalMessage(draft) else it.editLocalMessage(id,draft) }
            draft="";editing=null
        }
    }
    if(attachment) AttachmentPreview(s){attachment=false}
    selected?.let { m ->
        AlertDialog(properties=DialogProperties(securePolicy=SecureFlagPolicy.SecureOn),onDismissRequest={selected=null}, title={Text(s.tr("خيارات الرسالة المحلية","Local message options"))},
            text={Text(s.tr("تعديل أو حذف الرسالة على هذا الجهاز فقط.","Edit or delete this message on this device only."))},
            confirmButton={TextButton(onClick={draft=m.text;editing=m.id;selected=null}){Text(s.tr("تعديل","Edit"))}},
            dismissButton={TextButton(onClick={vm.update{it.deleteLocalMessage(m.id)}; if(editing==m.id){draft="";editing=null};selected=null}){Text(s.tr("حذف محلي","Delete locally"),color=MaterialTheme.colorScheme.error)}})
    }
    // IME space is already applied by the parent Scaffold.
    Column(Modifier.fillMaxSize()) {
        Surface(color=MaterialTheme.colorScheme.surfaceVariant,shape=RoundedCornerShape(12.dp),modifier=Modifier.padding(12.dp).fillMaxWidth()) {
            Text(s.tr("معاينة محلية — الرسائل التجريبية محفوظة محلياً ولا تُرسل للخادم.","Local preview — sample messages are stored locally and never transmitted."),Modifier.padding(12.dp),style=MaterialTheme.typography.bodySmall,textAlign=TextAlign.Center)
        }
        val listState=androidx.compose.foundation.lazy.rememberLazyListState()
        LaunchedEffect(messages.size){listState.scrollToItem(messages.size)}
        LazyColumn(Modifier.weight(1f).fillMaxWidth(),state=listState,contentPadding=PaddingValues(16.dp),verticalArrangement=Arrangement.spacedBy(10.dp)) {
            item { Bubble(s.sample(chat),false,s) }
            items(messages,key={it.id}){m -> Bubble(m.text,m.outgoing,s,if(m.outgoing) ({selected=m}) else null)}
        }
        if(messages.size>=100 && editing==null) Text(s.tr("بلغت حد المعاينة المحلية","Preview limit reached"),Modifier.padding(horizontal=16.dp),style=MaterialTheme.typography.labelSmall)
        if(editing!=null) Row(Modifier.fillMaxWidth().padding(horizontal=12.dp),verticalAlignment=Alignment.CenterVertically){
            Text(s.tr("تعديل رسالة محلية","Editing local message"),Modifier.weight(1f),style=MaterialTheme.typography.labelMedium)
            TextButton(onClick={draft="";editing=null}){Text(s.tr("إلغاء","Cancel"))}
        }
        Surface(color=MaterialTheme.colorScheme.surface) {
            Row(Modifier.fillMaxWidth().navigationBarsPadding().padding(10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                IconButton(onClick={attachment=true}){Icon(Icons.Default.Add,s.tr("معاينة المرفقات","Attachment preview"))}
                OutlinedTextField(draft,{draft=it.take(2000)},modifier=Modifier.weight(1f),placeholder={Text(s.tr("رسالة تجريبية","Sample message"))},minLines=1,maxLines=3,shape=RoundedCornerShape(22.dp),keyboardOptions=KeyboardOptions(imeAction=ImeAction.Send),keyboardActions=KeyboardActions(onSend={submit()}))
                FilledIconButton(onClick=submit,enabled=draft.isNotBlank()&&(editing!=null||messages.size<100)){if(editing==null) Icon(Icons.AutoMirrored.Filled.Send,s.tr("إضافة محلية","Add locally")) else Icon(Icons.Default.Check,s.tr("حفظ التعديل","Save edit"))}
            }
        }
    }
}
@Composable private fun Bubble(text:String,outgoing:Boolean,s:DemoState,onSelect:(()->Unit)?=null) {
    Row(Modifier.fillMaxWidth(),horizontalArrangement=if(outgoing) Arrangement.End else Arrangement.Start) {
        Surface(shape=RoundedCornerShape(18.dp),color=if(outgoing) MaterialTheme.colorScheme.secondaryContainer else MaterialTheme.colorScheme.surface,modifier=Modifier.widthIn(max=290.dp).then(if(onSelect!=null) Modifier.clickable{onSelect()} else Modifier)) {
            Column(Modifier.padding(horizontal=15.dp,vertical=11.dp),verticalArrangement=Arrangement.spacedBy(5.dp)) {
                Text(text,color=if(outgoing) MaterialTheme.colorScheme.onSecondaryContainer else MaterialTheme.colorScheme.onSurface)
                if(outgoing) Text(s.tr("محلي فقط","Local only"),style=MaterialTheme.typography.labelSmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}
@Composable private fun Settings(s:DemoState,vm:HiwarViewModel,biometric:(Boolean)->Unit,lockNow:()->Unit,openAccount:()->Unit) {
    LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(18.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
        item { Card(Modifier.fillMaxWidth()) { Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
            Text(s.name.ifBlank { s.tr("ملف تجريبي","Demo profile") },style=MaterialTheme.typography.titleLarge,fontWeight=FontWeight.Bold)
            Text(s.tr("الملف المحلي • لا يمثل حساباً متصلاً","Local profile • not a connected account"),style=MaterialTheme.typography.bodySmall)
            Button(onClick=openAccount,modifier=Modifier.fillMaxWidth()){Text(s.tr("الحساب والهوية والأجهزة","Account, identity & devices"))}
        } } }
        item { Text(s.tr("التفضيلات","Preferences"),style=MaterialTheme.typography.titleLarge,fontWeight=FontWeight.Bold) }
        item { SettingRow(s.tr("الوضع الداكن","Dark appearance")){Switch(s.theme==ThemeMode.DARK,{v->vm.update{it.copy(theme=if(v) ThemeMode.DARK else ThemeMode.LIGHT)}})} }
        item { SettingRow(s.tr("اللغة","Language")){TextButton(onClick={vm.update{it.copy(language=if(it.language==Language.AR) Language.EN else Language.AR)}}){Text(s.tr("English","العربية"))}} }
        item { HorizontalDivider(); Text(s.tr("الأمان والاتصال","Security & connection"),Modifier.padding(top=14.dp),style=MaterialTheme.typography.titleLarge,fontWeight=FontWeight.Bold) }
        item { SettingRow(s.tr("فتح بالبصمة القوية","Strong biometric unlock")){ Switch(vm.bioEnabled,{v->if(v) biometric(true) else vm.disableBio()}) } }
        item { OutlinedButton(onClick=lockNow,modifier=Modifier.fillMaxWidth()){Text(s.tr("قفل التطبيق الآن","Lock now"))} }
        item { Text(s.tr("القفل التلقائي عند مغادرة التطبيق أو بعد دقيقتين من الخمول.","Locks when backgrounded or after two minutes without interaction."),style=MaterialTheme.typography.bodySmall) }
        if(vm.error!=null) item { Text(s.tr("تعذر إتمام العملية الأمنية.","Security operation could not be completed."),color=MaterialTheme.colorScheme.error) }
        item { SettingRow(s.tr("الإشعارات الخارجية","External notifications")){Text(s.tr("غير مفعلة","Not enabled"),style=MaterialTheme.typography.labelMedium)} }
        item { SettingRow(s.tr("التشفير الإنتاجي","Production encryption")){Text(s.tr("غير متاح بعد","Not available yet"),style=MaterialTheme.typography.labelMedium)} }
        item { RatchetLabPanel(s.language==Language.AR,vm.vault) }
        item { Card(Modifier.fillMaxWidth()) { Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(10.dp)) {
            Text(s.tr("فحص الخادم المحلي","Local relay health"),fontWeight=FontWeight.Bold)
            Text(when(s.health){Health.IDLE->s.tr("لم يتم الفحص","Not checked");Health.CHECKING->s.tr("جارٍ الفحص","Checking");Health.REFERENCE->s.tr("الخادم المرجعي يستجيب","Reference relay responded");Health.FOUNDATION->s.tr("خادم Rust يستجيب","Rust foundation responded");Health.UNAVAILABLE->s.tr("غير متاح أو استجابة غير متوقعة","Unavailable or unexpected response")},style=MaterialTheme.typography.bodyMedium)
            Text("10.0.2.2:8080 /health",style=MaterialTheme.typography.labelSmall)
            OutlinedButton(onClick=vm::checkHealth,enabled=s.health!=Health.CHECKING){Text(s.tr("فحص الاتصال","Check connection"))}
        } } }
        item { OutlinedButton(onClick=vm::logout,modifier=Modifier.fillMaxWidth()){Text(s.tr("إنهاء التجربة وحذف السجل المحلي","End preview and remove local history"))} }
    }
}
@Composable private fun SettingRow(title:String,content:@Composable ()->Unit){ Row(Modifier.fillMaxWidth().padding(vertical=6.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){Text(title,Modifier.weight(1f),style=MaterialTheme.typography.bodyLarge);content()} }

@Composable private fun LockScreen(vm:HiwarViewModel,biometric:(Boolean)->Unit) {
    val s=vm.state
    var pin by remember { mutableStateOf("") }
    var confirm by remember { mutableStateOf("") }
    val valid=if(vm.configured) PinEnvelope.validPin(pin.toCharArray()) else PinEnvelope.acceptableNewPin(pin.toCharArray()) && pin==confirm
    Column(Modifier.fillMaxSize().padding(24.dp),verticalArrangement=Arrangement.Center,horizontalAlignment=Alignment.CenterHorizontally) {
        TextButton(onClick=vm::switchLockedLanguage){Text(s.tr("English","العربية"))}
        Image(painterResource(R.drawable.ic_hiwar),null,Modifier.size(82.dp))
        Spacer(Modifier.height(16.dp))
        Text(s.tr("حوار","HIWAR"),style=MaterialTheme.typography.headlineLarge,fontWeight=FontWeight.Bold)
        Text(if(vm.configured) s.tr("فتح الخزنة المحلية","Unlock local vault") else s.tr("إنشاء رمز حماية","Create a vault PIN"),style=MaterialTheme.typography.titleMedium)
        Spacer(Modifier.height(12.dp))
        if(vm.unavailable) Text(s.tr("الخزنة غير متاحة. لا تتم إعادة إنشائها تلقائياً.","Vault unavailable. It will not be recreated automatically."),color=MaterialTheme.colorScheme.error)
        else {
            if(!vm.configured) Text(s.tr("اختر 8 إلى 12 رقماً غير متتابع. لا توجد استعادة للرمز المفقود. يلزم قفل نظام آمن ومفتاح مدعوم عتادياً.","Choose 8–12 non-sequential digits. No lost-PIN recovery. Secure system lock and hardware-backed key required."),textAlign=TextAlign.Center,style=MaterialTheme.typography.bodySmall)
            if(!vm.pinExhausted) {
                OutlinedTextField(pin,{pin=it.filter{c->c in '0'..'9'}.take(12)},label={Text(s.tr("الرقم السري","PIN"))},singleLine=true,visualTransformation=PasswordVisualTransformation(),keyboardOptions=KeyboardOptions(keyboardType=KeyboardType.NumberPassword),modifier=Modifier.fillMaxWidth())
                if(!vm.configured) OutlinedTextField(confirm,{confirm=it.filter{c->c in '0'..'9'}.take(12)},label={Text(s.tr("تأكيد الرقم","Confirm PIN"))},singleLine=true,visualTransformation=PasswordVisualTransformation(),keyboardOptions=KeyboardOptions(keyboardType=KeyboardType.NumberPassword),modifier=Modifier.fillMaxWidth())
                Button(onClick={val chars=pin.toCharArray();pin="";confirm="";vm.submitPin(chars)},enabled=valid,modifier=Modifier.fillMaxWidth().padding(top=12.dp)){Text(if(vm.configured) s.tr("فتح","Unlock") else s.tr("إنشاء الخزنة","Create vault"))}
            } else Text(s.tr("استُنفدت محاولات الرقم. استخدم البصمة إن سبق تفعيلها؛ وإلا لا توجد استعادة للبيانات.","PIN attempts exhausted. Use previously enabled biometrics, otherwise recovery is unavailable."),color=MaterialTheme.colorScheme.error)
            if(vm.configured && vm.bioEnabled) OutlinedButton(onClick={pin="";confirm="";biometric(false)},modifier=Modifier.fillMaxWidth()){Text(s.tr("فتح بالبصمة القوية","Unlock with strong biometrics"))}
        }
        if(vm.error!=null) Text(s.tr("لم تنجح العملية. تحقق من الرمز أو إعدادات الجهاز. لا يوجد فتح بديل غير آمن.","Operation failed. Check PIN or device settings. No insecure fallback."),color=MaterialTheme.colorScheme.error,style=MaterialTheme.typography.bodySmall)
        Spacer(Modifier.height(12.dp));Text(s.tr("نسخة تطويرية • لا تستخدم بيانات حقيقية","Developer preview • no real sensitive data"),style=MaterialTheme.typography.labelSmall)
    }
}
