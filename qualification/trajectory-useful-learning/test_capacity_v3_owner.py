"""Offline codec and projection controls. The native process suite runs separately."""
from dataclasses import asdict, replace
from hashlib import sha256
import json
import unittest

import capacity_v3 as history
import capacity_v3_finite as finite
import capacity_v3_owner as ledger
from checkpoint_transport import canonical, decode_checkpoint, identity
from test_capacity_v3 import OWNER, reserve, root
from test_capacity_v3_finite import fixture, pin


class ProjectionControls(unittest.TestCase):
    def test_prefix_projection_and_event_codec(self):
        for mode in (finite.FIXED, finite.RANDOM):
            initial, batch, draws = fixture(mode)
            events = initial + (finite.Observe(batch[:16]), finite.Observe(batch[16:]),
                                history.Stop(), history.Close())
            projection = ledger._Projection(OWNER)
            scope, profile = identity("offline-control"), identity("offline-policy")
            prior = None
            proof = None
            for i, event in enumerate(events):
                slot = draws[15 if i == 3 else 31] if draws and i in (3, 4) else None
                request = ledger._request(root(i), projection.head, event, slot)
                self.assertEqual(ledger._event(request["kind"], request["body"]), event)
                record, state = projection.advance(request, scope, profile)
                if slot:
                    proof = slot
                pure = finite.review(OWNER, events[:i+1], previous=pin(events[:i]),
                                     expected=pin(events[:i+1]), draws=proof)
                self.assertEqual(canonical(state["report"]), canonical(pure))
                cp = decode_checkpoint(projection.checkpoint.raw, scope, profile)
                self.assertEqual(record["previous"], None if prior is None else prior.hex())
                self.assertEqual((cp.generation, cp.event_root, cp.state_root),
                                 (i, identity(record), identity(state)))
                self.assertEqual(cp.raw[56:88], bytes(32) if prior is None else prior[640:])
                prior = cp.raw
                response = projection.receipt(request)
                self.assertNotIn("statistical_indication", response)
                self.assertEqual(response["operation_generation"], i)

    def test_invalid_request_shapes_and_wrong_predecessor(self):
        for kind, body in [("Unknown", {}), ("Stop", {"schema": "other"}),
                           ("Reserve", {}), ("Observe", {"batch": {}})]:
            with self.assertRaises(ValueError):
                ledger._event(kind, body)
        wrong = ledger._request(root(0), root("wrong"), fixture()[0][0], None)
        projection = ledger._Projection(OWNER)
        with self.assertRaisesRegex(ValueError, "predecessor"):
            projection.advance(wrong, root("scope"), root("policy"))
        with self.assertRaises(ValueError):
            ledger._request(root(0), None, replace(reserve(), training=[]), None)
        with self.assertRaises(ValueError):
            ledger._request(root(0), None, history.Observe(()), None)

    def test_request_content_and_generation_binding(self):
        projection = ledger._Projection(OWNER)
        scope, profile = root("scope"), root("profile")
        opened = ledger._request(root(0), None, fixture()[0][0], None)
        projection.advance(opened, scope, profile)
        modified = dict(opened, expected=projection.head)
        with self.assertRaisesRegex(ValueError, "request ID"):
            projection.receipt(modified)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            projection.advance(modified, scope, profile)
        with self.assertRaisesRegex(ValueError, "unexpected draw"):
            projection.advance(ledger._request(root(1), projection.head, reserve(),
                                                finite.draw_genesis(OWNER)), scope, profile)

    def test_malformed_draw_cannot_use_boolean_as_position(self):
        initial, batch, draws = fixture(finite.RANDOM)
        projection = ledger._Projection(OWNER)
        scope, profile = root("scope"), root("profile")
        for i, event in enumerate(initial):
            projection.advance(ledger._request(root(i), projection.head, event, None), scope, profile)
        request = ledger._request(root(3), projection.head, finite.Observe(batch[:1]), draws[0])
        request["draws"] = dict(asdict(draws[0]), count=True)
        with self.assertRaisesRegex(ValueError, "independent draw"):
            projection.advance(request, scope, profile)


class RecordedNativeControls(unittest.TestCase):
    """Validate the saved record. This never substitutes for rerunning the native experiment."""

    def test_process_record_links_exact_sources(self):
        result = json.loads((history.HERE / "capacity_v3_owner_results.json").read_bytes())
        self.assertEqual(result["schema"], ledger.NS + "/process-controls")
        self.assertEqual(result["protocol"], ledger.PROTOCOL)
        self.assertEqual(len(result["source_sha256"]), 3)
        for name, digest in result["source_sha256"].items():
            self.assertEqual(digest, sha256((history.HERE / name).read_bytes()).hexdigest())
        for mode in ("fixed", "biased_draw_control"):
            self.assertTrue(result[mode]["pure_equivalence"])
            self.assertEqual(result[mode]["unauthorized_effects"], 0)
        for category, acknowledgements in [("identical_races", 2), ("distinct_races", 1)]:
            self.assertEqual(len(result[category]), 4)
            for row in result[category]:
                self.assertEqual(row["acknowledgements"], acknowledgements)
                self.assertEqual(row["compare_refusals"] + acknowledgements, row["workers"])
                self.assertEqual(row["committed_manifests"], 1)
                self.assertEqual(row["spent_attempts"], 1)
        self.assertEqual(len(result["crashes"]), 5)
        for phase, row in result["crashes"].items():
            if phase == "exit-before-export":
                self.assertEqual(row["outcome"], "unknown")
                self.assertIsNone(row["spending_after_retry"])
            else:
                self.assertEqual(row["outcome"], "recovered")
                self.assertEqual(row["spending_after_retry"], 1)
        self.assertEqual(result["rollback"]["only_native_snapshot"], "refused")
        self.assertTrue(result["rollback"]["same_request_id_different_branch"])
        self.assertFalse(result["rollback"]["independent_custody_authenticated"])


if __name__ == "__main__":
    unittest.main()
