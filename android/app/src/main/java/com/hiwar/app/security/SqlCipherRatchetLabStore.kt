package com.hiwar.app.security

import com.hiwar.core.*
import net.zetetic.database.sqlcipher.SQLiteDatabase

/** Each call resolves the active encrypted connection; no persistent handle across locks. */
internal class SqlCipherRatchetLabStore(private val connection: () -> SQLiteDatabase) : RatchetLabStore {
    companion object {
        fun ensureSchema(db: SQLiteDatabase) { db.execSQL("CREATE TABLE IF NOT EXISTS ratchet_lab (id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL CHECK(revision BETWEEN 1 AND 1000), state BLOB NOT NULL CHECK(length(state) BETWEEN 1 AND 1048576))") }
    }
    override fun load(): RatchetLabSnapshot? {
        val opened=connection()
        return opened.rawQuery("SELECT revision,state FROM ratchet_lab WHERE id=1",emptyArray<String>()).use {
            if(it.moveToFirst()) RatchetLabSnapshot(it.getLong(0),it.getBlob(1)) else null
        }
    }
    override fun commit(expected: Long?, next: RatchetLabSnapshot): Boolean {
        val opened=connection()
        require(next.revision==(expected ?: 0L)+1 && next.revision in 1..RatchetLabController.MAX_ROUNDS)
        require(next.bytes.size in 1..RatchetLabController.MAX_STATE)
        opened.beginTransaction()
        try {
            val actual=opened.rawQuery("SELECT revision FROM ratchet_lab WHERE id=1",emptyArray<String>()).use { if(it.moveToFirst()) it.getLong(0) else null }
            if(actual!=expected) return false
            opened.execSQL("INSERT OR REPLACE INTO ratchet_lab(id,revision,state) VALUES(1,?,?)",arrayOf<Any>(next.revision,next.bytes))
            opened.setTransactionSuccessful()
            return true
        } finally { opened.endTransaction() }
    }
}
