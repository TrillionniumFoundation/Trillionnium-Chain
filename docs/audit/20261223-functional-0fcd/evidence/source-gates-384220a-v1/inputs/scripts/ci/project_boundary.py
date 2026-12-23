#!/usr/bin/env python3
"""Read-only project/branch/source boundary; never changes remote policy."""
import hashlib, json, pathlib, re, subprocess, sys, tomllib
ROOT=pathlib.Path(__file__).resolve().parents[2]
# GitHub checkout uses the HTTPS URL without .git. Keep an exact allowlist;
# do not normalize foreign hosts, repository suffixes, credentials or URL extras.
CANONICAL_ORIGINS=frozenset({
    'https://github.com/TrillionniumFoundation/Trillionnium-Chain',
    'https://github.com/TrillionniumFoundation/Trillionnium-Chain.git',
    'git@github.com:TrillionniumFoundation/Trillionnium-Chain.git',
})
HIA_WORKFLOW='.github/workflows/hia-native-migration.yml'
# GitHub rejects workflows over 500 KB before any job can run.
HIA_WORKFLOW_MAX_BYTES=490_000
PQ_CORPUS='config/pon/pq-cross-branch-corpus-v1.json'
def require(ok,msg):
    if not ok: raise ValueError(msg)
def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()
def source(path,mode):
    if mode=='--staged': return git('show',':'+path)
    if mode=='--push': return git('show','HEAD:'+path)
    return (ROOT/path).read_text()
def require_workflow_size(mode,head):
    if mode not in ('--staged','--push'):
        return
    def git_bytes(*args):
        return subprocess.check_output(['git','--no-replace-objects',*args],cwd=ROOT)
    # Never read the mutable worktree or normalize line endings/whitespace.
    # Reject absent, unmerged or non-regular entries, including Git symlinks.
    if mode=='--staged':
        entry=git_bytes('ls-files','--stage','-z','--',HIA_WORKFLOW)
        pattern=rb'100(?:644|755) ([0-9a-f]{40}|[0-9a-f]{64}) 0'
    else:
        entry=git_bytes('ls-tree','-z',head,'--',HIA_WORKFLOW)
        pattern=rb'100(?:644|755) blob ([0-9a-f]{40}|[0-9a-f]{64})'
    match=re.fullmatch(pattern+rb'\t'+re.escape(HIA_WORKFLOW.encode())+rb'\0',entry)
    require(match is not None,f'{HIA_WORKFLOW}: expected one regular workflow in {mode} source')
    oid=match[1].decode('ascii')
    size=int(git_bytes('cat-file','-s',oid))
    require(0<size<=HIA_WORKFLOW_MAX_BYTES,
            f'{HIA_WORKFLOW}: {size} bytes outside 1..{HIA_WORKFLOW_MAX_BYTES} in {mode} source')
    raw=git_bytes('cat-file','blob',oid)
    require(len(raw)==size,f'{HIA_WORKFLOW}: Git blob byte count differs in {mode} source')
    try:
        raw.decode('utf-8')
    except UnicodeDecodeError as error:
        raise ValueError(f'{HIA_WORKFLOW}: invalid UTF-8 in {mode} source') from error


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
        return subprocess.check_output(['git', '--no-replace-objects', *args], cwd=ROOT)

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

    manifest = json.loads(git_bytes('cat-file', 'blob', regular_oid(PQ_CORPUS)),
                          object_pairs_hook=unique)
    fail_unless(isinstance(manifest, dict) and
                manifest.get('schema') == 'trnm-pq-cross-branch-corpus-v1',
                'unexpected corpus schema')
    pins = manifest.get('pinned_blobs')
    fail_unless(isinstance(pins, dict) and bool(pins), 'empty or malformed pinned source roster')
    for path, expected in pins.items():
        pure = pathlib.PurePosixPath(path)
        fail_unless(not pure.is_absolute() and pure.as_posix() == path and
                    path not in ('', '.', PQ_CORPUS) and '..' not in pure.parts and
                    not any(c in path for c in '\r\n\0\\'),
                    'noncanonical pinned source path')
        fail_unless(type(expected) is str and
                    re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', expected) is not None,
                    'malformed source identity ' + path)
        fail_unless(regular_oid(path) == expected,
                    'stale source ' + path + '; rebind the reviewed current-source corpus')

NODE_POOL_PLAN = "hia/platform/mempool_node/composition.json"
NODE_POOL_FUNCTION = re.compile(rb"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end(?:\n|$)")


