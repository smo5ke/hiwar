"""Static/fixture guards; these do not replace Gradle and emulator execution."""
import unittest
from pathlib import Path
import zipfile
import test_apk_build_gate as fixtures
from test_apk_build_gate import v

ROOT = Path(__file__).resolve().parents[1]

class ReleasePolicy(unittest.TestCase):
    def test_opt_in_and_signing(self):
        text = (ROOT/'android/app/build.gradle.kts').read_text()
        for token in ('gradleProperty("hiwarPrivateRelease").orElse("false")',
                      'if (!privateReleaseEnabled) it.enable = false',
                      'require(signingValues.values.all', 'isDebuggable = false',
                      'identityOrigin != "https://localhost:8443"',
                      'signingConfig = signingConfigs.getByName("privateRelease")',
                      'testBuildType = if (privateReleaseEnabled) "release" else "debug"'):
            self.assertIn(token, text)
    def test_release_workflow_order(self):
        wf = (ROOT/'.github/workflows/release.yml').read_text()
        upload = wf.index('uses: actions/upload-artifact@v4')
        for token in ('Confirm private pilot', 'scripts/pilot_origin.py --github-env',
                      'scripts/build_release_apk.sh', 'test_olm_native_https.py',
                      'test_olm_recovery_https.py', 'test_internet_pilot_stack.py',
                      'test_release_apk_device.sh emulator'):
            self.assertLess(wf.index(token), upload)
        self.assertNotIn('continue-on-error', wf)
        self.assertNotIn('HIWAR-private-release-androidTest.apk', wf[upload:])
        self.assertIn('trap \'rm -f -- "$HIWAR_KEYSTORE_PATH"\' EXIT', wf)
    def test_build_checks_before_packaging(self):
        s = (ROOT/'scripts/build_release_apk.sh').read_text()
        for token in ('build_ratchet_android.sh release', ':core:test', ':app:lintRelease',
                      'verify_apk.py --bundle', 'zipalign', 'apksigner', 'jarsigner',
                      'application-debuggable', 'dump permissions'):
            self.assertLess(s.index(token), s.index('mkdir -p "$out"'))
    def test_release_instrumentation(self):
        s = (ROOT/'scripts/test_release_apk_device.sh').read_text()
        for token in ('HIWAR_DISPOSABLE_DEVICE', 'hiwarExpectedBuildType release',
                      'com.hiwar.app.test/', 'INSTRUMENTATION_CODE: -1', 'OlmEndpointDeviceTest'):
            self.assertIn(token, s)

class BundleGate(unittest.TestCase):
    def test_bundle_fixture(self):
        fixture = fixtures.ApkGate('test_valid_fixture')
        fixture.setUp()
        try:
            names = {'AndroidManifest.xml': 'base/manifest/AndroidManifest.xml',
                     'classes.dex': 'base/dex/classes.dex'}
            with zipfile.ZipFile(fixture.path, 'w') as z:
                for name, data in fixture.entries.items():
                    z.writestr(names.get(name, 'base/'+name), data)
            self.assertEqual(len(v.verify(fixture.path, bundle=True)), 4)
            with self.assertRaises(ValueError): v.verify(fixture.path)
        finally:
            fixture.doCleanups()
