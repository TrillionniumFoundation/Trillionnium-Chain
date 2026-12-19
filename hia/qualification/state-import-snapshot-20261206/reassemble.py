"""Reassemble an exact retained archive, checking every part and the whole file."""
import argparse
import hashlib
import json
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / 'archive-parts.json').read_text())
    if manifest['schema'] != 'trnm.hia.lossless-evidence-parts.v1':
        raise ValueError('Unsupported archive manifest')
    if not args.output.is_absolute():
        raise ValueError('Output must be a new absolute path')
    length = manifest['archive_bytes']
    if type(length) is not int or length <= 0:
        raise ValueError('Invalid complete archive length')
    full = hashlib.sha256()
    git = hashlib.sha1(b'blob ' + str(length).encode() + b'\0')
    offset = 0
    created = False
    try:
        with args.output.open('xb') as output:
            created = True
            for index, part in enumerate(manifest['parts']):
                if (part['index'] != index or part['offset'] != offset
                        or part['file'] != f'observations.part-{index:02d}.bin'
                        or not re.fullmatch(r'observations\.part-\d{2}\.bin', part['file'])
                        or type(part['bytes']) is not int or not 0 < part['bytes'] <= 8388608):
                    raise ValueError('Invalid ordered part extent')
                path = root / part['file']
                if path.is_symlink() or not path.is_file() or path.stat().st_size != part['bytes']:
                    raise ValueError('Missing or changed regular part: ' + part['file'])
                raw = path.read_bytes()
                oid = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
                if hashlib.sha256(raw).hexdigest() != part['sha256'] or oid != part['git_blob_sha1']:
                    raise ValueError('Part identity differs: ' + part['file'])
                output.write(raw)
                full.update(raw)
                git.update(raw)
                offset += len(raw)
            if (offset != length or full.hexdigest() != manifest['archive_sha256']
                    or git.hexdigest() != manifest['archive_git_blob_sha1']):
                raise ValueError('Reassembled archive identity differs')
        print(json.dumps({'status': 'PASS', 'bytes': offset, 'sha256': full.hexdigest(),
                          'git_blob_sha1': git.hexdigest(), 'parts': len(manifest['parts'])}, sort_keys=True))
    except BaseException:
        if created:
            args.output.unlink(missing_ok=True)
        raise


if __name__ == '__main__':
    main()
