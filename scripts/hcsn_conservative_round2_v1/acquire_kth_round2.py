"""Fetch only sixty fixed KTH ZIP extents after verifying all six policy seals."""
import argparse
import binascii
import concurrent.futures
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import time
import zlib

ROSTER_SHA = 'f1db87c6b7550ea0af8b8c9718f9511042252dfcb1cd9ca514670a913a1fdfe5'
PLAN_SHA = '6ca6dc53c82c9d98bce94e450c0e64484bbafc96336ada8ae75e5bd9711f901c'
SEAL_SHA = '831b6907522a45f9c2f9478ea8fa535b4fe13829774e642350e5bb0d1c5ac4f4'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def record(path, value):
    raw = (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
    with path.open('xb') as out:
        out.write(raw);out.flush();os.fsync(out.fileno())
    return {'bytes':len(raw),'sha256':sha(raw)}


def fetch(row, first, last, target):
    header = target.with_suffix(target.suffix+'.headers')
    cap = last-first+1
    command = ['curl','--silent','--show-error','--fail','--http1.1','--location',
        '--max-time','180','--max-filesize',str(cap),'--header','If-Match: '+row['etag'],
        '--range',f'{first}-{last}','--dump-header',str(header),'--output',str(target),row['url']]
    start = time.perf_counter()
    result = subprocess.run(command,capture_output=True,text=True)
    headers = header.read_text() if header.exists() else ''
    receipt = {'returncode':result.returncode,'stderr':result.stderr,'first':first,'last':last,
        'seconds':time.perf_counter()-start,'bytes':target.stat().st_size if target.exists() else 0,
        'headers':headers,'normal_tls_verification':True}
    record(target.with_suffix(target.suffix+'.receipt.json'),receipt)
    ranges = re.findall(r'Content-Range: bytes (\d+)-(\d+)/(\d+)',headers,re.I)
    etags = re.findall(r'ETag: (.+)',headers,re.I)
    if (result.returncode!=0 or not ranges or tuple(map(int,ranges[-1]))!=(first,last,row['archive_bytes'])
            or not etags or etags[-1].strip()!=row['etag'] or receipt['bytes']!=cap):
        raise ValueError('incomplete or identity-mismatched range retained')
    return target.read_bytes()


def download(row, destination):
    started = time.perf_counter()
    result = {'name':row['name'],'success':False,'selected_member_replaced':False}
    try:
        header = fetch(row,row['offset'],row['offset']+29,destination/(row['name']+'.localheader'))
        fields = struct.unpack('<4s5H3I2H',header)
        if fields[0]!=b'PK\x03\x04' or fields[2]&1 or fields[3]!=row['method']:
            raise ValueError('unsupported ordinary local ZIP header')
        name_size, extra_size = fields[-2:]
        prefix = name_size+extra_size
        if not 0<prefix<4096:
            raise ValueError('bounded local ZIP header exceeded')
        first = row['offset']+30
        complete = fetch(row,first,first+prefix+row['compressed_bytes']-1,
                         destination/(row['name']+'.compressed'))
        if complete[:name_size].decode('utf-8')!=row['name']:
            raise ValueError('local member name differs from frozen roster')
        payload = complete[prefix:]
        if row['method']==8:
            inflater=zlib.decompressobj(-15)
            body=inflater.decompress(payload,row['uncompressed_bytes']+1)
            if not inflater.eof or inflater.unused_data or inflater.unconsumed_tail:
                raise ValueError('unexpected bounded deflate extent')
        else:
            body=payload
        if (len(body)!=row['uncompressed_bytes'] or binascii.crc32(body)&0xffffffff!=row['crc32']
                or body[:4]!=b'RIFF' or body[8:12]!=b'AVI '):
            raise ValueError('AVI byte identity or CRC mismatch')
        with (destination/row['name']).open('xb') as output:
            output.write(body);output.flush();os.fsync(output.fileno())
        result.update(success=True,bytes=len(body),sha256=sha(body),compressed_sha256=sha(payload))
    except Exception as error:
        result['error']=type(error).__name__+': '+str(error)
    result['seconds']=time.perf_counter()-started
    record(destination/(row['name']+'.result.json'),result)
    print(json.dumps(result),flush=True)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--seal',type=Path,required=True)
    args=parser.parse_args();os.umask(0o077)
    root=args.root.resolve(strict=True)
    roster_raw=(root/'source/HOLDOUT_ROSTER_ROUND2.json').read_bytes()
    plan_raw=(root/'CAPTURE_PLAN_ROUND2.json').read_bytes()
    seal_raw=args.seal.read_bytes()
    if sha(roster_raw)!=ROSTER_SHA or sha(plan_raw)!=PLAN_SHA or sha(seal_raw)!=SEAL_SHA:
        raise ValueError('immutable pre-payload identity changed')
    roster,plan,seal=map(json.loads,(roster_raw,plan_raw,seal_raw))
    if (seal['all_six_policy_selections_complete'] is not True or len(seal['policies'])!=6
            or seal['new_external_payload_acquired'] is not False
            or seal['new_external_pixels_decoded'] is not False
            or seal['source_hashes']['HOLDOUT_ROSTER_ROUND2.json']!=ROSTER_SHA):
        raise ValueError('all six pre-external selections must be sealed before acquisition')
    if (plan['roster_sha256']!=ROSTER_SHA or [row['name'] for row in plan['members']]!=roster['capture_names']
            or len(plan['members'])!=60 or sum(row['compressed_bytes'] for row in plan['members'])>256*1024**2):
        raise ValueError('frozen member roster or acquisition budget changed')
    started=datetime.now(timezone.utc).isoformat()
    if datetime.fromisoformat(started)<datetime.fromisoformat(seal['created_at']):
        raise ValueError('acquisition timestamp precedes selection seal')
    begin={'schema':'hepta.conservative-round2-acquisition-start.v1','started_at':started,
        'policy_seal_sha256':SEAL_SHA,'policy_seal_created_at':seal['created_at'],'roster_sha256':ROSTER_SHA,
        'capture_plan_sha256':PLAN_SHA,'all_six_policies_sealed_before_first_payload':True,
        'source_sha256':sha(Path(__file__).read_bytes())}
    record(root/'ACQUISITION_START.json',begin)
    destination=root/'download-v1';destination.mkdir(mode=0o700,exist_ok=False)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(lambda row:download(row,destination),plan['members']))
    value={'schema':'hepta.conservative-round2-acquisition-result.v1','completed':all(r['success'] for r in results),
        'policy_seal_sha256':SEAL_SHA,'capture_plan_sha256':PLAN_SHA,'roster_sha256':ROSTER_SHA,
        'acquisition_start':begin,'results':results,'new_pixels_decoded':False,'models_evaluated':False,
        'selected_members_replaced':False,'maximum_workers':8,'maximum_range_request_seconds':180,
        'finished_at':datetime.now(timezone.utc).isoformat()}
    identity=record(root/'DOWNLOAD_RESULT_ROUND2.json',value)
    print(json.dumps({'complete':value['completed'],'captures':len(results),'receipt':identity}),flush=True)
    if not value['completed']:raise SystemExit(2)


if __name__=='__main__':
    main()
