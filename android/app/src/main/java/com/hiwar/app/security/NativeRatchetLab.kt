package com.hiwar.app.security

import com.hiwar.core.RatchetLabProvider

/** Optional debug native library. Unavailable means disabled, never fallback to HPKE. */
object NativeRatchetLab : RatchetLabProvider {
    private val loaded: Boolean by lazy {
        try { System.loadLibrary("hiwar_ratchet_lab"); true }
        catch (_: LinkageError) { false }
        catch (_: SecurityException) { false }
    }
    val available: Boolean get() = loaded
    private external fun nativeStep(previous: ByteArray): ByteArray?
    override fun step(previous: ByteArray): ByteArray {
        check(available) { "Native ratchet library unavailable" }
        return nativeStep(previous) ?: error("Native ratchet operation failed")
    }
}
