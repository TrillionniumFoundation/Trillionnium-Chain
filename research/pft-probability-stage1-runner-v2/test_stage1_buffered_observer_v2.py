"""Proposed observer-only controls; mocked fsync, no PFT numerical calls."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from stage1_run_audit import Journal, AuditFault
from stage1_run_storage import IO_PROFILE, StorageFault


class BufferedObserverV2Controls(unittest.TestCase):
    def journal(self, temporary):
        root = Path(temporary)/"trace-control"
        root.mkdir()
        return Journal(root)

    def records(self, journal):
        return [json.loads(line) for path in sorted((journal.output/"trace").glob("*.jsonl"))
                for line in path.read_bytes().splitlines()]

    def test_01_full_return_raise_and_batched_sync(self):
        with tempfile.TemporaryDirectory() as temporary, patch("os.fsync") as sync:
            journal = self.journal(temporary)
            returned = journal.wrap(lambda x: {"kept": x}, "control.return")
            def refuses():
                raise ValueError("original-control-rejection")
            raised = journal.wrap(refuses, "control.raise")
            self.assertEqual(returned(7), {"kept": 7})
            with self.assertRaisesRegex(ValueError, "original-control-rejection"):
                raised()
            self.assertEqual(sync.call_count, 0)
            self.assertEqual(journal.trace.segments[0]["path"].stat().st_size, 0)
            journal.checkpoint("control-boundary")
            self.assertEqual(sync.call_count, 2)
            journal.close()
            self.assertEqual(sync.call_count, 4)
            result = journal.snapshot()
            self.assertTrue(result["trace_storage"]["normal_terminal_trace_complete"])
            self.assertEqual(result["counts"]["control.return"]["original_returns"], 1)
            self.assertEqual(result["counts"]["control.raise"]["original_raises"], 1)
            records = self.records(journal)
            self.assertEqual([x["trace_sequence"] for x in records], list(range(1, len(records)+1)))
            captures = [x["capture"] for x in records if x["record_type"] == "capture"]
            self.assertEqual([x["suffix"] for x in captures], ["arguments", "return", "arguments", "exception"])
            self.assertEqual(captures[-1]["value"]["message"], "original-control-rejection")

    def test_02_uncheckpointed_suffix_is_unknown(self):
        with tempfile.TemporaryDirectory() as temporary, patch("os.fsync"):
            journal = self.journal(temporary)
            journal.checkpoint("before-control-call")
            marker = journal.snapshot()["trace_storage"]["last_successful_checkpoint"]
            journal.wrap(lambda: "completed", "control.after-checkpoint")()
            live = journal.snapshot()
            self.assertEqual(live["counts"]["control.after-checkpoint"]["original_returns"], 1)
            self.assertGreater(live["trace_storage"]["records_after_last_successful_checkpoint"], 0)
            self.assertEqual(live["trace_storage"]["hard_termination_suffix_after_last_checkpoint"], "unknown-not-zero")
            for segment in journal.trace.segments:
                segment["stream"].close()
            journal.emergency.close()
            record = json.loads((journal.output/marker["marker_path"]).read_bytes())
            self.assertNotIn("control.after-checkpoint", record["state_at_checkpoint"]["counts"])
            self.assertFalse(live["trace_storage"]["normal_terminal_trace_complete"])

    def test_03_pressure_and_record_budget(self):
        with tempfile.TemporaryDirectory() as temporary, patch("os.fsync") as sync:
            journal = self.journal(temporary)
            for _ in range(3):
                journal.event("control-padding", text="x"*400000)
            state = journal.snapshot()["trace_storage"]
            self.assertGreater(state["records_written_without_durability_claim"], 0)
            self.assertIsNone(state["last_successful_checkpoint"])
            self.assertLessEqual(state["buffered_bytes"], IO_PROFILE["maximum_buffer_bytes"])
            self.assertEqual(sync.call_count, 0)
            with self.assertRaises(StorageFault):
                journal.trace.append_payload("event", b"x"*(IO_PROFILE["maximum_event_payload_bytes"]+1))
            journal.close()
            self.assertTrue(journal.snapshot()["trace_storage"]["normal_terminal_trace_complete"])

    def test_04_encoding_failure_retains_original_return(self):
        with tempfile.TemporaryDirectory() as temporary, patch("os.fsync"), patch("os.write"):
            journal = self.journal(temporary)
            wrapped = journal.wrap(lambda: object(), "control.unserializable-return")
            with self.assertRaises(AuditFault):
                wrapped()
            count = journal.counts["control.unserializable-return"]
            self.assertEqual(count["original_invocations"], 1)
            self.assertEqual(count["original_returns"], 1)
            self.assertEqual(count["original_raises"], 0)
            self.assertEqual(count["wrapper_returns"], 0)
            journal.close()
            events = [x["event"] for x in self.records(journal) if x["record_type"] == "event"]
            self.assertTrue(any(x["kind"] == "original_returned" for x in events))
            self.assertTrue(any(x["kind"] == "serialization_failed" for x in events))
            self.assertTrue(journal.snapshot()["audit_faults"])

    def test_05_segment_rotation_and_readback_refusal(self):
        with tempfile.TemporaryDirectory() as temporary, patch("os.fsync") as sync:
            # Lower only this separate unit process's storage threshold; no original suite/fixture is run.
            with patch.dict(IO_PROFILE, {"maximum_segment_bytes": 1024}):
                journal = self.journal(temporary)
                journal.event("small-segment-a", text="x"*600)
                journal.event("small-segment-b", text="x"*600)
                self.assertEqual(len(journal.trace.segments), 2)
                self.assertEqual(sync.call_count, 0)
                journal.close()
                self.assertTrue(journal.snapshot()["trace_storage"]["normal_terminal_trace_complete"])
        with tempfile.TemporaryDirectory() as temporary, patch("os.fsync"), patch("os.write"):
            journal = self.journal(temporary)
            journal.wrap(lambda: "ok", "control.before-change")()
            journal.checkpoint("before-trace-change")
            with journal.trace.segments[0]["path"].open("r+b") as stream:
                stream.write(b"!")
            with self.assertRaises(AuditFault):
                journal.close()
            snapshot = journal.snapshot()
            self.assertFalse(snapshot["trace_storage"]["normal_terminal_trace_complete"])
            self.assertEqual(snapshot["trace_storage"]["terminal_readback"]["status"], "failed")
            self.assertEqual(snapshot["counts"]["control.before-change"]["original_returns"], 1)


    def test_06_unencodable_arguments_are_known_blocked(self):
        with tempfile.TemporaryDirectory() as temporary, patch("os.fsync"), patch("os.write"):
            journal = self.journal(temporary)
            entered = []
            def original(argument):
                entered.append(argument)
                return "must-not-run"
            wrapped = journal.wrap(original, "control.unencodable-arguments")
            with self.assertRaises(AuditFault):
                wrapped(object())
            count = journal.counts["control.unencodable-arguments"]
            self.assertEqual(entered, [])
            self.assertEqual(count["attempts"], 1)
            self.assertEqual(count["original_invocations"], 0)
            self.assertEqual(count["original_returns"], 0)
            self.assertEqual(count["original_raises"], 0)
            self.assertEqual(count["blocked_before_original"], 1)
            self.assertEqual(count["evidence_failures"], 1)
            self.assertEqual(journal.active, {})
            self.assertTrue(journal.faults)
            journal.close()

if __name__ == "__main__":
    unittest.main()
