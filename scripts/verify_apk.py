#!/usr/bin/env python3
"""Inspect the actual APK/AAB ZIP and ELF load-segment alignment. Not a security audit."""
import argparse
import hashlib
import struct
import zipfile
from pathlib import Path

ABIS = {"arm64-v8a": 183, "x86_64": 62}
LIBS = {"libhiwar_ratchet_lab.so", "libsqlcipher.so"}
PAGE = 16384


def verify_elf(data: bytes, machine: int) -> None:
    # Supported ABIs are 64-bit little-endian Android ELF shared objects.
    if len(data) < 64 or data[:7] != b'\x7fELF\x02\x01\x01':
        raise ValueError('not a 64-bit little-endian ELF')
    etype, actual_machine, version = struct.unpack_from('<HHI', data, 16)
    if etype != 3 or actual_machine != machine or version != 1:
        raise ValueError('ELF type, architecture or version mismatch')
    phoff = struct.unpack_from('<Q', data, 32)[0]
    phentsize, phnum = struct.unpack_from('<HH', data, 54)
    if phentsize != 56 or not 0 < phnum <= 1024 or phoff < 64 or phoff + phentsize * phnum > len(data):
        raise ValueError('invalid ELF program header table')
    loads = 0
    for i in range(phnum):
        typ, _, off, va, _, filesz, memsz, align = struct.unpack_from('<IIQQQQQQ', data, phoff+i*phentsize)
        if typ != 1:
            continue
        loads += 1
        if off+filesz > len(data) or filesz > memsz or align < PAGE or align & (align-1) or off % align != va % align:
            raise ValueError('invalid or non-16KB-compatible ELF LOAD segment')
    if not loads:
        raise ValueError('ELF has no loadable segments')


def verify(path: Path, bundle: bool = False) -> list[str]:
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if len(set(names)) != len(names):
            raise ValueError('duplicate ZIP entries')
        if z.testzip() is not None:
            raise ValueError('ZIP CRC mismatch')
        required_files = ('base/manifest/AndroidManifest.xml', 'base/dex/classes.dex') if bundle else ('AndroidManifest.xml', 'classes.dex')
        for required in required_files:
            if required not in names or not z.getinfo(required).file_size:
                raise ValueError(f'missing {required}')
        prefix = 'base/' if bundle else ''
        native = [n for n in names if n.startswith(prefix + 'lib/') and n.endswith('.so')]
        required = {f'{prefix}lib/{abi}/{lib}' for abi in ABIS for lib in LIBS}
        if missing := required - set(native):
            raise ValueError('missing native libraries: ' + ', '.join(sorted(missing)))
        for name in native:
            parts = name.removeprefix(prefix).split('/')
            if len(parts) != 3 or parts[1] not in ABIS:
                raise ValueError('unexpected native ABI/path: ' + name)
            if z.getinfo(name).file_size > 128 * 1024 * 1024:
                raise ValueError('oversized native library')
            verify_elf(z.read(name), ABIS[parts[1]])
        return sorted(native)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('apk', type=Path)
    p.add_argument('--bundle', action='store_true', help='Verify an Android App Bundle')
    args = p.parse_args()
    try:
        for name in verify(args.apk, args.bundle): print('ELF PASS', name)
        with args.apk.open('rb') as f: print('SHA256', hashlib.file_digest(f, 'sha256').hexdigest())
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        p.exit(1, f'APK verification failed: {exc}\n')

if __name__ == '__main__': main()
