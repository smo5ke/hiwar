#!/usr/bin/env python3
"""Initialize a separate synthetic-data private stack, never the public one."""
import os
import runpy
from pathlib import Path

def initialize(base: Path):
    if os.name != 'posix':
        raise RuntimeError('Linux/WSL with POSIX permissions required')
    setup = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'staging/setup.py'))
    setup['initialize'](base, 'localhost', False)

if __name__ == '__main__':
    initialize(Path(__file__).resolve().parent)
    print('Private test credentials created; localhost only.')
