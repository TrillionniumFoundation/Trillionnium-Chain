from pathlib import Path
import hashlib,json,re,subprocess,sys,time
root=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=False)
paths=['trillionnium/Cargo.toml','trillionnium/Cargo.lock','trillionnium/crates/trnm-pon-node/Cargo.toml','trillionnium/crates/trnm-pon-node/src/store.rs','trillionnium/crates/trnm-pon-node/src/native_account_query_tests.rs','trillionnium/crates/trnm-pon-node/tests/native_node.rs']
def hashes():return {p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in paths}
before=hashes()
(out/'sources.json').write_text(json.dumps({'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),'sha256':before,'scope':'native storage candidate; no global qualification'},indent=2)+'\n')
base=['cargo','test','--locked','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node']
stages=[('preflight',['bash','scripts/project-preflight.sh'],None),('fmt',['cargo','fmt','--manifest-path','trillionnium/Cargo.toml','--all','--','--check'],None),('metadata',['cargo','metadata','--locked','--manifest-path','trillionnium/Cargo.toml','--format-version','1','--no-deps'],None),('account-query',base+['--lib','native_account_query_tests','--','--nocapture'],15)]
for name,selector in [('readback-final-write','consumed_active_reader_refuses_a_last_callback_write'),('readback-cancellation','original_cancellation_before_and_after_a_match_is_preserved'),('readback-roles','four_original_roles_are_bounded_and_a_fifth_root_never_becomes_a_receipt'),('error-classification','persisted_state_bytes_and_root_are_local_but_progress_errors_keep_their_identity')]:stages.append((name,base+['--lib',selector,'--','--nocapture'],1))
stages += [('active-state-integration',base+['--test','native_node','test_active_state_','--','--nocapture'],2),('clippy',['cargo','clippy','--locked','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--lib','--tests','--','-D','warnings'],None)]
results=[]
for name,cmd,expected in stages:
 start=time.time()
 with (out/(name+'.stdout')).open('wb') as a,(out/(name+'.stderr')).open('wb') as b:r=subprocess.run(cmd,cwd=root,stdout=a,stderr=b)
 text=(out/(name+'.stdout')).read_text(errors='replace')
 row={'stage':name,'command':cmd,'exit_code':r.returncode,'wall_seconds':time.time()-start,'expected_tests':expected,'source_unchanged':hashes()==before}
 ok=r.returncode==0 and row['source_unchanged']
 if expected is not None:
  found=re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;',text);row['summaries']=found
  ok=ok and found==[(str(expected),'0','0')]
 if name=='metadata' and r.returncode==0:
  row['workspace_packages']=len(json.loads(text)['workspace_members']);ok=ok and row['workspace_packages']==29
 row['passed']=ok;results.append(row)
 (out/(name+'.json')).write_text(json.dumps(row,indent=2)+'\n')
 (out/'summary.json').write_text(json.dumps({'results':results,'complete':len(results)==len(stages),'all_passed':all(x['passed'] for x in results),'scope':'retained native storage tests; no TPS, WAN, crypto strength or release qualification'},indent=2)+'\n')
 print(json.dumps(row),flush=True)
 if not ok:
  print(text[-4000:]);print((out/(name+'.stderr')).read_text(errors='replace')[-6000:]);raise SystemExit(1)

