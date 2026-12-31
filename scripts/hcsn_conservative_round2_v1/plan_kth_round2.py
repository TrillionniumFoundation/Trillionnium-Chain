"""Bind the preregistered roster to existing ZIP directory bytes, without media."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import struct

ROSTER_SHA256 = 'f1db87c6b7550ea0af8b8c9718f9511042252dfcb1cd9ca514670a913a1fdfe5'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata-root', type=Path, required=True)
    parser.add_argument('--roster', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    raw = args.roster.read_bytes()
    if sha(raw) != ROSTER_SHA256:
        raise ValueError('preregistered roster changed')
    roster = json.loads(raw)
    wanted = set(roster['capture_names'])
    if len(wanted) != 60 or len(roster['capture_names']) != 60:
        raise ValueError('roster is not sixty unique captures')
    found, archives = {}, []
    for category in roster['categories']:
        metadata_raw = (args.metadata_root / (category+'.metadata.json')).read_bytes()
        metadata = json.loads(metadata_raw)
        ranges = re.findall(r'Content-Range: bytes (\d+)-(\d+)/(\d+)', metadata['headers'], re.I)
        etags = re.findall(r'ETag: (.+)', metadata['headers'], re.I)
        if len(ranges) != 1 or len(etags) != 1 or metadata['returncode'] != 0:
            raise ValueError('ambiguous retained archive metadata')
        first, last, total = map(int, ranges[0])
        declared = metadata['zip_directory']
        relative = declared['offset'] - first
        if not (0 <= relative < last-first+1 and 0 < declared['bytes'] < 65536):
            raise ValueError('directory is outside retained metadata range')
        # Read only central-directory coordinates, never the AVI payload prefix.
        fd = os.open(args.metadata_root/(category+'.tail'), os.O_RDONLY | os.O_NOFOLLOW)
        try:
            if os.fstat(fd).st_size != last-first+1:
                raise ValueError('retained range length changed')
            directory = os.pread(fd, declared['bytes'], relative)
        finally:
            os.close(fd)
        if len(directory) != declared['bytes']:
            raise ValueError('truncated central directory')
        offset, count = 0, 0
        while offset < len(directory):
            fields = struct.unpack_from('<4s6H3I5H2I', directory, offset)
            if fields[0] != b'PK\x01\x02' or fields[3] & 1 or fields[4] not in (0,8):
                raise ValueError('unsupported ordinary ZIP member')
            name_size, extra_size, comment_size = fields[10:13]
            end = offset+46+name_size+extra_size+comment_size
            if end > len(directory):
                raise ValueError('central directory record overflow')
            name = directory[offset+46:offset+46+name_size].decode('utf-8')
            if name in wanted:
                if name in found:
                    raise ValueError('duplicate selected ZIP member')
                match = re.fullmatch(r'person(\d{2})_([a-z]+)_(d[14])_uncomp\.avi', name)
                if match is None or match.group(2) != category:
                    raise ValueError('roster/category identity mismatch')
                if not (0 < fields[8] <= 16*1024**2 and 0 < fields[9] <= 32*1024**2):
                    raise ValueError('bounded selected payload exceeded')
                found[name] = {'name':name, 'category':category, 'subject':match.group(1),
                    'scenario':match.group(3), 'url':metadata['url'], 'etag':etags[0].strip(),
                    'archive_bytes':total, 'offset':fields[16], 'method':fields[4],
                    'compressed_bytes':fields[8], 'uncompressed_bytes':fields[9], 'crc32':fields[7],
                    'central_directory_sha256':sha(directory)}
            count += 1
            offset = end
        if count != declared['entries']:
            raise ValueError('retained directory entry count changed')
        archives.append({'category':category,'url':metadata['url'],'etag':etags[0].strip(),
                         'archive_bytes':total,'entries':count,'directory_sha256':sha(directory),
                         'retained_metadata_sha256':sha(metadata_raw)})
    if set(found) != wanted:
        raise ValueError('missing preregistered captures: '+repr(sorted(wanted-set(found))))
    members = [found[name] for name in roster['capture_names']]
    total = sum(row['compressed_bytes'] for row in members)
    if total > 256*1024**2:
        raise ValueError('total bounded acquisition budget exceeded')
    value = {'schema':'hepta.conservative-round2-kth-capture-plan.v1',
             'created_at':datetime.now(timezone.utc).isoformat(),'roster_sha256':ROSTER_SHA256,
             'archives':archives,'members':members,'captures':60,'total_compressed_bytes':total,
             'new_avi_payloads_fetched':0,'new_pixels_decoded':False,'models_evaluated':False,
             'only_preexisting_central_directory_ranges_read':True,
             'planner_source_sha256':sha(Path(__file__).read_bytes())}
    encoded = (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
    with args.output.open('xb') as handle:
        handle.write(encoded)
    print(json.dumps({'captures':60,'compressed_bytes':total,'plan_sha256':sha(encoded),
                      'new_avi_payloads_fetched':0,'new_pixels_decoded':False}),flush=True)


if __name__ == '__main__':
    main()
