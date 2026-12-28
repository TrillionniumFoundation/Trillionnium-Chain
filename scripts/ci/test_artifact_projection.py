"""A published redaction applies only to its exact campaign and all its files."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from audit_artifact_projection import PACKAGES
from evidence_projection import PROJECTIONS, measured_suffix, verify_artifact_hashes

ROOT = Path(__file__).resolve().parents[2] / 'evidence'


class ProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples = []
        for package in PACKAGES:
            folder = ROOT / package
            manifest = json.loads((folder / 'manifest.json').read_bytes())
            observed = {k: sha256((folder / k).read_bytes()).hexdigest() for k in manifest['files']}
            names = [k for k, v in observed.items() if manifest['files'][k] != v]
            cls.samples.append((manifest, observed, names))

    def reject(self, m, o):
        with self.assertRaises(ValueError):
            verify_artifact_hashes(m, o)

    def test_all_committed_changes(self):
        self.assertEqual({m['implementation_commit'] for m, _, _ in self.samples}, set(PROJECTIONS))
        self.assertEqual(sum(verify_artifact_hashes(m, o) for m, o, _ in self.samples), 143)

    def test_every_changed_member_binds_both_sides(self):
        for m, o, names in self.samples:
            for name in names:
                with self.subTest(member=name):
                    self.reject(m, {**o, name: 'f' * 64})
                    self.reject(m, {**o, name: m['files'][name]})
                    self.reject({**m, 'files': {**m['files'], name: o[name]}}, o)
                    self.reject({**m, 'files': {**m['files'], name: '1' * 64}}, o)

    def test_omission_relabel_and_extra_change(self):
        for m, o, names in self.samples:
            name = names[0]
            reduced = dict(o)
            del reduced[name]
            self.reject(m, reduced)
            files = dict(m['files'])
            del files[name]
            self.reject({**m, 'files': files}, reduced)
            self.reject({**m, 'schema': m['schema'] + '-other'}, o)
            self.reject({**m, 'implementation_commit': '1' * 40}, o)
            other = next(k for k in o if k not in names)
            self.reject(m, {**o, other: 'a' * 64})

    def test_rehash_of_unchanged_file_or_added_member_is_refused(self):
        for m, o, names in self.samples:
            other = next(k for k in o if k not in names)
            for name in (other, 'invented-member.json'):
                self.reject({**m, 'files': {**m['files'], name: 'a' * 64}}, {**o, name: 'a' * 64})

    def test_nested_regression_has_a_distinct_verified_projection(self):
        folder = ROOT / 'pon-public-readiness-v1/baseline'
        m = json.loads((folder / 'manifest.json').read_bytes())
        o = {k: sha256((folder / k).read_bytes()).hexdigest() for k in m['files']}
        self.assertEqual(verify_artifact_hashes(m, o), 4)
        self.reject({**m, 'schema': 'trnm-public-readiness-evidence-v1'}, o)
        self.reject(m, {**o, 'qualification.json': 'f' * 64})

    def test_no_suffix_inference_from_unknown_or_partial_token(self):
        x = '/redacted/host-path-00003168'
        self.assertEqual(measured_suffix(x), 'trnm-pon-node')
        for value in (x + '0', x + '/x', x + '\n', x[1:], x[:-1], x + '.json',
                      '/redacted/host-path-99999999', None, 3168):
            self.assertEqual(measured_suffix(value), value)

    def test_unrelated_evidence_still_requires_identity(self):
        o = {'synthetic.txt': '2' * 64}
        manifest = dict(files=o)
        self.assertEqual(verify_artifact_hashes(manifest, o), 0)
        self.reject(manifest, {'synthetic.txt': '3' * 64})
        self.reject(manifest, {'other.txt': '2' * 64})
        self.reject(manifest, {'synthetic.txt': None})


if __name__ == '__main__':
    unittest.main()
