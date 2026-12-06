package com.hiwar.core

/** Opaque PRIVATE state. Real provider is native vodozemac only; no fallback. */
class RatchetLabSnapshot(val revision: Long, val bytes: ByteArray)
interface RatchetLabStore {
    fun load(): RatchetLabSnapshot?
    /** Must atomically compare revision (null = absent) and commit. */
    fun commit(expected: Long?, next: RatchetLabSnapshot): Boolean
}
fun interface RatchetLabProvider {
    fun step(previous: ByteArray): ByteArray
}
class RatchetLabController(private val store: RatchetLabStore, private val provider: RatchetLabProvider) {
    companion object { const val MAX_STATE = 1_048_576; const val MAX_ROUNDS = 1000L }
    /** No output is displayed as successful until storage commits. */
    fun advance(): Long {
        val current = store.load()
        val input = current?.bytes ?: byteArrayOf()
        var output: ByteArray? = null
        try {
            require(current == null || (current.revision in 1 until MAX_ROUNDS && input.size in 1..MAX_STATE))
            val next = provider.step(input)
            output = next
            require(next.size in 1..MAX_STATE && next !== input)
            val revision = (current?.revision ?: 0L) + 1L
            check(store.commit(current?.revision, RatchetLabSnapshot(revision, next))) { "Stale or unavailable vault" }
            return revision
        } finally { input.fill(0); output?.fill(0) }
    }
}