def check_node_pool_sources(root, mode, head=None, old_heads=()):
    def git(*args):
        return subprocess.check_output(
            ["git", "--no-replace-objects", *args], cwd=root, stderr=subprocess.PIPE)

    if mode == "--staged":
        paths = git("diff", "--cached", "--name-only", "--no-renames", "-z", "--", "hia").split(b"\0")
    elif mode == "--push":
        paths = []
        for old in old_heads:
            if old == "0" * 40:
                paths.extend(git("ls-tree", "-r", "--name-only", "-z", head, "--", "hia").split(b"\0"))
            else:
                paths.extend(git("diff", "--name-only", "--no-renames", "-z", old, head,
                                 "--", "hia").split(b"\0"))
    else:
        return
    if not any(path == NODE_POOL_PLAN.encode() or path.endswith(b".hepta") for path in paths):
        return

    def require(condition, message):
        if not condition:
            raise ValueError("Node Pool source preflight: " + message)

    def blob(path):
        require(type(path) is str and path.startswith("hia/") and pathlib.PurePosixPath(path).as_posix() == path
                and ".." not in pathlib.PurePosixPath(path).parts and not any(c in path for c in "\r\n\0"),
                "noncanonical fixed source path")
        if mode == "--staged":
            pattern = rb"100(?:644|755) ([0-9a-f]{40}|[0-9a-f]{64}) 0"
            entry = git("ls-files", "--stage", "-z", "--", path)
        else:
            pattern = rb"100(?:644|755) blob ([0-9a-f]{40}|[0-9a-f]{64})"
            entry = git("ls-tree", "-z", head, "--", path)
        match = re.fullmatch(pattern + rb"\t" + re.escape(path.encode()) + rb"\0", entry)
        require(match is not None, "missing, linked or unmerged source " + path)
        return git("cat-file", "blob", match[1].decode("ascii"))

    def identity(raw):
        return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    def same_identity(raw, expected):
        return (isinstance(expected, dict) and type(expected.get("bytes")) is int
                and identity(raw) == expected)

    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "duplicate composition field")
        return obj

    plan = json.loads(blob(NODE_POOL_PLAN), object_pairs_hook=unique)
    require(plan["schema"] == "trnm.production-m05-fixed-composition.v1",
            "unexpected composition schema")
    order = plan["image_order"] + ["linux_emitter"]
    images = plan["images"]
    require(len(order) == len(set(order)) and set(order) == set(images), "incomplete image roster")
    cache = {}
    for role in order:
        row = images[role]
        raw = bytearray()
        for entry in row["entries"]:
            path = entry["file"]
            if path not in cache:
                functions = {}
                for match in NODE_POOL_FUNCTION.finditer(blob(path)):
                    name = match[1].decode("ascii")
                    require(name not in functions, "duplicate source function " + path + ":" + name)
                    functions[name] = match[0]
                cache[path] = functions
            name = entry["function"]
            body = cache[path].get(name)
            require(body is not None and same_identity(body, entry["identity"]),
                    f"stale function {role}:{name}; rebuild and independently verify the locked images")
            raw.extend(bytes.fromhex(entry["prefix_hex"]))
            raw.extend(body)
        raw.extend(bytes.fromhex(row["suffix_hex"]))
        require(same_identity(raw, row["source"]),
                f"stale composed input {role}; rebuild and independently verify the locked images")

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
    head=None
    old_heads=[]
    if mode=='--push':
        require(sys.argv[2]=='origin' and sys.argv[3] in CANONICAL_ORIGINS,'push target mismatch')
        updates=sys.stdin.read().splitlines()
        require(bool(updates),'no exact push updates supplied')
        head=git('rev-parse','HEAD')
        for line in updates:
            local,sha,remote,old=line.split()
            old_heads.append(old)
            require(sha==head,'only checked-out HEAD can be pushed')
            require(remote.startswith('refs/heads/') and re.fullmatch(p['branch']['development_regex'],remote.removeprefix('refs/heads/')) is not None,'protected/invalid remote branch')
            if old!='0'*40:
                require(subprocess.run(['git','merge-base','--is-ancestor',old,sha],cwd=ROOT).returncode==0,'non-fast-forward push rejected')
            else:
                require(remote == 'refs/heads/'+branch, 'new continuation must be the checked-out branch')
    require_workflow_size(mode,head)
    require_pq_source_pins(mode,head)
    check_node_pool_sources(ROOT, mode, head, old_heads)
    print(json.dumps({'result':'PASS','mode':mode,'project':'trillionnium-chain','packages':len(members),'branch':branch,'remote_policy_mutated':False}))
if __name__=='__main__':
    try: check(sys.argv[1])
    except (ValueError,KeyError,OSError,subprocess.CalledProcessError) as e:
        print('project boundary failed: '+str(e),file=sys.stderr);sys.exit(2)
