#!/usr/bin/env python3
"""Read-only portable-source integrity. Does not certify a runnable consensus."""
from __future__ import annotations
import decimal,hashlib,json,math,pathlib,re,subprocess,sys,tomllib
from urllib.parse import unquote,urlsplit
ROOT=pathlib.Path(__file__).resolve().parents[2]
MODULES={f'M{i:02d}' for i in range(18)}
FORBIDDEN_NAME=re.compile(r'poco|tendermint|cometbft|hotstuff|consensus-(?:core|types|crypto|safety|signer|sim)|order-finality|core-restart',re.I)
FORBIDDEN_SYMBOL=re.compile(r'PoCO|poco|QuorumCertificate|TimeoutVote|VotingPower|CanonicalSignIntent|ValidatorSetV[0-9]|locked_qc|high_qc|three_chain_finality')
CLAIMS=('production_candidate','production_consensus_activation','public_testnet_ready','release_ready','runtime_implemented','work_profile_qualified')
# A retained failed command used a .stdout.json filename but produced no JSON.
# Preserve its original output and paired failure receipt byte-for-byte. This
# is an exact historical capture, not an exception for a suffix or directory.
RETAINED_RAW_JSON_CAPTURES = {
    'evidence/bep52-libtorrent-interop-20261207-7dca/attempt02-metadata-diagnostic.stdout.json': {
        'bytes': 0,
        'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
        'receipt': 'evidence/bep52-libtorrent-interop-20261207-7dca/attempt02-metadata-diagnostic-receipt.json',
        'receipt_bytes': 1610,
        'receipt_sha256': 'ed66fdeac00d2a40c5e11f1bf7aa1046c97aa89ceeae487026b5268d32dde8f6',
    },
}
# This is the *current main* research-only claim, not a security certificate.
# A new field, silent activation alias, or changed scope requires deliberate
# versioned review rather than passing with all known booleans still false.
FROZEN_MAINLINE_CONSENSUS_RESEARCH = {
    "schema": "trnm-consensus-mainline-truth-v2",
    "development_target": "pon-nakamoto-v1",
    "stage": "invariant-driven-native-application-candidate",
    "runtime_implemented": False,
    "work_profile_qualified": False,
    "active_consensus_implementation": None,
    "historical_consensus_sources_present": False,
    "source_inventory": "config/portability-inventory-v1.json",
    "production_candidate": False,
    "production_consensus_activation": False,
    "public_testnet_ready": False,
    "release_ready": False,
    "experimental_contracts": "config/pon/module-contracts-v1.json",
    "module_maturity": "config/pon/module-maturity-v1.json",
    "invariant_contract": "config/pon/invariants-v2.json",
    "native_application_scope": "profile-gated-native-ledger-model-evidence-and-recovery-not-publicly-qualified",
}
class Invalid(ValueError):pass
def require(ok,msg):
    if not ok:raise Invalid(msg)
def unique(pairs):
    d={}
    for k,v in pairs:
        require(k not in d,'duplicate key '+k);d[k]=v
    return d
def reject_nonfinite_json_constant(token):
    # NaN/Infinity are accepted by Python's json decoder but not RFC 8259.
    # A different policy/authority reader must not see a different document.
    raise Invalid('nonstandard JSON numeric constant '+token)
def parse_bounded_json_float(token):
    # A JSON exponent such as 1e309 is syntactically valid, but Python's
    # binary64 decoder silently turns it into infinity even with a strict
    # parse_constant hook. Likewise 1e-99999 silently becomes zero. Refuse
    # such cross-parser policy ambiguity without changing ordinary floats.
    value=float(token)
    require(math.isfinite(value),'nonfinite JSON float '+token)
    if value == 0.0:
        require(decimal.Decimal(token).is_zero(),'underflowed JSON float '+token)
    return value
def load(path):
    require(not path.is_symlink(),'aliased JSON policy source '+str(path))
    try:
        return json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=unique,
                          parse_constant=reject_nonfinite_json_constant,
                          parse_float=parse_bounded_json_float)
    except (ValueError,UnicodeError) as error:
        raise Invalid('invalid JSON '+str(path)+': '+str(error)) from error
def no_promotion(value):
    if isinstance(value,dict):
        for key,item in value.items():
            if key in CLAIMS:require(item is False,'unsupported activation '+key)
            no_promotion(item)
    elif isinstance(value,list):
        for item in value:no_promotion(item)
def check_mainline_consensus_research_claim(profile):
    """Refuse unknown, missing, type-confused or promoted consensus metadata.

    This asserts a frozen nonproduction declaration, not any cryptographic
    property of the real native node or its research protocol.
    """
    expected = FROZEN_MAINLINE_CONSENSUS_RESEARCH
    require(isinstance(profile, dict) and set(profile) == set(expected),
            'unreviewed consensus declaration fields')
    for field, value in expected.items():
        observed = profile[field]
        require(type(observed) is type(value) and observed == value,
                'unreviewed consensus declaration '+field)

