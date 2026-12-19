"""Compile and bind the original and parameter-projected private owner images."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import struct
import time
import traceback
from hia.platform.model_candidate_owner.build import (
    Build as CandidateBuild, REPOSITORY, IMAGE_ORDER, bind_images, check_sources, identity,
)
from hia.platform.execution_state.build import declarations, regular
from .authoring.block_liveness import transform

OWNED = 'hia/platform/model_evidence_owner/'
REQUIRED = frozenset({'README.md', 'projection_build.py', 'projection_controls.py',
    'qualify_projection.py', 'authoring/block_liveness.py', 'authoring/test_block_liveness.py'})


def source_capture() -> dict:
    directory = regular(REPOSITORY, OWNED+'projection_build.py').parent
    names = []
    for path in sorted(directory.rglob('*')):
        if path.is_symlink() or path.name == '__pycache__':
            raise ValueError('Noncanonical projection source')
        if path.is_file():
            names.append(path.relative_to(directory).as_posix())
        elif not path.is_dir():
            raise ValueError('Nonregular projection source')
    if set(names) != REQUIRED:
        raise ValueError('Projection source inventory differs')
    return {OWNED+name: identity(regular(REPOSITORY, OWNED+name).read_bytes()) for name in names}


class Build(CandidateBuild):
    def __init__(self, output: Path):
        super().__init__(output)
        self.projection_inputs = source_capture()
        self.projections = {}

    def check_projection_sources(self):
        if source_capture() != self.projection_inputs:
            raise ValueError('Projection authoring/qualification source changed')

    def build(self) -> dict:
        started = time.monotonic_ns()
        baseline = copy.deepcopy(super().build())
        (self.output/'baseline-build.json').write_text(json.dumps(baseline, sort_keys=True, indent=2)+'\n')
        (self.output/'baseline-owner.elf').write_bytes(self.executable)
        baseline_images = dict(self.images)
        self.executable = None
        error = None; checks = []; original_elf = None
        try:
            for name in IMAGE_ORDER:
                before = self.sources[name]
                after, proof = transform(before)
                left, right = declarations(before), declarations(after)
                if left.keys() != right.keys():
                    raise ValueError('Projected function inventory changed')
                proof['functions_source'] = {fn: {'original': identity(left[fn]),
                    'projected': identity(right[fn])} for fn in left}
                (self.output/(name+'-before.hepta')).write_bytes(before)
                (self.output/(name+'-projected.hepta')).write_bytes(after)
                (self.output/(name+'-projection.json')).write_text(json.dumps(proof, sort_keys=True, indent=2)+'\n')
                self.projections[name] = proof
                self.images[name] = self.pinned.stage(self.pinned.compiler, after, 'compile-projected-'+name)
                (self.output/(name+'-projected.flat')).write_bytes(self.images[name])
            payload = struct.pack('<2Q', len(self.images['owner']), len(self.images['root']))
            payload += self.images['owner']+self.images['root']
            original_elf = self.pinned.stage(self.images['old_emitter'], payload, 'emit-projected-original-owner')
            (self.output/'projected-original-owner.elf').write_bytes(original_elf)
            payload = struct.pack('<4Q', *(len(self.images[name]) for name in IMAGE_ORDER))
            payload += b''.join(self.images[name] for name in IMAGE_ORDER)
            elf = self.pinned.stage(self.images['emitter'], payload, 'emit-projected-candidate-owner')
            bind_images(elf, self.images, original_elf)
            (self.output/'owner.elf').write_bytes(elf)
            self.executable = elf
        except BaseException as failure:
            error = {'error': repr(failure), 'traceback': traceback.format_exc()}
        finally:
            for label, check in (('pinned-compiler', self.pinned.check_pin),
                    ('candidate-source', lambda: check_sources(self.inputs, self.original)),
                    ('projection-source', self.check_projection_sources)):
                try: check()
                except BaseException as failure: checks.append({'stage': label, 'error': repr(failure)})
            self.report = {'schema': 'trnm.block-projected-owner-build.v1',
                'status': 'PASS' if error is None and not checks and self.executable else 'FAIL',
                'failure': error, 'source_inputs': self.inputs, 'original_sources': self.original,
                'projection_inputs': self.projection_inputs, 'baseline_build': baseline,
                'projections': self.projections, 'stages': copy.deepcopy(self.pinned.stages),
                'baseline_images': {n: identity(v) for n, v in baseline_images.items()},
                'images': {n: identity(v) for n, v in self.images.items()},
                'executable': None if self.executable is None else identity(self.executable),
                'original_executable': None if original_elf is None else identity(original_elf),
                'source_after': {'status': 'PASS' if not checks else 'FAIL', 'errors': checks},
                'original_elf_cap_bytes': 1048576, 'original_function_cap': 128,
                'operations_removed': 0, 'defining_instructions_retained': True,
                'same_private_heap': True, 'runtime_host_proxy': False,
                'actual_model_evidence_admit_executed': False,
                'elapsed_ns': time.monotonic_ns()-started}
            (self.output/'build.json').write_text(json.dumps(self.report, sort_keys=True, indent=2)+'\n')
        if self.report['status'] != 'PASS':
            raise RuntimeError('Actual block-projection build failed: '+repr(error))
        return self.report
