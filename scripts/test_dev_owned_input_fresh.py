"""Independent fresh filesystem/owned-wait4 controls; no historical or settlement inputs."""
import copy
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import tempfile
import time
import unittest
from unittest.mock import patch

import dev_runtime_artifacts as artifacts
import dev_owned_wait4_timeval as wait4


class RuntimeArtifactControls(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'a').mkdir()
        (self.root / 'a' / 'x').write_bytes(b'abc')
        (self.root / 'a' / 'y').write_bytes(b'd')

    def test_independent_inventory_exact_sorted_bytes(self):
        m = artifacts.snapshot(self.root, ['a'])
        files = [{'path': 'a/x', 'sha256': hashlib.sha256(b'abc').hexdigest(), 'size': 3},
                 {'path': 'a/y', 'sha256': hashlib.sha256(b'd').hexdigest(), 'size': 1}]
        self.assertEqual(m['files'], files)
        self.assertEqual(m['total_bytes'], 4)
        self.assertEqual(m['inventory_sha256'], hashlib.sha256(json.dumps(files, sort_keys=True, separators=(',', ':')).encode()).hexdigest())
        self.assertEqual(artifacts.verify_installed(m, self.root, []), m)

    def test_content_mutation_and_unknown_file_refuse(self):
        m = artifacts.snapshot(self.root, ['a'])
        (self.root / 'a' / 'x').write_bytes(b'abd')
        with self.assertRaises(ValueError): artifacts.verify_installed(m, self.root, [])
        (self.root / 'a' / 'x').write_bytes(b'abc')
        (self.root / 'a' / 'new').write_bytes(b'new')
        with self.assertRaises(ValueError): artifacts.verify_installed(m, self.root, [])

    def test_symlink_path_and_nonregular_inputs_refuse_before_read(self):
        os.symlink('x', self.root / 'a' / 'link')
        with self.assertRaises(ValueError): artifacts.snapshot(self.root, ['a'])
        (self.root / 'a' / 'link').unlink()
        os.symlink('a', self.root / 'alias')
        with self.assertRaises(ValueError): artifacts.snapshot(self.root / 'alias', ['x'])
        if hasattr(os, 'mkfifo'):
            os.mkfifo(self.root / 'a' / 'fifo')
            with self.assertRaises(ValueError): artifacts.snapshot(self.root, ['a'])

    def test_manifest_shape_and_budget_refusals(self):
        m = artifacts.snapshot(self.root, ['a'])
        for mutate in [lambda x:x['roots'].append('a'), lambda x:x['roots'].append('a/x'),
                       lambda x:x['files'].append(x['files'][0]), lambda x:x['files'][0].update(path='../a/x'),
                       lambda x:x['files'][0].update(size=True), lambda x:x['files'][0].update(sha256='0'*64),
                       lambda x:x.update(total_bytes=3), lambda x:x.update(extra=True)]:
            bad = copy.deepcopy(m); mutate(bad)
            with self.assertRaises(ValueError): artifacts.validate(bad)

    def test_installed_distribution_actual_record_coverage(self):
        # Actual PathDistribution metadata, no installed dependency code import.
        import importlib.metadata as meta
        info = self.root / 'fresh_example-1.0.dist-info'; info.mkdir()
        (info / 'METADATA').write_text('Metadata-Version: 2.1\nName: fresh-example\nVersion: 1.0\n')
        (info / 'RECORD').write_text('a/x,,\nfresh_example-1.0.dist-info/METADATA,,\nfresh_example-1.0.dist-info/RECORD,,\n')
        m = artifacts.snapshot(self.root, ['a', 'fresh_example-1.0.dist-info'])
        with patch.object(meta, 'distribution', side_effect=lambda name: meta.PathDistribution(info)):
            self.assertEqual(artifacts.verify_installed(m, self.root, ['fresh-example']), m)
            (self.root / 'unlisted').mkdir()
            (self.root / 'unlisted' / 'present.py').write_bytes(b'fresh')
            (info / 'RECORD').write_text('a/x,,\nunlisted/present.py,,\n')
            changed = artifacts.snapshot(self.root, ['a', 'fresh_example-1.0.dist-info'])
            with self.assertRaises((ValueError, FileNotFoundError)):
                artifacts.verify_installed(changed, self.root, ['fresh-example'])


class OwnedWait4Controls(unittest.TestCase):
    def record(self, values=(2,3,1,4)):
        raw=bytearray(144)
        for n,v in enumerate(values): struct.pack_into('<q',raw,n*8,v)
        abi=dict(schema=wait4.ABI,system='linux',machine='x86_64',byteorder='little',glibc_version='2.35',layout=copy.deepcopy(wait4.EXPECTED_LAYOUT))
        return dict(schema=wait4.SCHEMA,abi=abi,requested_pid=123,returned_pid=123,options=os.WNOHANG,status=0,observed_monotonic_ns=15,rusage_wire_hex=raw.hex(),user=dict(seconds=values[0],microseconds=values[1]),system=dict(seconds=values[2],microseconds=values[3]))

    def test_exact_integer_oracle_and_zero(self):
        self.assertEqual(wait4.cpu_ns(self.record()), 3_000_007_000)
        self.assertEqual(wait4.cpu_ns(self.record((0,0,0,0))), 0)

    def test_shape_scalar_abi_wire_and_ownership_refusals(self):
        for mutate in [lambda x:x['user'].update(seconds=True),lambda x:x['user'].update(seconds=2.0),lambda x:x['user'].update(microseconds=1_000_000),lambda x:x.update(returned_pid=124),lambda x:x.update(options=0),lambda x:x.update(status=0x7f),lambda x:x.update(observed_monotonic_ns=0),lambda x:x.update(rusage_wire_hex='00'),lambda x:x['abi']['layout'].update(c_long_bytes=4),lambda x:x['abi']['layout']['timeval_offsets'].update(tv_usec=8.0),lambda x:x.update(extra=0)]:
            bad=self.record();mutate(bad)
            with self.assertRaises(ValueError): wait4.cpu_ns(bad)
        for vals in [(2**63-1,0,0,0),(18_446_744_073,0,1,0),(0,1_000_000,0,0),(-1,0,0,0)]:
            with self.assertRaises(ValueError): wait4.cpu_ns(self.record(vals))

    def test_actual_owned_disposable_child_only(self):
        abi=wait4.runtime_abi()
        owner=wait4.OwnedWait4(abi)
        with self.assertRaises(ValueError): owner.poll(0)
        pid=os.fork()
        if pid==0: os._exit(0)
        reaped=False
        try:
            deadline=time.monotonic()+2
            while time.monotonic()<deadline:
                returned,status,record=owner.poll(pid)
                if returned:
                    reaped=True
                    self.assertEqual(returned,pid)
                    self.assertTrue(os.WIFEXITED(status))
                    self.assertEqual(os.WEXITSTATUS(status),0)
                    self.assertGreaterEqual(wait4.cpu_ns(record),0)
                    break
                time.sleep(0.01)
            self.assertTrue(reaped,'fresh disposable child not observed within bound')
        finally:
            if not reaped:
                try: os.kill(pid,signal.SIGKILL)
                except ProcessLookupError: pass
                try: os.waitpid(pid,0)
                except ChildProcessError: pass

if __name__=='__main__': unittest.main(verbosity=2)
