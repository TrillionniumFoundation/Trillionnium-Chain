#!/usr/bin/env python3
"""Read-only project/branch/source boundary; never changes remote policy."""
import hashlib, json, os, pathlib, re, subprocess, sys, tomllib
ROOT=pathlib.Path(__file__).resolve().parents[2]
# GitHub checkout uses the HTTPS URL without .git. Keep an exact allowlist;
# do not normalize foreign hosts, repository suffixes, credentials or URL extras.
CANONICAL_ORIGINS=frozenset({
    'https://github.com/TrillionniumFoundation/Trillionnium-Chain',
    'https://github.com/TrillionniumFoundation/Trillionnium-Chain.git',
    'git@github.com:TrillionniumFoundation/Trillionnium-Chain.git',
})
PQ_CORPUS = 'config/pon/pq-cross-branch-corpus-v1.json'
PQ_PREDECESSOR = '4e6380685b4a82a23f722425bbb7ee401c2b8093'
PQ_SUCCESSOR = 'config/pon/pq-current-source-successor-v2.json'
PQ_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V2.json'
PQ_PROJECTION = 'docs/security/public-evidence-redaction-20261224-r004.json'
PQ_PROJECTION_BLOB = '39a96ca509420cb2c7dd1ed040d38b2d566ba441'
PQ_PROJECTION_SOURCE = '821b87f24c26478a6a29614a90dbbebe47647d22'
def require(ok,msg):
    if not ok: raise ValueError(msg)
def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()
def source(path,mode):
    if mode=='--staged': return git('show',':'+path)
    if mode=='--push': return git('show','HEAD:'+path)
    return (ROOT/path).read_text()
