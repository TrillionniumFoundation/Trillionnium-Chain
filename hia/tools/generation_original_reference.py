"""Build an allowlisted original Node reference in its actual genuine source root."""
import argparse,hashlib,importlib,json,os,sys,traceback
from pathlib import Path

RUST_TREE='590c080d68b458b7cfc574ed368bb7bfc271a63c'
PROFILES={
    'v11':('generation_sqlite_readback_current_v11','original-node-current-reference'),
    'v13':('generation_witness_current_v13','original-witness-current-reference'),
}
def need(ok,why):
    if not ok:raise ValueError(why)
def identity(path):
    path=Path(path);need(path.resolve(strict=True)==path and path.is_file(),'Actual regular original input required')
    raw=path.read_bytes();return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def save(path,row):
    with path.open('x') as f:json.dump(row,f,indent=2,sort_keys=True);f.write('\n')

def original_scope(root,original,execute):
    sources=original.source_snapshot(execute)
    need(execute(['git','--no-replace-objects','cat-file','-t','HEAD']).stdout==b'commit\n',
         'A genuine original commit object is required')
    ids=execute(['git','--no-replace-objects','rev-parse','HEAD','HEAD^{tree}','HEAD:trillionnium']).stdout.decode().splitlines()
    need(len(ids)==3 and ids[2]==RUST_TREE,'Actual original Node tree differs')
    entries=execute(['git','--no-replace-objects','ls-tree','-rz','HEAD','--',
                     'trillionnium','rust-toolchain.toml','.cargo']).stdout.split(b'\0')
    blobs={}
    for entry in entries:
        if not entry:continue
        header,name=entry.split(b'\t',1);mode,kind,oid=header.split();name=os.fsdecode(name)
        path=root/name;raw=path.read_bytes()
        actual=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw,usedforsecurity=False).hexdigest()
        need(kind==b'blob' and mode in (b'100644',b'100755') and oid.decode()==actual
             and bool(path.stat().st_mode&0o111)==(mode==b'100755')
             and identity(path)==sources[name],'Actual original source differs from its genuine Git blob: '+name)
        blobs[name]={'mode':mode.decode(),'blob':actual,**sources[name]}
    status=execute(['git','status','--porcelain=v1','--untracked-files=all']).stdout.decode().splitlines()
    need(not status,'A clean genuine original source checkout is required')
    return {'git':ids,'git_worktree':status,'sources':sources,'actual_original_git_blobs':blobs}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile',choices=PROFILES,required=True)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--observer',type=Path,required=True)
    parser.add_argument('--observer-sha256',required=True)
    parser.add_argument('--helper-sha256',required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--verify-existing',type=Path)
    args=parser.parse_args();root=args.root.resolve(strict=True);output=args.output
    need(output.is_absolute() and output.resolve()==output and not output.exists()
         and not output.is_relative_to(root),'Fresh external original-reference output required')
    profile,predecessor_name=PROFILES[args.profile]
    helper=root/'hia/platform'/profile/'qualify.py'
    need(identity(helper)['sha256']==args.helper_sha256 and identity(args.observer)['sha256']==args.observer_sha256,
         'Actual original helper or qualified external observer differs')
    sys.path.insert(0,str(root))
    original=importlib.import_module('hia.platform.'+profile+'.qualify')
    need(original.ROOT==root and Path(original.__file__).resolve()==helper,'Original helper loaded from wrong source domain')
    output.mkdir(mode=0o700,parents=True);execute=original.Commands(output);problem=None
    report={'schema':'trnm.original-node-reference-source-pair.v1','status':'FAIL',
            'actual_original_root':str(root),'original_profile':args.profile,
            'observer_source':str(args.observer),'observer_identity':identity(args.observer),
            'original_source_or_guard_modified':False}
    binary=output/'qualified-original-node-reference';linked=None
    try:
        report['before']=original_scope(root,original,execute)
        if args.verify_existing is not None:
            prior=json.loads(args.verify_existing.read_bytes())
            need(prior['status']=='ORIGINAL_REFERENCE_READY' and prior['source_interval_unchanged'] is True
                 and prior['actual_original_root']==str(root) and prior['original_profile']==args.profile
                 and prior['observer_source']==str(args.observer)
                 and prior['observer_identity']==report['observer_identity']
                 and prior['original_source_or_guard_modified'] is False
                 and prior['before']==prior['after']==report['before'],
                 'Actual original source differs from the fresh reference build interval')
            report.update(status='PENDING_RECHECK_INTERVAL',reference_receipt=identity(args.verify_existing))
        else:
            def paired(argv,**options):
                nonlocal linked
                answer=execute(argv,**options);command=list(map(os.fspath,argv))
                if str(original.REFERENCE) in command:
                    need(command[-3:]==[str(original.REFERENCE),'-o',str(output/predecessor_name)]
                         and linked is None,'Actual original reference link shape changed')
                    selected=[*command[:-3],str(args.observer),'-o',str(binary)];execute(selected,**options)
                    linked={'image':identity(binary),'source':identity(args.observer),'argv':selected,
                            'same_actual_fresh_original_libraries':True}
                return answer
            predecessor,build=original.original_reference(output,paired)
            need(linked is not None,'Actual external observer did not link')
            report.update(status='PENDING_SOURCE_INTERVAL',unchanged_original_build=build,
                unchanged_original_binary=identity(predecessor),external_observer=linked,binary=str(binary))
    except BaseException as error:
        problem=error;report.update(status='FAIL',error=repr(error),traceback=traceback.format_exc())
    finally:
        if 'before' in report:
            try:
                report['after']=original_scope(root,original,execute)
                need(report['before']==report['after'] and identity(helper)['sha256']==args.helper_sha256
                     and identity(args.observer)['sha256']==args.observer_sha256,'Actual original source interval changed')
                report['source_interval_unchanged']=True
            except BaseException as error:
                report.update(status='FAIL',source_interval_traceback=traceback.format_exc())
                if problem is None:problem=error
        if report['status']=='PENDING_SOURCE_INTERVAL':report['status']='ORIGINAL_REFERENCE_READY'
        if report['status']=='PENDING_RECHECK_INTERVAL':report['status']='ORIGINAL_SOURCE_RECHECK_PASS'
        report['commands']=execute.rows;save(output/'result.json',report)
    if problem is not None:raise problem
    print(json.dumps({'status':report['status'],'actual_original_root':str(root),'binary':report.get('binary')}))

if __name__=='__main__':main()
