"""Offline state enumeration and archived native fault checks. No live authority."""
from itertools import product
from pathlib import Path
import unittest

import public_shadow_epoch as epoch
from public_shadow_epoch_run import shadow
from public_shadow_wire import HERE


class EpochTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = shadow.REF.panel_io.load_json(HERE/"public_shadow_epoch_results.json")

    def test_scope_and_source_bindings(self):
        v = self.data
        self.assertEqual(v["plan"], epoch.PLAN)
        self.assertEqual(v["protocol_sha256"], epoch.PROTOCOL)
        self.assertEqual(shadow.digest(HERE/"public_shadow_epoch_protocol.md"), epoch.PROTOCOL)
        self.assertEqual(v["panel"], shadow.REF.PINS["panel"])
        self.assertEqual(v["upstream"], shadow.previous.FIXED)
        self.assertEqual(v["scorer"], shadow.REF.panel_io.load_json(HERE/"public_shadow_results.json")["executable"])
        self.assertEqual(len(v["sources"]), 7)
        for name, expected in v["sources"].items():
            self.assertEqual(shadow.digest(HERE/name), expected)

    def test_exhaustive_traces_and_predecessors(self):
        profile = dict(domain="airline", role="candidate", model="synthetic")
        accepted = set()
        for size in range(8):
            for sequence in product(("read", "withdraw"), repeat=size):
                # Only successful mutations enter the history. Retries return status.
                valid = (sequence.count("read") <= 1 and sequence.count("withdraw") <= 1 and
                         not ("withdraw" in sequence and "read" in sequence and
                              sequence.index("withdraw") < sequence.index("read")))
                if not valid:
                    with self.assertRaises(ValueError):
                        list(epoch.history(profile, sequence))
                    continue
                accepted.add(sequence)
                prefix = epoch.ZERO
                records = list(epoch.history(profile, sequence))
                self.assertEqual(len(records), size+1)
                for i, (checkpoint, state, event) in enumerate(records):
                    self.assertEqual(checkpoint.raw[56:88], prefix)
                    self.assertEqual(checkpoint.generation, i)
                    self.assertEqual(checkpoint.state_root, epoch.identity(state))
                    self.assertEqual(checkpoint.event_root, epoch.identity(event))
                    self.assertIs(state["spent"], "read" in sequence[:i])
                    self.assertIs(state["withdrawn"], "withdraw" in sequence[:i])
                    self.assertEqual(state["epoch"], 1+int(state["withdrawn"]))
                    prefix = bytes.fromhex(checkpoint.head)
        self.assertEqual(accepted, set(epoch.TRACES))

    def test_scope_swap_and_skip_are_rejected(self):
        p = dict(domain="airline", role="candidate")
        scope = epoch.identity([epoch.NS, p["domain"], "frozen-candidate"])
        cp = list(epoch.history(p, ("read",)))[-1][0]
        for changed in (dict(p, domain="retail"), dict(p, role="reference")):
            with self.assertRaises(ValueError):
                epoch.decode_checkpoint(cp.raw, scope, epoch.identity(changed))
        # Invalid jumps must fail before any access to the native store.
        actor = epoch.Custody(Path("/unused"), None, p)
        for before, next_trace in ((None, ("read",)), ((), ("read", "withdraw")),
                                   (("read",), ()), (("withdraw",), ("read", "withdraw"))):
            with self.assertRaisesRegex(ValueError, "non-adjacent"):
                actor._commit(before, next_trace)

    def test_both_orders_and_all_races(self):
        self.assertEqual(set(self.data["domains"]), set(epoch.ROWS))
        for domain, d in self.data["domains"].items():
            self.assertEqual(d["batch_rows"], epoch.ROWS[domain])
            self.assertEqual(d["order"]["withdrawal_after_scoring"], "no_output")
            self.assertEqual(d["order"]["withdrawal_after_consumption"], "after_delivery")
            self.assertTrue(d["order"]["lock_contention_observed"])
            self.assertEqual(d["order"]["killed_custodian_outputs"], 0)
            self.assertEqual(d["races"]["duplicate_pairs"], 4)
            self.assertEqual(d["races"]["duplicate_outputs"], 4)
            orders = d["races"]["orders"]
            self.assertEqual(set(orders), {"read_first", "withdraw_first"})
            self.assertEqual(sum(orders.values()), 4)
            self.assertTrue(all(type(x) is int and x >= 0 for x in orders.values()))

    def test_unavailable_response_remains_consumed(self):
        for d in self.data["domains"].values():
            for mode, n, retry, m in (("before", 0, "delivered", 1),
                                      ("committed", 0, "spent", 0), ("delivered", 1, "spent", 1)):
                self.assertEqual(d["faults"][mode], dict(outputs_before_retry=n, retry=retry, total_outputs=m))
            self.assertEqual(d["faults"]["unexported"], "blocked")
            self.assertEqual(d["faults"]["withdraw_before_mirror"], "refused_by_authority")
            self.assertEqual(len(d["controls"]), 4)
            self.assertTrue(all(d["controls"].values()))

    def test_joint_rollback_retained(self):
        for d in self.data["domains"].values():
            for op, n in (("read", 2), ("withdraw", 1)):
                self.assertEqual(d["rollback"][op], dict(local_only="blocked", held_only_after_mirror="blocked",
                                                        both="old_batch_accepted", total_visible_markers=n))

    def test_no_adoption_or_external_right(self):
        for key, expected in shadow.REF.scope("offline_epoch_only").items():
            if key != "schema":
                self.assertEqual(self.data[key], expected)
        self.assertFalse(self.data["node_activation"] or self.data["independent_custody_proven"])
        self.assertEqual(self.data["historical_decision"], "Aborted")
        for name in ("external_actions", "real_users", "new_attempts", "fresh_groups", "additional_alpha_ppm"):
            self.assertEqual(self.data[name], 0)


if __name__ == "__main__":
    unittest.main()
