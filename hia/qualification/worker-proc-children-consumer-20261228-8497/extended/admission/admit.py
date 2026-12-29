"""Admit the exact retained ordinary-Worker inputs into an isolated rog checkout."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import stat
import subprocess
import sys
import zipfile

ROOT = Path('/home/qian-qi/chain-proc-children-consumer-source-849732b02e3e-r2')
PACKAGE = Path('/home/qian-qi/proc-children-extended-inputs-849732b02e3e-r1.zip')
EVIDENCE = Path('/home/qian-qi/chain-proc-children-extended-input-evidence-849732b02e3e-r1')
HEAD = '21fec679889e3505e44b7b876f63101969c3d925'
SHA = '4cdbd1c9db96063dab9cc40c26543a7b357cd0b15abdffbe88615ccb7f0a419c'


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path):
    assert path.is_absolute() and path.resolve(strict=True) == path
    before = path.stat()
    assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
    raw = path.read_bytes()
    after = path.stat()
    fields = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    assert all(getattr(before, name) == getattr(after, name) for name in fields)
    return raw, identity(raw) | {'mode': stat.S_IMODE(before.st_mode)}


def write(path, raw, mode):
    assert path.is_absolute() and path.resolve() == path
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        read(path)
    temporary = path.with_name(path.name + '.849732-transfer-tmp')
    with temporary.open('xb') as stream:
        stream.write(raw)
    temporary.chmod(mode)
    os.replace(temporary, path)
    assert read(path) == (raw, identity(raw) | {'mode': mode})


def git(*args):
    return subprocess.check_output(['git', '--no-replace-objects', *args], cwd=ROOT)


def main():
    assert ROOT.resolve(strict=True) == ROOT and not EVIDENCE.exists()
    assert git('rev-parse', 'HEAD').decode().strip() == HEAD
    subprocess.run(['bash', 'scripts/project-preflight.sh'], cwd=ROOT, check=True)
    assert identity(read(PACKAGE)[0]) == {'bytes': 410956, 'sha256': SHA}
    with zipfile.ZipFile(PACKAGE) as archive:
        manifest_raw = archive.read('transfer-manifest.json')
        manifest = json.loads(manifest_raw)
        assert len(archive.namelist()) == len(set(archive.namelist()))
        assert set(archive.namelist()) == set(manifest['sources']) | {'transfer-manifest.json'}
        contents = {}
        for name, pin in manifest['sources'].items():
            pure = PurePosixPath(name)
            assert pure.as_posix() == name and not pure.is_absolute() and '..' not in pure.parts
            assert name.startswith(('source/', 'evidence/'))
            info = archive.getinfo(name)
            assert stat.S_ISREG(info.external_attr >> 16)
            raw = archive.read(name)
            assert identity(raw) | {'mode': stat.S_IMODE(info.external_attr >> 16)} == pin
            assert pin['mode'] in (0o644, 0o755)
            contents[name] = (raw, pin['mode'])
    expected = {name.removeprefix('source/'): pin for name, pin in manifest['sources'].items()
                if name.startswith('source/')}
    tracked = {}
    for row in git('ls-tree', '-r', '-z', HEAD).split(b'\0'):
        if row:
            prefix, name = row.split(b'\t', 1)
            mode, kind, oid = prefix.decode().split()
            if name.decode() in expected:
                assert kind == 'blob' and mode in ('100644', '100755')
                tracked[name.decode()] = {'git_mode': mode, 'git_oid': oid}
    before = {}
    for name in expected:
        path = ROOT / name
        if name in tracked:
            raw, pin = read(path)
            assert hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == tracked[name]['git_oid']
            assert pin['mode'] == int(tracked[name]['git_mode'], 8) & 0o7777
            before[name] = pin | tracked[name]
        else:
            assert not path.exists()
            before[name] = None
    EVIDENCE.mkdir(parents=True)
    for name, (raw, mode) in contents.items():
        path = ROOT / name.removeprefix('source/') if name.startswith('source/') else EVIDENCE / name
        write(path, raw, mode)
    write(EVIDENCE / 'transfer-manifest.json', manifest_raw, 0o644)
    sys.path.insert(0, str(ROOT))
    from hia.platform.worker_proc_children_consumer_v1 import publish as child
    from hia.platform.worker_proc_identity_consumer_v1 import publish as proc
    refresh = json.loads(contents['evidence/report.json'][0])
    assert child.verify_existing() == refresh['children_after']
    assert proc.verify_existing() == refresh['proc_identity']
    after = {name: read(ROOT / name)[1] for name in expected}
    assert after == expected
    for profile in refresh['generated'].values():
        for name, pin in profile['metadata'].items():
            raw = read(ROOT / name)[0]
            assert identity(raw) == pin
            if name.endswith('_archive.hex'):
                assert raw == git('show', HEAD + ':' + name)
    subprocess.run(['bash', 'scripts/project-preflight.sh'], cwd=ROOT, check=True)
    result = {'status': 'PASS_EXACT_EXTENDED_INPUT_ADMISSION', 'head': HEAD,
              'input_count': manifest['source_input_count'], 'publication_count': manifest['publication_count'],
              'package': {'bytes': 410956, 'sha256': SHA}, 'before_overlay': before, 'after_overlay': after,
              'children': child.verify_existing(), 'proc_identity': proc.verify_existing()}
    write(EVIDENCE / 'admission.json', (json.dumps(result, sort_keys=True, indent=2) + '\n').encode(), 0o644)
    write(EVIDENCE / 'admit.py', Path(__file__).read_bytes(), 0o644)
    print(json.dumps({'status': result['status'], 'inputs': result['input_count'], 'publications': result['publication_count']}))


if __name__ == '__main__':
    main()
