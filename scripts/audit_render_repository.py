"""Detect known local credentials in a candidate deployment tree and Git history."""
import argparse
import re
from pathlib import Path
import subprocess

from dotenv import dotenv_values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    root = args.destination.resolve(strict=True)
    credentials = {
        value.encode()
        for name in ('.env', '.env.cloud')
        for key, value in dotenv_values(name).items()
        if value and len(value) >= 8 and any(word in key for word in ('KEY', 'PASSWORD', 'SECRET', 'TOKEN', 'DATABASE_URL'))
    }
    rule = re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|GOCSPX-[a-zA-Z0-9_-]{16,}')

    def suspicious(data):
        return rule.search(data) or any(value in data for value in credentials)

    files = [p for p in root.rglob('*') if p.is_file() and '.git' not in p.relative_to(root).parts]
    hits = sum(bool(suspicious(p.read_bytes())) for p in files)
    history = subprocess.check_output(['git', 'rev-list', '--objects', '--all', '--no-object-names']).splitlines()
    info = subprocess.check_output(['git', 'cat-file', '--batch-check'], input=b'\n'.join(history) + b'\n')
    blobs = [line.split()[0] for line in info.splitlines() if line.split()[1] == b'blob']
    for blob in blobs:
        content = subprocess.check_output(['git', 'cat-file', 'blob', blob.decode('ascii')])
        hits += bool(suspicious(content))
    print(f'{len(files)} fichiers Cloud et {len(blobs)} blobs historiques contrôlés. Correspondances : {hits}.')
    if hits:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
