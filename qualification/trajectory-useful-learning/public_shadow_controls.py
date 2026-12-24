"""Crash and negative controls for the disposable shadow scorer. No real grants."""
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory

from public_shadow_wire import (
    LIMIT, crash, decode, durable, initialize, process, recover, request, require, switch,
)


def change(raw, offset, byte):
    value = byte if type(byte) is bytes else bytes([byte])
    return raw[:offset]+value+raw[offset+len(value):]


def exercise(exe, domain, make, example):
    """Use genuine snapshots for all switch tests, including withdrawal and the ABA case."""
    old, new = make("candidate", 1), make("parent", 2)
    again = make("candidate", 3)
    revoked = make("candidate", 2, withdrawn=True)
    inputs = [example]
    q = request(old, inputs)
    fresh = request(new, inputs)
    refusals, restarts = [], []

    def reject(name, root, reason, query=q, interrupt=None):
        process(exe, root, query, failure=reason, interrupt=interrupt)
        refusals.append(name)

    with TemporaryDirectory() as td:
        root = Path(td)/"scope"
        initialize(root, old)
        before = process(exe, root, q)[0]
        decode(before, domain, 1)
        for name, offset, value in (
                ("other_domain", 4, 1-old[4]), ("different_role", 5, 0), ("generation", 6, 2),
                ("revision", 7, 2), ("model_id", 15, ord("z")), ("nonbinary", 91, 2),
                ("zero_batch", 87, 0), ("oversize_batch", 87, pack("<I", 16385))):
            why = "nonbinary" if name == "nonbinary" else "batch" if offset == 87 else "binding"
            reject(name, root, why, change(q, offset, value))
        reject("truncated", root, "truncated", q[:-1])
        reject("appended", root, "trailing request", q+b"x")
        for name, a, b in (("early", 9, 10), ("expired", 30, 30),
                           ("expired_during", 10, 30), ("clock_regression", 15, 14)):
            reject(name, root, "window" if a in (9, 30) else "end clock", request(old, inputs, a, b))

        # Even a matching copy cannot make an invalid structural profile valid.
        header = old.index(b"\x02u", 224)
        words = old[224:header].split(b" ")
        swapped = b" ".join([words[1], words[0], *words[2:]])
        middle = (header+1+len(old))//2
        for name, offset, value, why in (
                ("unregistered_domain", 4, 3, "profile"), ("unregistered_role", 5, 3, "profile"),
                ("wrong_generation", 6, 2, "profile"), ("zero_revision", 7, 0, "revision"),
                ("wrong_model", 15, ord("z"), "model"), ("encoder", 96, ord("z"), "encoder"),
                ("feature_order", 160, ord("z"), "features"),
                ("action_order", 224, swapped, "vocabulary"),
                ("missing_head", header, 1, "head count"),
                ("swapped_head", header+1, old[middle:]+old[header+1:middle], "head"),
                ("action_count", header+2, old[header+2]-1, "head"),
                ("row_width", header+3, 64, "head"),
                ("parameter", header+4, pack("<i", LIMIT+1), "coefficient")):
            changed = change(old, offset, value)
            durable(root/"expected", changed)
            durable(root/"cached", changed)
            reject(name, root, why, request(changed, inputs))
        for name, raw, reason in (("truncated_state", old[:-1], "truncated"),
                                  ("extra_state", old+b"x", "trailing snapshot"),
                                  ("oversize_state", bytes(16385), "size")):
            durable(root/"expected", raw)
            durable(root/"cached", raw)
            reject(name, root, reason)

        durable(root/"expected", old)
        durable(root/"cached", old[:-1]+bytes([old[-1] ^ 1]))
        reject("changed_weight_bytes", root, "mismatch")
        (root/"cached").unlink()
        reject("missing_cache", root, "missing")
        recover(root, old)
        (root/"expected").unlink()
        reject("missing_external", root, "missing")
        durable(root/"expected", old)

        reject("switch_in_flight", root, "changed", interrupt=lambda: switch(root, old, new))
        reject("stale_after_switch", root, "binding")
        after = process(exe, root, fresh)[0]
        decode(after, domain, 1)
        switch(root, new, again)
        reject("aba_old_revision", root, "binding")
        require(process(exe, root, request(again, inputs))[0] == before, "return to former model")
        for name, fn in (("stale_writer", lambda: switch(root, old, new)),
                         ("stale_repair", lambda: recover(root, old)),
                         ("rollback_writer", lambda: switch(root, again, old))):
            try:
                fn()
            except ValueError:
                refusals.append(name)
            else:
                raise ValueError("stale local write")
        require((root/"cached").read_bytes() == (root/"expected").read_bytes() == again, "dirty write")

        for point in (1, 2, 3):
            root = Path(td)/str(point)
            initialize(root, old)
            crash(root, old, new, point)
            require((root/"prepared").read_bytes() == new, "lost staging")
            if point == 1:
                require(process(exe, root, q)[0] == before, "invalid previous view")
                reject("premature_next", root, "binding", fresh)
                restarts.append("old_only")
            else:
                if point == 2:
                    reject("mixed_old", root, "mismatch")
                    reject("mixed_new", root, "mismatch", fresh)
                    recover(root, new)
                reject("stale_restart_"+str(point), root, "binding")
                require(process(exe, root, fresh)[0] == after, "incorrect recovery")
                restarts.append("blocked_until_repair" if point == 2 else "new_only")

        root = Path(td)/"revoke"
        initialize(root, old)
        reject("withdrawn_in_flight", root, "changed", interrupt=lambda: switch(root, old, revoked))
        reject("stale_after_withdrawal", root, "binding")
        reject("withdrawn", root, "revoked", request(revoked, inputs))
        durable(root/"cached", old)
        reject("isolated_rollback", root, "mismatch")
        # Negative result: restoring all inputs including the simulated clock is indistinguishable.
        durable(root/"expected", old)
        require(process(exe, root, q)[0] == before, "common rollback counterexample")
    require(len(set(refusals)) == len(refusals), "duplicate control")
    return dict(refusals=refusals, restarts=restarts, old_scores_restored_at_new_revision=True,
                common_rollback_detected=False, common_rollback_returned_old_scores=True)
