package com.hiwar.app.security

import net.zetetic.database.sqlcipher.SQLiteDatabase
import org.json.JSONObject

/** Captures a single vault-open generation. State and history/outbox commit in one row. */
internal class OlmVaultStore(private val connection:()->SQLiteDatabase,private val owner:String,private val device:String,private val origin:String) {
    data class Snapshot(val revision:Long,val data:JSONObject)
    companion object {
        fun ensureSchema(db:SQLiteDatabase) {
            db.execSQL("CREATE TABLE IF NOT EXISTS olm_endpoint (owner TEXT NOT NULL, device TEXT NOT NULL, origin TEXT NOT NULL, revision INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(owner,device,origin))")
        }
    }
    private fun load(db:SQLiteDatabase):Snapshot?=db.rawQuery("SELECT revision,payload FROM olm_endpoint WHERE owner=? AND device=? AND origin=?",arrayOf(owner,device,origin)).use {
        if(it.moveToFirst()) Snapshot(it.getLong(0),JSONObject(it.getString(1))) else null
    }
    fun load():Snapshot?=load(connection())
    fun commit(old:Snapshot?,data:JSONObject):Snapshot {
        val payload=data.toString(); require(payload.toByteArray(Charsets.UTF_8).size<=2_097_152)
        val db=connection();db.beginTransaction()
        try {
            check(load(db)?.revision==old?.revision) {"Concurrent update"}
            val revision=(old?.revision?:0L)+1
            db.execSQL("INSERT OR REPLACE INTO olm_endpoint(owner,device,origin,revision,payload) VALUES(?,?,?,?,?)",arrayOf<Any>(owner,device,origin,revision,payload))
            db.setTransactionSuccessful();return Snapshot(revision,JSONObject(payload))
        } finally {db.endTransaction()}
    }
}
