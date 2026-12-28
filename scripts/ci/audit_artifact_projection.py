"""Read immutable pre-redaction bytes only in memory, never extract or print them."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

from evidence_projection import (BASENAMES, EXAMPLES, PROJECTIONS, fingerprint,
                                 measured_suffix, verify_artifact_hashes)

ORIGINAL = '59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88'
TREE = '4c554367bbbff5a8a7183b30eb37a7e321a561cb'
PACKAGES = (
    'pon-client-confirmation-v1',
    'pon-closed-round-v1',
    'pon-contract-authority-v1',
    'pon-evaluation-bundle-v1',
    'pon-native-node-v1',
    'pon-native-session-v1',
    'pon-public-readiness-v1',
    'pon-v3',
    'pon-v4',
)
LOCAL = re.compile(rb'/home/[^\s)"\x27,]+')
PUBLIC = re.compile(rb'/redacted/host-path-[0-9]{8}')


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return sha256(data).hexdigest()


def original(process, path):
    process.stdin.write((ORIGINAL + ':' + path.as_posix() + '\n').encode())
    process.stdin.flush()
    header = process.stdout.readline().split()
    need(len(header) == 3 and header[1] == b'blob', 'historical artifact unavailable')
    n = int(header[2])
    need(n <= 2000000, 'projection member too large')
    raw = process.stdout.read(n)
    need(len(raw) == n and process.stdout.read(1) == b'\n', 'partial artifact')
    return raw


def campaign(root, package, batch, checked):
    rel = Path('evidence') / package
    manifest_path = rel / 'manifest.json'
    raw = original(batch, manifest_path)
    need((root / manifest_path).read_bytes() == raw, 'manifest changed')
    manifest = json.loads(raw)
    observed = {}
    pairs = []
    replacements = 0
    for name, historical in manifest['files'].items():
        file = root / rel / name
        need(file.is_file() and file.resolve() == file and file.is_relative_to(root / rel),
             'invalid path')
        current = file.read_bytes()
        value = sha(current)
        observed[name] = value
        if value == historical:
            continue
        source = original(batch, rel / name)
        need(sha(source) == historical, 'historical manifest mismatch')
        parts = LOCAL.split(source)
        need(len(parts) > 1 and parts == PUBLIC.split(current) and b'/home/' not in current,
             'non-path bytes changed')
        for before, after in zip(LOCAL.findall(source), PUBLIC.findall(current)):
            token = after.decode('ascii')
            inferred = measured_suffix(token)
            if inferred == token:
                continue
            if inferred.startswith('/'):
                need(before.endswith(inferred.encode()), 'unverified executable suffix')
            else:
                need(before.rsplit(b'/', 1)[-1] == inferred.encode(), 'unverified path name')
            checked.add(int(after[-8:]))
        replacements += len(parts) - 1
        pairs.append((name, historical, value))
    need(verify_artifact_hashes(manifest, observed) == len(pairs), 'projection')
    commit = manifest['implementation_commit']
    return dict(package=package, commit=commit, files=len(observed), changed=len(pairs),
                paths=replacements, digest=fingerprint(manifest['schema'], commit, pairs))


def audit(root):
    git = ['git', '--no-replace-objects']
    need(subprocess.check_output(git + ['rev-parse', ORIGINAL + '^{tree}'], cwd=root,
                                 text=True).strip() == TREE, 'original tree')
    with subprocess.Popen(git + ['cat-file', '--batch'], cwd=root,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as batch:
        checked = set()
        rows = [campaign(root, p, batch, checked) for p in PACKAGES]
        need(checked == set(EXAMPLES) | set(BASENAMES), 'unverified public token')
        batch.stdin.close()
        need(not batch.stdout.read(1) and batch.wait() == 0, 'original read')
    need(set(PROJECTIONS) == {r['commit'] for r in rows}, 'projection inventory')
    counts = {k: sum(row[k] for row in rows) for k in ('files', 'changed', 'paths')}
    need(counts['changed'] == 143 and counts['paths'] == 3825, 'redaction scope')
    return dict(original=ORIGINAL, tree=TREE, counts=counts, campaigns=rows,
                production_activation=False, independent_accepted=False)


def audit_costs(root):
    """Some work-cost subpackages are outside the enclosing campaign manifest."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from pon_work_cost_report import RETAINED_COSTS, verify_cost_files
    git = ['git', '--no-replace-objects']
    need(subprocess.check_output(git + ['rev-parse', ORIGINAL + '^{tree}'], cwd=root,
                                 text=True).strip() == TREE, 'original tree')
    seen = set()
    rows = []
    with subprocess.Popen(git + ['cat-file', '--batch'], cwd=root,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as batch:
        for p in ('pon-contract-authority-v1', 'pon-native-node-v1',
                  'pon-native-session-v1', 'pon-closed-round-v1'):
            rel = Path('evidence') / p / 'work-cost'
            folder = root / rel
            raw = original(batch, rel / 'manifest.json')
            need((folder / 'manifest.json').read_bytes() == raw, 'cost manifest changed')
            manifest = json.loads(raw)
            seen.add(sha(raw))
            binding = verify_cost_files(folder, manifest, False)
            need(binding is not None, 'cost projection is missing')
            replacements = 0
            for name, historical in manifest['files'].items():
                old = original(batch, rel / name)
                new = (folder / name).read_bytes()
                need(sha(old) == historical, 'original cost file')
                if name in binding[2]:
                    parts = LOCAL.split(old)
                    need(len(parts) == 2 and parts == PUBLIC.split(new)
                         and b'/home/' not in new, 'unexpected cost artifact change')
                    replacements += 1
                else:
                    need(old == new, 'unexpected cost delta')
                if name == 'execution.json':
                    src, pub = json.loads(old), json.loads(new)
                    need(src['source_commit'] == binding[0] == pub['source_commit'],
                         'cost source identity')
                    need(len(src['command']) == len(pub['command']) == 1 and
                         Path(src['command'][0]).name == 'pon_adversarial_cost',
                         'cost command identity')
                    if name in binding[2]:
                        need(pub['command'][0] == binding[1], 'cost token identity')
            rows.append(dict(package=p, manifest=sha(raw), members=len(manifest['files']),
                             changed=replacements))
        batch.stdin.close()
        need(not batch.stdout.read(1) and batch.wait() == 0, 'original read')
    need(seen == set(RETAINED_COSTS), 'cost inventory')
    need(sum(x['changed'] for x in rows) == 6, 'cost changes')
    return dict(original=ORIGINAL, tree=TREE, campaigns=rows, production_activation=False)


if __name__ == '__main__':
    function = audit_costs if sys.argv[2:] == ['--cost'] else audit
    print(json.dumps(function(Path(sys.argv[1]).resolve()), sort_keys=True, indent=2))
