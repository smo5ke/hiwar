import unittest,tomllib,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/'android/app/src/main/java/com/hiwar/app'
class NetworkIntegrationLayout(unittest.TestCase):
    def test_native_provider_and_v2(self):
        dep=tomllib.loads((ROOT/'security/ratchet_lab/Cargo.toml').read_text())['dependencies']['vodozemac']
        self.assertEqual(dep['version'],'=0.11.2');self.assertIn('experimental-session-config',dep['features'])
        src=(ROOT/'security/ratchet_lab/src/endpoint.rs').read_text();self.assertIn('SessionConfig::version_2()',src);self.assertIn('create_inbound_session',src);self.assertIn('create_outbound_session',src);self.assertNotIn('version_1()',src)
    def test_jni_link(self):
        self.assertIn('mod endpoint;', (ROOT/'security/ratchet_lab/src/lib.rs').read_text());self.assertIn('Java_com_hiwar_app_security_NativeOlmEndpoint_nativeCall',(ROOT/'security/ratchet_lab/src/endpoint.rs').read_text());self.assertIn('external fun nativeCall',(APP/'security/NativeOlmEndpoint.kt').read_text())
    def test_commit_before_send_and_ack(self):
        src=(APP/'security/OlmNetworkClient.kt').read_text();send=src.split('fun send(text:String)')[1].split('fun sync()')[0];sync=src.split('fun sync()')[1]
        self.assertLess(send.index('store.commit(s,data)'),send.index('return retry()'));self.assertLess(sync.index('store.commit(s,data)'),sync.index('command("ack"'));self.assertIn('env.verify(p,expected,device,sig)',sync)
    def test_verified_peer_and_outbox(self):
        src=(APP/'security/OlmNetworkClient.kt').read_text();self.assertIn('verifyPrekey',src);self.assertIn('it.verify(expected)',src);self.assertIn('pendingBody',src);self.assertIn('check(!s.data.has("pending"))',src)
    def test_encrypted_vault_scope(self):
        src=(APP/'security/OlmVaultStore.kt').read_text();self.assertIn('net.zetetic.database.sqlcipher',src);self.assertIn('PRIMARY KEY(owner,device,origin)',src);self.assertIn('beginTransaction()',src);self.assertIn('load(db)?.revision==old?.revision',src);self.assertIn('setTransactionSuccessful()',src)
        vault=(APP/'security/Vault.kt').read_text();self.assertIn('check(db===opened)',vault);self.assertIn('check(opened===generation)',vault)
    def test_opt_in_and_loopback_tls(self):
        gradle=(ROOT/'android/app/build.gradle.kts').read_text();self.assertIn('orElse("false")',gradle);self.assertIn('https://localhost:8443',gradle);self.assertIn('if (!privateReleaseEnabled) it.enable = false',gradle)
        config=ET.parse(ROOT/'android/app/src/debug/res/xml/network_security_config.xml').getroot()
        for c in config.findall('domain-config'):
            if c.find('trust-anchors') is not None:
                self.assertEqual(c.find('domain').text,'localhost');self.assertEqual(c.get('cleartextTrafficPermitted'),'false')
        self.assertIn('OLM_REFERENCE_ENABLED',(APP/'AccountScreen.kt').read_text())
    def test_instrumentation_gate(self):
        text=(ROOT/'scripts/test_debug_apk_device.sh').read_text();self.assertIn('OlmEndpointDeviceTest',text);self.assertIn('expected=5',text);self.assertIn('expected=6',text)
    def test_keyboard_and_no_notification(self):
        manifest=(ROOT/'android/app/src/main/AndroidManifest.xml').read_text();self.assertIn('adjustResize',manifest);self.assertNotIn('POST_NOTIFICATIONS',manifest);self.assertIn('FLAG_SECURE',(APP/'MainActivity.kt').read_text())
if __name__=='__main__': unittest.main()
