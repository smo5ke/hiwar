"""Test the verifier against synthetic ZIP/ELF fixtures, NOT real APKs."""
import importlib.util
import struct
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('verify_apk', ROOT/'scripts/verify_apk.py')
v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)


def elf(machine=183, align=16384, offset=0, va=0, ptype=1):
    b = bytearray(128)
    b[:7] = b'\x7fELF\x02\x01\x01'
    struct.pack_into('<HHI', b, 16, 3, machine, 1)
    struct.pack_into('<Q', b, 32, 64)
    struct.pack_into('<HHH', b, 52, 64, 56, 1)
    struct.pack_into('<IIQQQQQQ', b, 64, ptype, 5, offset, va, 0, 120, 120, align)
    return bytes(b)


class ApkGate(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'fixture.zip'
        self.entries={'AndroidManifest.xml':b'fixture', 'classes.dex':b'fixture'}
        self.entries.update({f'lib/{abi}/{lib}':elf(machine) for abi,machine in v.ABIS.items() for lib in v.LIBS})
    def write(self):
        with zipfile.ZipFile(self.path,'w') as z:
            for name,data in self.entries.items(): z.writestr(name,data)
    def invalid(self):
        self.write()
        with self.assertRaises(ValueError): v.verify(self.path)
    def test_valid_fixture(self):
        self.write(); self.assertEqual(len(v.verify(self.path)),4)
    def test_missing_native(self):
        del self.entries['lib/arm64-v8a/libhiwar_ratchet_lab.so']; self.invalid()
    def test_missing_sqlcipher(self):
        del self.entries['lib/x86_64/libsqlcipher.so']; self.invalid()
    def test_missing_dex(self):
        del self.entries['classes.dex']; self.invalid()
    def test_empty_manifest(self):
        self.entries['AndroidManifest.xml']=b''; self.invalid()
    def test_wrong_architecture(self):
        self.entries['lib/arm64-v8a/libsqlcipher.so']=elf(62); self.invalid()
    def test_wrong_alignment(self):
        self.entries['lib/arm64-v8a/libsqlcipher.so']=elf(align=4096); self.invalid()
    def test_non_power_of_two_alignment(self):
        self.entries['lib/arm64-v8a/libsqlcipher.so']=elf(align=24576); self.invalid()
    def test_noncongruent_address(self):
        self.entries['lib/arm64-v8a/libsqlcipher.so']=elf(va=4096); self.invalid()
    def test_truncated_elf(self):
        self.entries['lib/arm64-v8a/libsqlcipher.so']=elf()[:75]; self.invalid()
    def test_missing_load(self):
        self.entries['lib/arm64-v8a/libsqlcipher.so']=elf(ptype=2); self.invalid()
    def test_invalid_segment_length(self):
        self.entries['lib/arm64-v8a/libsqlcipher.so']=elf(offset=128); self.invalid()
    def test_unexpected_abi(self):
        self.entries['lib/armeabi-v7a/libsqlcipher.so']=elf(); self.invalid()
    def test_duplicate_entries(self):
        self.write()
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            with zipfile.ZipFile(self.path,'a') as z: z.writestr('classes.dex',b'duplicate')
        with self.assertRaises(ValueError): v.verify(self.path)
    def test_additional_library_also_checked(self):
        self.entries['lib/x86_64/libextra.so']=elf(62,4096); self.invalid()
    def test_corrupt_zip(self):
        self.path.write_bytes(b'not zip')
        with self.assertRaises(zipfile.BadZipFile): v.verify(self.path)

class BuildWiring(unittest.TestCase):
    def test_emulator_before_upload(self):
        text=(ROOT/'.github/workflows/ratchet-lab.yml').read_text()
        self.assertLess(text.index('test_debug_apk_device.sh emulator'),text.index('Upload emulator-tested debug APK'))
        self.assertNotIn('continue-on-error',text)
    def test_no_ungated_artifact_from_old_workflow(self):
        self.assertNotIn('upload-artifact',(ROOT/'.github/workflows/development.yml').read_text())
    def test_build_disables_default_release_and_filters_abis(self):
        text=(ROOT/'android/app/build.gradle.kts').read_text()
        self.assertIn('if (!privateReleaseEnabled) it.enable = false',text);self.assertIn('abiFilters += setOf("arm64-v8a", "x86_64")',text)
    def test_no_artifact_before_package_checks(self):
        text=(ROOT/'scripts/build_debug_apk.sh').read_text()
        for check in ('verify_apk.py','zipalign','apksigner','dump permissions'):
            self.assertLess(text.index(check),text.index('mkdir -p "$out"'))
    def test_distinct_hardware_gate(self):
        text=(ROOT/'scripts/test_debug_apk_device.sh').read_text()
        self.assertIn('HIWAR_DISPOSABLE_DEVICE',text)
        self.assertIn('hardware ]]; then classes+=,com.hiwar.app.DeviceSigningKeyTest',text)
        self.assertIn('INSTRUMENTATION_CODE: -1',text)
