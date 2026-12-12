from pathlib import Path
import base64
import hashlib
import json
import lzma
import shutil
import subprocess
import sys
import time
import traceback

ROOT = Path('/workspace/scratch/1e67c7876368/Trillionnium-Chain')
BASE = ROOT.parent
sys.path.insert(0, str(ROOT))
from hia.tests import test_task_operation_binding_v2 as subject
from hia.tests.native_support import NativeModule

OUT = BASE / 'binding-v2-canonical-graph-01'
OUT.mkdir()
original = BASE / 'binding-v2-diagnostic-01/original'


def identity(path):
    with path.open('rb') as stream:
        return {'bytes': path.stat().st_size,
                'sha256': hashlib.file_digest(stream, 'sha256').hexdigest()}


def save(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def encoded(value):
    if isinstance(value, bytes):
        return {'base64': base64.b64encode(value).decode()}
    raise TypeError(type(value).__name__)


assert identity(original)['sha256'] == '244d79f54d6f45af007e5b7707e17a8fd7d3ffa4f8b4e4c8c5cd5d8c153de2c5'
fence = json.loads((BASE / 'binding-v2-main-graph-fence-attempt-02-before.json').read_bytes())
paths = [ROOT / row['path'] for row in fence['files']]
paths += [ROOT / 'hia/src/crypto/sha256_stream.hepta', ROOT / 'hia/tools/toolchain.py',
          *subject.ORIGINAL_INPUTS, Path(__file__), original]
before = {str(path): identity(path) for path in paths}
save('source-and-artifacts.before.json', before)
for path, wanted in subject.ORIGINAL_INPUTS.items():
    assert identity(path)['sha256'] == wanted
for path in paths:
    if path.is_relative_to(ROOT):
        target = OUT / 'source' / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', 'trillionnium',
                'rust-toolchain.toml', '.cargo'], cwd=ROOT, check=True)
head = subprocess.check_output(['git', 'rev-parse', 'HEAD', 'HEAD^{tree}'], cwd=ROOT).decode().splitlines()
assert head[0] == fence['head']
save('invocation.json', {
    'argv': sys.argv, 'head_and_tree': head,
    'profile': 'CANONICAL_GRAPH_VALUE_DIFFERENTIAL_WITH_RETAINED_ORIGINAL',
    'native_build': 'Fresh Direct and Selfhost NativeModule on the canonical working-tree includes graph',
    'original': identity(original),
    'original_provenance': 'Actual previously linked original Rust adapter, retained in the focused archive',
    'original_focused_archive_sha256': '8ae07a201461b42f5f088b923beb6741151add571a7a9de05bde0d2a5df3730d',
    'fresh_original_cargo_build': False,
    'formal_unittest_result': 'FAIL in three separate original SQLite compiler attempts',
    'formal_gate_replaced': False,
})
report = {'profile': 'CANONICAL_GRAPH_VALUE_DIFFERENTIAL_WITH_RETAINED_ORIGINAL',
          'status': 'FAIL', 'full_service_qualification': False,
          'fresh_original_cargo_build': False, 'formal_gate_replaced': False,
          'backends': {}}
started = time.monotonic_ns()
try:
    for backend in ('direct', 'selfhost'):
        began = time.monotonic_ns()
        with NativeModule(subject.SOURCE, byte_exports=('f0',), backend=backend) as module:
            built = OUT / backend
            built.mkdir()
            for path in Path(module.library).parent.rglob('*'):
                if path.is_file():
                    target = built / path.relative_to(Path(module.library).parent)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, target)
            save(backend + '.build.json', module.receipt)
            save(backend + '.core.json', module.document)
            stream_path = OUT / (backend + '.observations.jsonl.xz')
            records = [0]
            with lzma.open(stream_path, 'wt', preset=3) as stream:
                def observe(kind, data):
                    records[0] += 1
                    stream.write(json.dumps({'index': records[0], 'kind': kind, **data},
                                            default=encoded, separators=(',', ':')) + '\n')
                phases = {}
                for phase in ('decode', 'value_methods', 'capacity'):
                    phases[phase] = getattr(subject, 'verify_' + phase)(module, original, observe=observe)
                    print(json.dumps({'backend': backend, 'phase': phase,
                                      'cases': phases[phase]['cases']}), flush=True)
            report['backends'][backend] = {
                'status': 'PASS', 'artifact_sha256': module.artifact_sha256,
                'phases': phases, 'observation_records': records[0],
                'observations_sha256': identity(stream_path)['sha256'],
                'elapsed_ns': time.monotonic_ns() - began,
            }
    report['status'] = 'PASS'
except BaseException as error:
    report['error'] = {'type': type(error).__name__, 'message': str(error)}
    (OUT / 'failure-traceback.txt').write_text(traceback.format_exc())
    raise
finally:
    after = {str(path): identity(path) for path in paths}
    save('source-and-artifacts.after.json', after)
    same_head = subprocess.check_output(['git', 'rev-parse', 'HEAD', 'HEAD^{tree}'], cwd=ROOT).decode().splitlines() == head
    report['source_artifact_fence'] = 'PASS' if before == after and same_head else 'FAIL'
    if report['source_artifact_fence'] != 'PASS':
        report['status'] = 'FAIL'
    report['elapsed_ns'] = time.monotonic_ns() - started
    save('report.json', report)
    print(json.dumps({k: v for k, v in report.items() if k != 'backends'}), flush=True)
assert report['status'] == 'PASS'
