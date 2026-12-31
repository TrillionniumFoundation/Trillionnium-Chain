"""Resume only fixed KTH archive extents; retain all first-attempt failures."""
import argparse
import binascii
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import time
import zlib

ROOT = None
PLAN_SHA256 = 'e2cd8d3dfe4e37844715000496b3e7ca19d60f9bc775b57e289c0fa50ef87871'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def validate_headers(text, row, first, last):
    ranges = re.findall(r'Content-Range: bytes (\d+)-(\d+)/(\d+)', text, re.I)
    etags = re.findall(r'ETag: (.+)', text, re.I)
    if not ranges or tuple(map(int, ranges[-1])) != (first, last, row['archive_bytes']):
        raise ValueError('range identity mismatch')
    if not etags or etags[-1].strip() != row['etag']:
        raise ValueError('archive ETag changed')


def fetch(row, first, last, target):
    header = target.with_suffix(target.suffix + '.headers')
    cap = last - first + 1
    command = ['curl', '--silent', '--show-error', '--fail', '--http1.1', '--location',
               '--max-time', '180', '--max-filesize', str(cap), '--header',
               'If-Match: ' + row['etag'], '--range', f'{first}-{last}',
               '--dump-header', str(header), '--output', str(target), row['url']]
    began = time.monotonic()
    result = subprocess.run(command, capture_output=True, text=True)
    record = {'returncode': result.returncode, 'stderr': result.stderr,
              'first': first, 'last': last, 'seconds': time.monotonic() - began,
              'bytes': target.stat().st_size if target.exists() else 0,
              'headers': header.read_text() if header.exists() else ''}
    target.with_suffix(target.suffix + '.receipt.json').write_text(json.dumps(record, indent=2) + '\n')
    validate_headers(record['headers'], row, first, last)
    body = target.read_bytes()
    if result.returncode != 0 or len(body) != cap:
        raise RuntimeError('incomplete range retained')
    return body


def download(row, destination):
    start = time.monotonic()
    name = row['name']
    old = ROOT / 'download'
    result = {'name': name, 'success': False, 'original_attempt_unchanged': True}
    try:
        existing = old / (name + '.result.json')
        if existing.exists() and json.loads(existing.read_text())['success']:
            body = (old / name).read_bytes()
            result['retained_complete_original'] = True
        else:
            header_path = old / (name + '.localheader')
            if header_path.exists() and header_path.stat().st_size == 30:
                validate_headers(header_path.with_suffix(header_path.suffix + '.headers').read_text(),
                                 row, row['offset'], row['offset'] + 29)
                header = header_path.read_bytes()
            else:
                header = fetch(row, row['offset'], row['offset'] + 29,
                               destination / (name + '.localheader'))
            fields = struct.unpack('<4s5H3I2H', header)
            if fields[0] != b'PK\x03\x04' or fields[3] != row['method']:
                raise ValueError('local ZIP header mismatch')
            name_size, extra_size = fields[-2:]
            prefix = name_size + extra_size
            if not 0 < prefix < 4096:
                raise ValueError('bounded local header violated')
            total = prefix + row['compressed_bytes']
            first = row['offset'] + 30
            prior = old / (name + '.compressed')
            partial = b''
            if prior.exists() and prior.stat().st_size:
                validate_headers(prior.with_suffix(prior.suffix + '.headers').read_text(),
                                 row, first, first + total - 1)
                partial = prior.read_bytes()
                if len(partial) > total:
                    raise ValueError('old partial exceeds frozen extent')
            result['reused_partial_bytes'] = len(partial)
            if len(partial) < total:
                suffix = fetch(row, first + len(partial), first + total - 1,
                               destination / (name + '.suffix'))
                complete = partial + suffix
            else:
                complete = partial
            if complete[:name_size].decode('utf-8') != name:
                raise ValueError('ZIP filename mismatch')
            payload = complete[prefix:]
            body = zlib.decompress(payload, -15) if row['method'] == 8 else payload
            result['compressed_sha256'] = sha(payload)
        if (len(body) != row['uncompressed_bytes'] or
                binascii.crc32(body) & 0xffffffff != row['crc32'] or
                body[:4] != b'RIFF' or body[8:12] != b'AVI '):
            raise ValueError('original AVI identity or CRC mismatch')
        (destination / name).write_bytes(body)
        result.update(success=True, bytes=len(body), sha256=sha(body))
    except Exception as error:
        result['error'] = type(error).__name__ + ': ' + str(error)
    result['seconds'] = time.monotonic() - start
    (destination / (name + '.result.json')).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result), flush=True)
    return result


def main():
    global ROOT
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--verify-metadata-only', action='store_true')
    args = parser.parse_args()
    metadata = Path(__file__).with_name('kth_metadata')
    selection = (metadata / 'SELECTION.json').read_bytes()
    raw = (metadata / 'CAPTURE_PLAN.json').read_bytes()
    if sha(selection) != 'fb4d267492675532c7ce6aa3490b2ed8efd8c6c924fd5e4b20208c746f4c7b22':
        raise ValueError('external selection changed')
    if sha(raw) != PLAN_SHA256:
        raise ValueError('external capture plan changed')
    plan = json.loads(raw)
    if len(plan['members']) != 36 or sum(x['compressed_bytes'] for x in plan['members']) > 128 * 1024**2:
        raise ValueError('capture count or byte budget changed')
    if args.verify_metadata_only:
        print(json.dumps({'metadata_verified': True, 'members': 36, 'pixels_decoded': False,
                          'compressed_bytes': sum(x['compressed_bytes'] for x in plan['members'])}))
        return
    ROOT = args.root.resolve()
    ROOT.mkdir(parents=True, mode=0o700, exist_ok=True)
    if ROOT.stat().st_mode & 0o077:
        raise ValueError('acquisition root must be private to its owner')
    for name, body in [('SELECTION.json', selection), ('CAPTURE_PLAN.json', raw)]:
        target = ROOT / name
        if target.exists():
            if target.read_bytes() != body: raise ValueError('existing metadata differs')
        else:
            with target.open('xb') as output: output.write(body)
    sequences = ROOT / '00sequences.txt'
    if not sequences.exists():
        fetched = subprocess.run(['curl', '--silent', '--show-error', '--fail', '--location',
            '--max-time', '60', '--max-filesize', '131072',
            'https://www.csc.kth.se/cvap/actions/00sequences.txt'], capture_output=True, check=True)
        if not fetched.stdout or len(fetched.stdout) > 131072: raise ValueError('metadata byte budget')
        with sequences.open('xb') as output: output.write(fetched.stdout)
    raw = (ROOT / 'CAPTURE_PLAN.json').read_bytes()
    if sha(raw) != PLAN_SHA256:
        raise ValueError('prepixel plan changed')
    plan = json.loads(raw)
    destination = ROOT / 'download-resume-02'
    destination.mkdir(mode=0o700, exist_ok=False)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda row: download(row, destination), plan['members']))
    record = {'plan_sha256': PLAN_SHA256, 'completed': all(x['success'] for x in results),
              'results': results, 'pixels_decoded': False, 'models_evaluated': False,
              'selected_members_replaced': False, 'maximum_workers': 8,
              'maximum_request_seconds': 180, 'original_failures_retained': True}
    (ROOT / 'DOWNLOAD_RESUME_RESULT.json').write_text(json.dumps(record, indent=2) + '\n')
    print('COMPLETE', record['completed'], flush=True)


if __name__ == '__main__':
    main()