def contained(root,relative):
    path=pathlib.Path(relative)
    require(not path.is_absolute() and '..' not in path.parts,'noncanonical inventory path')
    root=root.resolve()
    # A byte-identical in-tree symlink is still a different source/provenance.
    # Reject it before resolve(), including symlinked ancestor directories.
    for depth in range(1,len(path.parts)+1):
        require(not root.joinpath(*path.parts[:depth]).is_symlink(),
                'aliased inventory path '+relative)
    p=(root/path).resolve()
    require(p.is_relative_to(root) and p.is_file(),'missing/escaping file '+relative)
    return p
def retained_raw_json_paths(root):
    """Require the exact original capture and receipt, including absent files.

    The returned paths may be classified as raw output by the repository walk.
    Calling load() on these bytes still fails; no JSON parser is relaxed.
    """
    for relative,identity in RETAINED_RAW_JSON_CAPTURES.items():
        for name,size,digest in (
            (relative,identity['bytes'],identity['sha256']),
            (identity['receipt'],identity['receipt_bytes'],identity['receipt_sha256']),
        ):
            path=contained(root,name)
            with path.open('rb') as source:
                raw=source.read(size+1)
            require(len(raw)==size and hashlib.sha256(raw).hexdigest()==digest,
                    'changed retained raw capture/receipt '+name)
    return frozenset(RETAINED_RAW_JSON_CAPTURES)
def graph_acyclic(graph):
    visiting=set();done=set()
    def visit(node):
        require(node not in visiting,'package cycle '+node)
        if node in done:return
        visiting.add(node)
        for dep in graph[node]:
            require(dep in graph,'undeclared dependency '+dep);visit(dep)
        visiting.remove(node);done.add(node)
    for node in graph:visit(node)
def all_files(root):
    return sorted(p for p in root.rglob('*') if p.is_file() and not any(s in {'.git','target','__pycache__','.pytest_cache','node_modules'} for s in p.relative_to(root).parts))
