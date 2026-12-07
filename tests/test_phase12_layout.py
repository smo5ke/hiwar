import unittest, xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/'android/app/src/main/java/com/hiwar/app'
VAULT=(APP/'security/Vault.kt').read_text()
UI=(APP/'MainActivity.kt').read_text()
class Phase12Layout(unittest.TestCase):
    def test_encrypted_db_dependency(self):
        self.assertIn('net.zetetic:sqlcipher-android:',(ROOT/'android/app/build.gradle.kts').read_text())
        self.assertIn('net.zetetic.database.sqlcipher.SQLiteDatabase',VAULT)
        self.assertNotIn('import android.database.sqlite.SQLiteDatabase',VAULT)
    def test_keystore_policy(self):
        for token in ['AndroidKeyStore','SECURITY_LEVEL_TRUSTED_ENVIRONMENT','SECURITY_LEVEL_STRONGBOX','setUserAuthenticationParameters(0,KeyProperties.AUTH_BIOMETRIC_STRONG)']:
            self.assertIn(token,VAULT)
    def test_attempt_commit_before_unwrap(self):
        self.assertLess(VAULT.index('putInt("attempts",used+1).commit()'),VAULT.index('PinEnvelope.unwrap(pin,inner)'))
    def test_cipher_binding(self):
        self.assertIn('BiometricPrompt.CryptoObject(cipher)',UI);self.assertIn('result.cryptoObject?.cipher',UI)
    def test_lifecycle_lock(self):
        self.assertIn('override fun onStop()',UI);self.assertIn('120_000L',UI);self.assertIn('vault.close()',UI)
        self.assertIn('if(!vm.unlocked)',UI)
    def test_backup_exclusions(self):
        root=ET.parse(ROOT/'android/app/src/main/res/xml/data_extraction_rules.xml').getroot()
        for group in ['cloud-backup','device-transfer']:
            self.assertIn('sharedpref',[x.attrib['domain'] for x in root.find(group).findall('exclude')])
        self.assertIn('noBackupFilesDir',VAULT)
    def test_no_auto_recreate(self):
        self.assertIn('if(creating) !file.exists() else file.isFile',VAULT)
        self.assertIn('DatabaseErrorHandler { _, exception -> throw exception }',VAULT)
    def test_device_instrumentation_present(self):
        self.assertTrue((ROOT/'android/app/src/androidTest/java/com/hiwar/app/SqlCipherDeviceTest.kt').is_file())
if __name__=='__main__':unittest.main()
