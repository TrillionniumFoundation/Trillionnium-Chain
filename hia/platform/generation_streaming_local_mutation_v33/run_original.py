"""Run the three original public methods in a fresh external Cargo observer."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import tomllib

HERE = Path(__file__).resolve().parent
REFERENCE = 'a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c'
SERVICE = 'trillionnium/crates/trnm-service-settlement/Cargo.toml'
SOURCES = {
    SERVICE: 'd03746a3a0e9f5449b3f5641276221bde996b0f93d3160ad72f975879900649e',
    'trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs':
        '05f0896425d3495124758396c3513d52949f29550e84eef7fe9d6790715c2257',
    'trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2/recovery_checkpoint_v3.rs':
        'af4d32879a2509f2cd9877b19b69b233ca3fe609949eed04dba7942a00340618',
    'trillionnium/crates/trnm-service-settlement/src/native_budget.rs':
        'ca9cbdcf910d777d703793fcb0667426f3003c7c76b4c99feb750dc01815fe81',
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_record(path):
    raw=Path(path).read_bytes()
    return {'bytes':len(raw),'sha256':digest(raw)}


def registry(raw):
    return { (row['name'],row['version'],row['source']):row['checksum']
             for row in tomllib.loads(raw.decode())['package'] if 'source' in row }


def source_state(root):
    head=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
    clean=not subprocess.check_output(['git','-C',str(root),'status','--porcelain'],text=True)
    sources={name:digest((root/name).read_bytes()) for name in SOURCES}
    if head!=REFERENCE or not clean or sources!=SOURCES:
        raise ValueError('The original public method checkout is not the pinned clean a78 source')
    return {'head':head,'clean':clean,'source_sha256':sources,
            'lock':file_record(root/'trillionnium/Cargo.lock')}


def run(reference_root, output, input_raw):
    root=reference_root.resolve(strict=True)
    output=output.resolve()
    output.mkdir(parents=True,exist_ok=False)
    before=source_state(root)
    harness=output/'observer';harness.mkdir()
    (harness/'src').mkdir()
    shutil.copyfile(HERE/'local_original_observer.rs',harness/'src/main.rs')
    input_path=output/'input.jsonl';input_path.write_bytes(input_raw)
    expected_names=[json.loads(line)['name'] for line in input_raw.splitlines()]
    if not expected_names or len(set(expected_names))!=len(expected_names):
        raise ValueError('Original observation needs a nonempty unique fixture roster')
    source_path=str((root/SERVICE).parent)
    manifest=(
        '[package]\nname = "trnm-v33-original-observer"\nversion = "0.0.0"\n'
        'edition = "2021"\npublish = false\n\n[workspace]\n\n[dependencies]\n'
        'trnm-service-settlement = { path = '+json.dumps(source_path)+', default-features = false }\n'
        'rusqlite = { version = "=0.41.1", features = ["bundled", "fallible_uint"] }\n'
        'serde_json = "=1.0.149"\nsha2 = "=0.10.9"\n')
    (harness/'Cargo.toml').write_text(manifest)
    original_lock=(root/'trillionnium/Cargo.lock').read_bytes()
    (harness/'Cargo.lock').write_bytes(original_lock)
    target=output/'target'
    env={**os.environ,'CARGO_TARGET_DIR':str(target),'TMPDIR':str(output/'tmp')}
    (output/'tmp').mkdir()
    commands=[]

    def command(label, argv, stdin=None):
        stdout=output/(label+'.stdout.raw');stderr=output/(label+'.stderr.raw')
        began=time.monotonic_ns()
        with stdout.open('wb') as out,stderr.open('wb') as err:
            result=subprocess.run(argv,cwd=harness,env=env,input=stdin,stdout=out,stderr=err,timeout=1200)
        row={'label':label,'argv':argv,'exit_code':result.returncode,
             'elapsed_ns':time.monotonic_ns()-began,
             'stdout':file_record(stdout),'stderr':file_record(stderr)}
        commands.append(row)
        (output/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
        if result.returncode:
            raise ValueError('Original public observer command failed: '+label)
        return stdout

    metadata_path=command('metadata',['cargo','metadata','--offline','--format-version=1'])
    original_registry=registry(original_lock)
    new_registry=registry((harness/'Cargo.lock').read_bytes())
    if any(original_registry.get(key)!=row for key,row in new_registry.items()):
        raise ValueError('The external observer introduced or changed an original registry package')
    metadata=json.loads(metadata_path.read_bytes())
    package=next(p for p in metadata['packages'] if Path(p['manifest_path'])==root/SERVICE)
    node=next(n for n in metadata['resolve']['nodes'] if n['id']==package['id'])
    if node['features']:
        raise ValueError('The original public method observer activated a feature')
    command('build',['cargo','build','--offline','--locked'])
    executable=target/'debug/trnm-v33-original-observer'
    executable_before=file_record(executable)
    stdout=command('run',[str(executable),str(output/'original.sqlite')],input_raw)
    if file_record(executable)!=executable_before:
        raise ValueError('The original executable changed during observation')
    observed=[json.loads(line)['name'] for line in stdout.read_bytes().splitlines()]
    if observed!=expected_names:
        raise ValueError('The original observer did not execute the exact fixture roster')
    after=source_state(root)
    if after!=before:
        raise ValueError('Original sources changed across the execution interval')
    result={
        'schema':'trnm.generation-streaming-local-mutation-v33.original-execution.v1',
        'status':'ORIGINAL_PUBLIC_METHODS_EXECUTED_NOT_COMPARED',
        'reference_before':before,'reference_after':after,
        'observer_source':file_record(HERE/'local_original_observer.rs'),
        'input':file_record(input_path),'stdout':file_record(stdout),
        'executable':executable_before,'manifest':file_record(harness/'Cargo.toml'),
        'generated_lock':file_record(harness/'Cargo.lock'),
        'original_registry_packages':len(original_registry),'observer_registry_packages':len(new_registry),
        'registry_entries_unchanged':True,'original_service_features':node['features'],
        'cases':observed,'commands':commands,
        'public_node_qualified':False,'production_activation':False,
    }
    (output/'result.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({key:result[key] for key in ('schema','status','executable','stdout',
        'original_registry_packages','observer_registry_packages')},sort_keys=True))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-root',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,required=True)
    sources=parser.add_mutually_exclusive_group(required=True)
    sources.add_argument('--input',type=Path)
    sources.add_argument('--input-gzip',type=Path)
    args=parser.parse_args()
    raw=args.input.read_bytes() if args.input else gzip.decompress(args.input_gzip.read_bytes())
    run(args.reference_root,args.output_dir,raw)


if __name__=='__main__':main()
