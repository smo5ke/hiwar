#!/usr/bin/env python3
"""Initialize an isolated pilot stack; never overwrite existing secrets."""
import os, runpy
from pathlib import Path

def initialize(base: Path):
    if os.name != 'posix':
        raise RuntimeError('Run on the Linux VPS')
    setup = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'staging/setup.py'))
    setup['initialize'](base, 'localhost', False)

if __name__ == '__main__':
    initialize(Path(__file__).resolve().parent)
    print('Pilot credentials created. Loopback only; configure private Serve separately.')
