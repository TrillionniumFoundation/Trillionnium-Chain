"""Offline summary tests. Supply five paths to additionally check the live final-clock barrier."""
import json
from pathlib import Path
import select
from struct import pack
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns
from types import SimpleNamespace
import unittest

import public_shadow_run as study
from public_shadow_run import DOMAINS, HERE, ROLES, require, wire


SAVED = HERE/"public_shadow_results.json"


class ShadowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = study.REF.panel_io.load_json(SAVED)

    def test_pins(self):
        v = self.data
        self.assertEqual(study.digest(HERE/"public_shadow_protocol.md"), study.PROTOCOL)
        self.assertEqual((v["plan"], v["protocol_sha256"]), (study.PLAN, study.PROTOCOL))
        self.assertEqual((v["upstream"], v["tree"]), (study.previous.FIXED, study.previous.FIXED_TREE))
        self.assertEqual(v["head_source"], study.HEAD)
        self.assertEqual(v["native_bins"], study.REF.BINS)
        self.assertEqual(v["freeze"], study.FREEZE)
        self.assertEqual(v["old_pins"], study.REF.PINS)
        self.assertEqual(len(v["sources"]), 4)
        for name, expected in v["sources"].items():
            self.assertEqual(study.digest(HERE/name), expected)

    def test_counts(self):
        self.assertEqual(self.data["timed_cold_processes"], 30)
        self.assertEqual(set(self.data["domains"]), set(DOMAINS))
        decisions = scores = 0
        for d, domain in enumerate(DOMAINS):
            roles = self.data["domains"][domain]["roles"]
            self.assertEqual(set(roles), set(ROLES))
            for name, result in roles.items():
                n = (649, 1881)[d]
                self.assertEqual(result["rows"], n)
                self.assertEqual(result["tasks"], (17, 38)[d])
                self.assertEqual(result["logits"], n*(15+d))
                self.assertEqual(result["selected_head_rows"],
                                 ([331, 318], [908, 973])[d] if name == "candidate" else [n])
                self.assertEqual(result["request_bytes"], 99+64*n)
                self.assertEqual(result["response_bytes"], len(wire.READY)+(2+4*(15+d))*n)
                self.assertEqual(len(result["elapsed_ns"]), 5)
                self.assertTrue(all(type(t) is int and t > 0 for t in result["elapsed_ns"]))
                self.assertIs(result["all_five_outputs_identical"], True)
                for key in ("edge_disagreements", "action_disagreements", "score_disagreements",
                            "panel_disagreements", "abstentions"):
                    self.assertEqual(result[key], 0)
                decisions += result["rows"]
                scores += result["logits"]
        self.assertEqual((decisions, scores), (7590, 119493))

    def test_limits_and_faults(self):
        for domain in DOMAINS:
            c = self.data["domains"][domain]["controls"]
            self.assertEqual(c["restarts"], ["old_only", "blocked_until_repair", "new_only"])
            self.assertTrue(c["old_scores_restored_at_new_revision"])
            self.assertFalse(c["common_rollback_detected"])
            self.assertTrue(c["common_rollback_returned_old_scores"])
            self.assertEqual(len(c["refusals"]), len(set(c["refusals"])))
            self.assertEqual(len(c["refusals"]), 48)
            for name in ("withdrawn_in_flight", "mixed_old", "mixed_new", "action_order", "swapped_head",
                         "clock_regression", "stale_writer", "aba_old_revision", "isolated_rollback"):
                self.assertIn(name, c["refusals"])

    def test_no_authority(self):
        v = self.data
        for key, expected in study.REF.scope("offline_shadow_only").items():
            if key != "schema":
                self.assertEqual(v[key], expected)
        self.assertEqual(v["historical_decision"], "Aborted")
        for name in ("fresh_groups", "new_attempts", "additional_alpha_ppm", "tool_calls", "real_users"):
            self.assertEqual(v[name], 0)
        for name in ("independent_controller", "production_node_compatible", "deployment"):
            self.assertIs(v[name], False)

    def test_rejected_structural_request(self):
        for bad in ([], [[1]*63], [[1]*65], [[0]*63+[True]], [[0]*63+[2]], [[0]*64]*16385):
            with self.assertRaises(ValueError):
                wire.request(bytes(80), bad)

    def test_exact_output_and_tie_oracle(self):
        for domain in DOMAINS:
            width = 15+DOMAINS.index(domain)
            raw = bytes([0, 255]) + bytes(4*width)
            self.assertEqual(wire.decode(raw, domain, 1), [(0, 255, [0]*width)])
            for bad in (raw[1:], raw+b"x", bytes([0, 0])+raw[2:], bytes([3])+raw[1:],
                        raw[:2]+pack("<i", wire.LIMIT+1)+raw[6:]):
                with self.assertRaises(ValueError):
                    wire.decode(bad, domain, 1)

    def test_mismatches_are_counted_separately(self):
        for dom in DOMAINS:
            w = 15+DOMAINS.index(dom)
            src = SimpleNamespace(x=[0]*64, source="x", y=2)
            result = study.compare(dom, "candidate", [(0, 1, [1]*w)],
                                   {"after_user": [[0]*w]}, [("edge-1", 2)], [src],
                                   {"x": {"target": [2], "candidate": [1]}})
            self.assertEqual(result["score_disagreements"], w)
            self.assertEqual(result["action_disagreements"], 1)
            self.assertEqual(result["edge_disagreements"], 1)
            self.assertEqual(result["panel_disagreements"], 0)
            with self.assertRaises(ValueError):
                study.compare(dom, "candidate", [], {}, [], [src], {})


def barrier(exe, root, query, *, expire):
    """A second check withholds the final test clock until the full batch has been computed."""
    start = monotonic_ns()
    cmd = [exe, root/"cached", root/"expected"]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
        try:
            p.stdin.write(query[:-8])
            p.stdin.flush()
            require(select.select([p.stdout], [], [], 10)[0] and p.stdout.readline() == wire.READY,
                    "failed barrier")
            final = 30 if expire else 10+(monotonic_ns()-start)//10**9
            body, err = p.communicate(input=pack("<Q", final), timeout=30)
            if expire:
                require(p.returncode == 2 and err == b"end clock\n" and not body, "late output")
            else:
                require(p.returncode == 0 and not err and body, "scoring failed")
            return body
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()


def integration(source, archive, trial, build, exe):
    frozen, weights, _ = study.load(source, trial, build)
    import moments
    import prefix
    with TemporaryDirectory() as td:
        for d in DOMAINS:
            _, steps = prefix.rows(archive, d, "o4", False)
            for role in ROLES:
                state = wire.package(d, role, 1, frozen["models"], weights[d],
                                     prefix.ACTIONS[d], moments.contract(d))
                root = Path(td)/(d+role)
                wire.initialize(root, state)
                query = wire.request(state, [s.x for s in steps])
                ordinary = wire.process(exe, root, query)[0]
                require(ordinary == barrier(exe, root, query, expire=False), "split-clock drift")
                barrier(exe, root, query, expire=True)
    print(json.dumps(dict(full_batches_identical=6, expiry_after_scoring_refused=6)))


if __name__ == "__main__":
    if len(sys.argv) == 6:
        integration(*map(Path, sys.argv[1:]))
    else:
        unittest.main()
