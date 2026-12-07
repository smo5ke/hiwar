import com.hiwar.core.IdentityTransport

fun main() {
    val host="https://api--hiwar--test.code.run"
    val key="ab".repeat(32)
    var count=0
    fun test(name:String, body:()->Boolean) { check(body()) { name }; count++; println("PASS $name") }
    fun rejects(base:String, invitation:String?)=runCatching{IdentityTransport(base,pilotKey=invitation)}.exceptionOrNull() is IllegalArgumentException
    test("valid Northflank invitation") { runCatching{IdentityTransport(host,pilotKey=key)}.isSuccess }
    test("missing invitation") { rejects(host,null) }
    test("short invitation") { rejects(host,"ab") }
    test("nonhex invitation") { rejects(host,"z".repeat(64)) }
    test("uppercase invitation") { rejects(host,key.uppercase()) }
    test("HTTP blocked") { rejects(host.replace("https:","http:"),key) }
    test("port override blocked") { rejects("$host:443",key) }
    test("path blocked") { rejects("$host/other",key) }
    test("unrelated host cannot receive invitation") { rejects("https://example.org",key) }
    test("suffix impersonation blocked") { rejects("$host.evil.org",key) }
    test("loopback invitation blocked") { rejects("https://localhost:8443",key) }
    test("existing loopback works") { runCatching{IdentityTransport("https://localhost:8443")}.isSuccess }
    test("existing tailnet works") { runCatching{IdentityTransport("https://hiwar.test.ts.net",true)}.isSuccess }
    test("invalid endpoint rejected before network") { runCatching{IdentityTransport(host,pilotKey=key).request("GET","/wrong")}.exceptionOrNull() is IllegalArgumentException }
    println("$count Northflank JVM transport checks passed (no HTTP requests)")
}
