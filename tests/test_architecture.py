import unittest
from pathlib import Path
import re
ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    'README.md', 'SECURITY.md', 'CONTRIBUTING.md',
    'docs/PROJECT_SCOPE.md', 'docs/architecture/SYSTEM_ARCHITECTURE.md',
    'docs/architecture/ANDROID_ARCHITECTURE.md', 'docs/architecture/BACKEND_ARCHITECTURE.md',
    'docs/architecture/CRYPTOGRAPHIC_ARCHITECTURE.md', 'docs/architecture/IDENTITY_AND_KEY_MANAGEMENT.md',
    'docs/architecture/MESSAGING_PROTOCOL.md', 'docs/architecture/NO_NOTIFICATION_POLICY.md',
    'docs/threat-model/THREAT_MODEL.md', 'docs/threat-model/SECURITY_RISK_REGISTER.md',
    'docs/privacy/DATA_INVENTORY.md', 'docs/privacy/DATA_RETENTION_POLICY.md',
    'docs/SECURITY_TESTING_PLAN.md', 'docs/DEPENDENCY_EVALUATION.md',
    'docs/DEVELOPMENT_ROADMAP.md', 'docs/PHASE_0_1_REPORT.md']
class ArchitectureDocuments(unittest.TestCase):
    def test_required_documents(self):
        for name in REQUIRED:
            with self.subTest(name=name):
                self.assertGreater(len((ROOT / name).read_text()), 100)
    def test_internal_readme_links(self):
        for link in re.findall(r'\]\((docs/[^)]+)\)', (ROOT/'README.md').read_text()):
            self.assertTrue((ROOT/link).is_file(), link)
    def test_risk_register(self):
        rows = re.findall(r'^\| (R\d{2}) \|.*$', (ROOT/'docs/threat-model/SECURITY_RISK_REGISTER.md').read_text(), re.M)
        self.assertEqual(len(rows), 18)
        self.assertEqual(len(set(rows)), len(rows))
    def test_decisions(self):
        files = list((ROOT/'docs/decisions').glob('ADR-*.md'))
        self.assertEqual(len(files), 7)
        for file in files:
            self.assertIn('Status: proposed', file.read_text())
    def test_mermaid_source_blocks(self):
        for name in ['SYSTEM_ARCHITECTURE','MESSAGING_PROTOCOL']:
            data = (ROOT/f'docs/architecture/{name}.md').read_text()
            self.assertIn('```mermaid', data)
            self.assertEqual(data.count('```') % 2, 0)
    def test_no_notification_contract(self):
        data = (ROOT/'docs/architecture/NO_NOTIFICATION_POLICY.md').read_text()
        for phrase in ['No FCM', 'POST_NOTIFICATIONS', 'Do not bypass', 'not supported']:
            self.assertIn(phrase, data)
    def test_security_gate_not_claimed(self):
        data = (ROOT/'docs/SECURITY_TESTING_PLAN.md').read_text()
        self.assertEqual(data.count('Not run'), 7)
        self.assertIn('No crypto provider installed or exercised', (ROOT/'docs/PHASE_0_1_REPORT.md').read_text())
    def test_no_private_key_files(self):
        for file in ROOT.rglob('*'):
            self.assertNotIn(file.suffix, {'.pem','.key','.jks','.keystore','.p12'})
if __name__ == '__main__': unittest.main()
