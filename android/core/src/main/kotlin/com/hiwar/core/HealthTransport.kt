package com.hiwar.core

import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URL

/** Development only: fixed emulator host, GET health, no account or content data. */
class HealthTransport(private val base: String = "http://10.0.2.2:8080") {
    init { require(base in setOf("http://10.0.2.2:8080", "http://127.0.0.1:8080", "http://127.0.0.1:18080", "http://127.0.0.1:18081")) }
    fun fetch(): String {
        val conn = URL("$base/health").openConnection(java.net.Proxy.NO_PROXY) as HttpURLConnection
        try {
            conn.requestMethod = "GET"
            conn.instanceFollowRedirects = false
            conn.connectTimeout = 3000
            conn.readTimeout = 3000
            conn.useCaches = false
            conn.setRequestProperty("Accept", "application/json")
            check(conn.responseCode == 200) { "Health unavailable" }
            check(conn.contentType?.substringBefore(';')?.trim()?.equals("application/json", true) == true) { "Unexpected content type" }
            val out = ByteArrayOutputStream()
            conn.inputStream.use { input ->
                val buffer = ByteArray(1024)
                while (true) {
                    val n = input.read(buffer)
                    if (n < 0) break
                    check(out.size() + n <= 4096) { "Health response too large" }
                    out.write(buffer, 0, n)
                }
            }
            return out.toString("UTF-8")
        } finally { conn.disconnect() }
    }
}