def require_pq_source_pins(mode, head):
    """Check the declared current-source pins against the exact Git publication.

    This early byte-identity check complements the full corpus gate, whose
    required-source roster and semantic refusal controls remain authoritative.
    Mutable worktree repairs cannot bless a stale index or a stale push commit.
    """
    if mode not in ('--staged', '--push'):
        return

    def fail_unless(ok, message):
        require(ok, 'PQ source preflight: ' + message)

    def git_bytes(*args):
        return subprocess.check_output(['git', '--no-replace-objects', '-c', 'protocol.allow=never', *args],
                                       cwd=ROOT, env={**os.environ, 'GIT_NO_LAZY_FETCH': '1'})

    raw = (git_bytes('ls-files', '--stage', '-z') if mode == '--staged'
           else git_bytes('ls-tree', '-r', '-z', head))
    entries = {}
    pattern = (rb'100(?:644|755) ([0-9a-f]{40}|[0-9a-f]{64}) 0' if mode == '--staged'
               else rb'100(?:644|755) blob ([0-9a-f]{40}|[0-9a-f]{64})')
    for record in raw.split(b'\0'):
        if record:
            header, path = record.split(b'\t', 1)
            entries.setdefault(path, []).append(header)

    def regular_oid(path):
        rows = entries.get(path.encode('utf-8'), [])
        match = re.fullmatch(pattern, rows[0]) if len(rows) == 1 else None
        fail_unless(match is not None, 'missing, linked or unmerged source ' + path)
        return match[1].decode('ascii')

    def unique(pairs):
        result = dict(pairs)
        fail_unless(len(result) == len(pairs), 'duplicate corpus field')
        return result

    def read_json(path):
        return json.loads(git_bytes('cat-file', 'blob', regular_oid(path)),
                          object_pairs_hook=unique)

    manifest = read_json(PQ_CORPUS)
    fail_unless(isinstance(manifest, dict) and
                manifest.get('schema') == 'trnm-pq-cross-branch-corpus-v1',
                'unexpected corpus schema')
    pins = manifest.get('pinned_blobs')
    fail_unless(isinstance(pins, dict) and bool(pins), 'empty or malformed pinned source roster')
    # The ordinary successor keeps the immutable predecessor and its raw
    # evidence. Check *publication* identity here, not private qualification.
    # Never use public redactions as original evidence.
    pins = dict(pins)
    projected = {}
    if regular_oid(PQ_CORPUS) == PQ_PREDECESSOR or PQ_SUCCESSOR.encode() in entries:
        successor = read_json(PQ_SUCCESSOR)
        fail_unless(successor.get('schema') == 'trnm-pq-current-source-successor-v2' and
                    successor.get('status') == 'research-only-hold-no-go' and
                    successor.get('predecessor_corpus_blob') == regular_oid(PQ_CORPUS),
                    'wrong successor predecessor or status')
        ledger_raw = git_bytes('cat-file', 'blob', regular_oid(PQ_REVIEW))
        fail_unless(hashlib.sha256(ledger_raw).hexdigest() == successor.get('review_ledger_sha256'),
                    'successor review ledger differs')
        ledger = json.loads(ledger_raw, object_pairs_hook=unique)
        fail_unless(ledger.get('schema') == 'trnm-pq-current-source-successor-review-v2' and
                    all(ledger.get(k) == successor.get(k) for k in
                        ('reviewed_source_commit', 'reviewed_source_tree')),
                    'successor review scope differs')
        changes = successor.get('source_advancements')
        new = successor.get('new_coverage_paths')
        rows = ledger.get('rows')
        fail_unless(type(changes) is dict and type(new) is dict and type(rows) is dict and
                    set(changes) <= set(pins) and not set(new) & set(pins) and
                    set(rows) == set(changes) | set(new), 'invalid successor coverage')
        for path, binding in {**changes, **new}.items():
            fail_unless(type(binding) is dict and type(rows[path]) is dict and
                        set(binding) == {'old_blob', 'new_blob', 'review_row_sha256'} and
                        binding['old_blob'] == pins.get(path) and
                        binding['new_blob'] != binding['old_blob'] and
                        not path.startswith('evidence/') and
                        not (path in changes and path.startswith(('formal/', 'qualification/'))),
                        'invalid successor binding ' + path)
            row = rows[path]
            canonical = json.dumps(row, sort_keys=True, separators=(',', ':'),
                                   ensure_ascii=False, allow_nan=False).encode('utf-8')
            fail_unless(row.get('path') == path and row.get('old_blob') == binding['old_blob'] and
                        row.get('new_blob') == binding['new_blob'] and
                        hashlib.sha256(canonical).hexdigest() == binding['review_row_sha256'],
                        'invalid successor review row ' + path)
            pins[path] = binding['new_blob']
        if regular_oid(PQ_CORPUS) == PQ_PREDECESSOR:
            fail_unless(regular_oid(PQ_PROJECTION) == PQ_PROJECTION_BLOB,
                        'historic public projection summary differs')
            summary = read_json(PQ_PROJECTION)
            fail_unless(len(summary['batches']) == 34 and summary['source_ref'] == PQ_PROJECTION_SOURCE,
                        'public projection roster differs')
            for batch in summary['batches']:
                fail_unless(regular_oid(batch['path']) == batch['blob'], 'public projection batch differs')
                data = read_json(batch['path'])
                fail_unless(data['source_ref'] == PQ_PROJECTION_SOURCE and
                            len(data['paths']) == batch['paths'], 'invalid public projection batch')
                for row in data['paths']:
                    fail_unless(row['path'] not in projected, 'duplicate public projection path')
                    projected[row['path']] = row['redacted_sha256']
            fail_unless(len(projected) == 5000 and len(set(pins) & set(projected)) == 208,
                        'historic public projection intersection differs')
    for path, expected in pins.items():
        pure = pathlib.PurePosixPath(path)
        fail_unless(not pure.is_absolute() and pure.as_posix() == path and
                    path not in ('', '.', PQ_CORPUS) and '..' not in pure.parts and
                    not any(c in path for c in '\r\n\0\\'),
                    'noncanonical pinned source path')
        fail_unless(type(expected) is str and
                    re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', expected) is not None,
                    'malformed source identity ' + path)
        actual = regular_oid(path)
        if path in projected:
            fail_unless(path.startswith('evidence/') and actual != expected and
                        hashlib.sha256(git_bytes('cat-file', 'blob', actual)).hexdigest() == projected[path],
                        'stale public projection ' + path)
        else:
            fail_unless(actual == expected,
                        'stale source ' + path + '; rebind the reviewed current-source corpus')

