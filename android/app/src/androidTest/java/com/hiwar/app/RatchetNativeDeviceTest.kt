package com.hiwar.app

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.hiwar.app.security.NativeRatchetLab
import com.hiwar.app.security.SqlCipherRatchetLabStore
import com.hiwar.core.*
import net.zetetic.database.DatabaseErrorHandler
import net.zetetic.database.Logger
import net.zetetic.database.NoopTarget
import net.zetetic.database.sqlcipher.SQLiteDatabase
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

/** Run only on disposable test device with the native debug library packaged. No user vault changes. */
@RunWith(AndroidJUnit4::class)
class RatchetNativeDeviceTest {
    @Test fun nativeRatchetRoundTripsAcrossEncryptedDatabaseReopen() {
        assertTrue("Build the native lab first; this test must not silently skip",NativeRatchetLab.available)
        System.loadLibrary("sqlcipher")
        Logger.setTarget(NoopTarget())
        val context=InstrumentationRegistry.getInstrumentation().targetContext
        val dir=File(context.cacheDir,"ratchet-test-${System.nanoTime()}").apply{check(mkdirs())}
        val file=File(dir,"test.db"); val key=PinEnvelope.randomKey()
        val handler=DatabaseErrorHandler { _, e -> throw e }
        fun open(create:Boolean)=SQLiteDatabase.openDatabase(file.absolutePath,key,null,SQLiteDatabase.OPEN_READWRITE or (if(create) SQLiteDatabase.CREATE_IF_NECESSARY else 0),handler,null)
        try {
            open(true).use { db ->
                SqlCipherRatchetLabStore.ensureSchema(db)
                val store=SqlCipherRatchetLabStore{db}
                assertEquals(1L,RatchetLabController(store,NativeRatchetLab).advance())
                assertEquals(2L,RatchetLabController(store,NativeRatchetLab).advance())
                assertFalse(store.commit(1L,RatchetLabSnapshot(2L,byteArrayOf(8))))
            }
            val raw=file.readBytes()
            assertFalse(raw.copyOfRange(0,16).contentEquals("SQLite format 3\u0000".toByteArray()))
            assertFalse(String(raw,Charsets.ISO_8859_1).contains("\"rounds\""))
            open(false).use { db ->
                val store=SqlCipherRatchetLabStore{db}
                assertEquals(3L,RatchetLabController(store,NativeRatchetLab).advance())
                val saved=store.load()!!; try { assertEquals(3L,saved.revision) } finally { saved.bytes.fill(0) }
            }
        } finally { key.fill(0);dir.deleteRecursively() }
    }
    @Test fun nativeFailureDoesNotReplaceCommittedState() {
        assertTrue(NativeRatchetLab.available)
        System.loadLibrary("sqlcipher")
        Logger.setTarget(NoopTarget())
        val context=InstrumentationRegistry.getInstrumentation().targetContext
        val dir=File(context.cacheDir,"ratchet-failure-${System.nanoTime()}").apply{check(mkdirs())}
        val key=PinEnvelope.randomKey()
        val handler=DatabaseErrorHandler { _, e -> throw e }
        try {
            SQLiteDatabase.openDatabase(File(dir,"test.db").absolutePath,key,null,SQLiteDatabase.OPEN_READWRITE or SQLiteDatabase.CREATE_IF_NECESSARY,handler,null).use { db ->
                SqlCipherRatchetLabStore.ensureSchema(db)
                val store=SqlCipherRatchetLabStore{db}
                val malformed=byteArrayOf(1,2,3)
                assertTrue(store.commit(null,RatchetLabSnapshot(1L,malformed)))
                assertTrue(runCatching { RatchetLabController(store,NativeRatchetLab).advance() }.isFailure)
                val saved=store.load()!!
                try { assertEquals(1L,saved.revision);assertArrayEquals(malformed,saved.bytes) }
                finally {saved.bytes.fill(0);malformed.fill(0)}
            }
        } finally {key.fill(0);dir.deleteRecursively()}
    }

}
