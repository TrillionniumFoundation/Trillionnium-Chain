"""One trusted controller, actual short-lived score and custody processes, aggregate observations only."""
import argparse
from collections import Counter
from contextlib import contextmanager
import json
from pathlib import Path
import select
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import public_shadow_epoch as owner
import public_shadow_run as shadow
import public_shadow_wire as wire
from public_shadow_wire import HERE, require


class Fixture:
    def __init__(self, path, native, scorer, domain, snapshot, query):
        self.base, self.scorer = path, scorer
        self.path, self.local = path/"authority", path/"local"
        self.profile = owner.registration(domain, snapshot, query, scorer)
        self.owner = owner.Custody(self.path, native, self.profile)
        self.owner.enroll()
        wire.initialize(self.local, snapshot)
        wire.durable(self.local/"epoch", b"1")
        wire.durable(self.local/"query", query)
        raw = owner.canonical(self.profile)
        wire.durable(path/"registration", raw)
        self.cmd = [sys.executable, "-B", str(HERE/"public_shadow_epoch.py"),
                    path, native, scorer, owner.digest(raw)]

    @contextmanager
    def spawn(self, op, mode=""):
        with subprocess.Popen([*self.cmd, op, mode], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as worker:
            try:
                yield worker
            finally:
                if worker.poll() is None:
                    worker.kill()
                    worker.wait()

    def call(self, op, mode="", code=0):
        with self.spawn(op, mode) as worker:
            return result(worker, code)

    def count(self):
        path = self.base/"count"
        if not path.exists():
            return 0
        lines = path.read_bytes().splitlines()
        require(all(x == str(self.profile["rows"]).encode() for x in lines), "partial batch")
        return len(lines)

    def check(self, expected, received):
        require(self.owner._match() == expected and self.count() == received, "wrong durable result")


def wait(worker, line):
    require(select.select([worker.stdout], [], [], 20)[0] and worker.stdout.readline() == line.encode()+b"\n",
            "worker missed "+line)


def go(worker):
    worker.stdin.write(b"go\n")
    worker.stdin.flush()


def result(worker, code=0):
    out, err = worker.communicate(timeout=30)
    require(worker.returncode == code and not err, "worker failed")
    if code:
        require(not out, "unexpected final reply")
        return "crashed"
    return out.decode().strip()


def order_checks(fresh):
    with fresh() as f:
        with f.spawn("read", "pause") as reader:
            wait(reader, "computed")
            require(f.call("withdraw") == "withdrawn", "withdrawal did not commit")
            go(reader)
            require(result(reader) == "withdrawn", "release after withdrawal")
        require(f.call("withdraw") == "already-withdrawn", "non-idempotent withdrawal")
        f.check(("withdraw",), 0)
    with fresh() as f:
        with f.spawn("read", "hold") as reader:
            wait(reader, "consumed")
            with f.spawn("withdraw", "contended") as writer:
                wait(writer, "contended")
                require(f.count() == 0, "early output")
                go(reader)
                require(result(reader) == "delivered" and result(writer) == "withdrawn", "wrong order")
        f.check(("read", "withdraw"), 1)
    with fresh() as f:
        with f.spawn("read", "pause") as reader:
            wait(reader, "computed")
            reader.kill()
            reader.wait()
        f.check((), 0)
        require(f.call("withdraw") == "withdrawn" and f.call("read") == "withdrawn", "kill recovery")
        f.check(("withdraw",), 0)
    return dict(withdrawal_after_scoring="no_output", withdrawal_after_consumption="after_delivery",
                lock_contention_observed=True, killed_custodian_outputs=0)


def competition(fresh):
    ordered = Counter(read_first=0, withdraw_first=0)
    duplicates = 0
    for _ in range(4):
        for op in ("withdraw", "read"):
            with fresh() as f, f.spawn("read", "pause") as left, f.spawn(op, "pause") as right:
                wait(left, "computed")
                wait(right, "computed" if op == "read" else "ready")
                go(left)
                go(right)
                a, b = result(left), result(right)
                if op == "read":
                    require(sorted([a, b]) == ["delivered", "spent"], "duplicate delivery")
                    f.check(("read",), 1)
                    duplicates += 1
                else:
                    require(b == "withdrawn" and a in ("delivered", "withdrawn"), "bad race")
                    if a == "delivered":
                        f.check(("read", "withdraw"), 1)
                        ordered["read_first"] += 1
                    else:
                        f.check(("withdraw",), 0)
                        ordered["withdraw_first"] += 1
    return dict(orders=dict(ordered), duplicate_pairs=duplicates, duplicate_outputs=duplicates)


def faults(fresh):
    trials = {}
    for mode, code, count, retry in (("before", 70, 0, "delivered"), ("committed", 71, 0, "spent"),
                                     ("delivered", 72, 1, "spent")):
        with fresh() as f:
            f.call("read", mode, code)
            f.check(() if mode == "before" else ("read",), count)
            require(f.call("read") == retry and f.call("read") == "spent", "retry order")
            final = count+int(retry == "delivered")
            f.check(("read",), final)
            trials[mode] = dict(outputs_before_retry=count, retry=retry, total_outputs=final)
    with fresh() as f:
        f.call("read", "unexported", 81)
        require(f.call("read") == f.call("withdraw") == "refused" and f.count() == 0,
                "unknown checkpoint must block")
        trials["unexported"] = "blocked"
    with fresh() as f:
        f.call("withdraw", "committed", 71)
        require((f.local/"epoch").read_bytes() == b"1" and f.call("read") == "withdrawn",
                "unmirrored revocation")
        f.check(("withdraw",), 0)
        trials["withdraw_before_mirror"] = "refused_by_authority"
    return trials


def restore(backup, live):
    # Only for deliberate rollback on throwaway fixtures with all actors stopped.
    require(live.parent == backup.parent and live.name in ("authority", "local"), "wrong rollback path")
    shutil.rmtree(live)
    shutil.copytree(backup, live)


def rollback(fresh):
    observed = {}
    for op in ("read", "withdraw"):
        with fresh() as f:
            local, held = f.base/"initial_local", f.base/"initial_custody"
            shutil.copytree(f.local, local)
            shutil.copytree(f.path, held)
            expect = "delivered" if op == "read" else "withdrawn"
            require(f.call(op) == expect, "initial action")
            n = int(op == "read")
            f.check((op,), n)
            advanced = f.base/"advanced"
            shutil.copytree(f.local, advanced)
            restore(local, f.local)
            require(f.call("read") == ("spent" if n else "withdrawn") and f.count() == n,
                    "old local view accepted")
            restore(advanced, f.local)
            restore(held, f.path)
            require(f.call("read") == "refused" and f.count() == n, "old authority accepted")
            restore(local, f.local)
            require(f.call("read") == "delivered", "joint rollback counterexample")
            f.check(("read",), n+1)
            observed[op] = dict(local_only="blocked", held_only_after_mirror="blocked",
                                both="old_batch_accepted", total_visible_markers=n+1)
    return observed


def controls(fresh):
    with fresh() as f:
        require(f.call("read", "expired") == "expired", "missed expiry")
        f.check((), 0)
        require(f.call("read", "expires-after") == "expired-consumed", "missed final expiry")
        require(f.call("read") == "spent", "reissued expired request")
        f.check(("read",), 0)
    with fresh() as f:
        (f.path/"custody"/"1.pin").unlink()
        require(f.call("read") == "refused" and f.count() == 0, "missing pin")
    with fresh() as f:
        (f.local/"query").write_bytes(b"renamed")
        require(f.call("read") == "refused", "changed batch")
        f.check((), 0)
    with fresh() as f:
        root = next(f.path.glob("objects/*.json"))
        root.unlink()
        require(f.call("read") == "refused" and f.count() == 0, "missing evidence")
    return dict(expired_before_and_after_cas=True, changed_batch_refused=True,
                missing_progress_refused=True, missing_object_refused=True)


def domain_run(native, scorer, domain, archive, weights, frozen):
    import prefix
    from moments import contract
    _, steps = prefix.rows(archive, domain, "o4", False)
    snapshot = wire.package(domain, "candidate", 1, frozen["models"], weights,
                            prefix.ACTIONS[domain], contract(domain))
    query = wire.request(snapshot, [s.x for s in steps])

    @contextmanager
    def fresh():
        with TemporaryDirectory() as temp:
            yield Fixture(Path(temp), native, scorer, domain, snapshot, query)

    return dict(batch_rows=len(steps), order=order_checks(fresh), races=competition(fresh),
                faults=faults(fresh), rollback=rollback(fresh), controls=controls(fresh))


def run(source, archive, trial, build, scorer, native):
    require(shadow.digest(HERE/"public_shadow_epoch_protocol.md") == owner.PROTOCOL, "protocol drift")
    frozen, weights, _ = shadow.load(source, trial, build)
    baseline = shadow.REF.panel_io.load_json(HERE/"public_shadow_results.json")
    require(shadow.digest(scorer) == baseline["executable"]
            and all(shadow.digest(HERE/name) == expected for name, expected in baseline["sources"].items()),
            "changed shadow reader")
    report = shadow.REF.scope("offline_epoch_only")
    report.update(schema=owner.NS, plan=owner.PLAN, protocol_sha256=owner.PROTOCOL,
                  upstream=shadow.previous.FIXED, panel=shadow.REF.PINS["panel"],
                  historical_decision="Aborted", node_activation=False, external_actions=0,
                  real_users=0, new_attempts=0, additional_alpha_ppm=0, fresh_groups=0,
                  independent_custody_proven=False, scorer=shadow.digest(scorer), probe=shadow.digest(native),
                  sources={name: shadow.digest(HERE/name) for name in (
                      "public_shadow_epoch.py", "public_shadow_epoch_run.py", "public_shadow_results.json",
                      "checkpoint_transport.py", "capacity_v3_owner_probe.rs",
                      "capacity_v3_owner_experiment.py", "capacity_v3_intent.py")})
    report["domains"] = {d: domain_run(native, scorer, d, archive, weights[d], frozen) for d in wire.DOMAINS}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "archive", "trial", "build", "scorer", "native"):
        parser.add_argument(name, type=Path)
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True, indent=2))
