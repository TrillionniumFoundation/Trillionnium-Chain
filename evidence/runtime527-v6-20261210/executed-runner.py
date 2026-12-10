"""One bounded NEW Transformers 5.27 OFFLINE CPU adapter research task.

No old campaign or Kaggle request is replayed. Read the exact frozen source
capsule from stdin. The HeptaRuntime supervisor must enforce 1 CPU / 2 GiB /
600 seconds; this runner additionally verifies its cgroup, pins one available
CPU, limits subprocess deadlines, and reports the final private disk size.
Disk size is a final observation, not a filesystem quota.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys
import sysconfig
import time
import traceback
import urllib.parse
import zipfile

TASK = 'trnm-a04fb8df-runtime527-offline-ai395-cpu312-06'
SOURCE_TASK = 'trnm-a04fb8df-runtime527-cpu312-tokenizer-fixture-04'
ROOT = Path('/home/qq/chain-a04f-runtime527-offline-cpu312-06')
CACHE_ARCHIVE = Path('/home/qq/chain-a04f-runtime527-wheelcache-04/runtime527-wheel-cache.zip')
CACHE_SHA256 = None
CACHE_BYTES = None
CACHE_EXPECTED = {}
INTERPRETER_EXPECTED = {'python': '3.12.16 (main, Dec  1 2026, 15:53:36) [Clang 23.1.3 ]', 'executable': '/home/qq/.local/share/uv/python/cpython-3.12.16-linux-x86_64-gnu/bin/python3.12', 'resolved_executable': '/home/qq/.local/share/uv/python/cpython-3.12.16-linux-x86_64-gnu/bin/python3.12', 'implementation': 'cpython', 'machine': 'x86_64', 'libc': ['glibc', '2.43'], 'byteorder': 'little', 'abiflags': '', 'cache_tag': 'cpython-312', 'sysconfig': {'ABIFLAGS': '', 'EXT_SUFFIX': '.cpython-312-x86_64-linux-gnu.so', 'LDLIBRARY': 'libpython3.12.so', 'LDVERSION': '3.12', 'LIBDIR': '/home/qq/.local/share/uv/python/cpython-3.12.16-linux-x86_64-gnu/lib', 'MULTIARCH': 'x86_64-linux-gnu', 'Py_DEBUG': 0, 'Py_ENABLE_SHARED': 1, 'Py_GIL_DISABLED': None, 'SHLIB_SUFFIX': '.so', 'SIZEOF_VOID_P': 8, 'SIZEOF_WCHAR_T': 4, 'SOABI': 'cpython-312-x86_64-linux-gnu', 'WITH_PYMALLOC': 1}, 'files': [{'real_path': '/home/qq/.local/share/uv/python/cpython-3.12.16-linux-x86_64-gnu/bin/python3.12', 'bytes': 31062600, 'sha256': '4a1fe4df3f608f79f79d2f18693ba4440eca4998cf9806b480e48c84a6fc5b6d'}, {'real_path': '/home/qq/.local/share/uv/python/cpython-3.12.16-linux-x86_64-gnu/lib/libpython3.12.so.1.0', 'bytes': 32890400, 'sha256': '87a4c83b2cee645dfae9a671b732c3714ec57d1f3e6d016c3aeb9678046d52b3'}]}
OFFLINE_LOCK_SHA256 = 'f90b011d0eba55e11c42a7f42400caed32715c865ad57235214e92e5c87e251a'
CAPSULE_SHA256 = 'a9c1c161cf7c398bebe968992cbdabcaec637aa06e54190b06c2515018cd4feb'
LOCK_SHA256 = 'b268444fae314544ac776aca7b0c84aaa8bb3be559aa69fe6c9fb04d586b9e3a'
START = time.monotonic()
DEADLINE = START + 575
STEPS = []
CREATED = False
SOURCE_EXPECTED = {}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def store(name, data):
    (ROOT / 'evidence' / name).write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')


def emit(data):
    print(json.dumps(data, sort_keys=True), flush=True)


def limits():
    entry = next(line.split(':', 2)[2] for line in Path('/proc/self/cgroup').read_text().splitlines()
                 if line.startswith('0::'))
    path = Path('/sys/fs/cgroup') / entry.lstrip('/')
    return dict(path=str(path), memory_max=(path/'memory.max').read_text().strip(),
                cpu_max=(path/'cpu.max').read_text().strip())


def final_source_integrity():
    observations = []
    for name, entry in SOURCE_EXPECTED.items():
        path = ROOT/'source'/name
        record = dict(path=name,expected_bytes=entry['bytes'],expected_sha256=entry['sha256'])
        descriptor = None
        try:
            ancestors = [path.parent]
            while ancestors[-1]!=ROOT:
                ancestors.append(ancestors[-1].parent)
            if any(parent.is_symlink() or not parent.is_dir() for parent in ancestors):
                raise RuntimeError('source parent changed type')
            descriptor = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
            before = os.fstat(descriptor)
            if not stat.S_ISREG(before.st_mode) or before.st_size!=entry['bytes']:
                raise RuntimeError('source member changed type or size')
            with os.fdopen(descriptor,'rb',closefd=False) as stream:
                raw = stream.read(entry['bytes']+1)
            after = os.fstat(descriptor)
            fields = ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
            record.update(actual_bytes=len(raw),actual_sha256=digest(raw),
                stable_descriptor=all(getattr(before,key)==getattr(after,key) for key in fields))
            record['matched'] = (len(raw)==entry['bytes'] and digest(raw)==entry['sha256']
                                  and record['stable_descriptor'])
        except Exception as error:
            record.update(matched=False,error_type=type(error).__name__,error=str(error))
        finally:
            if descriptor is not None:
                os.close(descriptor)
        observations.append(record)
    return dict(expected_count=14,checked_count=len(observations),
        all_matched=len(observations)==14 and all(item['matched'] for item in observations),
        files=observations,scope='all frozen source members re-read at completion, not historical continuous filesystem attestation')


"""Reviewed helper source embedded into the new native offline runner."""

def checked_regular_sha256(path, expected_bytes):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != expected_bytes:
            raise RuntimeError('cache member type, link count or size differs')
        hashed = hashlib.sha256()
        actual = 0
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            while actual < expected_bytes:
                block = stream.read(min(1024 * 1024, expected_bytes - actual))
                if not block:
                    break
                actual += len(block)
                hashed.update(block)
            if stream.read(1):
                raise RuntimeError('cache member grew during read')
        after = os.fstat(descriptor)
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        if actual != expected_bytes or any(getattr(before, key) != getattr(after, key) for key in fields):
            raise RuntimeError('cache member descriptor changed during read')
        return hashed.hexdigest()
    finally:
        os.close(descriptor)


def install_cache_from_archive(capsule):
    global CACHE_EXPECTED
    bootstrap = dict(name='pip', version='26.3', filename='pip-26.3-py3-none-any.whl', bytes=1950951,
        sha256='f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13')
    records = capsule['expected_wheels'] + [bootstrap]
    expected = {entry['filename']: entry for entry in records}
    if len(records) != 47 or len(expected) != 47 or sum(x['bytes'] for x in records) != 254272932:
        raise RuntimeError('offline cache must contain the exact 46 wheels plus fixed pip')
    expected_zip_bytes = 254272932 + sum(76 + 2 * len(name.encode('ascii')) for name in expected) + 22
    if CACHE_BYTES != expected_zip_bytes:
        raise RuntimeError('cache ZIP byte count differs from deterministic stored archive shape')
    for parent in (CACHE_ARCHIVE.parent, CACHE_ARCHIVE.parent.parent):
        if parent.is_symlink() or not parent.is_dir():
            raise RuntimeError('cache archive parent changed type')
    observed_sha = checked_regular_sha256(CACHE_ARCHIVE, CACHE_BYTES)
    if observed_sha != CACHE_SHA256:
        raise RuntimeError('received cache archive differs from acquired archive SHA256')
    wheelhouse = ROOT / 'wheelhouse'
    wheelhouse.mkdir(mode=0o700)
    CACHE_EXPECTED = expected
    observations = []
    with zipfile.ZipFile(CACHE_ARCHIVE, 'r', allowZip64=False) as archive:
        members = archive.infolist()
        if archive.comment or len(members) != 47 or {x.filename for x in members} != set(expected):
            raise RuntimeError('archive member roster differs from the exact cache')
        for member in members:
            item = expected[member.filename]
            mode = member.external_attr >> 16
            if (member.is_dir() or member.compress_type != zipfile.ZIP_STORED or member.extra or
                member.comment or member.flag_bits or member.create_system != 3 or
                not stat.S_ISREG(mode) or (mode & 0o7777) != 0o600 or
                member.file_size != item['bytes'] or member.compress_size != item['bytes']):
                raise RuntimeError('cache ZIP member is not the expected plain stored wheel')
            target = wheelhouse / member.filename
            actual = 0
            hashed = hashlib.sha256()
            with archive.open(member, 'r') as source, target.open('xb') as destination:
                while actual < item['bytes']:
                    block = source.read(min(1024 * 1024, item['bytes'] - actual))
                    if not block:
                        break
                    actual += len(block)
                    hashed.update(block)
                    destination.write(block)
                if source.read(1):
                    raise RuntimeError('cache ZIP member has excess bytes')
                destination.flush()
                os.fsync(destination.fileno())
            if actual != item['bytes'] or hashed.hexdigest() != item['sha256']:
                raise RuntimeError('independent complete cached wheel verification failed: ' + item['name'])
            observations.append(dict(name=item['name'], filename=member.filename, bytes=actual,
                sha256=hashed.hexdigest(), independently_verified=True))
    receipt = dict(schema='trnm-runtime527-offline-cache-validation-v1', archive_path=str(CACHE_ARCHIVE),
        archive_bytes=CACHE_BYTES, archive_sha256=observed_sha, member_count=47,
        model_wheel_count=46, payload_bytes=254272932, source='same-host-verified-local-cache-only',
        all_payloads_independently_rehashed=True, files=observations)
    store('cache-extraction-validation.json', receipt)
    return bootstrap


def final_cache_integrity():
    observations = []
    wheelhouse = ROOT / 'wheelhouse'
    for name, entry in CACHE_EXPECTED.items():
        record = dict(filename=name, expected_bytes=entry['bytes'], expected_sha256=entry['sha256'])
        try:
            if wheelhouse.is_symlink() or not wheelhouse.is_dir():
                raise RuntimeError('wheelhouse changed type')
            record['actual_sha256'] = checked_regular_sha256(wheelhouse / name, entry['bytes'])
            record['matched'] = record['actual_sha256'] == entry['sha256']
        except Exception as error:
            record.update(matched=False, error_type=type(error).__name__, error=str(error))
        observations.append(record)
    return dict(expected_count=47, checked_count=len(observations),
        all_matched=len(observations) == 47 and all(x['matched'] for x in observations), files=observations,
        scope='complete cached payload bytes reread at completion; not continuous host attestation')


def verify_interpreter_identity():
    expected=INTERPRETER_EXPECTED
    observed=dict(python=sys.version,executable=sys.executable,
        resolved_executable=str(Path(sys.executable).resolve(strict=True)),
        implementation=sys.implementation.name,machine=platform.machine(),
        libc=list(platform.libc_ver()),byteorder=sys.byteorder,abiflags=sys.abiflags,
        cache_tag=sys.implementation.cache_tag,
        sysconfig={name:sysconfig.get_config_var(name) for name in expected['sysconfig']})
    if any(observed[name]!=expected[name] for name in observed):
        raise RuntimeError('frozen CPython 3.12.16 interpreter, ABI or macros differ')
    observed['files']=[]
    for item in expected['files']:
        actual=checked_regular_sha256(Path(item['real_path']),item['bytes'])
        if actual!=item['sha256']:
            raise RuntimeError('frozen interpreter executable or libpython bytes differ')
        observed['files'].append(dict(item,actual_sha256=actual,matched=True))
    observed.update(all_matched=True,full_interpreter_distribution_hashed=False,
        scope='observed installed executable and libpython plus ABI; not continuous host attestation')
    return observed


def run(name, argv, env, timeout):
    before = time.monotonic()
    remaining = DEADLINE - before
    if remaining <= 0:
        raise TimeoutError('overall research deadline exhausted before ' + name)
    paths = {stream: ROOT/'evidence'/(name+'.'+stream) for stream in ('stdout', 'stderr')}
    with paths['stdout'].open('wb') as out, paths['stderr'].open('wb') as err:
        try:
            result = subprocess.run(argv, cwd=ROOT/'source', env=env, stdout=out, stderr=err,
                                    timeout=min(timeout, remaining), check=False)
            item = dict(step=name, argv=argv, exit_code=result.returncode,
                        elapsed_seconds=time.monotonic()-before, timeout=False)
        except subprocess.TimeoutExpired:
            item = dict(step=name, argv=argv, exit_code=None,
                        elapsed_seconds=time.monotonic()-before, timeout=True)
    for stream, path in paths.items():
        raw = path.read_bytes()
        item[stream] = dict(bytes=len(raw), sha256=digest(raw),
                            tail=raw[-6000:].decode('utf-8', errors='replace'))
    STEPS.append(item)
    store('steps.json', STEPS)
    emit(item)
    if item['exit_code'] != 0:
        raise RuntimeError(name + ' did not pass')


TEST_CODE = r'''
import importlib.metadata as metadata
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path.cwd()/'scripts'))
expected = json.loads(sys.argv[2])
unittest.TestCase.maxDiff = None
class EvidenceResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.started_ids = []
    def startTest(self, test):
        self.started_ids.append(test.id())
        super().startTest(test)
suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(name)
                           for name in expected)
result = unittest.TextTestRunner(verbosity=2, resultclass=EvidenceResult).run(suite)
expected_ids = sorted(name+'.'+method for name, methods in expected.items() for method in methods)
receipt = dict(tests_run=result.testsRun, skipped=len(result.skipped),
    failures=len(result.failures), errors=len(result.errors), successful=result.wasSuccessful(),
    qualification=False, original_campaign_executed=False,
    expected_counts={name:len(methods) for name,methods in expected.items()},
    actual_counts={name:sum(i.startswith(name+'.') for i in result.started_ids) for name in expected},
    expected_test_ids=expected_ids, started_test_ids=result.started_ids,
    failure_ids=[test.id() for test,_ in result.failures],
    error_ids=[test.id() for test,_ in result.errors],
    skipped_ids=[test.id() for test,_ in result.skipped],
    failure_details=[dict(test_id=test.id(),traceback=detail) for test,detail in result.failures],
    error_details=[dict(test_id=test.id(),traceback=detail) for test,detail in result.errors])
receipt['passed'] = (result.wasSuccessful() and result.testsRun==32 and not result.skipped
    and sorted(result.started_ids)==expected_ids and len(set(result.started_ids))==32)
Path(sys.argv[1]).write_text(json.dumps(receipt, indent=2, sort_keys=True)+'\n')
print(json.dumps(receipt, sort_keys=True), flush=True)
sys.exit(0 if receipt['passed'] else 1)
'''


def main():
    global CREATED, SOURCE_EXPECTED, CACHE_SHA256, CACHE_BYTES
    if len(sys.argv)!=3 or not re.fullmatch("[0-9a-f]{64}",sys.argv[1]):
        raise RuntimeError("expected the acquired cache SHA256 and exact byte count")
    CACHE_SHA256 = sys.argv[1]
    CACHE_BYTES = int(sys.argv[2])
    initial = dict(task=TASK, python=sys.version, executable=sys.executable,
        machine=platform.machine(), libc=platform.libc_ver(), implementation=sys.implementation.name,
        private_path=str(ROOT), existing=ROOT.exists() or ROOT.is_symlink(),
        free_bytes=shutil.disk_usage(ROOT.parent).free, scope='NEW-runtime527-adapter-tiny-normal-controls',
        old_kaggle02_replayed=False, model_qualification=False)
    emit(dict(environment=initial))
    if initial['existing']:
        raise RuntimeError('private target exists; inspect original job instead of rerunning')
    if sys.version_info[:3] != (3,12,16) or sys.implementation.name != 'cpython' or platform.machine() != 'x86_64':
        raise RuntimeError('this new frozen task requires the observed CPython 3.12.16 x86_64 target')
    interpreter_identity=verify_interpreter_identity()
    if platform.libc_ver()[0] != 'glibc' or tuple(map(int,platform.libc_ver()[1].split('.'))) < (2,34):
        raise RuntimeError('full closure requires glibc >= 2.34')
    if initial['free_bytes'] < 3*1024**3:
        raise RuntimeError('insufficient space for a 2 GiB final target plus transient unpacking')
    controls = limits()
    quota, period = controls['cpu_max'].split()
    if controls['memory_max']=='max' or int(controls['memory_max'])>2*1024**3:
        raise RuntimeError('required supervisor memory boundary is not installed')
    if quota=='max' or int(quota)>int(period):
        raise RuntimeError('required supervisor CPU boundary is not installed')
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(allowed)})
    controls['affinity'] = sorted(os.sched_getaffinity(0))
    raw = sys.stdin.buffer.read(1024*1024+1)
    if len(raw)>1024*1024 or digest(raw)!=CAPSULE_SHA256:
        raise RuntimeError('source capsule bytes/hash mismatch')
    capsule = json.loads(raw)
    if capsule['task_id']!=SOURCE_TASK or capsule['lock_sha256']!=LOCK_SHA256:
        raise RuntimeError('new task/profile identity mismatch')
    if len(capsule['expected_wheels'])!=46 or sum(x['bytes'] for x in capsule['expected_wheels'])!=252321981:
        raise RuntimeError('new closure size/count mismatch')
    if len(capsule['files'])!=14:
        raise RuntimeError('new source roster requires exactly 14 frozen members')
    SOURCE_EXPECTED = {name:{key:entry[key] for key in ('bytes','sha256')}
                       for name,entry in capsule['files'].items()}
    ROOT.mkdir(mode=0o700)
    CREATED = True
    for name in ('evidence','source','tmp','hf'):
        (ROOT/name).mkdir(mode=0o700)
    store('environment.json', dict(initial, resource_controls=controls))
    for name, entry in capsule['files'].items():
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise RuntimeError('unsafe source capsule path')
        data = base64.b64decode(entry['base64'],validate=True)
        if len(data)!=entry['bytes'] or digest(data)!=entry['sha256']:
            raise RuntimeError('source member mismatch: '+name)
        path = ROOT/'source'/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    lock = ROOT/'source/scripts/ci/model-runtime-527-cpu-requirements.txt'
    if digest(lock.read_bytes())!=LOCK_SHA256:
        raise RuntimeError('new model lock mismatch')
    store('interpreter-start-integrity.json',interpreter_identity)
    store('source-capsule-receipt.json', dict(task_id=TASK,source_task_id=SOURCE_TASK,capsule_sha256=CAPSULE_SHA256,
        lock_sha256=LOCK_SHA256,profile=capsule['runtime_profile'],
        files={k:{key:entry[key] for key in ('sha256','bytes')} for k,entry in capsule['files'].items()},
        expected_tests=capsule['expected_tests'],qualification=False))
    bootstrap = install_cache_from_archive(capsule)
    offline_lines = ['# Derived x86_64 CPython 3.12 offline execution lock. Frozen source lock remains unchanged.',
        '# Exactly 46 reviewed payload identities; local cache only, no alternative wheel hashes.']
    offline_lines += [item['name']+'=='+item['version']+' --hash=sha256:'+item['sha256']
        for item in sorted(capsule['expected_wheels'],key=lambda item:item['name'])]
    offline_lock = ROOT/'offline-requirements.txt'
    offline_lock.write_text('\n'.join(offline_lines)+'\n')
    if digest(offline_lock.read_bytes())!=OFFLINE_LOCK_SHA256:
        raise RuntimeError('derived offline lock differs from reviewed mapping')
    store('offline-lock-receipt.json',dict(frozen_source_lock_sha256=LOCK_SHA256,
        derived_execution_lock_sha256=OFFLINE_LOCK_SHA256,source_lock_modified=False,
        exact_x86_64_package_versions_and_wheel_hashes_preserved=True))
    env = os.environ.copy()
    for key in ('PYTHONPATH','PYTHONHOME','PIP_INDEX_URL','PIP_EXTRA_INDEX_URL','PIP_TARGET','PIP_PREFIX'):
        env.pop(key,None)
    env.update(PYTHONNOUSERSITE='1',PIP_CONFIG_FILE=os.devnull,PIP_NO_CACHE_DIR='1',
        HF_HOME=str(ROOT/'hf'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_DATASETS_OFFLINE='1',
        HF_HUB_DISABLE_TELEMETRY='1',USE_HUB_KERNELS='0',
        OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',
        TOKENIZERS_PARALLELISM='false',TMPDIR=str(ROOT/'tmp'),TRNM_TRANSFORMERS527_TENSOR_TESTS='1')
    run('venv-create',[sys.executable,'-m','venv','--without-pip',str(ROOT/'venv')],env,45)
    py = str(ROOT/'venv/bin/python')
    wheel = ROOT/'wheelhouse'/bootstrap['filename']
    if checked_regular_sha256(wheel,bootstrap['bytes'])!=bootstrap['sha256']:
        raise RuntimeError('offline pinned pip bootstrap bytes/hash mismatch')
    store('bootstrap-payload.json',dict(bootstrap,payload_verified=True))
    requirement = ROOT/'pip-bootstrap-requirements.txt'
    requirement.write_text('pip @ '+wheel.as_uri()+' --hash=sha256:'+bootstrap['sha256']+'\n')
    bootstrap_code = 'import sys,runpy;sys.path.insert(0,sys.argv.pop(1));runpy.run_module("pip",run_name="__main__")'
    run('pip-bootstrap',[py,'-I','-c',bootstrap_code,str(wheel),'--isolated','install',
        '--disable-pip-version-check','--no-index','--no-deps','--only-binary=:all:','--require-hashes',
        '--report',str(ROOT/'evidence/bootstrap-install-report.json'),'-r',str(requirement)],env,45)
    run('pip-bootstrap-version',[py,'-I','-c',
        'import importlib.metadata as m;v=m.version("pip");print(v);assert v=="26.3"'],env,15)
    run('pip-install',[py,'-I','-m','pip','--isolated','install','--disable-pip-version-check',
        '--no-index','--find-links',str(ROOT/'wheelhouse'),'--only-binary=:all:','--require-hashes','--no-cache-dir',
        '--report',str(ROOT/'evidence/install-report.json'),'-r',str(offline_lock)],env,240)
    install = json.loads((ROOT/'evidence/install-report.json').read_text())
    normalize = lambda name: re.sub(r'[-_.]+','-',name).lower()
    observed = {normalize(item['metadata']['name']):item for item in install['install']}
    expected = {normalize(item['name']):item for item in capsule['expected_wheels']}
    if set(observed)!=set(expected) or len(install['install'])!=46:
        raise RuntimeError('installed closure differs from the exact 46 wheels')
    for name, entry in expected.items():
        item = observed[name]
        if (item['metadata']['version']!=entry['version'] or
            item['download_info']['archive_info']['hashes']['sha256']!=entry['sha256']):
            raise RuntimeError('installed version/wheel hash differs: '+name)
        location = urllib.parse.urlsplit(item['download_info']['url'])
        if location.scheme!='file' or location.netloc not in ('','localhost') or Path(urllib.parse.unquote(location.path))!=ROOT/'wheelhouse'/entry['filename']:
            raise RuntimeError('installer source was not the exact local cached wheel: '+name)
    store('install-report-validation.json',dict(wheel_count=46,exact_versions=True,
        exact_archive_hashes=True,installer_enforced_require_hashes=True,
        independent_payload_rehash=True,package_sources_local_only=True,
        network_traffic_measured=False,expected_cached_model_bytes=252321981))
    run('pip-check',[py,'-I','-m','pip','--isolated','check'],env,20)
    version_code = ('import importlib.metadata as m,json,re,sys,torch;'
        'expected=json.loads(sys.argv[1]);actual={n:m.version(n) for n in expected};'
        'installed={re.sub(r"[-_.]+","-",d.metadata["Name"]).lower():d.version for d in m.distributions()};'
        'print(json.dumps({"expected":expected,"actual":actual,"installed":installed,"torch_cuda":torch.version.cuda,"torch_hip":torch.version.hip},sort_keys=True));'
        'assert actual==expected;assert set(installed)==set(expected)|{"pip"};'
        'assert installed["pip"]=="26.3";assert torch.version.cuda is None and torch.version.hip is None')
    run('exact-versions',[py,'-I','-c',version_code,
        json.dumps({name:item['version'] for name,item in expected.items()})],env,25)
    run('runtime527-actual-tests',[py,'-I','-c',TEST_CODE,str(ROOT/'evidence/tests-summary.json'),
        json.dumps(capsule['expected_tests'])],env,120)
    tests = json.loads((ROOT/'evidence/tests-summary.json').read_text())
    if tests['passed'] is not True:
        raise RuntimeError('expected 32 actual tests did not pass')
    return True


def finish(passed, failure=None):
    summary = dict(task_id=TASK,status='PASS' if passed else 'FAIL',
        compatibility_passed=passed,elapsed_seconds=time.monotonic()-START,
        capsule_sha256=CAPSULE_SHA256,lock_sha256=LOCK_SHA256,
        derived_offline_lock_sha256=OFFLINE_LOCK_SHA256,archive_sha256=CACHE_SHA256,archive_bytes=CACHE_BYTES,
        new_runtime_profile_only=True,old_kaggle02_replayed=False,
        original_campaign_executed=False,qualification=False,pretrained_weights_downloaded=False,
        frozen_proof_inputs_modified=False,failure=failure,steps=STEPS)
    if CREATED:
        try:
            interpreter_integrity=verify_interpreter_identity()
            store('interpreter-end-integrity.json',interpreter_integrity)
            summary['interpreter_end_verified']=True
        except Exception as error:
            summary.update(status='FAIL',compatibility_passed=False,interpreter_end_verified=False,
                interpreter_end_error=dict(type=type(error).__name__,message=str(error)))
        integrity = final_source_integrity()
        store('final-source-integrity.json',integrity)
        summary['source_integrity_end_verified'] = integrity['all_matched']
        summary['source_members_checked_at_end'] = integrity['checked_count']
        if not integrity['all_matched']:
            summary.update(status='FAIL',compatibility_passed=False,
                post_source_integrity_failure='frozen source bytes changed or could not be re-read')
        cache_integrity = final_cache_integrity()
        store('final-cache-integrity.json',cache_integrity)
        summary['cached_payloads_end_verified'] = cache_integrity['all_matched']
        if not cache_integrity['all_matched']:
            summary.update(status='FAIL',compatibility_passed=False)
        try:
            summary['archive_end_sha256'] = checked_regular_sha256(CACHE_ARCHIVE,CACHE_BYTES)
            summary['archive_end_verified'] = summary['archive_end_sha256']==CACHE_SHA256
        except Exception as error:
            summary['archive_end_verified'] = False
            summary['archive_end_error'] = dict(type=type(error).__name__,message=str(error))
        if not summary['archive_end_verified']:
            summary.update(status='FAIL',compatibility_passed=False)
        external_archive_bytes = CACHE_ARCHIVE.stat().st_size if CACHE_ARCHIVE.is_file() else 0
        summary['received_cache_archive_bytes_outside_private_target'] = external_archive_bytes
        size = external_archive_bytes + sum(path.stat().st_size for path in ROOT.rglob('*')
                   if path.is_file() and not path.is_symlink())
        summary.update(private_bytes_before_bundle=size,final_disk_budget_bytes=2*1024**3,
            evidence_bundle_reserve_bytes=16*1024**2,
            disk_is_post_run_check_not_quota=True,within_disk_budget=size+16*1024**2<=2*1024**3)
        if not summary['within_disk_budget']:
            summary.update(status='FAIL',compatibility_passed=False)
        tests = ROOT/'evidence/tests-summary.json'
        summary['tests'] = json.loads(tests.read_text()) if tests.exists() else None
        summary['actual_test_count'] = summary['tests']['tests_run'] if summary['tests'] else 0
        store('run-summary.json',summary)
        files = {}
        for path in sorted((ROOT/'evidence').iterdir()):
            if path.is_file():
                raw = path.read_bytes()
                files[path.name] = dict(bytes=len(raw),sha256=digest(raw),base64=base64.b64encode(raw).decode())
        bundle = json.dumps(dict(summary=summary,files=files),sort_keys=True,indent=2).encode()+b'\n'
        if len(bundle)>16*1024**2:
            raise RuntimeError('evidence exceeds the bounded collection budget')
        (ROOT/'evidence-bundle.json').write_bytes(bundle)
        emit(dict(evidence_bundle=dict(path=str(ROOT/'evidence-bundle.json'),bytes=len(bundle),sha256=digest(bundle)),
                  final_private_bytes=size+len(bundle),within_final_disk_budget=size+len(bundle)<=2*1024**3))
        if size+len(bundle)>2*1024**3:
            summary.update(status='FAIL',compatibility_passed=False,within_disk_budget=False)
            store('final-disk-budget-failure.json',summary)
    emit(summary)
    return 0 if summary['compatibility_passed'] else 1


if __name__ == '__main__':
    try:
        passed = main()
        failure = None
    except Exception as error:
        passed = False
        failure = dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        emit(dict(failure=failure))
        if CREATED:
            store('failure.json',failure)
    sys.exit(finish(passed,failure))
