#!/usr/bin/env python3
"""Bind retained local evidence to actual inputs; never grant independent acceptance."""
from pathlib import Path
import hashlib,json,re,subprocess

def require(ok,msg):
    if not ok:raise ValueError(msg)
# The original measurement manifest remains unchanged. These are the exact
# published projections from 4400136dd06ac9f6e96269719fc349331bb1b0da.
# Never accept an unredacted checkout or arbitrary substitute path labels.
ARCHIVE = '5d59b9540268914794a62e8fa237caf999499314'
MANIFEST_SHA256 = 'b0d8d0e3ffdd9a11b554384380e1b337e3caf463abd121b4531555d63ade3eeb'
PUBLISHED = {
    'campaign-logs/native-probes.log': '458bb5232311b4778fc1110c09d00c0b4105fce83002f8b900b647aa22bf1134',
    'campaign.json': '83bbe9521923707a0ec73fe7582170b9c7c7063e064df13823d8dd7d09a461d0',
    'native-logs/8b87fee77dde-5.log': '1b178ba2c0fadf0d9bb299fb24fcecfa2a7d04b32cff1ed103755ad6bc36b953',
    'native-logs/8b87fee77dde-6.log': 'd979e7f0f72140e90aff0b2746c7e99af361cf9f7603368de5de10f16dc3ee86',
    'native-logs/8b87fee77dde-7.log': '006442aadfefca615203d57711db75c1feb5aa3478f466a6728ad4d7e6ca5cd6',
    'native-logs/8b87fee77dde-8.log': '9ae6f1279c44beded084f5df2428da9007d4a4722fb743ceb8bdebf6b02f1a9b',
}
SOURCE_PATH = re.compile(rb'/home/[^\s)"\x27,]+')
PUBLIC_PATH = re.compile(rb'/redacted/host-path-[0-9]{8}')


def verify_projection(name, measured, retained):
    require(hashlib.sha256(retained).hexdigest() == PUBLISHED[name],
            'unexpected published evidence ' + name)
    old = SOURCE_PATH.split(measured)
    new = PUBLIC_PATH.split(retained)
    require(len(old) > 1 and old == new and b'/home/' not in retained,
            'changes beyond host-path redaction ' + name)
    return len(old) - 1


def archive_blob(process, relative):
    # Paths come from the immutable manifest. Use one process for all files.
    process.stdin.write((ARCHIVE + ':' + relative + '\n').encode())
    process.stdin.flush()
    fields = process.stdout.readline().split()
    require(len(fields) == 3 and fields[1] == b'blob' and fields[2].isdigit(),
            'historical blob unavailable, fetch measured source ' + relative)
    size = int(fields[2])
    data = process.stdout.read(size)
    require(len(data) == size and process.stdout.read(1) == b'\n',
            'incomplete historical blob ' + relative)
    return data


