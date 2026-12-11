"""Static guards for the consolidated demo. Not Android UI execution tests."""
import unittest, xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/'android/app/src/main/java/com/hiwar/app'
UI=(APP/'Workspace.kt').read_text()
MAIN=(APP/'MainActivity.kt').read_text()
class ConsolidatedUi(unittest.TestCase):
    def test_four_tabs_and_account_entry(self):
        for tab in ('CHATS','CONTACTS','CALLS','SPACES'):
            self.assertIn('Tab.'+tab,UI)
        self.assertIn('NavigationBarItem',UI)
        self.assertIn('Screen.CHATS -> Workspace(s,vm)',MAIN)
        self.assertIn('openAccount',UI)
    def test_no_new_network_code_in_demo(self):
        for token in ('IdentityTransport','OlmNetworkClient','java.net','https://','startActivity','ActivityResultContracts','MediaRecorder','CameraManager'):
            self.assertNotIn(token,UI)
    def test_unimplemented_actions_are_explicit(self):
        for label in ('Preview only','not enabled','no microphone','No space is created','File encryption and upload are not enabled'):
            self.assertIn(label,UI)
        self.assertIn('enabled=false',UI)
    def test_local_edit_and_delete_use_vault_state(self):
        self.assertIn('vm.update{ if(id==null) it.addLocalMessage(draft) else it.editLocalMessage(id,draft) }',MAIN)
        self.assertIn('vm.update{it.deleteLocalMessage(m.id)}',MAIN)
        self.assertIn('vault.save(next)',MAIN)
    def test_capture_protection_in_new_dialogs(self):
        self.assertIn('FLAG_SECURE',MAIN)
        for source in (UI,MAIN):
            self.assertEqual(source.count('AlertDialog('),source.count('SecureFlagPolicy.SecureOn'))
    def test_no_added_permissions_or_release(self):
        m=ET.parse(ROOT/'android/app/src/main/AndroidManifest.xml').getroot()
        self.assertEqual({x.get('{http://schemas.android.com/apk/res/android}name') for x in m.findall('uses-permission')},{'android.permission.INTERNET','android.permission.USE_BIOMETRIC'})
        self.assertFalse(m.findall('.//service'))
        gradle=(ROOT/'android/app/build.gradle.kts').read_text()
        self.assertIn('if (!privateReleaseEnabled) it.enable = false',gradle)
        self.assertIn('https://localhost:8443',gradle)
    def test_keyboard_policy(self):
        thread=MAIN.split('@Composable private fun Thread(')[1].split('@Composable private fun Bubble(')[0]
        self.assertNotIn('.imePadding()',thread)
        self.assertIn('Modifier.fillMaxSize().imePadding()',MAIN)
        self.assertIn('maxLines=3',thread)
    def test_ci_keeps_security_gates(self):
        wf=(ROOT/'.github/workflows/ratchet-lab.yml').read_text()
        for token in ('test_olm_native_https.py','test_olm_recovery_https.py','test_debug_apk_device.sh','HIWAR-0.3.0-ui-alpha-emulator-tested-debug'):
            self.assertIn(token,wf)
if __name__=='__main__': unittest.main()
