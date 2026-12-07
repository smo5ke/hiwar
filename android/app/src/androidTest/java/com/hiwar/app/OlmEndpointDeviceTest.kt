package com.hiwar.app

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.hiwar.app.security.NativeOlmEndpoint as Native
import com.hiwar.app.security.OlmVaultStore
import com.hiwar.core.PinEnvelope
import net.zetetic.database.DatabaseErrorHandler
import net.zetetic.database.Logger
import net.zetetic.database.NoopTarget
import net.zetetic.database.sqlcipher.SQLiteDatabase
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

@RunWith(AndroidJUnit4::class)
class OlmEndpointDeviceTest {
    @Test fun twoIndependentEndpointsPersistAndReply() {
        System.loadLibrary("sqlcipher");Logger.setTarget(NoopTarget())
        val context=InstrumentationRegistry.getInstrumentation().targetContext
        val dir=File(context.cacheDir,"olm-test-${System.nanoTime()}").apply{check(mkdirs())}
        val akey=PinEnvelope.randomKey();val bkey=PinEnvelope.randomKey()
        val handler=DatabaseErrorHandler { _, e -> throw e }
        fun db(name:String,key:ByteArray,create:Boolean)=SQLiteDatabase.openDatabase(File(dir,name).absolutePath,key,null,SQLiteDatabase.OPEN_READWRITE or (if(create) SQLiteDatabase.CREATE_IF_NECESSARY else 0),handler,null)
        fun call(op:String,state:JSONObject?=null,configure:(JSONObject)->Unit={}):JSONObject=Native.call(JSONObject().put("op",op).apply{if(state!=null)put("state",state.getJSONObject("state"));configure(this)})
        try {
            val a=call("init");var b=call("prepare",call("init"));val key=b.getJSONArray("prekey");b=call("mark",b)
            assertNotEquals(a.getJSONArray("curve").toString(),b.getJSONArray("curve").toString())
            val text="اختبار حوار".toByteArray(Charsets.UTF_8)
            val sent=call("send",a){it.put("peer",b.getJSONArray("curve")).put("prekey",key).put("text",Native.array(text))}
            db("alice.db",akey,true).use { d->OlmVaultStore.ensureSchema(d);val s=OlmVaultStore({d},"alice","device","local");s.commit(null,sent);assertTrue(runCatching{s.commit(null,a)}.isFailure)}
            db("bob.db",bkey,true).use {d->OlmVaultStore.ensureSchema(d);OlmVaultStore({d},"bob","device","local").commit(null,b)}
            val reply=db("bob.db",bkey,false).use {d->
                val store=OlmVaultStore({d},"bob","device","local");val before=store.load()!!
                val opened=call("receive",before.data){it.put("peer",a.getJSONArray("curve")).put("kind",sent.getInt("kind")).put("ciphertext",sent.getJSONArray("ciphertext"))}
                assertArrayEquals(text,Native.bytes(opened.getJSONArray("text"),4096))
                val saved=store.commit(before,opened)
                assertTrue(runCatching{call("receive",saved.data){it.put("peer",a.getJSONArray("curve")).put("kind",sent.getInt("kind")).put("ciphertext",sent.getJSONArray("ciphertext"))}}.isFailure)
                assertEquals(saved.revision,store.load()!!.revision)
                val next=call("send",saved.data){it.put("peer",a.getJSONArray("curve")).put("prekey",JSONObject.NULL).put("text",Native.array("reply".toByteArray()))};store.commit(saved,next);next
            }
            db("alice.db",akey,false).use{d->val store=OlmVaultStore({d},"alice","device","local");val before=store.load()!!
                val opened=call("receive",before.data){it.put("peer",reply.getJSONArray("curve")).put("kind",reply.getInt("kind")).put("ciphertext",reply.getJSONArray("ciphertext"))}
                assertArrayEquals("reply".toByteArray(),Native.bytes(opened.getJSONArray("text"),4096));store.commit(before,opened)
            }
            for(name in listOf("alice.db","bob.db")){val raw=File(dir,name).readBytes();assertFalse(raw.copyOfRange(0,16).contentEquals("SQLite format 3\u0000".toByteArray()));assertFalse(String(raw,Charsets.ISO_8859_1).contains("\"account\""))}
        } finally {akey.fill(0);bkey.fill(0);dir.deleteRecursively()}
    }
}
