import com.hiwar.core.*

// Deliberately non-cryptographic test double. Never packaged in Android app.
private class MemoryStore: RatchetLabStore {
    var data: RatchetLabSnapshot?=null
    var locked=false
    var conflict=false
    override fun load():RatchetLabSnapshot? { check(!locked);return data?.let { RatchetLabSnapshot(it.revision,it.bytes.copyOf()) } }
    override fun commit(expected:Long?,next:RatchetLabSnapshot):Boolean {
        if(locked || conflict || expected!=data?.revision)return false
        data=RatchetLabSnapshot(next.revision,next.bytes.copyOf());return true
    }
}
fun main(){
    var count=0
    fun test(name:String,run:()->Unit){run();count++;println("PASS $name")}
    fun fails(run:()->Unit){check(runCatching(run).isFailure)}
    val provider=RatchetLabProvider { byteArrayOf((it.firstOrNull()?.toInt()?:0).inc().toByte()) }
    test("initial commit") {val s=MemoryStore();check(RatchetLabController(s,provider).advance()==1L);check(s.data!!.bytes.contentEquals(byteArrayOf(1)))}
    test("restore across controller instances") {val s=MemoryStore();RatchetLabController(s,provider).advance();check(RatchetLabController(s,provider).advance()==2L);check(s.data!!.bytes[0]==2.toByte())}
    test("locked load prevents provider call") {val s=MemoryStore();s.locked=true;var called=false;fails{RatchetLabController(s,RatchetLabProvider{called=true;byteArrayOf(1)}).advance()};check(!called)}
    test("unavailable provider leaves absent state") {val s=MemoryStore();fails{RatchetLabController(s,RatchetLabProvider{error("missing library")}).advance()};check(s.data==null)}
    test("provider failure retains previous state") {val s=MemoryStore();RatchetLabController(s,provider).advance();fails{RatchetLabController(s,RatchetLabProvider{error("failure")}).advance()};check(s.data!!.revision==1L && s.data!!.bytes[0]==1.toByte())}
    test("conflict preserves committed state") {val s=MemoryStore();RatchetLabController(s,provider).advance();s.conflict=true;fails{RatchetLabController(s,provider).advance()};check(s.data!!.revision==1L)}
    test("empty output rejected") {val s=MemoryStore();fails{RatchetLabController(s,RatchetLabProvider{byteArrayOf()}).advance()};check(s.data==null)}
    test("oversized output rejected") {val s=MemoryStore();fails{RatchetLabController(s,RatchetLabProvider{ByteArray(RatchetLabController.MAX_STATE+1)}).advance()};check(s.data==null)}
    test("oversized stored input rejected") {val s=MemoryStore();s.data=RatchetLabSnapshot(1,ByteArray(RatchetLabController.MAX_STATE+1));fails{RatchetLabController(s,provider).advance()};check(s.data!!.revision==1L)}
    test("empty stored state cannot silently reinitialize") {val s=MemoryStore();s.data=RatchetLabSnapshot(1,byteArrayOf());fails{RatchetLabController(s,provider).advance()}}
    test("round limit") {val s=MemoryStore();s.data=RatchetLabSnapshot(1000,byteArrayOf(1));fails{RatchetLabController(s,provider).advance()};check(s.data!!.revision==1000L)}
    test("provider must return separate buffer") {val s=MemoryStore();RatchetLabController(s,provider).advance();fails{RatchetLabController(s,RatchetLabProvider{it}).advance()};check(s.data!!.revision==1L)}
    test("temporary arrays zeroed after commit") {val s=MemoryStore();RatchetLabController(s,provider).advance();var input=byteArrayOf();val output=byteArrayOf(8);RatchetLabController(s,RatchetLabProvider{input=it;output}).advance();check(input.all{it==0.toByte()} && output.all{it==0.toByte()});check(s.data!!.bytes[0]==8.toByte())}
    test("temporary arrays zeroed on conflict") {val s=MemoryStore();RatchetLabController(s,provider).advance();s.conflict=true;var input=byteArrayOf();val output=byteArrayOf(8);fails{RatchetLabController(s,RatchetLabProvider{input=it;output}).advance()};check(input.all{it==0.toByte()} && output.all{it==0.toByte()})}
    println("$count orchestration checks passed; no cryptographic provider executed")
}
