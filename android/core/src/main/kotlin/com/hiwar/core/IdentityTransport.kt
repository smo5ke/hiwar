package com.hiwar.core

import java.io.ByteArrayOutputStream
import java.net.URI
import java.net.Proxy
import javax.net.ssl.HttpsURLConnection

/** Account-only HTTPS transport. Default JVM/platform trust and hostname verification. */
class IdentityTransport(base: String, private val allowOlmReference: Boolean = false, private val pilotKey: String? = null) {
    private val origin = URI(base).also {
        require(it.scheme == "https" && it.host != null && it.userInfo == null &&
            it.rawQuery == null && it.rawFragment == null && it.rawPath.isNullOrEmpty() &&
            (it.port == -1 || it.port in 1..65535)) { "HTTPS origin required" }
    }
    private val render = origin.host.endsWith(".onrender.com", ignoreCase = true)
    init {
        val hosted = render || origin.host.endsWith(".code.run", ignoreCase = true)
        val allowedHosted = Regex("[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\\.(?:code\\.run|onrender\\.com)")
        require(if (hosted) allowedHosted.matches(origin.host) && origin.port == -1 && pilotKey?.matches(Regex("[0-9a-f]{64}")) == true else pilotKey == null) { "Pilot key/origin mismatch" }
    }
    /** Wake a sleeping Render instance before constructing a signed command. No secrets sent. */
    fun awaitReady() {
        if (!render) return
        val conn = origin.resolve("/ready").toURL().openConnection(Proxy.NO_PROXY) as HttpsURLConnection
        try {
            conn.requestMethod = "GET"
            conn.instanceFollowRedirects = false
            conn.connectTimeout = 15000; conn.readTimeout = 75000
            conn.useCaches = false
            conn.setRequestProperty("Accept", "application/json")
            check(conn.responseCode == 200 && conn.contentType?.substringBefore(';')?.trim()?.equals("application/json", true) == true) { "Server not ready; retry manually" }
            // No automatic mutation retry; discard the health body.
        } finally { conn.disconnect() }
    }
    data class Reply(val status: Int, val body: String)
    fun request(method: String, path: String, token: String? = null, json: String? = null): Reply {
        val deviceWrite = method == "POST" && path in setOf("/v1/crypto-devices/enroll-challenge", "/v1/crypto-devices/revoke-challenge", "/v1/crypto-devices/complete")
        val deviceRead = method == "GET" && (path == "/v1/crypto-devices" || path.matches(Regex("/v1/crypto-directory/[0-9a-f-]{36}")))
        val olmWrite = allowOlmReference && method == "POST" && path == "/v1/olm-reference/command"
        require(olmWrite || deviceWrite || deviceRead || (method to path) in setOf("POST" to "/v1/auth/register", "POST" to "/v1/auth/login",
            "GET" to "/v1/auth/me", "GET" to "/v1/auth/sessions", "POST" to "/v1/auth/logout", "POST" to "/v1/auth/logout-all") ||
            (method == "DELETE" && path.matches(Regex("/v1/auth/sessions/[0-9a-f-]{36}"))))
        val credentials = path == "/v1/auth/register" || path == "/v1/auth/login"
        require(if (credentials) token == null && json != null else token?.matches(Regex("[A-Za-z0-9_-]{43}")) == true && (if (deviceWrite || olmWrite) json != null else json == null))
        val bytes = json?.toByteArray(Charsets.UTF_8)
        require(bytes == null || bytes.size <= (if (olmWrite) 16384 else 4096))
        val conn = origin.resolve(path).toURL().openConnection(Proxy.NO_PROXY) as HttpsURLConnection
        try {
            conn.requestMethod = method
            conn.instanceFollowRedirects = false
            conn.connectTimeout = if (render) 15000 else 5000; conn.readTimeout = if (render) 75000 else 5000
            conn.useCaches = false
            conn.setRequestProperty("Accept", "application/json")
            conn.setRequestProperty("Cache-Control", "no-store")
            if (pilotKey != null) conn.setRequestProperty("X-Hiwar-Pilot-Key", pilotKey)
            if (token != null) conn.setRequestProperty("Authorization", "Bearer $token")
            if (bytes != null) {
                conn.doOutput = true; conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                conn.setFixedLengthStreamingMode(bytes.size)
                conn.outputStream.use { it.write(bytes) }
            }
            val status = conn.responseCode
            check(status in 200..299 || status in 400..499) { "Unexpected response" }
            if (status == 204) return Reply(status, "")
            check(conn.contentType?.substringBefore(';')?.trim()?.equals("application/json",true) == true) { "Unexpected response" }
            val stream = if (status >= 400) conn.errorStream else conn.inputStream
            val out = ByteArrayOutputStream()
            stream?.use { input ->
                val buf = ByteArray(1024)
                while (true) {
                    val n = input.read(buf); if (n < 0) break
                    check(out.size()+n <= (if (olmWrite) 1048576 else 65536)) { "Response too large" }; out.write(buf,0,n)
                }
            }
            return Reply(status,out.toString("UTF-8"))
        } finally { bytes?.fill(0); conn.disconnect() }
    }
}
