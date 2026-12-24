"""Offline verification of the historical files and the navigation additions."""
from pathlib import Path
import hashlib
import json
import tarfile

HERE = Path(__file__).resolve().parent
ORIGINALS = (
    ('source-gates-384220a-v1', 'source-gates-C-originals.tar.gz',
     '215d116db7dce7b7ba68803435226e546039a705a8209a75435f6ec8b582a463', 100, 66),
    ('source-gates-a5-v1', 'original-transfer.tar.gz',
     'cd366306595d653b4bea7a763e320e946f51ebd852c153e509b9b6ccbb00398a', 98, 58),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), 'duplicate key')
    return obj


def verify(location=HERE):
    report = {}
    record = json.loads((location / 'overlay.json').read_bytes(), object_pairs_hook=unique)
    require(set(record) == {row[0] for row in ORIGINALS}, 'archive names')
    for name, archive, digest, files, reviewed in ORIGINALS:
        directory = location.parent / name
        require(not directory.is_symlink(), name)
        actual = set()
        for p in directory.rglob('*'):
            require(not p.is_symlink(), str(p))
            if not p.is_dir():
                require(p.is_file(), str(p))
                actual.add(p.relative_to(directory).as_posix())
        v1 = record[name]['original']
        nav = record[name]['navigation']
        require(len(v1) == files and len(nav) == 80 and not set(v1).intersection(nav), name)
        require(set(v1).union(nav) == actual, 'unexpected or missing files in ' + name)
        require(sha((directory / archive).read_bytes()) == digest, archive)
        for path, expected in v1.items():
            require(sha((directory / path).read_bytes()) == expected, path)
        if 'archive-manifest.json' in v1:
            original = json.loads((directory / 'archive-manifest.json').read_bytes(),
                                  object_pairs_hook=unique)
            projected = {k: v for k, v in v1.items() if k != 'archive-manifest.json'}
            require(projected == {k: v['sha256'] for k, v in original['files'].items()},
                    'historical file list')
        with tarfile.open(directory / archive, 'r:gz') as package:
            def read(member):
                return package.extractfile(member).read()
            snapshot = json.loads(read('original/source-inputs.json'), object_pairs_hook=unique)
            roster = json.loads(read('original/reviewed-inputs.json'), object_pairs_hook=unique)
            require(len(roster) == reviewed and {'inputs/' + p for p in roster} ==
                    {p for p in v1 if p.startswith('inputs/')}, 'historical input roster')
            for p, item in roster.items():
                require(item['sha256'] == v1['inputs/' + p] == sha(read('inputs/' + p)), p)
        for path, expected in nav.items():
            data = (directory / path).read_bytes()
            require(path.startswith('inputs/') and sha(data) == expected, path)
            source = path[len('inputs/'):]
            if source.endswith('.md'):
                require(path + '.source' in nav, path)
                continue
            source = source.removesuffix('.md.source') + '.md' if source.endswith('.md.source') else source
            require(source not in roster, source)
            raw = b'blob ' + str(len(data)).encode() + b'\0' + data
            require(hashlib.sha1(raw, usedforsecurity=False).hexdigest() ==
                    snapshot[source]['tree_blob'], source)
        report[name] = dict(original_files=files, original_inputs=reviewed, navigation_files=len(nav))
    return report


if __name__ == '__main__':
    print(json.dumps(verify(), sort_keys=True))
