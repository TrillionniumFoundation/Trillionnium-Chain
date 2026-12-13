import datetime, hashlib, json, os, pathlib, shutil, stat, subprocess, sys, tarfile, time, traceback

BASE = pathlib.Path('/home/qq/chain-ci-complete-tree-73c7-a04f-02')
ROOT = BASE / 'repair-02'
CHECKOUT = BASE / 'repair-01/checkout'
PRIOR = BASE / 'repair-01/evidence'
CAP_SHA = '86198d1de08ece0d23d89034a6cbea931a44fc5d5cb8b0b8bfbd789040cf9e5f'
INVENTORY_SHA = 'a9f62f3a4b9dea522fbb87b3512403fff30ef0e0bb79d8705fe431d453232ad9'
RECORDER_SHA = 'df7ff68c4e79c2afb8b3aa84ab5dc01e1a0b69083852154b66c1c7f546a058de'
START = time.monotonic()
DEADLINE = START + 1100
assert not ROOT.exists()
assert shutil.disk_usage(BASE).free > 10 << 30
ROOT.mkdir(mode=0o700)
EVIDENCE = ROOT / 'evidence'
EVIDENCE.mkdir()
TMP = ROOT / 'tmp'
TMP.mkdir(mode=0o700)
(EVIDENCE / 'driver.py').write_text(sys.argv[1])

def save(name, value):
    (EVIDENCE / name).write_text(json.dumps(value, sort_keys=True, indent=2) + '\n')

def run(label, argv, cwd, limit):
    timeout = min(limit, DEADLINE - time.monotonic() - 20)
    assert timeout > 0
    started = time.monotonic()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', GIT_NO_LAZY_FETCH='1',
               GIT_TERMINAL_PROMPT='0', TMPDIR=str(TMP), TMP=str(TMP), TEMP=str(TMP))
    with (EVIDENCE / (label + '.stdout')).open('xb') as out, (EVIDENCE / (label + '.stderr')).open('xb') as err:
        process = subprocess.run(argv, cwd=cwd, env=env, stdout=out, stderr=err, timeout=timeout)
    receipt = dict(argv=argv, cwd=str(cwd), exit_code=process.returncode,
                   seconds=time.monotonic() - started, tmpdir=str(TMP))
    save(label + '.receipt.json', receipt)
    print(json.dumps(dict(stage=label, **receipt)), flush=True)
    if process.returncode:
        raise RuntimeError(label + ' failed')

def verify(expected, label):
    changed = []
    total = 0
    for name, row in expected.items():
        path = CHECKOUT / name
        st = path.lstat()
        assert stat.S_ISREG(st.st_mode), name
        with path.open('rb') as source:
            digest = hashlib.file_digest(source, 'sha256').hexdigest()
        total += st.st_size
        if st.st_size != row['bytes'] or digest != row['sha256']:
            changed.append(name)
    actual = {p.relative_to(CHECKOUT).as_posix() for p in CHECKOUT.rglob('*')
              if p.is_file() and '.git' not in p.relative_to(CHECKOUT).parts}
    added = sorted(actual - set(expected))
    missing = sorted(set(expected) - actual)
    result = dict(files=len(expected), bytes=total, changed=changed, added=added, missing=missing,
                  all_matched=not (changed or added or missing))
    save(label + '.json', result)
    assert result['all_matched'], result
    return result

state = dict(schema='trnm-retained-raw-ci-repair-validation-v2', status='STARTED',
             source_head='73c7e2b51aecc8358dff733e2a75826e61c5da8b',
             source_projection_not_git_head=True, source_capsule_sha256=CAP_SHA,
             previous_job='1a25f226744-10ced-2505', previous_outcome='kernel-oom-kill',
             source_change_from_repair01=False, python=sys.version,
             rust_tests_executed=0, planned_python_tests=70)
expected = None
try:
    mount = subprocess.run(['findmnt', '-T', str(TMP), '-J', '-o', 'FSTYPE,TARGET,SOURCE'],
                           capture_output=True, text=True, timeout=10, check=True)
    mount_data = json.loads(mount.stdout)
    assert mount_data['filesystems'][0]['fstype'] not in ('tmpfs', 'ramfs')
    save('temporary-filesystem.json', mount_data)
    raw = (PRIOR / 'source-capsule.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == CAP_SHA
    (EVIDENCE / 'source-capsule.json').write_bytes(raw)
    capsule = json.loads(raw)
    raw_inventory = (BASE / 'complete-source-inventory.json').read_bytes()
    assert hashlib.sha256(raw_inventory).hexdigest() == INVENTORY_SHA
    expected = json.loads(raw_inventory)
    assert len(expected) == 45568
    for name, row in capsule['files'].items():
        expected[name] = dict(expected[name], **row)
    state['source_before'] = verify(expected, 'source-before-controls')
    recorder = (PRIOR / 'test-recorder.py').read_bytes()
    assert hashlib.sha256(recorder).hexdigest() == RECORDER_SHA
    (EVIDENCE / 'test-recorder.py').write_bytes(recorder)
    run('preflight-before-validation', ['bash', 'scripts/project-preflight.sh'], CHECKOUT, 30)
    run('all-repository-controls', [sys.executable, '-B', '-c', recorder.decode('utf-8'),
        str(EVIDENCE / 'tests-summary.json')], CHECKOUT / 'scripts/ci', 850)
    state['tests'] = json.loads((EVIDENCE / 'tests-summary.json').read_text())
    assert state['tests']['passed'] and state['tests']['tests_run'] == 70
    state['status'] = 'PASS_COMPONENT_SOURCE_VALIDATION'
except Exception as error:
    state['status'] = 'FAIL_PRESERVED'
    state['error'] = repr(error)
    (EVIDENCE / 'exception.txt').write_text(traceback.format_exc())
finally:
    if expected is not None:
        try:
            state['source_after'] = verify(expected, 'source-after-controls')
        except Exception as error:
            state['status'] = 'FAIL_PRESERVED'
            state['final_source_error'] = repr(error)
    state['elapsed_seconds'] = time.monotonic() - START
    state['ended_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    save('RESULT.json', state)
    archive = ROOT / 'validation-evidence.tar.gz'
    with tarfile.open(archive, 'w:gz') as tar:
        for path in sorted(EVIDENCE.rglob('*')):
            if path.is_file():
                tar.add(path, arcname=path.relative_to(EVIDENCE).as_posix())
    with archive.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    print(json.dumps(dict(status=state['status'], result=str(EVIDENCE / 'RESULT.json'),
                          archive=str(archive), archive_bytes=archive.stat().st_size,
                          archive_sha256=digest, seconds=state['elapsed_seconds'])), flush=True)
sys.exit(0 if state['status'] == 'PASS_COMPONENT_SOURCE_VALIDATION' else 1)
