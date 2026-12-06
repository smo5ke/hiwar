import com.hiwar.core.DeviceIdentity as D
import java.security.KeyPairGenerator
import java.security.spec.ECGenParameterSpec

fun main(){
    val g=KeyPairGenerator.getInstance("EC");g.initialize(ECGenParameterSpec("secp256r1"));val k=g.generateKeyPair();val other=g.generateKeyPair()
    val a="00000000-0000-0000-0000-000000000001";val s="00000000-0000-0000-0000-000000000002";val i="00000000-0000-0000-0000-000000000003";val t="00000000-0000-0000-0000-000000000004"
    val c=D.Challenge("enroll",i,a,s,t,null,D.fingerprint(k.public.encoded),D.encode(ByteArray(32){it.toByte()}),1800000180)
    val bytes=c.bytes();val sig=D.sign(k.private,bytes);var count=0
    fun ok(b:Boolean){check(b);count++}
    fun rejects(f:()->Unit){ok(runCatching(f).isFailure)}
    ok(D.verify(k.public,bytes,sig));ok(!D.verify(other.public,bytes,sig));ok(!D.verify(k.public,bytes+byteArrayOf(1),sig))
    c.validateFirst(a,s,k.public.encoded,D.encode(bytes),1800000000);count++
    rejects{c.validateFirst(t,s,k.public.encoded,D.encode(bytes),1800000000)}
    rejects{c.validateFirst(a,t,k.public.encoded,D.encode(bytes),1800000000)}
    rejects{c.validateFirst(a,s,other.public.encoded,D.encode(bytes),1800000000)}
    rejects{c.validateFirst(a,s,k.public.encoded,D.encode(bytes),1800000180)}
    rejects{c.validateFirst(a,s,k.public.encoded,D.encode(bytes+byteArrayOf(1)),1800000000)}
    rejects{c.copy(approverId=t).validateFirst(a,s,k.public.encoded,D.encode(bytes),1800000000)}
    rejects{c.copy(nonce="abc").bytes()};rejects{c.copy(purpose="other").bytes()};rejects{D.decode("YQ==")}
    val qr=D.qrPayload(a,t,k.public.encoded);ok(D.matchesContact(qr,a,t,k.public.encoded));ok(!D.matchesContact(qr,a,t,other.public.encoded));ok(!D.matchesContact(qr,a,i,k.public.encoded));ok(!D.matchesContact(qr+"x",a,t,k.public.encoded))
    println("PASS $count JVM checks")
    println("PUBLIC="+D.encode(k.public.encoded));println("TRANSCRIPT="+D.encode(bytes));println("SIGNATURE="+D.encode(sig))
}
