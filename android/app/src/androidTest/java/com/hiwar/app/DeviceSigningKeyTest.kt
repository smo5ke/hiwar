package com.hiwar.app

import androidx.test.ext.junit.runners.AndroidJUnit4
import com.hiwar.app.security.DeviceSigningKey
import com.hiwar.core.DeviceIdentity
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.security.KeyFactory
import java.security.KeyStore
import java.security.spec.X509EncodedKeySpec
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class DeviceSigningKeyTest {
    @Test fun hardwareKeyPersistsAndSignsBoundChallenge() {
        val account=UUID.randomUUID().toString();val session=UUID.randomUUID().toString()
        val signer=DeviceSigningKey(account)
        val store=KeyStore.getInstance("AndroidKeyStore").apply{load(null)}
        val alias="hiwar.device.sign.v1.$account"
        try {
            val pub=signer.getOrCreate();assertArrayEquals(pub,DeviceSigningKey(account).getOrCreate())
            assertNull(store.getKey(alias,null).encoded)
            val now=System.currentTimeMillis()/1000
            val c=DeviceIdentity.Challenge("enroll",UUID.randomUUID().toString(),account,session,UUID.randomUUID().toString(),null,DeviceIdentity.fingerprint(pub),DeviceIdentity.encode(ByteArray(32)),now+180)
            val sig=DeviceIdentity.decode(signer.signFirst(c,account,session,DeviceIdentity.encode(c.bytes()),now))
            val publicKey=KeyFactory.getInstance("EC").generatePublic(X509EncodedKeySpec(pub))
            assertTrue(DeviceIdentity.verify(publicKey,c.bytes(),sig))
            assertTrue(runCatching{signer.signFirst(c,account,UUID.randomUUID().toString(),DeviceIdentity.encode(c.bytes()),now)}.isFailure)
        } finally {store.deleteEntry(alias)}
    }
}