def check(root=ROOT):
    inventory=load(contained(root,'config/portability-inventory-v1.json'))
    rows=inventory['packages'];names=[r['package'] for r in rows]
    require(len(names)==len(set(names)) and bool(names),'duplicate/empty package inventory')
    require(inventory['runtime_implemented'] is False and inventory['old_protocol_compatibility'] is False,'inventory false claim')
    cargo=tomllib.loads((root/'trillionnium/Cargo.toml').read_text())
    require(set(cargo['workspace']['members'])=={'crates/'+n for n in names},'workspace differs from inventory')
    require(set(p.name for p in (root/'trillionnium/crates').iterdir() if p.is_dir())==set(names),'undeclared crate directory')
    graph={};normal_graph={};source_count=0
    for row in rows:
        name=row['package'];require(row['module'] in MODULES,'unknown module')
        require(row['path']=='trillionnium/crates/'+name,'wrong source binding')
        require(row['consensus_authority'] is False and row['production_activation'] is False,'source grants authority')
        require(not FORBIDDEN_NAME.search(name),'retired package restored')
        manifest=contained(root,row['path']+'/Cargo.toml');data=tomllib.loads(manifest.read_text())
        require(data['package']['name']==name,'package name drift');deps=set();normal=set()
        tables=[(key,data.get(key,{})) for key in ['dependencies','build-dependencies','dev-dependencies']]
        for cfg in data.get('target',{}).values():tables.extend((k,cfg.get(k,{})) for k in ['dependencies','build-dependencies','dev-dependencies'])
        for category,table in tables:
            for alias,dep in table.items():
                actual=dep.get('package',alias) if isinstance(dep,dict) else alias
                require(not FORBIDDEN_NAME.search(actual),'retired dependency '+actual)
                if isinstance(dep,dict) and 'path' in dep:
                    target=(manifest.parent/dep['path']).resolve()
                    require(target.parent==(root/'trillionnium/crates').resolve() and target.name in names,'external/absent path dependency')
                    require(actual==target.name,'path dependency alias mismatch')
                    deps.add(actual)
                    if category!='dev-dependencies':normal.add(actual)
        graph[name]=deps;normal_graph[name]=normal
        for p in manifest.parent.rglob('*.rs'):
            require(not p.is_symlink(),'aliased Rust source '+str(p.relative_to(root)))
            source_count+=1
            require(not FORBIDDEN_SYMBOL.search(p.read_text()),'retired code symbol in '+str(p.relative_to(root)))
    # Normal dependency cycles are forbidden; dev edges are still inventoried and checked.
    graph_acyclic(normal_graph)
    locks=tomllib.loads((root/'trillionnium/Cargo.lock').read_text())
    for package in locks['package']:require(not FORBIDDEN_NAME.search(package['name']),'retired lock package')
    truth=load(contained(root,'config/consensus-mainline.json'))
    check_mainline_consensus_research_claim(truth)
    require(set(CLAIMS) <= set(truth), 'missing explicit runtime/readiness claim')
    no_promotion(truth)
    require(truth['active_consensus_implementation'] is None and truth['historical_consensus_sources_present'] is False,'active runtime claim')
    pon=load(contained(root,'config/pon-nakamoto-v1.json'));no_promotion(pon)
    require(pon['selected_development_target']=='pon-nakamoto-v1','selected target drift')
    require(pon['fork_choice']=='maximum-fully-validated-cumulative-required-work','wrong fork choice')
    for key in ['validator_voting','quality_weighted_chainwork','automatic_bft_fallback','automatic_hash_only_fallback']:require(pon[key] is False,'forbidden authority/fallback')
    require(pon['work_profile']['status']=='implemented-experimental-not-security-qualified' and pon['work_profile']['concrete_profile_id']=='pon-matmul-transcript-64-v1' and pon['work_profile']['canonical_codec_frozen'] is True and pon['work_profile']['codec_scope']=='experimental-genesis-only','experimental work identity or qualification drift')
    for key in ['cost_hardness_accepted','independent_verifier','quality_is_work','historical_training_is_fresh_work']:require(pon['work_profile'][key] is False,'work security claim')
    required_axes={'runtime_implemented','work_profile_qualified','public_model_efficacy_measured','public_model_product_loop_accepted','reorg_external_effects_qualified','independent_security_accepted','independent_economics_accepted'}
    require(set(pon['implementation']) == required_axes, 'incomplete or unknown implementation axes')
    require(all(v is False for v in pon['implementation'].values()),'implementation acceptance fabricated')
    require(pon['retirement']['history_only'] is True and pon['retirement']['old_protocol_decoders_present'] is False,'old source compatibility restored')
    specs=pon['module_targets'];require({r['id'] for r in specs}==MODULES and len(specs)==18,'module contract coverage')
    for row in specs:
        text=contained(root,row['technical_spec']).read_text()
        require('## Retired PoCO implementation reference' not in text,'legacy appendix restored')
    # Every current Markdown link, not just selected navigation, must resolve locally.
    links=0;files=all_files(root)
    raw_json_paths=retained_raw_json_paths(root)
    for p in files:
        relative=p.relative_to(root).as_posix()
        if relative in {'config/portability-inventory-v1.json','scripts/ci/check_repository.py','scripts/ci/test_repository.py'}:continue
        require(not FORBIDDEN_NAME.search(p.name),'retired filename '+relative)
        if p.suffix=='.json' and relative not in raw_json_paths:load(p)
        if p.suffix=='.toml':tomllib.loads(p.read_text())
        if p.suffix=='.md':
            text=re.sub(r'^```[^\n]*\n.*?^```[^\n]*$', '',p.read_text(),flags=re.M|re.S)
            for target in re.findall(r'\[[^\]]*\]\(([^\s)]+)\)',text):
                u=urlsplit(target.strip('<>'))
                if u.scheme or u.netloc or not u.path:continue
                resolved=(p.parent/unquote(u.path)).resolve()
                require(resolved.is_relative_to(root.resolve()) and resolved.exists(),'broken link '+relative+' -> '+target);links+=1
    require(not any(p.is_dir() and p.name.startswith('poco') for p in (root/'docs/protocol').iterdir()),'old protocol tree restored')
    wf=root/'.github/workflows/trnm-required-baseline.yml';text=wf.read_text()
    for name in load(root/'config/repository-policy-v1.json')['required_check_names']:require('  '+name+':' in text,'missing required job '+name)
    require('self-hosted' not in text and 'contents: write' not in text,'privileged PR execution')
    require('persist-credentials: false' in text,'checkout credentials retained')
    require(not re.search(r'(?ms)^    env:\n(?:(?:^      [^\n]*\n)|(?:^\s*\n))*?^      [^\n]*\$\{\{\s*runner\.', text), 'runner context is unavailable in job-level env')
    # The five required head checks and separate prospective-merge matrix all
    # receive isolated paths after allocation. Check each actual job, not a
    # fixed count that would accidentally prohibit a merge-verification lane.
    from check_ci_contract import validate as ci_validate
    ci_validate(root)
    require('RUST_TEST_THREADS: "1"' in text,'fault-test harness isolation missing')
    for row in specs:
        prose=contained(root,row['technical_spec']).read_text()
        require('VerifyHistoricalPoCO' not in prose and 'decoders in explicit legacy dispatch' not in prose,'old decoder requirement restored')
    require('pull_request_target' not in text,'privileged pull request event')
    from check_detailed_contracts import validate as detailed_validate
    detailed_validate(root)
    from check_applicability import validate as applicability_validate
    applicability_validate(root)
    from check_invariants import validate as invariant_validate
    invariant_validate(root)
    from report_current_implementation import validate as current_validate
    current_validate(root)
    return {'result':'PASS','workspace_packages':len(names),'rust_files':source_count,'local_links':links,'runtime_implemented':False,'activation':False,'normal_dependency_edges':sum(map(len,normal_graph.values()))}
if __name__=='__main__':
    try:
        report=check();report['head']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
        report['tree']=subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=ROOT,text=True).strip()
        report['source_state']='dirty-candidate' if subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip() else 'committed-clean'
        print(json.dumps(report,sort_keys=True))
    except (Invalid,KeyError,ValueError,OSError) as e:
        print('Repository check failed: '+str(e),file=sys.stderr);sys.exit(2)
