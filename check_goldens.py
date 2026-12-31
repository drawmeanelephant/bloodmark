"""Verify the frozen IR, rendering and recipe baseline before invoking any checks."""
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PATTERNS = (
    'ir-contract/schema.json', 'ir-contract/examples/*/*.json',
    'ir-contract/roundtrip/*.json', 'ir-contract/roundtrip/inputs/**/*.bmark',
    'ir-contract/pony/*', 'render-contract/goldens/*',
    'ir-contract/repeated-includes/*.json',
    'ir-contract/repeated-includes/inputs/**/*.bmark',
    'ir-contract/escapes/*.json', 'ir-contract/escapes/inputs/**/*.bmark',
    'ir-contract/edges/*.json', 'ir-contract/edges/inputs/**/*.bmark',
    'ir-contract/citations/*.json', 'ir-contract/citations/body.html',
    'ir-contract/citations/inputs/**/*.bmark',
    'recipe-contract/cases/*/expected.json',
    'recipe-contract/cases/*/expected/*',
    'recipe-contract/cases/*/source.bmark',
    'recipe-contract/cases/*/sauces/*.bmark',
    'render-contract/islands-v1.js', 'render-contract/site-v1.css',
)


def inventory():
    records = {}
    for pattern in PATTERNS:
        for path in ROOT.glob(pattern):
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"expected regular file: {path}")
            data = path.read_bytes()
            records[path.relative_to(ROOT).as_posix()] = {
                'size': len(data), 'sha256': sha256(data).hexdigest()
            }
    return records


if __name__ == '__main__':
    expected = json.loads((ROOT / 'goldens.json').read_bytes())
    actual = inventory()
    mismatches = sorted(k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k))
    if mismatches:
        raise SystemExit('Golden inventory or bytes differ: ' + ', '.join(mismatches))
    print(f'{len(actual)} IR, rendering and recipe artifacts match the contract baseline')
