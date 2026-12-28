"""Normal paired examples. All clocks and packet labels are synthetic."""
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from paired_clocks import paired


def example():
    return json.loads((HERE / "example_clocks.json").read_text(encoding="utf-8"))


def original_shape():
    projected = example()
    phases = []
    for i, window in enumerate(projected["events"]):
        marker = projected["read_observations"][i][0]["packets"][0]["work"]
        begin, end, cpu, done, ok = marker
        phase = dict(
            phase="work", started=True, started_ns=begin, ended_ns=end,
            thread_cpu_ns=cpu, completed=done, accepted=ok,
        )
        observation = dict(measurement_failures=0, packets=[dict(phases=[phase])])
        replay = dict(window["replays"][0], prior_after="first", next_after="second",
                      native_import_observation=observation)
        payload = dict(after="first", next="second", packets=["example"])
        phases.append(dict(
            requested_window_ns=window["requested_window_ns"],
            independent_history_page_replay=[replay],
            honest_history=[dict(status="ok", response=dict(value=payload))],
        ))
    return dict(phases=phases, signed_honest_packets=["example"])


class PairedWork(unittest.TestCase):
    def test_projection(self):
        out = paired(example())
        self.assertEqual(out["accepted_prefix_counts"], [1, 1])
        self.assertEqual(out["matched_delta_wall_ns"], 50)
        self.assertEqual(out["matched_delta_calling_thread_ns"], 10)
        self.assertEqual(out["matched_delta_residual_ns"], 40)

    def test_matching_prefix(self):
        doc = example()
        w = doc["events"][0]
        w["history"].append(dict(status="ok", response=dict(heights=[2])))
        w["replays"].append(dict(w["replays"][0], replay_ended_ns=700,
                                 history_call_index=1, prior_number=1, next_number=2))
        doc["read_observations"][0].append(doc["read_observations"][0][0])
        out = paired(doc)
        self.assertEqual(out["accepted_prefix_counts"], [2, 1])
        self.assertEqual(out["matched"], 1)
        self.assertEqual(out["matched_delta_residual_ns"], 40)

    def test_unknown_thread_cpu(self):
        doc = example()
        doc["read_observations"][0][0]["packets"][0]["work"][2] = None
        out = paired(doc)
        self.assertEqual(out["matched_delta_wall_ns"], 50)
        self.assertIsNone(out["matched_delta_calling_thread_ns"])
        self.assertIsNone(out["matched_delta_residual_ns"])

    def test_same_values_in_original_shape(self):
        self.assertEqual(paired(example()), paired(original_shape()))

    def test_nested_calls_do_not_change_elapsed(self):
        doc = original_shape()
        calls = dict(calls_started=3, calls_completed=3, wall_ns=25, thread_cpu_ns=12,
                     wall_clock_unknown_calls=0, cpu_clock_unknown_calls=0)
        first = doc["phases"][0]["independent_history_page_replay"][0]
        first["native_import_observation"]["host_checkpoint_attribution"] = dict(
            all_checkpoint_calls_attributed=True,
            schema="pon-local-history-host-phase-attribution-v1",
            has_consensus_authority=False, buckets=[dict(owner_phase="work", calls=calls)],
        )
        out = paired(doc)
        self.assertEqual(out["matched_delta_residual_ns"], 40)
        self.assertEqual(out["ns"][0][0]["nested_host_work_calls"]["wall_ns"], 25)

    def test_gzip_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.json.gz"
            path.write_bytes(gzip.compress(json.dumps(original_shape()).encode()))
            got = subprocess.check_output(
                [sys.executable, "-ISB", HERE / "paired_clocks.py", path]
            )
            self.assertEqual(json.loads(got), paired(example()))


if __name__ == "__main__":
    unittest.main()