def verify_bindings(root, evidence, raw_manifest, manifest):
    require(hashlib.sha256(raw_manifest).hexdigest() == MANIFEST_SHA256,
            'historical evidence manifest changed')
    require(PUBLISHED.keys() <= manifest['files'].keys(), 'incomplete privacy projection')
    count = 0
    current = True
    with subprocess.Popen(['git', '--no-replace-objects', 'cat-file', '--batch'],
                          cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as git:
        require(archive_blob(git, 'evidence/pon-v1/manifest.json') == raw_manifest,
                'historical manifest mismatch')
        for relative, digest in manifest['files'].items():
            target = evidence / relative
            require(target.resolve() == target and target.is_file(), 'missing or aliased evidence')
            published = target.read_bytes()
            measured = archive_blob(git, 'evidence/pon-v1/' + relative)
            require(hashlib.sha256(measured).hexdigest() == digest,
                    'historical evidence digest mismatch ' + relative)
            if relative in PUBLISHED:
                count += verify_projection(relative, measured, published)
            else:
                require(measured == published, 'evidence digest mismatch ' + relative)
        for relative, digest in manifest['source_files_sha256'].items():
            target = (root / relative).resolve()
            require(target.is_relative_to(root), 'escaping source binding')
            measured = archive_blob(git, relative)
            require(hashlib.sha256(measured).hexdigest() == digest,
                    'stale historical evidence ' + relative)
            current = current and target.is_file() and target.read_bytes() == measured
        git.stdin.close()
        require(not git.stdout.read(1) and git.wait() == 0, 'historical read incomplete')
    require(count == 289, 'unexpected number of path replacements')
    return current, count


def validate(root,evidence=None):
    root=Path(root).resolve();evidence=Path(evidence or root/'evidence/pon-v1').resolve()
    def load(p):return json.loads((evidence/p).read_text())
    manifest_path = evidence / 'manifest.json'
    require(manifest_path.is_file() and manifest_path.resolve() == manifest_path, 'manifest alias')
    raw_manifest = manifest_path.read_bytes()
    manifest = json.loads(raw_manifest)
    require(manifest['schema']=='pon-local-evidence-files-v1'and manifest['independent_accepted']is False and manifest['production_activation']is False,'local report cannot grant acceptance')
    mandatory={'campaign.json','native-qualification.json','summary.json','work-cost.json','model-report.json','settlement-report.json','network-report.json','environment.json','artifacts/model.json','artifacts/model-work.bin','exploratory-failure/report.json','exploratory-failure/failure-record.json'}
    mandatory.update({'accepted-block/'+n for n in ['expected.json','header.bin','transaction.bin','work.bin','genesis-state.json','post-state.json']})
    require(mandatory<=set(manifest['files']),'missing positive or failed evidence')
    current_match, path_count = verify_bindings(root, evidence, raw_manifest, manifest)
    native=load('native-qualification.json');campaign=load('campaign.json');s=load('summary.json')
    require(native['head']==campaign['implementation_head_at_execution']==manifest['implementation_commit']==s['implementation_commit'],'source identity mismatch')
    require(native['all_passed']is True and native['source_unchanged']is True and all(r['returncode']==0 for r in native['results']),'native execution did not pass')
    require(campaign['all_commands_passed']is True and campaign['implementation_tree_clean']is True and len(campaign['commands'])==7 and all(r['returncode']==0 for r in campaign['commands']),'campaign did not execute every stage')
    require(campaign['production_activation']is False and campaign['independent_accepted']is False,'campaign overclaims')
    rust=next(r for r in native['results']if '--workspace'in r['command']and '--all-targets'in r['command']and r['command'][1]=='test')
    require(s['counts']['native_tests']==rust['passed'] and rust['failed']==0,'native count mismatch')
    model=load('model-report.json');settle=load('settlement-report.json');net=load('network-report.json');cost=load('work-cost.json');failure=load('exploratory-failure/report.json')
    require(s['model']['artifact']==model['models']['artifact_hash']==settle['source_model'],'model binding mismatch')
    # Same framing as the protocol, independently expressed here to avoid loading ledger dependencies.
    def framed(tag,b):
        import struct
        return hashlib.sha256(b'TRNM-PON1\0'+struct.pack('<H',len(tag))+tag+struct.pack('<I',len(b))+b).hexdigest()
    require(framed(b'artifact',(evidence/'artifacts/model.json').read_bytes())==s['model']['artifact'],'artifact bytes mismatch')
    require(model['ordinary_hepta_product_entry']is False and model['future_time_window_observed']is False and model['independent_operators']is False,'unearned model acceptance')
    require(s['model']['future_window_accepted']is False and s['model']['ordinary_hepta_entry']is False and s['model']['evaluation_reused_after_exploration']is True,'lost experimental scope')
    consumer=model['results']['consumer'];require(s['model']['composed_correct']==consumer['composed_correct']and s['model']['best_single_correct']==max(consumer['expert_correct']),'hidden control result')
    require(failure['results']['evaluation_a']['whole_gain']['score']==0 and failure['results']['evaluation_b']['whole_gain']['score']==0,'failed first experiment erased')
    require(settle['model_reward']<=settle['budget']and settle['duplicate_claim_rejected']is True and settle['consumer_paid']==0,'settlement invariant')
    require(settle['ordinary_hepta_entry']is False and settle['independent_evaluators']is False and settle['future_window_accepted']is False,'settlement overclaims')
    require(net['native_node']is False and net['independent_operators']is False and net['peer_processes']==3,'loopback is not independent deployment')
    require(cost['sample_count']==32 and cost['proof_bytes']==49188 and cost['hardness_accepted']is False,'work scope mismatch')
    for k in ['generation_ns','verification_ns','invalid_verification_ns','cheap_forgery_ns']:require(len(cost[k])==32 and all(type(n)is int and n>0 for n in cost[k]),'missing raw cost samples')
    require(s['production_activation']is False and len(s['not_accepted'])>=5,'remaining blockers erased')
    return {'evidence_files':len(manifest['files']),'source_bindings':len(manifest['source_files_sha256']),'implementation_commit':manifest['implementation_commit'],'consistency':'verified-historical','archive_commit':ARCHIVE,'redacted_files':len(PUBLISHED),'redacted_paths':path_count,'matches_current_source':current_match,'independent_accepted':False,'production_activation':False}
if __name__=='__main__':
    root=Path(__file__).resolve().parents[2];report=validate(root)
    manifest=json.loads((root/'evidence/pon-v1/manifest.json').read_text())
    tracked=set(subprocess.check_output(['git','ls-files'],cwd=root,text=True).splitlines())
    required={'evidence/pon-v1/'+name for name in manifest['files']}
    require(required<=tracked,'evidence exists locally but is absent from the Git index: '+repr(sorted(required-tracked)))
    report['tracked_artifacts_verified']=True
    print(json.dumps(report,sort_keys=True))
