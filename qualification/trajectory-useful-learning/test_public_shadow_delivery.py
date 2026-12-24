"""Pure transition checks and offline verification of the two real-batch experiments."""
from itertools import product
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory
import unittest

import public_shadow_delivery as app
from public_shadow_delivery_run import Fixture, HERE, outside_effects, shadow, wire


class DeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = shadow.REF.panel_io.load_json(HERE/"public_shadow_delivery_results.json")

    def test_evidence(self):
        d = self.data
        self.assertEqual((d["plan"], d["protocol_sha256"]), (app.PLAN, app.PROTOCOL))
        self.assertEqual(shadow.digest(HERE/"public_shadow_delivery_protocol.md"), app.PROTOCOL)
        self.assertEqual(d["old_pins"], shadow.REF.PINS)
        self.assertEqual(d["upstream"], shadow.previous.FIXED)
        self.assertEqual(d["scorer"], shadow.REF.panel_io.load_json(HERE/"public_shadow_results.json")["executable"])
        self.assertEqual(len(d["sources"]), 7)
        for name, expected in d["sources"].items():
            self.assertEqual(shadow.digest(HERE/name), expected)

    def test_exhaustive_state_pairs(self):
        profile = dict(domain="airline", role="candidate")
        accepted = set()
        for size in range(6):
            for trace in product(("queue", "accept", "withdraw", "expire"), repeat=size):
                prefix = trace[:-1] if trace and trace[-1] in ("withdraw", "expire") else trace
                valid = prefix in ((), ("queue",), ("queue", "accept"))
                record = app.Record(trace, "a"*64 if "queue" in trace else None,
                                    "b"*64 if "accept" in trace else None)
                if not valid:
                    with self.assertRaises(ValueError):
                        record.validate()
                    continue
                accepted.add(trace)
                chain = list(app.history(profile, record))
                self.assertEqual(len(chain), size+1)
                cp, state, event = chain[-1]
                self.assertEqual(cp.raw[56:88], chain[-2][0].raw[640:] if size else app.ZERO)
                self.assertEqual(cp.state_root, app.identity(state))
                self.assertEqual(cp.event_root, app.identity(event))
                self.assertIs(state["consumed"], "queue" in trace)
                self.assertIs(state["accepted"], "accept" in trace)
                self.assertEqual(state["pending"], "a"*64 if trace == ("queue",) else None)
                self.assertEqual(state["current"], "b"*64 if trace == ("queue", "accept") else None)
                self.assertFalse(state["current"] and state["pending"])
        self.assertEqual(accepted, set(app.VALID))
        self.assertEqual(len(accepted), 9)

    def test_key_binding_and_retries(self):
        config = dict(domain="retail", model="model", batch="batch", epoch=1, destination="stats")
        self.assertEqual(app.operation(config), app.operation(dict(reversed(list(config.items())))))
        for field in config:
            self.assertNotEqual(app.operation(config), app.operation({**config, field: "different"}))
        for record in (app.Record(("queue",)), app.Record(("queue", "accept"), "a"*64),
                       app.Record((), "a"*64), app.Record(("withdraw",), None, "b"*64)):
            with self.assertRaises(ValueError):
                record.validate()
        closed = app.Record().next("queue", "a"*64).next("withdraw")
        for action in ("queue", "accept", "expire", "withdraw"):
            with self.assertRaises(ValueError):
                closed.next(action)

    def test_exact_margin_reduction(self):
        for domain, n in app.prior.ROWS.items():
            width = 15+app.wire.DOMAINS.index(domain)
            clear = bytes([1, 2])+pack(f"<{width}i", *([-4, 2, 7]+[-3]*(width-3)))
            tie = bytes([0, 255])+bytes(4*width)
            data = clear*(n-1)+tie
            self.assertEqual(app.summarize(domain, data),
                             dict(rows=n, ties=1, routes=[1, n-1], summed_top_two_margin_q24=5*(n-1)))
            for bad in (data[:-1], data+b"x", data[:-len(tie)]+bytes(len(tie))):
                with self.assertRaises(ValueError):
                    app.summarize(domain, bad)

    def test_recovery(self):
        for domain, values in self.data["domains"].items():
            self.assertEqual(values["native_reference"]["rows"], app.prior.ROWS[domain])
            self.assertEqual(values["native_reference"]["ties"], 0)
            self.assertGreater(values["native_reference"]["summed_top_two_margin_q24"], 0)
            self.assertEqual(sum(values["native_reference"]["routes"]), app.prior.ROWS[domain])
            self.assertEqual(len(values["restarts"]), 6)
            for op in ("queue", "accept"):
                for cut in ("prepared", "committed", "ack-lost"):
                    record = values["restarts"][op+"-"+cut]
                    self.assertIs(record["committed_at_exit"], cut != "prepared")
                    self.assertEqual(record["acceptances"], 1)
                    self.assertEqual(record["retries"], [op if cut == "prepared" else "already-"+op,
                                                         "already-"+op, "already-"+op])
            for k in ("publisher_pair_queued", "receiver_pair_accepted"):
                self.assertEqual(values["races"][k], 1)
            self.assertTrue(all(values["races"].values()) and all(values["identity"].values()))
            self.assertIn("queue-unexported", values["unavailable"])
            self.assertIn("accept-unexported", values["unavailable"])
            self.assertIn("truncated-after-prepare", values["unavailable"])
            self.assertIn("old-log", values["unavailable"])
            self.assertIn("missing-receipt", values["unavailable"])
            for op in ("accept", "withdraw"):
                self.assertEqual(values["rollback"][op], dict(custody_only="blocked_after_mirror",
                                                             joint="accepted_again"))

    def test_impossible_external_equivalence(self):
        self.assertEqual(self.data["external_counterexample"], outside_effects())
        self.assertEqual(outside_effects(), {"drop": [0, 1], "resend": [1, 2]})
        self.assertNotIn([1, 1], outside_effects().values())

    def test_permissions(self):
        for key, value in shadow.REF.scope("offline_durable_inbox_only").items():
            if key != "schema":
                self.assertEqual(self.data[key], value)
        for name in ("external_exactly_once", "physical_power_loss_tested", "independent_custody_verified"):
            self.assertIs(self.data[name], False)
        for name in ("external_actions", "real_users", "fresh_groups", "new_attempts", "additional_alpha_ppm"):
            self.assertEqual(self.data[name], 0)
        self.assertEqual(self.data["historical_decision"], "Aborted")