def check(mode):
    require(mode in {'--dev','--audit','--staged','--push'},'unsupported mode')
    p=json.loads(source('PROJECT_BOUNDARY.json',mode))
    require(source('PROJECT_ID',mode).strip()=='trillionnium-chain','project id mismatch')
    require(p['canonical_repository']=='TrillionniumFoundation/Trillionnium-Chain','repository mismatch')
    origin=git('remote','get-url','origin')
    require(origin in CANONICAL_ORIGINS,'origin mismatch')
    require(p['lane']=='chain-consensus','lane mismatch')
    require(p['consensus']['production_consensus_activation'] is False,'activation changed')
    require(p['consensus']['development_target']=='pon-nakamoto-v1','target mismatch')
    review=p['repository']
    require(review['required_pull_request_reviews']==0 and review['require_code_owner_review'] is False and review['require_last_push_approval'] is False,'review contract changed')
    require(review['block_force_push'] is True and review['block_branch_deletion'] is True,'remote preservation contract changed')
    branch=git('branch','--show-current')
    if mode!='--audit':
        require(branch not in p['branch']['protected'] and re.fullmatch(p['branch']['development_regex'],branch) is not None,'not an allowed development branch')
    members=tomllib.loads(source('trillionnium/Cargo.toml',mode))['workspace']['members']
    inventory=json.loads(source('config/portability-inventory-v1.json',mode))
    require(set(members)=={'crates/'+r['package'] for r in inventory['packages']},'workspace/source inventory mismatch')
    for member in members:
        manifest='trillionnium/'+member+'/Cargo.toml'
        data=tomllib.loads(source(manifest,mode))
        tables=[data.get(k,{}) for k in ['dependencies','dev-dependencies','build-dependencies']]
        for target in data.get('target',{}).values():
            tables.extend(target.get(k,{}) for k in ['dependencies','dev-dependencies','build-dependencies'])
        for table in tables:
            for dep in table.values():
                if isinstance(dep,dict) and 'path' in dep:
                    resolved=(ROOT/manifest).parent.joinpath(dep['path']).resolve()
                    require(resolved.is_relative_to(ROOT/'trillionnium/crates'),'external path dependency')
                    require(resolved.is_dir(),'missing path dependency')
    require_pq_source_pins(mode, git('rev-parse','HEAD'))
    if mode=='--push':
        require(sys.argv[2]=='origin' and sys.argv[3] in CANONICAL_ORIGINS,'push target mismatch')
        updates=sys.stdin.read().splitlines()
        require(bool(updates),'no exact push updates supplied')
        for line in updates:
            local,sha,remote,old=line.split()
            require(sha==git('rev-parse','HEAD'),'only checked-out HEAD can be pushed')
            require(remote.startswith('refs/heads/') and re.fullmatch(p['branch']['development_regex'],remote.removeprefix('refs/heads/')) is not None,'protected/invalid remote branch')
            if old!='0'*40:
                require(subprocess.run(['git','merge-base','--is-ancestor',old,sha],cwd=ROOT).returncode==0,'non-fast-forward push rejected')
            else:
                require(remote == 'refs/heads/'+branch, 'new continuation must be the checked-out branch')
    print(json.dumps({'result':'PASS','mode':mode,'project':'trillionnium-chain','packages':len(members),'branch':branch,'remote_policy_mutated':False}))
if __name__=='__main__':
    try: check(sys.argv[1])
    except (ValueError,KeyError,OSError,subprocess.CalledProcessError) as e:
        print('project boundary failed: '+str(e),file=sys.stderr);sys.exit(2)
