package com.hiwar.app.security

import org.json.JSONObject
import org.json.JSONArray

/** Separate per-device endpoint. Never substitutes HPKE or local demo messages. */
internal object NativeOlmEndpoint {
    private external fun nativeCall(request: ByteArray): ByteArray?
    fun call(request: JSONObject): JSONObject {
        check(NativeRatchetLab.available)
        val bytes=request.toString().toByteArray(Charsets.UTF_8)
        try {
            require(bytes.size in 1..1_048_576)
            val result=nativeCall(bytes) ?: error("Olm native failure")
            try { require(result.size in 1..1_048_576); return JSONObject(String(result,Charsets.UTF_8)) }
            finally {result.fill(0)}
        } finally {bytes.fill(0)}
    }
    fun array(bytes:ByteArray)=JSONArray().apply {bytes.forEach {put(it.toInt() and 255)}}
    fun bytes(a:JSONArray,max:Int):ByteArray {
        require(a.length() in 1..max)
        return ByteArray(a.length()){i -> a.getInt(i).also {require(it in 0..255)}.toByte()}
    }
}
