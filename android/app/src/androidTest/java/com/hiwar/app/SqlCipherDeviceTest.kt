package com.hiwar.app
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.hiwar.core.PinEnvelope
import net.zetetic.database.DatabaseErrorHandler
import net.zetetic.database.sqlcipher.SQLiteDatabase
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
@RunWith(AndroidJUnit4::class)
class SqlCipherDeviceTest {
    @Test fun encryptedRoundTripAndWrongKey() {
        System.loadLibrary("sqlcipher")
        val context=InstrumentationRegistry.getInstrumentation().targetContext
        val folder=File(context.cacheDir,"cipher-test-${System.nanoTime()}").apply{mkdirs()}
        val file=File(folder,"test.db"); val key=PinEnvelope.randomKey(); val wrong=PinEnvelope.randomKey()
        val marker="HIWAR-DEVICE-TEST-مرحبا-plaintext-marker"
        val handler=DatabaseErrorHandler { _, e -> throw e }
        fun open(k:ByteArray,create:Boolean)=SQLiteDatabase.openDatabase(file.absolutePath,k,null,SQLiteDatabase.OPEN_READWRITE or (if(create) SQLiteDatabase.CREATE_IF_NECESSARY else 0),handler,null)
        try {
            open(key,true).use { db ->
                db.rawQuery("PRAGMA cipher_version",emptyArray<String>()).use { assertTrue(it.moveToFirst()); assertFalse(it.getString(0).isNullOrBlank()) }
                db.execSQL("CREATE TABLE sample(text TEXT NOT NULL)")
                db.execSQL("INSERT INTO sample VALUES(?)",arrayOf<Any>(marker))
            }
            val bytes=file.readBytes(); val original=bytes.copyOf()
            assertFalse(bytes.copyOfRange(0,16).contentEquals("SQLite format 3\u0000".toByteArray()))
            assertFalse(String(bytes,Charsets.ISO_8859_1).contains("HIWAR-DEVICE-TEST"))
            assertTrue(runCatching{open(wrong,false).use{it.rawQuery("SELECT text FROM sample",emptyArray<String>()).use{c->c.moveToFirst()}}}.isFailure)
            assertArrayEquals(original,file.readBytes())
            open(key,false).use{db->db.rawQuery("SELECT text FROM sample",emptyArray<String>()).use{assertTrue(it.moveToFirst());assertEquals(marker,it.getString(0))}}
        } finally {key.fill(0);wrong.fill(0);folder.deleteRecursively()}
    }
}
