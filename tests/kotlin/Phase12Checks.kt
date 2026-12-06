import com.hiwar.core.PinEnvelope
fun main() {
    var count=0
    fun test(name:String,f:()->Boolean){check(f()){name};count++;println("PASS $name")}
    val pin="42891763".toCharArray(); val key=PinEnvelope.randomKey(); val envelope=PinEnvelope.wrap(pin,key)
    test("PIN format 8-12 digits"){PinEnvelope.validPin(pin)&&PinEnvelope.validPin("123456789012".toCharArray())}
    test("reject short and long PIN"){!PinEnvelope.validPin("1234567".toCharArray())&&!PinEnvelope.validPin("1234567890123".toCharArray())}
    test("reject non-ASCII PIN"){!PinEnvelope.validPin("١٢٣٤٥٦٧٨".toCharArray())}
    test("reject repeated PIN"){!PinEnvelope.acceptableNewPin("11111111".toCharArray())&&!PinEnvelope.acceptableNewPin("12121212".toCharArray())}
    test("reject ascending and descending PIN"){!PinEnvelope.acceptableNewPin("12345678".toCharArray())&&!PinEnvelope.acceptableNewPin("09876543".toCharArray())}
    test("random 256-bit key"){key.size==32&&!key.contentEquals(PinEnvelope.randomKey())}
    test("envelope round trip"){PinEnvelope.unwrap(pin,envelope).contentEquals(key)}
    test("versioned envelope size"){envelope.size==PinEnvelope.SIZE&&envelope[0]==1.toByte()}
    test("wrong PIN rejected"){runCatching{PinEnvelope.unwrap("42891764".toCharArray(),envelope)}.isFailure}
    test("randomized envelopes"){!envelope.contentEquals(PinEnvelope.wrap(pin,key))}
    for((label,index) in listOf("salt" to 1,"nonce" to 17,"ciphertext" to 29,"tag" to envelope.lastIndex,"version" to 0)){
        test("tampered $label rejected"){val bad=envelope.copyOf();bad[index]=(bad[index].toInt() xor 1).toByte();runCatching{PinEnvelope.unwrap(pin,bad)}.isFailure}
    }
    test("truncated rejected"){runCatching{PinEnvelope.unwrap(pin,envelope.copyOf(envelope.size-1))}.isFailure}
    test("extended rejected"){runCatching{PinEnvelope.unwrap(pin,envelope+byteArrayOf(0))}.isFailure}
    test("invalid key length rejected"){runCatching{PinEnvelope.wrap(pin,ByteArray(31))}.isFailure}
    test("attempt budget 0 through 9"){(0..9).all(PinEnvelope::canAttempt)}
    test("exhausted and invalid budget rejected"){listOf(-1,10,11,Int.MAX_VALUE).none(PinEnvelope::canAttempt)}
    key.fill(0);pin.fill('\u0000');println("PASS $count checks")
}