def cascade(source, archive, trial, build, scorer, native):
    """Further real-process check. Keep interrupting the same key, not fresh trials."""
    frozen, weights, _ = shadow.load(source, trial, build)
    import prefix
    from moments import contract
    records = shadow.REF.panel_io.load_json(HERE/"public_shadow_delivery_results.json")
    app.require(shadow.digest(scorer) == records["scorer"], "scorer changed")
    for d in wire.DOMAINS:
        _, steps = prefix.rows(archive, d, "o4", False)
        snapshot = wire.package(d, "candidate", 1, frozen["models"], weights[d],
                                prefix.ACTIONS[d], contract(d))
        query = wire.request(snapshot, [s.x for s in steps])
        with TemporaryDirectory() as td:
            f = Fixture(Path(td), native, scorer, d, snapshot, query)
            for phase in ("queue", "accept"):
                for _ in range(3):
                    f.call(phase, "prepared", 73)
                f.call(phase, "committed", 74)
                if phase == "queue":
                    f.discard_sender()
                app.require(f.call(phase) == "already-"+phase, "replayed commit")
            f.check(("queue", "accept"), records["domains"][d]["native_reference"])
            app.require(f.inbox.probe.count() == 3, "extra commit")
    print("Both domains accepted one aggregate after eight consecutive interruptions per domain.")


if __name__ == "__main__":
    if len(sys.argv) == 7:
        cascade(*map(Path, sys.argv[1:]))
    else:
        unittest.main()
