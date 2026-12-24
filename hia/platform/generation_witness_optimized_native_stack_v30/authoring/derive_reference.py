"""Derive the V30 observer by changing only six metadata-label occurrences."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.platform.generation_witness_optimized_native_stack_v30.binding import need

FROZEN = ROOT / 'hia/tests/rust_generation_witness_native_stack_v27_reference.rs'
OUTPUT = ROOT / 'hia/tests/rust_generation_witness_optimized_native_stack_v30_reference.rs'
MANIFEST = HERE / 'observer-source-derivation.json'
FROZEN_IDENTITY = {'bytes': 85327,
    'sha256': '304be12fc17d0488f7b9c75ff42b7b96b819b790e9028e20e0d4391c8591bf70'}
REPLACEMENTS = (
    ('trnm-v24-v25-v26-normal', 'trnm-v30-optimized-witness', 1),
    ('trnm.witness-native-linux-descriptor-lifecycle.v27.2',
     'trnm.witness-native-linux-descriptor-lifecycle.v30', 1),
    ('"cached_signing_profile":"v24"', '"cached_signing_profile":"v28"', 2),
    ('trnm.witness-owned-linux-cached-normal.v24-v25-v26',
     'trnm.witness-owned-linux-optimized-normal.v30', 1),
    ('trnm.witness-native-linux-typed-unix-errors.v27.2',
     'trnm.witness-native-linux-typed-unix-errors.v30', 1),
)


def digest(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def derive(frozen=None):
    original = FROZEN.read_bytes() if frozen is None else frozen
    need(type(original) is bytes and digest(original) == FROZEN_IDENTITY,
         'The complete frozen V27 observer source changed')
    candidate = original
    for old, new, count in REPLACEMENTS:
        left, right = old.encode(), new.encode()
        need(candidate.count(left) == count and right not in candidate,
             'A metadata replacement is ambiguous or already applied')
        candidate = candidate.replace(left, right)
    reverse = candidate
    for old, new, count in reversed(REPLACEMENTS):
        need(reverse.count(new.encode()) == count, 'Derived metadata census changed')
        reverse = reverse.replace(new.encode(), old.encode())
    need(reverse == original, 'The observer derivation changed executable logic')
    record = {
        'schema': 'trnm.optimized-witness-observer-derivation.v30',
        'frozen_source': {'path': FROZEN.relative_to(ROOT).as_posix(), **digest(original)},
        'derived_source': {'path': OUTPUT.relative_to(ROOT).as_posix(), **digest(candidate)},
        'generator': {'path': Path(__file__).resolve().relative_to(ROOT).as_posix(),
                      **digest(Path(__file__).read_bytes())},
        'replacements': [{'old': old, 'new': new, 'occurrences': count}
                         for old, new, count in REPLACEMENTS],
        'only_metadata_labels_changed': True,
        'ordinary_cases_changed': False, 'fixed_fourteen_error_cases_changed': False,
        'message_seed_or_randomness_changed': False, 'syscall_lifecycle_changed': False,
        'original_exchange_budget_ns': 250_000_000,
        'qualification_claimed_by_derivation': False,
    }
    return candidate, record


def check(candidate=None, record=None):
    expected, metadata = derive()
    actual = OUTPUT.read_bytes() if candidate is None else candidate
    observed = json.loads(MANIFEST.read_bytes()) if record is None else record
    need(actual == expected and observed == metadata,
         'The explicit V30 observer bytes or metadata derivation differ')
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.check:
        result = check()
    else:
        subprocess.run(['bash', ROOT / 'scripts/project-preflight.sh'], cwd=ROOT, check=True)
        need(not OUTPUT.exists() and not MANIFEST.exists(), 'Refusing to overwrite a derived observer')
        candidate, result = derive()
        OUTPUT.write_bytes(candidate)
        MANIFEST.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
        check()
    print(json.dumps({'status': 'V30_OBSERVER_DERIVATION_CHECKED', **result}, sort_keys=True))


if __name__ == '__main__':
    main()
