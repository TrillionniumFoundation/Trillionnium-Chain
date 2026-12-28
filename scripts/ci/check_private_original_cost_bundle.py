#!/usr/bin/env python3
"""Offline private original cost-bundle diagnostic; not a public CI substitute.

Run only on an authorized private computer with a supplied immutable original
bundle and an independently checked source checkout. This tool never fetches
historical material, copies it into the public checkout, writes an evidence
file, signs a receipt, or emits a raw log. The original public required gate
and historical projection HOLD remain unchanged. A result is not a public gate
pass; any external signature requires a separately established trust policy.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from check_current_public_projection import (GitTree, HEX40, HEX64, ProjectionError,
                                             canonical, ishex, strict_json)
from pq_source_reader import SourceReadError, read_regular

ROOT = Path(__file__).resolve().parents[2]
VERIFIER = 'scripts/pon_work_cost_report.py'
REQUIRED = frozenset(('build.log','native-work.json','native-stderr.log','summary.json','execution.json'))
FALSE_FLAGS = ('independent_accepted','public_network_tested','honest_public_service_measured',
               'work_hardness_accepted','production_activation')
MAX_ARTIFACT = 64 * 1024 * 1024


@dataclass(frozen=True)
class CostPolicy:
    manifests: tuple[tuple[str,str],...]
    code_blobs: tuple[tuple[str,str],...]


# Exact current public metadata manifests, whose expected digests still describe
# original private bytes. No original raw artifact digest is inferred/replaced.
_POLICY = CostPolicy((
    ('pon-contract-authority-v1','e029536c2abe72eafe104cc146ae96f8bdc199bcc7578475cb1f2cea6db88744'),
    ('pon-native-session-v1','f4d2cad7c9c48725655a4cfaaccadc5c1e1a5c6ca93ef3f586bb9ccabce5678a'),
    ('pon-native-node-v1','eaa0df5a6de077d9532f8ebb70be4d2e9323c755330cf0edd48e898013310f12'),
    ('pon-closed-round-v1','af7c42f352c899bcbb802af1641af179cda15704c4291f3dbbc530872b6398f6'),
), (
    (VERIFIER,'4df15825e6483a1200eb2464f57abb6335883e1c'),
    ('scripts/ci/check_invariant_evidence.py','4d566e12bbc182adb6316fde3212874284161999'),
    ('formal/pon-nakamoto-v1/bounded_process.py','b8579d1ea76e8c84214570f3f08d84595bfc77b6'),
))


class PrivateInputError(ValueError):
    pass


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise PrivateInputError(reason)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def disjoint_roots(source: Path, private: Path) -> tuple[Path,Path]:
    a,b=Path(source).absolute(),Path(private).absolute()
    require(a.is_dir() and b.is_dir() and a.resolve(strict=True)==a and b.resolve(strict=True)==b,
            'ALIASED_OR_MISSING_ROOT')
    require(not (a.is_relative_to(b) or b.is_relative_to(a)), 'PRIVATE_ROOT_MUST_BE_DISJOINT_FROM_SOURCE')
    return a,b


def read_private(root: Path, relative: str) -> bytes:
    try:
        return read_regular(root, relative, MAX_ARTIFACT)
    except SourceReadError as exc:
        # Never expose private pathname, raw bytes, or provider details in a receipt.
        raise PrivateInputError('PRIVATE_ARTIFACT_UNAVAILABLE_OR_UNSAFE') from exc


def manifest_contract(raw: bytes) -> dict:
    data = strict_json(raw)
    require(data.get('schema')=='pon-native-cost-files-v1' and all(data.get(k) is False for k in FALSE_FLAGS),
            'ORIGINAL_MANIFEST_SCOPE')
    files=data.get('files')
    require(type(files) is dict and set(files)==REQUIRED and all(ishex(v,HEX64) for v in files.values()),
            'ORIGINAL_MANIFEST_MEMBERS')
    return data


def snapshot_private(g: GitTree, private: Path, policy: CostPolicy) -> list[dict]:
    reports=[]
    for package,expected_manifest in policy.manifests:
        base=f'evidence/{package}/work-cost/'
        public=g.read_current(base+'manifest.json')
        require(sha(public)==expected_manifest,'UNREVIEWED_PUBLIC_ORIGINAL_MANIFEST')
        manifest=manifest_contract(public)
        private_manifest=read_private(private,base+'manifest.json')
        require(private_manifest==public,'PRIVATE_MANIFEST_DIFFERS_FROM_PUBLIC_PIN')
        execution=None
        ledger=[]
        for name,expected in sorted(manifest['files'].items()):
            raw=read_private(private,base+name)
            require(sha(raw)==expected,'PRIVATE_ORIGINAL_ARTIFACT_DIGEST_MISMATCH')
            ledger.append([name,len(raw),expected])
            if name=='execution.json':
                execution=strict_json(raw)
        require(type(execution) is dict and execution.get('schema')=='pon-native-cost-execution-v1',
                'MEASURED_EXECUTION_MANIFEST_SCHEMA')
        commit,tree=execution.get('source_commit'),execution.get('source_tree')
        require(ishex(commit,HEX40) and ishex(tree,HEX40),'MEASURED_SOURCE_IDENTITY')
        pins=execution.get('source_files_sha256')
        require(type(pins) is dict and len(pins)>0 and all(ishex(v,HEX64) for v in pins.values()),
                'MEASURED_SOURCE_PIN_METADATA')
        reports.append({'package':package,'original_manifest_sha256':expected_manifest,
                        'original_artifact_count':len(ledger),'original_artifact_digest_ledger_sha256':sha(canonical(ledger)),
                        'declared_measured_commit':commit,'declared_measured_tree':tree,
                        'declared_measured_source_pin_count':len(pins),
                        'declared_measured_source_pin_metadata_sha256':sha(canonical(pins))})
    return reports


def verify_code(g: GitTree, policy: CostPolicy) -> str:
    rows=[]
    for relative,expected in policy.code_blobs:
        require(g.regular_entry(relative)[2]==expected,'UNREVIEWED_ORIGINAL_VERIFIER_SOURCE')
        rows.append([relative,expected,sha(g.read_current(relative))])
    return sha(canonical(rows))


def original_command(g: GitTree, private: Path, package: str, commit: str) -> dict:
    # No shell, no network history fetch, no root or private payload in output.
    # A successful old-source verifier can read authorized Git objects already
    # available on this *private* computer. Missing objects must fail closed.
    env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')
         and k not in ('PYTHONPATH','PYTHONHOME','PYTHONSTARTUP')}
    env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',GIT_NO_REPLACE_OBJECTS='1',
               GIT_NO_LAZY_FETCH='1',GIT_TERMINAL_PROMPT='0',GIT_OPTIONAL_LOCKS='0',
               GIT_CONFIG_COUNT='1',GIT_CONFIG_KEY_0='protocol.allow',GIT_CONFIG_VALUE_0='never')
    argv=[sys.executable,str(g.root/VERIFIER),'--verify',str(private/'evidence'/package/'work-cost'),'--historical']
    try:
        process=subprocess.run(argv,cwd=g.root,env=env,check=False,capture_output=True,timeout=300)
        out,err=process.stdout,process.stderr
        rc=process.returncode
    except subprocess.TimeoutExpired as exc:
        out,err=exc.stdout or b'',exc.stderr or b''; rc=None
    passed=False
    if rc==0:
        try:
            value=strict_json(out)
            passed=(value.get('source_commit')==commit and value.get('retained_observations_verified') is True
                    and type(value.get('current_measured_inputs_match')) is bool
                    and value.get('experiment_reexecuted_by_verifier') is False
                    and all(value.get(k) is False for k in FALSE_FLAGS))
        except (ProjectionError,ValueError):
            passed=False
    return {'original_historical_cost_command_exit':rc,
            'original_historical_cost_verifier_pass':passed,
            'stdout_sha256':sha(out),'stderr_sha256':sha(err),
            'stdout_bytes':len(out),'stderr_bytes':len(err),'raw_output_emitted':False}


def inspect(source: Path, private: Path, head: str, tree: str, *, run_original=False, _policy=_POLICY) -> dict:
    a,b=disjoint_roots(source,private)
    g=GitTree(a,head,tree)
    verifier=verify_code(g,_policy)
    before=snapshot_private(g,b,_policy)
    original=[]
    if run_original:
        for row in before:
            g.verify_identity()
            original.append(original_command(g,b,row['package'],row['declared_measured_commit']))
        # Refuse local drift; no claim about hostile same-UID concurrent writers.
        require(snapshot_private(g,b,_policy)==before,'PRIVATE_INPUT_CHANGED_DURING_VERIFICATION')
    g.verify_identity()
    require(verify_code(g,_policy)==verifier,'ORIGINAL_VERIFIER_CHANGED')
    passed=run_original and len(original)==len(before) and all(x['original_historical_cost_verifier_pass'] for x in original)
    status=('PRIVATE_ORIGINAL_COST_VERIFIERS_PASS_ONLY' if passed else
            'PRIVATE_ORIGINAL_COST_VERIFIERS_REFUSE_OR_UNAVAILABLE' if run_original else
            'PRIVATE_ORIGINAL_ARTIFACT_DIGESTS_MATCH_ONLY')
    packages=[]
    for index,row in enumerate(before):
        packages.append({**row,**(original[index] if run_original else
            {'original_historical_cost_command_exit':None,'original_historical_cost_verifier_pass':False})})
    return {'schema':'trnm-private-original-cost-diagnostic-v1','status':status,
            'tested_public_source_commit':head,'tested_public_source_tree':tree,
            'original_verifier_code_ledger_sha256':verifier,
            'private_original_artifact_digest_count':sum(r['original_artifact_count'] for r in before),
            'packages':packages,'original_historical_cost_verification_requested':run_original,
            'all_four_original_cost_verifiers_pass':passed,
            'public_required_ci_gate_passed':False,'full_external_evidence_contract_qualified':False,
            'current_source_requalified':False,'historical_pq_corpus_qualified':False,
            'native_experiment_reexecuted':False,'independent_accepted':False,
            'production_activation':False,'signed_attestation':False,
            'note':'Private hash-only diagnostic. Does not alter the public current tree, replace any original checker, grant any hosted gate or promote production.'}


def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,default=ROOT)
    parser.add_argument('--private-root',type=Path,required=True,help='externally supplied authorized original bundle; never a public checkout')
    parser.add_argument('--expected-head',required=True)
    parser.add_argument('--expected-tree',required=True)
    parser.add_argument('--run-original',action='store_true',help='execute unchanged cost verifier offline; requires already present authorized historical source Git objects')
    args=parser.parse_args(argv)
    try:
        report=inspect(args.source_root,args.private_root,args.expected_head,args.expected_tree,run_original=args.run_original)
    except (PrivateInputError,ProjectionError,OSError,ValueError,subprocess.SubprocessError):
        # Do not serialize exceptions: they may contain a private absolute path.
        print(json.dumps({'schema':'trnm-private-original-cost-diagnostic-v1','status':'REFUSE_PRIVATE_INPUT_OR_SOURCE',
                          'public_required_ci_gate_passed':False,'production_activation':False},sort_keys=True),file=sys.stderr)
        return 2
    print(json.dumps(report,sort_keys=True,allow_nan=False))
    return 2 if args.run_original and not report['all_four_original_cost_verifiers_pass'] else 0


if __name__=='__main__':
    sys.exit(main())
