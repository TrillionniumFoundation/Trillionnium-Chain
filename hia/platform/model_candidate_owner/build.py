"""Four actual native images, one private owner heap, unchanged 1 MiB ELF cap."""
from __future__ import annotations
import json
import os
from pathlib import Path
import struct
import sys
import time
from hia.platform.build import Build as PinnedBuild, inspect_executable
from hia.platform.execution_state.build import identity, digest, regular
from hia.platform.execution_state.rust_oracle import original_manifest
from hia.platform.model_state_owner.build import compose as original_compose
from .authoring.generate import generate

REPOSITORY = Path(__file__).resolve().parents[3]
OWNED = 'hia/platform/model_candidate_owner/'
REQUIRED = frozenset({'README.md', 'build.py', 'controller.hepta', 'kernel.hepta',
    'emitter.hepta', 'native_io.py', 'cases.py', 'rust_reference.rs', 'rust_oracle.py',
    'qualify.py', 'kernel_controls.py', 'test_integrity.py', 'authoring/controller_source.py',
    'authoring/generate.py', 'authoring/emitter.py'})
IMAGE_ORDER = ('owner', 'root', 'controller', 'kernel')


def owned_paths(repository: Path = REPOSITORY) -> list[str]:
    root = regular(repository, OWNED+'build.py').parent
    names = []
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError('Symbolic candidate-owner source')
        if path.is_dir():
            if path.name == '__pycache__':
                raise ValueError('Bytecode directory is not source')
            continue
        name = path.relative_to(root).as_posix()
        regular(repository, OWNED+name); names.append(name)
    if set(names) != REQUIRED:
        raise ValueError('Candidate-owner source inventory differs: '+repr(sorted(set(names)^REQUIRED)))
    return [OWNED+name for name in names]


def compose() -> tuple[dict, dict, dict]:
    original, captured, _ = original_compose()
    for name in owned_paths()+['hia/tests/test_model_candidate_owner.py','hia/tests/native_support.py']:
        raw = regular(REPOSITORY, name).read_bytes()
        if name in captured and captured[name] != identity(raw):
            raise ValueError('Captured source changed: '+name)
        captured[name] = identity(raw)
    emitter_source = regular(REPOSITORY, 'hia/platform/execution_state/linux_emitter.hepta').read_bytes()
    generated, receipt = generate(original, emitter_source)
    for name, raw in generated.items():
        if regular(REPOSITORY, OWNED+name+'.hepta').read_bytes() != raw:
            raise ValueError('Exact generated/shared/renamed candidate source differs: '+name)
    sources = {'owner': original['owner'], 'root': original['root'],
        'old_emitter': original['old_emitter'], **generated}
    return sources, dict(sorted(captured.items())), receipt


def check_sources(inputs: dict, original: dict) -> None:
    _, current, _ = compose()
    if current != inputs or original_manifest(REPOSITORY) != original:
        raise ValueError('Exact candidate-owner source closure changed')


def bind_images(elf: bytes, images: dict, old_elf: bytes) -> None:
    inspect_executable(elf)
    if len(elf) > 1048576:
        raise ValueError('Original 1 MiB executable cap exceeded')
    sizes = tuple(len(images[name]) for name in IMAGE_ORDER)
    body = b''.join(images[name] for name in IMAGE_ORDER)
    if len(elf) != 4096+len(body) or elf[4096:] != body or struct.unpack_from('<4Q', elf, 1552) != sizes:
        raise ValueError('Four exact native images/extents differ')
    if elf[1584:1600] != bytes(16):
        raise ValueError('Unexpected fifth image or adapter selector')
    if old_elf[1560:] != images['owner']+images['root'] or len(old_elf) != 1560+sizes[0]+sizes[1]:
        raise ValueError('Original native emitter image binding differs')
    prefix = bytearray(elf[:1560])
    for start, end in ((96,112), (1552,1560), (0x2ea,0x2f1), (0x3b8,0x3c6)):
        prefix[start:end] = old_elf[start:end]
    if bytes(prefix) != old_elf[:1560]:
        raise ValueError('Original syscall body differs beyond explicit selectors/sizes')


class Build:
    def __init__(self, output: Path):
        self.output = output.absolute()
        if self.output.resolve() != self.output or REPOSITORY in self.output.parents:
            raise ValueError('Real external build directory required')
        self.output.mkdir(mode=0o700)
        sys.path.insert(0, os.environ['HIA_TOOLCHAIN_ROOT'])
        self.sources, self.inputs, self.composition = compose()
        self.original = original_manifest(REPOSITORY)
        self.pinned = PinnedBuild(self.output/'pinned-native')
        self.images = {}; self.executable = None; self.report = None

    def build(self) -> dict:
        started = time.monotonic_ns(); failure = None; errors = []; old_elf = None
        try:
            for name in (*IMAGE_ORDER, 'old_emitter', 'emitter'):
                source = self.sources[name]
                (self.output/(name+'.hepta')).write_bytes(source)
                image = self.pinned.stage(self.pinned.compiler, source, 'compile-'+name)
                self.images[name] = image
                (self.output/(name+('.elf' if name.endswith('emitter') else '.flat'))).write_bytes(image)
            original_input = struct.pack('<2Q', len(self.images['owner']), len(self.images['root']))
            original_input += self.images['owner']+self.images['root']
            old_elf = self.pinned.stage(self.images['old_emitter'], original_input, 'emit-original-owner')
            (self.output/'original-owner.elf').write_bytes(old_elf)
            payload = struct.pack('<4Q', *(len(self.images[n]) for n in IMAGE_ORDER))
            payload += b''.join(self.images[n] for n in IMAGE_ORDER)
            elf = self.pinned.stage(self.images['emitter'], payload, 'emit-candidate-owner')
            (self.output/'owner.elf').write_bytes(elf)
            bind_images(elf, self.images, old_elf)
            self.executable = elf
        except BaseException as error:
            failure = repr(error)
        finally:
            for label, check in (('pinned-compiler', self.pinned.check_pin),
                    ('exact-source-closure', lambda: check_sources(self.inputs, self.original))):
                try: check()
                except BaseException as error: errors.append({'stage': label, 'error': repr(error)})
            self.report = {'schema': 'trnm.model-candidate-owner-build.v1',
                'status': 'PASS' if failure is None and not errors and self.executable else 'FAIL',
                'failure': failure, 'source_inputs': self.inputs, 'source_set_sha256': digest(self.inputs),
                'original_sources': self.original, 'original_source_set_sha256': digest(self.original),
                'composition': self.composition, 'composed_inputs': {n: identity(v) for n,v in self.sources.items()},
                'toolchain': self.pinned.lock, 'compiler_sha256': identity(self.pinned.compiler)['sha256'],
                'compiler_qualification_binding': self.pinned.binding, 'stages': self.pinned.stages,
                'images': {n: identity(v) for n,v in self.images.items()},
                'executable': None if self.executable is None else identity(self.executable),
                'original_executable': None if old_elf is None else identity(old_elf),
                'source_after': {'status': 'PASS' if not errors else 'FAIL', 'errors': errors},
                'same_private_heap': True, 'original_elf_cap_bytes': 1048576,
                'runtime_host_proxy': False, 'original_rust_executed': False,
                'elapsed_ns': time.monotonic_ns()-started}
            (self.output/'build.json').write_text(json.dumps(self.report, sort_keys=True, indent=2)+'\n')
        if self.report['status'] != 'PASS':
            raise RuntimeError('Actual candidate-owner build failed: '+repr(failure))
        return self.report
