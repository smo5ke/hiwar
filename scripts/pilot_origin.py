#!/usr/bin/env python3
"""Validate opt-in Android build settings. No credentials are accepted here."""
import argparse
import os
import re
from pathlib import Path

LABEL = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
TAILNET = re.compile(rf'https://{LABEL}\.{LABEL}\.ts\.net', re.ASCII)

NORTHFLANK = re.compile(rf'https://{LABEL}\.code\.run', re.ASCII)

RENDER = re.compile(rf'https://{LABEL}\.onrender\.com', re.ASCII)

def settings(origin: str, local: str) -> dict[str, str]:
    if local not in {'true', 'false'}:
        raise ValueError('Invalid local test flag')
    if origin and (local == 'true' or not (TAILNET.fullmatch(origin) or NORTHFLANK.fullmatch(origin) or RENDER.fullmatch(origin))):
        raise ValueError('Use either local test or a lowercase https://machine.tailnet.ts.net or https://service.code.run or https://service.onrender.com origin, without port, path or credentials')
    return {
        'ORG_GRADLE_PROJECT_hiwarIdentityOrigin': origin or ('https://localhost:8443' if local == 'true' else ''),
        'ORG_GRADLE_PROJECT_hiwarOlmReference': 'true' if origin or local == 'true' else 'false',
        'ORG_GRADLE_PROJECT_hiwarInternetPilot': 'true' if origin else 'false',
    }

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--github-env', action='store_true', required=True)
    args = p.parse_args()
    try:
        values = settings(os.environ.get('HIWAR_REQUESTED_ORIGIN', ''), os.environ.get('HIWAR_LOCAL_TEST', 'false'))
    except ValueError as exc:
        p.error(str(exc))
    with Path(os.environ['GITHUB_ENV']).open('a', encoding='utf-8') as stream:
        for key, value in values.items():
            stream.write(f'{key}={value}\n')
    print('Build mode: ' + ('private internet pilot' if values['ORG_GRADLE_PROJECT_hiwarInternetPilot']=='true' else 'local/default'))

if __name__ == '__main__':
    main()
