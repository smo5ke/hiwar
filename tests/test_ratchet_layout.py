import unittest, tomllib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/'android/app/src/main/java/com/hiwar/app'
class RatchetLayout(unittest.TestCase):
    def test_pinned_provider(self):
        manifest=tomllib.loads((ROOT/'security/ratchet_lab/Cargo.toml').read_text())
        self.assertEqual(manifest['dependencies']['vodozemac']['version'],'=0.11.2')
    def test_jni_symbol(self):
        self.assertIn('Java_com_hiwar_app_security_NativeRatchetLab_nativeStep',(ROOT/'security/ratchet_lab/src/lib.rs').read_text())
        self.assertIn('external fun nativeStep',(APP/'security/NativeRatchetLab.kt').read_text())
    def test_vault_storage_transaction(self):
        part=(APP/'security/SqlCipherRatchetLabStore.kt').read_text();self.assertIn('db ?: error("Locked")',(APP/'security/Vault.kt').read_text())
        for token in ['beginTransaction()','actual!=expected','setTransactionSuccessful()','endTransaction()','state FROM ratchet_lab']:
            self.assertIn(token,part)
    def test_lab_not_chat(self):
        ui=(APP/'RatchetLabPanel.kt').read_text()
        self.assertIn('BuildConfig.DEBUG && NativeRatchetLab.available',ui)
        self.assertIn('No network or real data',ui)
        self.assertNotIn('IdentityTransport',ui)
        self.assertNotIn('TextField',ui)
    def test_release_and_notifications_unchanged(self):
        self.assertIn('if (!privateReleaseEnabled) it.enable = false',(ROOT/'android/app/build.gradle.kts').read_text())
        self.assertNotIn('POST_NOTIFICATIONS',(ROOT/'android/app/src/main/AndroidManifest.xml').read_text())
    def test_no_fallback(self):
        text=(APP/'security/NativeRatchetLab.kt').read_text()
        self.assertIn('check(available)',text)
        self.assertNotIn('Hpke(',text)
    def test_build_variant_paths(self):
        self.assertIn('app/src/debug/jniLibs',(ROOT/'scripts/build_ratchet_android.sh').read_text())
        self.assertIn('app/src/release/jniLibs',(ROOT/'scripts/build_ratchet_android.sh').read_text())
if __name__=='__main__': unittest.main()
