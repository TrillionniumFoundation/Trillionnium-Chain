"""Decode the fixed sixty captures after the complete six-policy selection seal."""
import argparse
import binascii
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import numpy as np
from PIL import Image, __version__ as pillow_version

ROSTER_SHA='f1db87c6b7550ea0af8b8c9718f9511042252dfcb1cd9ca514670a913a1fdfe5'
PLAN_SHA='6ca6dc53c82c9d98bce94e450c0e64484bbafc96336ada8ae75e5bd9711f901c'
SEAL_SHA='831b6907522a45f9c2f9478ea8fa535b4fe13829774e642350e5bb0d1c5ac4f4'


def sha(raw):return hashlib.sha256(raw).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()


def record(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as output:
        output.write(raw);output.flush();os.fsync(output.fileno())
    return {'bytes':len(raw),'sha256':sha(raw)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--seal',type=Path,required=True)
    parser.add_argument('--ffmpeg',required=True)
    parser.add_argument('--ffprobe',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();os.umask(0o077);started=time.perf_counter()
    root=args.root.resolve(strict=True)
    roster_raw=(root/'source/HOLDOUT_ROSTER_ROUND2.json').read_bytes()
    plan_raw=(root/'CAPTURE_PLAN_ROUND2.json').read_bytes()
    seal_raw=args.seal.read_bytes()
    downloaded_raw=(root/'DOWNLOAD_RESULT_ROUND2.json').read_bytes()
    roster,plan,seal,download=map(json.loads,(roster_raw,plan_raw,seal_raw,downloaded_raw))
    if sha(roster_raw)!=ROSTER_SHA or sha(plan_raw)!=PLAN_SHA or sha(seal_raw)!=SEAL_SHA:
        raise ValueError('pre-decoding identity changed')
    if (seal['all_six_policy_selections_complete'] is not True or len(seal['policies'])!=6
            or seal['new_external_payload_acquired'] is not False or seal['new_external_pixels_decoded'] is not False
            or download['completed'] is not True or download['policy_seal_sha256']!=SEAL_SHA
            or download['capture_plan_sha256']!=PLAN_SHA or download['roster_sha256']!=ROSTER_SHA
            or download['selected_members_replaced'] is not False or download['new_pixels_decoded'] is not False
            or download['acquisition_start']['all_six_policies_sealed_before_first_payload'] is not True
            or datetime.fromisoformat(download['acquisition_start']['started_at'])<datetime.fromisoformat(seal['created_at'])):
        raise ValueError('acquisition not bound to the complete pre-payload selection')
    if len(plan['members'])!=60 or [r['name'] for r in plan['members']]!=roster['capture_names']:
        raise ValueError('fixed roster changed')
    receipts={row['name']:row for row in download['results']}
    if len(receipts)!=60 or set(receipts)!=set(roster['capture_names']):
        raise ValueError('missing or duplicate download receipt')
    for row in plan['members']:
        body=(root/'download-v1'/row['name']).read_bytes();receipt=receipts[row['name']]
        if (receipt['success'] is not True or len(body)!=receipt['bytes'] or len(body)!=row['uncompressed_bytes']
                or sha(body)!=receipt['sha256'] or binascii.crc32(body)&0xffffffff!=row['crc32']):
            raise ValueError('AVI bytes changed before first decoder')
    output=args.output.resolve();output.mkdir(parents=True,mode=0o700,exist_ok=False)
    begin={'schema':'hepta.conservative-round2-decode-start.v1','started_at':now(),
        'all_six_policies_sealed_before_first_decoder':True,'policy_seal_sha256':SEAL_SHA,
        'capture_plan_sha256':PLAN_SHA,'download_receipt_sha256':sha(downloaded_raw),
        'decoder_source_sha256':sha(Path(__file__).read_bytes())}
    record(output/'DECODE_START.json',begin)
    rows={(r['category'],r['subject'],r['scenario']):r for r in plan['members']}
    captures=[];files={};order=[]
    try:
        for category in roster['categories']:
            frames=[]
            for subject in roster['subjects']:
                for scenario in roster['scenarios']:
                    row=rows[(category,subject,scenario)];path=root/'download-v1'/row['name']
                    probe=subprocess.run([args.ffprobe,'-v','error','-show_streams','-of','json',str(path)],
                                         capture_output=True,check=True,timeout=30)
                    streams=json.loads(probe.stdout)['streams']
                    if (len(streams)!=1 or streams[0]['codec_type']!='video'
                            or (streams[0]['width'],streams[0]['height'])!=(160,120)):
                        raise ValueError('expected one 160x120 video stream without audio')
                    decoded=subprocess.run([args.ffmpeg,'-v','error','-nostdin','-threads','1','-i',str(path),
                        '-map','0:v:0','-an','-frames:v','24','-vsync','0','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],
                        capture_output=True,check=True,timeout=60)
                    if len(decoded.stdout)!=24*160*120*3:raise ValueError('expected exactly 24 RGB frames')
                    original=np.frombuffer(decoded.stdout,dtype=np.uint8).reshape(24,120,160,3)
                    resized=np.stack([np.asarray(Image.fromarray(frame).resize((32,32),Image.Resampling.BILINEAR))
                                      for frame in original])
                    if resized.dtype!=np.uint8 or resized.shape!=(24,32,32,3):raise ValueError('resized identity')
                    frames.append(resized);order.append([category,subject,scenario])
                    captures.append({'name':row['name'],'category':category,'subject':subject,'scenario':scenario,
                        'source_url':row['url'],'archive_etag':row['etag'],'avi_sha256':receipts[row['name']]['sha256'],
                        'avi_crc32':row['crc32'],'first24_rgb_sha256':sha(decoded.stdout),
                        'resized_rgb_sha256':sha(resized.tobytes()),'stream':streams[0],
                        'decode_stderr':decoded.stderr.decode('utf-8',errors='replace')})
            name='kth_'+category+'.npz'
            with (output/name).open('xb') as handle:np.savez_compressed(handle,frames=np.stack(frames))
            raw=(output/name).read_bytes()
            files[name]={'bytes':len(raw),'sha256':sha(raw),'shape':[10,24,32,32,3],'dtype':'uint8'}
            print(json.dumps({'category':category,'captures':10,**files[name]}),flush=True)
        version=subprocess.run([args.ffmpeg,'-version'],capture_output=True,text=True,check=True,timeout=15)
        manifest={'schema':'hepta.conservative-round2-external-frames.v1','files':files,'captures':captures,
            'capture_order':order,'roster_sha256':ROSTER_SHA,'policy_seal_sha256':SEAL_SHA,
            'capture_plan_sha256':PLAN_SHA,'download_receipt_sha256':sha(downloaded_raw),
            'decoder_source_sha256':sha(Path(__file__).read_bytes()),'decode_start':begin,
            'acquisition_seal_verified_before_first_payload':True,'models_evaluated':False,
            'source_members_replaced':False,'model_or_policy_changes_during_decode':False,
            'finished_at':now(),'seconds':time.perf_counter()-started,
            'environment':{'ffmpeg':version.stdout.splitlines()[0],'numpy':np.__version__,'pillow':pillow_version}}
        identity=record(output/'EXTERNAL_DATA_MANIFEST.json',manifest)
        print(json.dumps({'complete':True,'captures':len(captures),'manifest':identity}),flush=True)
    except Exception as error:
        record(output/'DECODE_FAILURE.json',{'at':now(),'error':type(error).__name__+': '+str(error),
            'completed_captures':len(captures),'source_members_replaced':False})
        raise


if __name__=='__main__':main()
