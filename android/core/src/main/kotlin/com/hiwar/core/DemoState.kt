package com.hiwar.core

enum class Screen { WELCOME, PROFILE, CHATS, THREAD, SETTINGS }
enum class Language { AR, EN }
enum class ThemeMode { DARK, LIGHT }
enum class Health { IDLE, CHECKING, REFERENCE, FOUNDATION, UNAVAILABLE }
data class Chat(val id: Int, val ar: String, val en: String, val initials: String, val sampleAr: String, val sampleEn: String)
data class Message(val id: Long, val text: String, val outgoing: Boolean)
val sampleChats = listOf(
    Chat(1,"أحمد","Ahmed","A","أهلاً بك في تجربة حوار.","Welcome to the HIWAR preview."),
    Chat(2,"فريق المشروع","Project team","P","هذه محادثة محلية تجريبية.","This is a local sample conversation."),
    Chat(3,"نورة","Noura","N","نلتقي قريباً.","See you soon."),
    Chat(4,"ملاحظاتي","My notes","M","مساحة لتجربة الواجهة.","A space to explore the interface.")
)
data class DemoState(
    val screen: Screen = Screen.WELCOME,
    val language: Language = Language.AR,
    val theme: ThemeMode = ThemeMode.DARK,
    val name: String = "",
    val activeChat: Int? = null,
    val drafts: Map<Int, List<Message>> = emptyMap(),
    val health: Health = Health.IDLE,
    val nextId: Long = 1
) {
    fun openProfile() = if (screen == Screen.WELCOME) copy(screen = Screen.PROFILE) else this
    fun enter(name: String): DemoState {
        val clean = name.trim()
        return if (screen == Screen.PROFILE && clean.length in 1..40 && clean.none { it.isISOControl() }) copy(name = clean, screen = Screen.CHATS) else this
    }
    fun openChat(id: Int) = if (screen == Screen.CHATS && sampleChats.any { it.id == id }) copy(screen = Screen.THREAD, activeChat = id) else this
    fun openSettings() = if (screen == Screen.CHATS) copy(screen = Screen.SETTINGS) else this
    fun back() = when (screen) {
        Screen.PROFILE -> copy(screen = Screen.WELCOME)
        Screen.THREAD, Screen.SETTINGS -> copy(screen = Screen.CHATS, activeChat = null)
        else -> this
    }
    fun addLocalMessage(text: String): DemoState {
        val id = activeChat ?: return this
        val clean = text.trim()
        val existing = drafts[id].orEmpty()
        if (screen != Screen.THREAD || clean.length !in 1..2000 || existing.size >= 100) return this
        return copy(drafts = drafts + (id to (existing + Message(nextId, clean, true))), nextId = nextId + 1)
    }
    /** Local preview only: edit/delete never mutate another chat or an incoming message. */
    fun editLocalMessage(id: Long, text: String): DemoState {
        val chat = activeChat ?: return this
        val clean = text.trim()
        val rows = drafts[chat].orEmpty()
        if (screen != Screen.THREAD || clean.length !in 1..2000 || rows.none { it.id == id && it.outgoing }) return this
        return copy(drafts = drafts + (chat to rows.map { if (it.id == id) it.copy(text = clean) else it }))
    }
    fun deleteLocalMessage(id: Long): DemoState {
        val chat = activeChat ?: return this
        val rows = drafts[chat].orEmpty()
        if (screen != Screen.THREAD || rows.none { it.id == id && it.outgoing }) return this
        val remaining = rows.filterNot { it.id == id }
        return copy(drafts = if (remaining.isEmpty()) drafts - chat else drafts + (chat to remaining))
    }
    fun logout() = DemoState(language = language, theme = theme)
    fun search(query: String) = sampleChats.filter { it.ar.contains(query.trim(), true) || it.en.contains(query.trim(), true) }
}
