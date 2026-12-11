import json, unittest, xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
A='{http://schemas.android.com/apk/res/android}'
class Phase11Layout(unittest.TestCase):
    def test_manifest_permissions_minimal(self):
        m=ET.parse(ROOT/'android/app/src/main/AndroidManifest.xml').getroot()
        self.assertEqual([x.attrib[A+'name'] for x in m.findall('uses-permission')], ['android.permission.INTERNET','android.permission.USE_BIOMETRIC'])
        self.assertEqual(m.find('application').attrib[A+'allowBackup'],'false')
        self.assertEqual(m.find('application').attrib[A+'usesCleartextTraffic'],'false')
        self.assertFalse(m.findall('.//service'))
    def test_debug_cleartext_only_local(self):
        base=ROOT/'android/app/src'
        prod=ET.parse(base/'main/res/xml/network_security_config.xml').getroot()
        debug=ET.parse(base/'debug/res/xml/network_security_config.xml').getroot()
        self.assertEqual(prod.find('base-config').attrib['cleartextTrafficPermitted'],'false')
        self.assertEqual(debug.find('base-config').attrib['cleartextTrafficPermitted'],'false')
        self.assertEqual([x.text for c in debug.findall('domain-config') if c.get('cleartextTrafficPermitted') == 'true' for x in c.findall('domain')], ['10.0.2.2'])
        self.assertEqual([x.text for c in debug.findall('domain-config') if c.get('cleartextTrafficPermitted') == 'false' for x in c.findall('domain')], ['localhost'])
        self.assertFalse(prod.findall('.//domain-config'))
    def test_release_disabled_by_default(self):
        self.assertIn('if (!privateReleaseEnabled) it.enable = false',(ROOT/'android/app/build.gradle.kts').read_text())
    def test_no_message_transport(self):
        source='\n'.join(p.read_text() for p in (ROOT/'android').rglob('*.kt') if '/src/main/' in str(p))
        self.assertNotIn('/v1/messages',source)
        self.assertNotIn('POST_NOTIFICATIONS',source)
        self.assertIn('FLAG_SECURE',source)
    def test_contract_preserved(self):
        contract=json.loads((ROOT/'protocol/openapi.json').read_text())
        self.assertIn('/health',contract['paths']); self.assertIn('/v1/messages',contract['paths'])
    def test_rust_routes_only_foundation(self):
        text=(ROOT/'backend/rust_server/src/main.rs').read_text()
        self.assertIn('route("/health"',text); self.assertIn('route("/ready"',text); self.assertNotIn('route("/v1/',text)
    def test_xml_parses(self):
        for p in (ROOT/'android').rglob('*.xml'): ET.parse(p)
if __name__=='__main__': unittest.main()
