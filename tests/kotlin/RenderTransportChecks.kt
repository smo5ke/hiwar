import com.hiwar.core.IdentityTransport
fun main() {
    val host="https://hiwar-api.onrender.com"
    val key="ab".repeat(32)
    var count=0
    fun test(name:String,body:()->Boolean){check(body()){name};count++;println("PASS $name")}
    fun rejects(base:String,invitation:String?)=runCatching{IdentityTransport(base,pilotKey=invitation)}.exceptionOrNull() is IllegalArgumentException
    test("Render invite accepted"){runCatching{IdentityTransport(host,true,key)}.isSuccess}
    test("missing invite rejected"){rejects(host,null)}
    test("short invite rejected"){rejects(host,"ab")}
    test("uppercase invite rejected"){rejects(host,key.uppercase())}
    test("HTTP rejected"){rejects(host.replace("https:","http:"),key)}
    test("port override rejected"){rejects("$host:443",key)}
    test("path rejected"){rejects("$host/",key)}
    test("query rejected"){rejects("$host?q=1",key)}
    test("wrong host rejected"){rejects("$host.evil.org",key)}
    test("uppercase host rejected"){rejects("https://HIWAR.onrender.com",key)}
    test("nested hostname rejected"){rejects("https://a.b.onrender.com",key)}
    test("bare domain rejected"){rejects("https://onrender.com",key)}
    test("unrelated origin rejected"){rejects("https://example.org",key)}
    test("wrong endpoint rejected without HTTP"){runCatching{IdentityTransport(host,pilotKey=key).request("GET","/wrong")}.exceptionOrNull() is IllegalArgumentException}
    test("local warmup is no-op"){runCatching{IdentityTransport("https://localhost:8443").awaitReady()}.isSuccess}
    println("$count Render JVM policy checks passed (no hosted HTTP requests)")
}
