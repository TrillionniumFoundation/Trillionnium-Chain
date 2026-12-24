"""Exercise actual cross-process delivery into a private, checkpoint-selected aggregate."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import public_shadow_delivery as app
import public_shadow_epoch_run as old
from public_shadow_epoch_run import go, result, shadow, wait
from public_shadow_wire import HERE, require
import public_shadow_wire as wire


class Fixture(old.Fixture):
    """Only inherit the old process driver. No separate delivery file."""
    def __init__(self, path, native, scorer, domain, snapshot, query):
        self.base, self.path, self.local = path, path/"authority", path/"local"
        self.scorer = scorer
        self.profile = app.profile(domain, snapshot, query, scorer)
        self.inbox = app.Inbox(path, self.profile, native)
        wire.initialize(self.local, snapshot)
        wire.durable(self.local/"query", query)
        raw = app.canonical(self.profile)
        wire.durable(path/"registration", raw)
        self.inbox.enroll()
        self.cmd = [sys.executable, "-B", str(HERE/"public_shadow_delivery.py"),
                    path, native, scorer, app.prior.digest(raw)]

    def discard_sender(self):
        for name in ("query", "expected", "cached"):
            (self.local/name).unlink()
        self.cmd[self.cmd.index(self.scorer)] = self.base/"no-scorer"

    def current(self):
        return self.inbox.inspect(self.inbox.key, 29)

    def check(self, trace, visible):
        require(self.inbox._load().trace == trace and self.current() == visible, "wrong selection")

    def payload(self):
        return self.path/"objects"/(self.inbox._load().batch+".json")


def restart(fresh, expected):
    checks = {}
    for actor in ("queue", "accept"):
        for where, code in (("prepared", 73), ("committed", 74), ("ack-lost", 75)):
            with fresh() as f:
                if actor == "accept":
                    require(f.call("queue") == "queue", "batch missing")
                    f.discard_sender()
                f.call(actor, where, code)
                durable = where != "prepared"
                if actor == "queue":
                    f.check(("queue",) if durable else (), None)
                    if durable:
                        f.discard_sender()
                else:
                    f.check(("queue", "accept") if durable else ("queue",), expected if durable else None)
                retries = [f.call(actor) for _ in range(3)]
                require(retries == (["already-"+actor]*3 if durable
                                    else [actor, "already-"+actor, "already-"+actor]), "wrong replay")
                if actor == "queue":
                    if not durable:
                        f.discard_sender()
                    require(f.call("accept") == "accept", "lost pending batch")
                f.check(("queue", "accept"), expected)
                checks[actor+"-"+where] = dict(committed_at_exit=durable, retries=retries, acceptances=1)
    return checks


def orders(fresh, expected):
    with fresh() as f:
        for step in ("queue", "accept"):
            with f.spawn(step, "pause") as a, f.spawn(step, "pause") as b:
                wait(a, "prepared")
                wait(b, "prepared")
                go(a)
                go(b)
                require({result(a), result(b)} == {step, "already-"+step}, "duplicate accepted")
            if step == "queue":
                f.discard_sender()
        f.check(("queue", "accept"), expected)
        require(f.call("withdraw") == "withdraw" and f.call("accept") == "already-withdraw",
                "withdrawal after receipt")
        f.check(("queue", "accept", "withdraw"), None)
    for step in ("queue", "accept"):
        with fresh() as f:
            if step == "accept":
                require(f.call("queue") == "queue", "queue")
            with f.spawn(step, "pause") as a:
                wait(a, "prepared")
                require(f.call("withdraw") == "withdraw", "withdraw")
                go(a)
                require(result(a) == "already-withdraw", "publication after withdrawal")
            require(f.call("withdraw") == "withdraw" and f.call(step) == "already-withdraw", "terminal")
            f.check(("queue", "withdraw") if step == "accept" else ("withdraw",), None)
    with fresh() as f:
        f.call("queue", "committed", 74)
        f.discard_sender()
        require(f.call("withdraw") == "withdraw" and f.call("accept") == "already-withdraw",
                "withdrawal did not invalidate recovery")
        f.check(("queue", "withdraw"), None)
    with fresh() as f:
        require(f.call("queue") == "queue", "queue")
        f.discard_sender()
        with f.spawn("accept", "pause") as a:
            wait(a, "prepared")
            a.kill()
            a.wait()
        f.check(("queue",), None)
        require(f.call("accept") == "accept", "interrupted receive")
        f.check(("queue", "accept"), expected)
    return dict(publisher_pair_queued=1, receiver_pair_accepted=1, withdrawn_during_both=True,
                revoked_pending_recovery_refused=True, receipt_invalidated=True, killed_receiver_recovered=True)


def time_and_identity(fresh):
    with fresh() as f:
        require(f.call("queue", "alias") == "refused" and f.call("accept") == "already-empty", "key")
        f.check((), None)
        require(f.call("queue") == "queue" and f.call("accept", "alias") == "refused", "receiver alias")
        f.check(("queue",), None)
        require(f.call("accept", "late") == "already-expire", "expiry during receiver")
        require(f.call("accept") == "already-expire", "backward clock revived closed batch")
        f.check(("queue", "expire"), None)
    with fresh() as f:
        require(f.call("queue") == "queue" and f.call("accept") == "accept", "activation")
        require(f.inbox.inspect(f.inbox.key, 30) is None, "expired result")
        f.check(("queue", "accept", "expire"), None)
    return dict(publisher_and_receiver_alias_refused=True, expiry_during_receiver=True,
                expired_receipt_hidden=True, expired_batch_not_revived=True)


def unavailable(fresh):
    rejections = []
    for failure in ("missing", "truncated", "truncated-after-prepare", "missing-pin", "old-log", "torn-pin"):
        with fresh() as f:
            native = f.path/"native"
            if failure == "old-log":
                shutil.copytree(native, f.base/"backup")
            require(f.call("queue") == "queue", "queue")
            batch = f.payload()
            latest = f.path/"custody"/"2.pin"
            if failure == "missing":
                batch.unlink()
            elif failure == "truncated":
                wire.durable(batch, batch.read_bytes()[:32])
            elif failure == "truncated-after-prepare":
                with f.spawn("accept", "pause") as a:
                    wait(a, "prepared")
                    wire.durable(batch, batch.read_bytes()[:32])
                    go(a)
                    require(result(a) == "refused", "publication after batch loss")
            elif failure == "missing-pin":
                latest.unlink()
            elif failure == "old-log":
                native.rename(f.base/"newer")
                shutil.copytree(f.base/"backup", native)
            else:
                wire.durable(latest, latest.read_bytes()[:40])
            require(f.call("accept") == "refused", "incomplete inbox "+failure)
            if failure in ("missing", "truncated", "truncated-after-prepare"):
                require(f.inbox._load().trace == ("queue",), "published damaged content")
                require(f.call("withdraw") == "withdraw", "lost payload blocked safe close")
                f.check(("queue", "withdraw"), None)
            rejections.append(failure)
    with fresh() as f:
        require(f.call("queue") == "queue" and f.call("accept") == "accept", "no receipt")
        receipt = f.inbox._load().receipt
        (f.path/"objects"/(receipt+".json")).unlink()
        require(f.call("accept") == "refused" and f.call("queue") == "refused", "missing receipt")
        require(f.inbox._load().trace == ("queue", "accept"), "retroactive refund")
        require(f.call("withdraw") == "withdraw", "lost receipt blocked safe close")
        f.check(("queue", "accept", "withdraw"), None)
        rejections.append("missing-receipt")
    for op in ("queue", "accept"):
        with fresh() as f:
            if op == "accept":
                require(f.call("queue") == "queue", "queue")
            f.call(op, "unexported", 81)
            require(f.call("accept") == f.call("withdraw") == "refused", "unknown CAS fell back")
            rejections.append(op+"-unexported")
    return rejections


def rollback(fresh, expected):
    results = {}
    for op in ("accept", "withdraw"):
        with fresh() as f:
            require(f.call("queue") == "queue", "queue")
            f.discard_sender()
            shutil.copytree(f.local, f.base/"stale-local")
            shutil.copytree(f.path, f.base/"stale-custody")
            require(f.call(op) == op, "initial transition")
            f.check(("queue", op), expected if op == "accept" else None)
            old.restore(f.base/"stale-custody", f.path)
            require(f.call("accept") == "refused", "local high water ignored")
            old.restore(f.base/"stale-local", f.local)
            require(f.call("accept") == "accept", "joint rollback counterexample")
            f.check(("queue", "accept"), expected)
            results[op] = dict(custody_only="blocked_after_mirror", joint="accepted_again")
    return results


def outside_effects():
    # Pure counterfactual enumeration. No external requests.
    return {op: [already_done+int(op == "resend") for already_done in (0, 1)]
            for op in ("drop", "resend")}


def domain_run(native, scorer, build, domain, archive, weights, frozen):
    import prefix
    from moments import contract
    _, steps = prefix.rows(archive, domain, "o4", False)
    snapshot = wire.package(domain, "candidate", 1, frozen["models"], weights,
                            prefix.ACTIONS[domain], contract(domain))
    query = wire.request(snapshot, [s.x for s in steps])
    with TemporaryDirectory() as td:
        logits, routes = shadow.native(domain, build, Path(td), steps, weights, frozen)
    margins, edges = [], [0, 0]
    for i, (edge, action) in enumerate(routes["candidate"]):
        bit = steps[i].x[0]
        require(edge == "edge-"+str(bit), "router mismatch")
        row = logits[("after_user", "after_tool")[bit]][i]
        edges[bit] += 1
        require(row[action] == max(row), "unexpected winner")
        margins.append(row[action]-max(row[:action]+row[action+1:]))
    expected = dict(rows=len(steps), ties=margins.count(0), routes=edges, summed_top_two_margin_q24=sum(margins))

    @contextmanager
    def fresh():
        with TemporaryDirectory() as temp:
            yield Fixture(Path(temp), native, scorer, domain, snapshot, query)

    return dict(native_reference=expected, restarts=restart(fresh, expected), races=orders(fresh, expected),
                identity=time_and_identity(fresh), unavailable=unavailable(fresh),
                rollback=rollback(fresh, expected))


def run(source, archive, trial, build, scorer, native):
    require(shadow.digest(HERE/"public_shadow_delivery_protocol.md") == app.PROTOCOL, "protocol drift")
    frozen, weights, _ = shadow.load(source, trial, build)
    earlier = shadow.REF.panel_io.load_json(HERE/"public_shadow_results.json")
    require(shadow.digest(scorer) == earlier["executable"] and
            all(shadow.digest(HERE/name) == value for name, value in earlier["sources"].items()),
            "wrong scoring implementation")
    report = shadow.REF.scope("offline_durable_inbox_only")
    report.update(schema=app.NS, plan=app.PLAN, protocol_sha256=app.PROTOCOL,
                  upstream=shadow.previous.FIXED, historical_decision="Aborted", old_pins=shadow.REF.PINS,
                  scorer=shadow.digest(scorer), probe=shadow.digest(native), fresh_groups=0,
                  additional_alpha_ppm=0, new_attempts=0, external_actions=0, real_users=0,
                  physical_power_loss_tested=False, external_exactly_once=False,
                  external_counterexample=outside_effects(), independent_custody_verified=False,
                  sources={name: shadow.digest(HERE/name) for name in (
                      "public_shadow_delivery.py", "public_shadow_delivery_run.py", "public_shadow_epoch.py",
                      "public_shadow_epoch_run.py", "public_shadow_results.json",
                      "checkpoint_transport.py", "capacity_v3_owner_probe.rs")})
    report["domains"] = {d: domain_run(native, scorer, build, d, archive, weights[d], frozen)
                         for d in wire.DOMAINS}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "archive", "trial", "build", "scorer", "native"):
        parser.add_argument(name, type=Path)
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True, indent=2))
