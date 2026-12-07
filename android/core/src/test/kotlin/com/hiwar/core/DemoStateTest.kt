package com.hiwar.core
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue
class DemoStateTest {
    @Test fun localProfile() { val s=DemoState().openProfile(); assertEquals(Screen.PROFILE,s.screen); assertEquals(s,s.enter("   ")); assertEquals(Screen.CHATS,s.enter("Demo").screen) }
    @Test fun messagesAreIsolated() { val s=DemoState().openProfile().enter("Demo").openChat(1).addLocalMessage("test"); assertEquals("test",s.drafts[1]?.single()?.text); assertTrue(s.back().openChat(2).drafts[2].isNullOrEmpty()) }
    @Test fun logoutClears() { val s=DemoState().openProfile().enter("Demo").openChat(1).addLocalMessage("test").copy(language=Language.EN); assertEquals(DemoState(language=Language.EN),s.logout()) }
    @Test fun localEditingAndDeletion() {
        val s=DemoState().openProfile().enter("Demo").openChat(1).addLocalMessage("test")
        val edited=s.editLocalMessage(1," revised ")
        assertEquals(Message(1,"revised",true),edited.drafts[1]?.single())
        assertEquals(s,s.editLocalMessage(1," "))
        assertEquals(s.back(),s.back().deleteLocalMessage(1))
        val other=s.back().openChat(2)
        assertEquals(other,other.editLocalMessage(1,"wrong"))
        assertEquals(other,other.deleteLocalMessage(1))
        val removed=edited.deleteLocalMessage(1)
        assertTrue(removed.drafts[1].isNullOrEmpty())
        assertEquals(2L,removed.addLocalMessage("again").drafts[1]?.single()?.id)
    }
    @Test fun bounds() { val s=DemoState().openProfile().enter("Demo").openChat(1); assertEquals(s,s.addLocalMessage(" ")); assertEquals(s,s.addLocalMessage("a".repeat(2001))); assertEquals(100,(1..101).fold(s){a,_->a.addLocalMessage("x")}.drafts[1]?.size) }
}
