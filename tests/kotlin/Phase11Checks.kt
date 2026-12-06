import com.hiwar.core.*
fun main(args: Array<String>) {
    var count = 0
    fun test(name:String, f:()->Boolean) { check(f()){name}; count++; println("PASS $name") }
    val init=DemoState(); val profile=init.openProfile(); val home=profile.enter("  Demo  "); val thread=home.openChat(1); val posted=thread.addLocalMessage("مرحبا")
    test("default Arabic dark welcome"){init.screen==Screen.WELCOME && init.language==Language.AR && init.theme==ThemeMode.DARK}
    test("open profile"){profile.screen==Screen.PROFILE}
    test("profile cannot be skipped"){init.enter("Demo")==init}
    test("blank profile rejected"){profile.enter("  ")==profile}
    test("oversized profile rejected"){profile.enter("x".repeat(41))==profile}
    test("control characters rejected"){profile.enter("a\nb")==profile}
    test("profile name trimmed"){home.name=="Demo" && home.screen==Screen.CHATS}
    test("unknown chat rejected"){home.openChat(500)==home}
    test("known chat opens"){thread.screen==Screen.THREAD && thread.activeChat==1}
    test("Arabic local message"){posted.drafts[1]?.single()?.text=="مرحبا"}
    test("message only inside thread"){home.addLocalMessage("x")==home}
    test("empty message rejected"){thread.addLocalMessage("  ")==thread}
    test("oversized message rejected"){thread.addLocalMessage("x".repeat(2001))==thread}
    test("chat isolation"){posted.back().openChat(2).drafts[2].isNullOrEmpty()}
    test("monotonic local ids"){posted.addLocalMessage("b").drafts[1]?.map{it.id}==listOf(1L,2L)}
    test("per-chat memory cap"){(1..101).fold(thread){s,_->s.addLocalMessage("x")}.drafts[1]?.size==100}
    test("Arabic search"){home.search("أحمد").single().id==1}
    test("English search"){home.search("  AHMED ").single().id==1}
    test("empty search"){home.search("").size==4}
    test("no matching search"){home.search("does-not-exist").isEmpty()}
    test("settings navigation"){home.openSettings().back()==home}
    test("logout clears sample data"){posted.copy(theme=ThemeMode.LIGHT,language=Language.EN,health=Health.REFERENCE).logout()==DemoState(theme=ThemeMode.LIGHT,language=Language.EN)}
    test("remote hosts blocked"){runCatching{HealthTransport("https://example.com")}.isFailure}
    if(args.contains("--http")) {
        test("real v0.3 HTTP health"){val body=HealthTransport("http://127.0.0.1:18080").fetch(); body.contains("\"status\":\"ok\"") && body.contains("\"mode\":\"local-reference\"")}
        test("redirect blocked"){runCatching{HealthTransport("http://127.0.0.1:18081").fetch()}.isFailure}
    }
    println("PASS $count checks")
}
