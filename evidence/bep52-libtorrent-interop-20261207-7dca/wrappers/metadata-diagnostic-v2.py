import hashlib,json,os,pathlib,subprocess,time
root=pathlib.Path("/home/qq/chain-closure-7dcacf/bt-interop")
out=root/"trillionnium/target/bt-interop-observations"
prefix=pathlib.Path("/home/qq/chain-closure-7dcacf/bt-multi-peer/trillionnium/target/bt-interop-tools/root")
code=r"""
import hashlib,json,pathlib,libtorrent as lt
root=pathlib.Path('/home/qq/chain-closure-7dcacf/bt-interop/trillionnium/target/bt-interop-observations/attempt02-interop/export')
expected=json.loads((root/'fixture.json').read_text())
data=(root/'cell.torrent').read_bytes(); info=lt.torrent_info(str(root/'cell.torrent'))
h=info.info_hashes(); v2=h.v2
decoded=lt.bdecode(data); files=info.files()
r={'has_v2':h.has_v2(),'has_v1':h.has_v1(),'v2_str':str(v2),'v2_repr':repr(v2),'v2_type':type(v2).__name__,'v2_methods':[x for x in dir(v2) if not x.startswith('_')],'total_size':info.total_size(),'expected_payload_bytes':expected['payload_bytes'],'expected_info_hash':expected['full_v2_info_hash'],'info_bencode_sha256':hashlib.sha256(lt.bencode(decoded[b'info'])).hexdigest(),'original_info_bytes_sha256':hashlib.sha256((root/'cell.info').read_bytes()).hexdigest(),'torrent_bytes_sha256':hashlib.sha256(data).hexdigest(),'num_pieces':info.num_pieces(),'piece_length':info.piece_length(),'files':[{'index':i,'path':files.file_path(i),'size':files.file_size(i),'offset':files.file_offset(i),'flags':int(files.file_flags(i))} for i in range(files.num_files())]}
if hasattr(v2,'to_bytes'):r['v2_to_bytes_hex']=v2.to_bytes().hex()
print(json.dumps(r,sort_keys=True))
"""
env=dict(os.environ,LD_LIBRARY_PATH=str(prefix/"usr/lib/x86_64-linux-gnu"),PYTHONPATH=str(prefix/"usr/lib/python3/dist-packages"),PYTHONNOUSERSITE="1")
start=time.time();r=subprocess.run(["/usr/bin/python3","-s","-c",code],cwd=root,env=env,capture_output=True,timeout=20)
(out/"attempt02-metadata-diagnostic-v2.stdout.json").write_bytes(r.stdout);(out/"attempt02-metadata-diagnostic-v2.stderr.log").write_bytes(r.stderr)
receipt={"code":code,"start_unix_seconds":start,"end_unix_seconds":time.time(),"exit_code":r.returncode,"stdout_sha256":hashlib.sha256(r.stdout).hexdigest(),"stderr_sha256":hashlib.sha256(r.stderr).hexdigest(),"sessions_created":0,"source_changed":False}
(out/"attempt02-metadata-diagnostic-v2-receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(r.stdout.decode());print(r.stderr.decode());raise SystemExit(r.returncode)
