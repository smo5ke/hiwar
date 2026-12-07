package com.hiwar.app.security

import android.content.Context
import android.app.KeyguardManager
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyInfo
import android.security.keystore.KeyProperties
import android.security.keystore.StrongBoxUnavailableException
import android.util.Base64
import com.hiwar.core.*
import net.zetetic.database.sqlcipher.SQLiteDatabase
import net.zetetic.database.DatabaseErrorHandler
import net.zetetic.database.Logger
import net.zetetic.database.NoopTarget
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.GCMParameterSpec

/** App-private vault. No network, no plaintext fallback. UI serializes operations on the main thread in this alpha. */
class Vault(context: Context) : AutoCloseable {
    private val app = context.applicationContext
    private val prefs = app.getSharedPreferences("hiwar_vault_v1", Context.MODE_PRIVATE)
    private val file = File(app.noBackupFilesDir,"hiwar-v1.db")
    private val keys = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
    @Volatile private var db: SQLiteDatabase? = null
    private var passphrase: ByteArray? = null
    val configured get() = prefs.contains("pin")
    val interrupted get() = !configured && (file.exists() || keys.containsAlias(DEVICE))
    val pinExhausted get() = !PinEnvelope.canAttempt(prefs.getInt("attempts",0))
    val bioEnabled get() = prefs.contains("bio")
    val isOpen get() = db != null
    companion object {
        private const val DEVICE = "hiwar.vault.device.v1"
        private const val BIO = "hiwar.vault.biometric.v1"
        private const val TRANSFORM = "AES/GCM/NoPadding"
        private const val DEVICE_AAD = "HIWAR/device-wrap/v1"
        private const val BIO_AAD = "HIWAR/biometric-wrap/v1"
    }
    private fun generate(alias: String, biometric: Boolean): SecretKey {
        require(!keys.containsAlias(alias))
        fun build(strong: Boolean): SecretKey {
            val spec = KeyGenParameterSpec.Builder(alias,KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setKeySize(256).setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setRandomizedEncryptionRequired(true)
                .setIsStrongBoxBacked(strong)
            if (biometric) spec.setUserAuthenticationRequired(true)
                .setUserAuthenticationParameters(0,KeyProperties.AUTH_BIOMETRIC_STRONG)
                .setInvalidatedByBiometricEnrollment(true)
            return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore").run {
                init(spec.build()); generateKey()
            }
        }
        val key = try { build(true) } catch (_: StrongBoxUnavailableException) { build(false) }
        val info = SecretKeyFactory.getInstance(key.algorithm,"AndroidKeyStore").getKeySpec(key,KeyInfo::class.java) as KeyInfo
        // Require TEE or StrongBox; never silently fall back to software.
        if (info.securityLevel !in setOf(KeyProperties.SECURITY_LEVEL_TRUSTED_ENVIRONMENT,KeyProperties.SECURITY_LEVEL_STRONGBOX)) {
            keys.deleteEntry(alias); error("Hardware-backed Keystore required")
        }
        return key
    }
    private fun existing(alias: String) = (keys.getKey(alias,null) as? SecretKey) ?: error("Missing key")
    private fun encode(bytes: ByteArray) = Base64.encodeToString(bytes,Base64.NO_WRAP)
    private fun decode(name: String, size: Int): ByteArray = Base64.decode(prefs.getString(name,null) ?: error("Missing envelope"),Base64.NO_WRAP).also { require(it.size==size) }
    private fun encryptCipher(key: SecretKey, aad: String) = Cipher.getInstance(TRANSFORM).apply { init(Cipher.ENCRYPT_MODE,key); updateAAD(aad.toByteArray()) }
    private fun decryptCipher(key: SecretKey, aad: String, envelope: ByteArray) = Cipher.getInstance(TRANSFORM).apply {
        init(Cipher.DECRYPT_MODE,key,GCMParameterSpec(128,envelope.copyOfRange(0,12))); updateAAD(aad.toByteArray())
    }
    private fun seal(c: Cipher, plaintext: ByteArray): ByteArray { require(c.iv.size==12); return c.iv + c.doFinal(plaintext) }
    fun create(pin: CharArray): DemoState {
        check(!configured && !interrupted && !isOpen)
        check(app.getSystemService(KeyguardManager::class.java)?.isDeviceSecure == true)
        require(PinEnvelope.acceptableNewPin(pin))
        val key = PinEnvelope.randomKey()
        try {
            val device = generate(DEVICE,false)
            val inner = PinEnvelope.wrap(pin,key)
            val outer = try { seal(encryptCipher(device,DEVICE_AAD),inner) } finally { inner.fill(0) }
            // Commit wrapped key first. A partial setup never overwrites existing files.
            check(prefs.edit().putString("pin",encode(outer)).putInt("attempts",0).commit())
            return open(key,true)
        } finally { key.fill(0) }
    }
    fun unlock(pin: CharArray): DemoState {
        check(configured && !isOpen && !pinExhausted)
        require(PinEnvelope.validPin(pin))
        val used = prefs.getInt("attempts",0)
        // Charge the attempt before decrypting, including process interruption.
        check(prefs.edit().putInt("attempts",used+1).commit())
        val outer = decode("pin",12+PinEnvelope.SIZE+16)
        val inner = decryptCipher(existing(DEVICE),DEVICE_AAD,outer).doFinal(outer.copyOfRange(12,outer.size))
        val key = try { PinEnvelope.unwrap(pin,inner) } finally { inner.fill(0) }
        return try { open(key,false).also { resetAttempts() } } catch(e: Exception) { close(); throw e } finally { key.fill(0) }
    }
    private fun resetAttempts() { check(prefs.edit().putInt("attempts",0).commit()) }
    fun prepareBioEnrollment(): Cipher {
        check(isOpen && !bioEnabled)
        // Only an unused/incomplete enrollment key can be removed here.
        if(keys.containsAlias(BIO)) keys.deleteEntry(BIO)
        // For auth-per-use keys, defer AAD until authentication completes.
        return Cipher.getInstance(TRANSFORM).apply { init(Cipher.ENCRYPT_MODE,generate(BIO,true)) }
    }
    fun finishBioEnrollment(cipher: Cipher) {
        check(isOpen && !bioEnabled)
        cipher.updateAAD(BIO_AAD.toByteArray())
        val wrapped=seal(cipher,passphrase ?: error("Locked"))
        check(prefs.edit().putString("bio",encode(wrapped)).commit())
    }
    fun prepareBioUnlock(): Cipher {
        check(configured && bioEnabled && !isOpen)
        val envelope=decode("bio",60)
        return Cipher.getInstance(TRANSFORM).apply { init(Cipher.DECRYPT_MODE,existing(BIO),GCMParameterSpec(128,envelope.copyOfRange(0,12))) }
    }
    fun finishBioUnlock(cipher: Cipher): DemoState {
        check(!isOpen && bioEnabled)
        val envelope=decode("bio",60)
        cipher.updateAAD(BIO_AAD.toByteArray())
        val key=cipher.doFinal(envelope.copyOfRange(12,envelope.size))
        return try { open(key,false).also { resetAttempts() } } catch(e: Exception) { close(); throw e } finally { key.fill(0) }
    }
    fun disableBio() {
        check(isOpen)
        check(prefs.edit().remove("bio").commit())
        if(keys.containsAlias(BIO)) keys.deleteEntry(BIO)
    }
    private fun open(key: ByteArray, creating: Boolean): DemoState {
        check(!isOpen && key.size==32)
        // Never recreate a missing database on ordinary unlock.
        check(if(creating) !file.exists() else file.isFile)
        System.loadLibrary("sqlcipher")
        Logger.setTarget(NoopTarget())
        val copy=key.copyOf()
        try {
            val handler=DatabaseErrorHandler { _, exception -> throw exception }
            val flags=SQLiteDatabase.OPEN_READWRITE or (if(creating) SQLiteDatabase.CREATE_IF_NECESSARY else 0)
            val opened=SQLiteDatabase.openDatabase(file.absolutePath,copy,null,flags,handler,null)
            db=opened
            opened.rawQuery("PRAGMA cipher_log_level = NONE",emptyArray<String>()).use { it.moveToFirst() }
            opened.rawQuery("PRAGMA cipher_version",emptyArray<String>()).use { check(it.moveToFirst() && !it.getString(0).isNullOrBlank()) }
            if(creating) {
                opened.execSQL("CREATE TABLE snapshot (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)")
                save(DemoState())
            }
            opened.execSQL("CREATE TABLE IF NOT EXISTS contact_pins (owner TEXT NOT NULL, contact TEXT NOT NULL, device TEXT NOT NULL, fingerprint TEXT NOT NULL, PRIMARY KEY(owner,contact,device))")
            SqlCipherRatchetLabStore.ensureSchema(opened)
            OlmVaultStore.ensureSchema(opened)
            val state=opened.rawQuery("SELECT payload FROM snapshot WHERE id=1",emptyArray<String>()).use { check(it.moveToFirst()); decodeState(it.getString(0)) }
            passphrase=copy
            return state
        } catch(t: Throwable) { try { close() } finally { copy.fill(0) }; throw t }
    }
    fun save(state: DemoState) {
        val opened=db ?: error("Locked")
        val payload=encodeState(state)
        require(payload.toByteArray(Charsets.UTF_8).size<=524_288) { "Preview storage limit" }
        opened.execSQL("INSERT OR REPLACE INTO snapshot(id,payload) VALUES(1,?)",arrayOf<Any>(payload))
    }
    /** Explicit verification only. Never silently replace a stored contact identity. */
    fun contactPin(owner:String,contact:String,device:String):String? {
        val opened=db ?: error("Locked")
        listOf(owner,contact,device).forEach { require(java.util.UUID.fromString(it).toString()==it) }
        return opened.rawQuery("SELECT fingerprint FROM contact_pins WHERE owner=? AND contact=? AND device=?",arrayOf(owner,contact,device)).use { if(it.moveToFirst()) it.getString(0) else null }
    }
    fun rememberContactPin(owner:String,contact:String,device:String,fingerprint:String):Boolean {
        val opened=db ?: error("Locked")
        require(fingerprint.matches(Regex("[0-9a-f]{64}")))
        val existing=contactPin(owner,contact,device)
        if(existing!=null)return existing==fingerprint
        opened.execSQL("INSERT OR IGNORE INTO contact_pins(owner,contact,device,fingerprint) VALUES(?,?,?,?)",arrayOf<Any>(owner,contact,device,fingerprint))
        return contactPin(owner,contact,device)==fingerprint
    }
    /** Synthetic pair only; never returned to a network API. */
    fun ratchetLabStore(): RatchetLabStore = SqlCipherRatchetLabStore { db ?: error("Locked") }
    internal fun olmGeneration():Any = db ?: error("Locked")
    internal fun olmStore(owner:String,device:String,origin:String,generation:Any):OlmVaultStore {
        val opened=db ?: error("Locked")
        check(opened===generation) {"Vault generation changed"}
        return OlmVaultStore({check(db===opened) {"Vault closed"}; opened},owner,device,origin)
    }
    fun clearRatchetLab() { (db ?: error("Locked")).execSQL("DELETE FROM ratchet_lab") }
    override fun close() {
        val opened=db; db=null
        try { opened?.close() } finally { passphrase?.fill(0); passphrase=null }
    }
    private fun encodeState(s: DemoState): String {
        val messages=JSONArray()
        s.drafts.forEach { (chat,items) -> items.forEach { m -> messages.put(JSONObject().put("chat",chat).put("id",m.id).put("text",m.text).put("out",m.outgoing)) } }
        return JSONObject().put("version",1).put("name",s.name).put("language",s.language.name).put("theme",s.theme.name).put("next",s.nextId).put("messages",messages).toString()
    }
    private fun decodeState(raw: String): DemoState {
        require(raw.toByteArray(Charsets.UTF_8).size<=524_288)
        val j=JSONObject(raw); check(j.getInt("version")==1)
        val name=j.getString("name"); require(name.length<=40 && name.none { it.isISOControl() })
        val arr=j.getJSONArray("messages"); require(arr.length()<=400)
        val seen=mutableSetOf<Long>(); val drafts=mutableMapOf<Int,MutableList<Message>>()
        for(i in 0 until arr.length()) {
            val m=arr.getJSONObject(i); val chat=m.getInt("chat"); val id=m.getLong("id"); val text=m.getString("text")
            require(sampleChats.any { it.id==chat } && id>0 && seen.add(id) && text.length in 1..2000)
            val list=drafts.getOrPut(chat){mutableListOf()}; require(list.size<100); list.add(Message(id,text,m.getBoolean("out")))
        }
        val next=j.getLong("next"); require(next>0 && next>(seen.maxOrNull()?:0))
        return DemoState(screen=if(name.isEmpty()) Screen.WELCOME else Screen.CHATS,language=Language.valueOf(j.getString("language")),theme=ThemeMode.valueOf(j.getString("theme")),name=name,drafts=drafts.mapValues { it.value.toList() },nextId=next)
    }
}
