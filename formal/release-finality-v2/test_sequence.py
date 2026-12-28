"""Positive replay with public test identities, disjoint epochs and SQLite reopens."""
from contextlib import ExitStack
from pathlib import Path
import unittest

from protocol import Replica, canonical, context, identity, require, verify_handoff
from read_sequence import read_sequence
from test_protocol import Fixture, keys_for, local_application, members_for, ordered


def reopen(group):
    for i, old in enumerate(group.nodes):
        saved = canonical(old.state())
        old.close()
        new = Replica(Path(group.tmp.name) / str(i), group.m, group.ctx,
                      group.keys[i], local_application)
        group.nodes[i] = new
        require(canonical(new.state()) == saved, "REOPEN_STATE")
    return len(group.nodes)


def identities(epoch):
    return 4 + epoch, 94000 + 100 * epoch


def new_group(stack, epoch, ctx=None):
    n, offset = identities(epoch)
    group = Fixture(n=n, offset=offset, epoch=epoch, ctx=ctx)
    stack.callback(group.close)
    return group


def run_sequence(payloads):
    """Return initial pins, nine canonical records and local fixture counters."""
    require(len(payloads) == 9, "FIXTURE_LENGTH")
    records = []
    counts = dict(decisions=0, reopens=0, acks_replayed=0, activations=0)
    with ExitStack() as stack:
        active = new_group(stack, 0)
        start = canonical(active.ctx), canonical(active.m)
        seen = set(active.m["members"])
        for height, payload in enumerate(payloads, 1):
            pivot = height in (3, 6)
            epoch = active.m["epoch"]
            n = len(active.nodes)
            view = 1 + (height - 1) % n
            voters = [(view - 1 + i) % n for i in range(active.m["quorum"])]
            next_manifest = None
            if pivot:
                size, offset = identities(epoch + 1)
                future = members_for(keys_for(size, offset), epoch=epoch + 1)
                require(seen.isdisjoint(future["members"]), "DISJOINT")
                seen.update(future["members"])
                next_manifest = identity(future)
            require(active.ctx["height"] == height, "HEIGHT")
            bundle, _, _ = active.run(view=view, artifact=payload,
                                      next_committee=next_manifest, ids=voters)
            wire = canonical(bundle)
            counts["reopens"] += reopen(active)
            for replica in active.nodes:
                require(canonical(replica.decision()) == wire, "DECISION")
                counts["decisions"] += 1
            change = None
            if pivot:
                stmt = bundle["statement"]
                ctx = context(future, height + 1, identity(stmt), stmt["model"])
                successor = new_group(stack, epoch + 1, ctx)
                size = successor.m["quorum"]
                args = bundle, active.ctx, active.m
                acks = ordered([r.acknowledge_epoch(*args, payload)
                                for r in successor.nodes[:size]])
                counts["reopens"] += reopen(successor)
                require(all(not r.state()["epoch_ready"] for r in successor.nodes),
                        "PENDING")
                repeated = ordered([r.acknowledge_epoch(*args, payload)
                                    for r in successor.nodes[:size]])
                require(canonical(acks) == canonical(repeated), "OUTBOX_REPLAY")
                counts["acks_replayed"] += size
                require(canonical(verify_handoff(*args, future, acks)) == canonical(ctx),
                        "SUCCESSOR")
                for replica in successor.nodes:
                    replica.activate_epoch(*args, acks)
                counts["reopens"] += reopen(successor)
                require(all(r.state()["epoch_ready"] for r in successor.nodes), "READY")
                counts["activations"] += len(successor.nodes)
                active = successor
                change = dict(committee=future, acknowledgments=acks)
            elif height < len(payloads):
                states = [node.advance() for node in active.nodes]
                require(all(canonical(s) == canonical(states[0]) for s in states),
                        "ADVANCE")
                active.ctx = states[0]
            records.append(canonical(dict(bundle=bundle, change=change)))
    return start, records, counts


class SequenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payloads = [bytes([group, version])
                        for group in range(3) for version in (0, 1, 0)]
        cls.pins, raw, cls.counts = run_sequence(cls.payloads)
        cls.entries = list(zip(raw, cls.payloads))

    def test_whole_interval(self):
        out = read_sequence(*self.pins, 9, iter(self.entries))
        self.assertEqual(self.counts, dict(decisions=45, reopens=67,
                                           acks_replayed=8, activations=11))
        self.assertEqual(out["changes"], 2)
        self.assertEqual(out["next_context"]["height"], 10)
        self.assertEqual(out["next_context"]["epoch"], 2)
        self.assertFalse(any(out[k] for k in ("production_activation", "hepta_final_use",
                            "long_term_availability_accepted", "model_quality_accepted")))

    def test_checkpoints(self):
        reference = read_sequence(*self.pins, 9, self.entries)
        for cut in (1, 3, 5, 6, 8):
            with self.subTest(cut=cut):
                head = read_sequence(*self.pins, cut, self.entries[:cut])
                tail = read_sequence(canonical(head["next_context"]),
                                     canonical(head["next_committee"]), 9,
                                     self.entries[cut:])
                self.assertEqual(head["changes"] + tail["changes"], 2)
                for key in ("next_context", "next_committee"):
                    self.assertEqual(canonical(tail[key]), canonical(reference[key]))


if __name__ == "__main__":
    unittest.main()
