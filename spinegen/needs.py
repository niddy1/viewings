#!/usr/bin/env python3
"""Which tapes still need a designed spine, and which wanted title logos have arrived.

    python3 spinegen/needs.py                 as things stand in this folder
    python3 spinegen/needs.py --since <sha>   only what is new since that commit (needs the commit fetched)

One line each: "spine <poster name>" or "logo <file name>".  Used by .github/workflows/spines.yml to decide
whether to wake Claude, and by Claude's own run (spinegen/AUTO.md).  Standard library only.
Films without a poster in posters/ (a Rec List film added from the VCR has only TMDB's address) are left out:
there is nothing here to cut a title from.
"""
import json
import re
import subprocess
import sys


def git(*a):
    return subprocess.run(['git', *a], capture_output=True, text=True, check=True).stdout


def needs(ref):
    """at a commit"""
    files = set(git('ls-tree', '-r', '--name-only', '-z', ref).split('\0'))
    out = set()
    for p in files:
        if not re.fullmatch(r'(films(-\d{4})?|vault-\d{4}s|recommendations)\.json', p):
            continue
        for f in json.loads(git('show', f'{ref}:{p}')).get('films', []):
            m = re.fullmatch(r'posters/([\w-]+)\.jpg', f.get('poster') or '')
            if m and f'posters/{m[1]}.jpg' in files and f'posters/{m[1]}-spine-b.jpg' not in files:
                out.add(f'spine {m[1]}')
    if 'data/logos-wanted.md' in files:
        for row in git('show', f'{ref}:data/logos-wanted.md').splitlines():
            m = re.match(r'\|.*`logos/([\w-]+-title)\.png`', row)
            if m:  # any picture type will do, whatever the list says
                out |= {f'logo {f[6:]}' for f in files if re.fullmatch(rf'logos/{re.escape(m[1])}\.(png|jpe?g|webp)', f)}
    return out


if __name__ == '__main__':
    now = needs('HEAD')
    if '--since' in sys.argv:
        now -= needs(sys.argv[sys.argv.index('--since') + 1])
    print('\n'.join(sorted(now)), end='\n' if now else '')
