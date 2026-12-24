"""Cold-start process experiment on disposable synthetic scopes only.

Run as a script with the compiled capacity_v3_owner_probe.rs path. No substitute
for the native authority is selected when it or a durable recovery pin is absent.
"""
from contextlib import contextmanager
from dataclasses import asdict, replace
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

import capacity_v3 as history
import capacity_v3_finite as finite
from capacity_v3_owner import FiniteOwner, NS, PROTOCOL
from checkpoint_transport import CHECKPOINT_BYTES, CompareFailed, ImmutableObjects, canonical
from test_capacity_v3 import OWNER, challenge, reserve, root, wins
from test_capacity_v3_finite import fixture, opened, pin
import useful_learning_gate as gate


class NativeRefusal(RuntimeError):
    pass


class Probe:
    """Exercise native Rust calls directly. Custody here shares the local fault domain."""

    def __init__(self, binary, base, stage="ordinary", rank=None):
        self.binary, self.base, self.stage, self.rank = binary, base, stage, rank
        self.log, self.custody = base / "native" / "journal", base / "custody"

    def _call(self, mode, pins, raw=b""):
        run = subprocess.run([self.binary, mode, self.log, *pins], input=raw,
                             capture_output=True, timeout=15)
        if run.returncode == 75:
            raise CompareFailed("native compare failed")
        if run.returncode in (81, 82) and mode.startswith("exit-"):
            os._exit(run.returncode)
        if run.returncode != 0:
            raise NativeRefusal(run.stderr.decode("utf-8", errors="replace")[:512])
        return run.stdout

    def register(self):
        for directory in (self.custody, self.log.parent, self.base / "objects"):
            directory.mkdir(mode=0o700)
        self._call("register", (self.custody / "0.pin",))

    @contextmanager
    def _snapshot(self):
        # Serialize the fixture's choice and publication of the next external file.
        # The authoritative comparison still occurs inside the Rust library.
        fd = os.open(self.custody, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            files = set(os.listdir(fd))
            n = len(files) - 1
            gate.require(n >= 0 and files == {f"{i}.pin" for i in range(n + 1)},
                         "missing external custody")
            current = self.custody / f"{n}.pin"
            data = current.read_bytes()
            gate.require(len(data) == 84 and int.from_bytes(data[12:20], "big") == n,
                         "pin count mismatch")
            yield current, self.custody / f"{n+1}.pin"
        finally:
            os.close(fd)

    def count(self):
        with self._snapshot() as (current, _):
            return int(current.stem)

    def load(self, scope):
        with self._snapshot() as (current, _):
            raw = self._call("load", (current,), bytes.fromhex(scope))
        gate.require(len(raw) in (0, CHECKPOINT_BYTES), "probe response")
        return raw or None

    def compare_and_advance(self, expected, target):
        if self.stage == "before-cas":
            os._exit(80)
        if self.rank is not None:
            (self.base / ("ready-" + self.rank)).touch(exist_ok=False)
            deadline = time.monotonic() + 10
            while not all((self.base / f"ready-{i}").is_file() for i in (0, 1)):
                gate.require(time.monotonic() < deadline, "worker barrier timeout")
                time.sleep(.005)
        mode = self.stage if self.stage.startswith("exit-") else "cas"
        with self._snapshot() as pins:
            self._call(mode, pins, (expected or b"") + target)


class _Objects(ImmutableObjects):
    def put(self, obj):
        if self.stage == "before-objects":
            os._exit(78)
        key = super().put(obj)
        if self.stage == "after-first-object":
            os._exit(79)
        return key


@contextmanager
def connect(binary, base, stage="ordinary", rank=None):
    objects = _Objects(base / "objects")
    objects.stage = stage
    try:
        yield FiniteOwner(OWNER, Probe(binary, base, stage, rank), objects)
    finally:
        objects.close()


@contextmanager
def fresh(binary):
    with tempfile.TemporaryDirectory(prefix="v3f-owner-") as directory:
        base = Path(directory)
        Probe(binary, base).register()
        with connect(binary, base) as owner:
            yield base, owner


@contextmanager
def refused(error, contains=""):
    try:
        yield
    except error as exc:
        gate.require(contains in str(exc), f"unexpected refusal {exc}")
        return
    raise AssertionError("expected refusal")


def operation(i):
    return root(["finite-owner", "operation", i])


def advance(owner, events):
    head = owner.status()["checkpoint"]
    for i, event in enumerate(events):
        head = owner.apply(operation(i), head, event)["current_checkpoint"]
    return head


def alternate_manifest():
    # The first source conflicts with the original. All other sources differ.
    original = fixture()[0][2]
    groups = list(challenge(16, 2).groups)
    groups[0] = replace(groups[0], exposure_root=original.groups[0].exposure_root)
    roots = tuple(finite.commitment(row, root(["alternate", i]))
                  for i, row in enumerate(wins(groups).rows))
    return finite.Manifest(tuple(groups), roots)


def worker(binary, directory, stage, rank, variant, expected):
    with connect(binary, Path(directory), stage, None if rank == "-" else rank) as owner:
        if variant == "reservation":
            args = (operation(1), expected, reserve())
        else:
            other = variant == "other"
            args = (operation(3 if other else 2), expected,
                    alternate_manifest() if other else fixture()[0][2])
        try:
            print(json.dumps(owner.apply(*args), sort_keys=True))
        except CompareFailed:
            print(json.dumps({"rejected": "compare"}))


def child(binary, base, stage, head, rank="-", variant="reservation"):
    return subprocess.Popen([sys.executable, "-B", __file__, "worker", str(binary), str(base),
                             stage, rank, variant, head], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)


def finish(proc, code=0):
    try:
        out, err = proc.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        raise
    gate.require(proc.returncode == code, f"child status {proc.returncode} {err[:512]}")
    return json.loads(out) if out else None


def races(binary, identical):
    with fresh(binary) as (base, owner):
        frozen = fixture()[0]
        head = advance(owner, frozen[:2])
        children = [child(binary, base, "ordinary", head, str(i),
                          "same" if identical or not i else "other") for i in range(2)]
        results = [finish(p) for p in children]
        success = [row for row in results if "operation_checkpoint" in row]
        gate.require(len(success) == (2 if identical else 1), "race winner count")
        gate.require(len({row["operation_checkpoint"] for row in success}) == 1, "forked results")
        report = owner.status()["report"]
        candidates = (frozen[2],) if identical else (frozen[2], alternate_manifest())
        gate.require(sum(asdict(pin(frozen[:2] + (item,))) == report["pin"] for item in candidates) == 1,
                     "committed manifest mismatch")
        gate.require(owner.client.count() == 3 and report["spent_attempts"] == 1
                     and report["exposed_identities"] == 283, "race bookkeeping")
        return dict(workers=2, acknowledgements=len(success), compare_refusals=2-len(success),
                    committed_manifests=owner.client.count()-2, exposed=report["exposed_identities"],
                    spent_attempts=report["spent_attempts"])


def crashes(binary):
    results = {}
    for stage, code in (("before-objects", 78), ("after-first-object", 79), ("before-cas", 80),
                        ("exit-before-export", 81), ("exit-after-export", 82)):
        with fresh(binary) as (base, owner):
            head = advance(owner, (opened(),))
            before = len(list((base / "objects").glob("*.json")))
            finish(child(binary, base, stage, head), code)
            count = owner.client.count()
            extra = len(list((base / "objects").glob("*.json"))) - before
            gate.require(extra == min(code - 78, 2), "unexpected materialization state")
            result = dict(exit=code, published_objects=extra, anchor_count=count)
            if stage == "exit-before-export":
                with refused(NativeRefusal):
                    owner.status()
                with refused(NativeRefusal):
                    owner.apply(operation(1), head, reserve())
                result.update(outcome="unknown", spending_after_retry=None)
            else:
                spent = owner.status()["report"]["spent_attempts"]
                gate.require(spent == int(code == 82), "unexpected pre-retry charge")
                first = finish(child(binary, base, "ordinary", head))
                second = finish(child(binary, base, "ordinary", head))
                final = owner.status()["report"]["spent_attempts"]
                gate.require(first == second and final == 1 and owner.client.count() == 2,
                             "non-idempotent recovery")
                result.update(outcome="recovered", spending_before_retry=spent,
                              spending_after_retry=final)
            results[stage] = result
    return results


def exclusions(binary):
    with fresh(binary) as (_, owner):
        first = opened(allocation=25_000)
        head = advance(owner, (first,))
        prior = sha256(b"cell-v1/airline/6").hexdigest()
        with refused(ValueError, "historical exposure"):
            owner.apply(operation(1), head, replace(reserve(), training=(prior,)))
        known = replace(reserve(), training=(root("train"),), calibration=(root("cal"),))
        original = owner.apply(operation(1), head, known)
        manifest = fixture()[0][2]
        manifest_head = original["current_checkpoint"]
        with refused(ValueError, "historical exposure"):
            unavailable = replace(manifest.groups[0], exposure_root=prior)
            owner.apply(operation(2), manifest_head,
                        replace(manifest, groups=(unavailable,) + manifest.groups[1:]))
        gate.require(owner.status()["report"]["spent_attempts"] == 1, "failed manifest refunded")
        gate.require(owner.client.count() == 2, "invalid manifest consumed CAS")
        receipt = owner.apply(operation(2), manifest_head, manifest)
        current = receipt["current_checkpoint"]
        for i, event in enumerate((history.Abort("consent_withdrawn", root("withdrawn")),
                                   history.Close()), 3):
            current = owner.apply(operation(i), current, event)["current_checkpoint"]
        retry = owner.apply(operation(1), head, known)
        gate.require(retry["operation_checkpoint"] == original["operation_checkpoint"]
                     and retry["current_checkpoint"] == current, "old retry changed operation")
        with refused(ValueError, "request ID"):
            owner.apply(operation(1), head, reserve(2))
        with refused(CompareFailed):
            owner.apply(operation(99), head, reserve(2))
        with refused(ValueError, "lifetime alpha"):
            owner.apply(operation(5), current, opened(ordinal=2, allocation=25_001))
        current = owner.apply(operation(5), current, opened(ordinal=2, allocation=25_000))["current_checkpoint"]
        alias = replace(reserve(2).proposal, update_digest=known.proposal.update_digest)
        with refused(ValueError, "alias"):
            owner.apply(operation(6), current, history.Reserve(alias))
        current = owner.apply(operation(6), current, reserve(2))["current_checkpoint"]
        other = alternate_manifest()
        blocked = (root("train"), root("cal"), manifest.groups[-1].group_root,
                   manifest.groups[-1].exposure_root)
        for value in blocked:
            group = replace(other.groups[0], exposure_root=value)
            with refused(ValueError, "nonfresh"):
                owner.apply(operation(7), current, replace(other, groups=(group,) + other.groups[1:]))
        report = owner.status()["report"]
        gate.require(report["exposed_identities"] == 285 and report["allocated_alpha_ppm"] == 50_000
                     and report["spent_attempts"] == 2 and owner.client.count() == 7, "reset detected")
        return dict(commits=7, exposed=285, retained_alpha_ppm=50_000, attempts=2,
                    blocked_reuses=len(blocked), historical_retry_generation=retry["operation_generation"])


def rollback(binary):
    with fresh(binary) as (base, owner):
        head = advance(owner, (opened(),))
        for name in ("native", "custody"):
            shutil.copytree(base / name, base / ("snapshot-" + name))
        owner.apply(operation(1), head, reserve())
        current = owner.status()
        gate.require(current["report"]["spent_attempts"] == 1, "missing debit")
        for name in ("native", "custody"):
            (base / name).rename(base / ("latest-" + name))
            (base / ("snapshot-" + name)).rename(base / name)
            if name == "native":
                with refused(NativeRefusal):
                    owner.status()
        restored = owner.status()
        gate.require(restored["checkpoint"] == head and restored["report"]["spent_attempts"] == 0,
                     "joint rollback control")
        # Demonstrate that both forked reservations can be accepted if custody
        # and local storage are restored to the identical earlier snapshot.
        alternate = owner.apply(operation(1), head, reserve(2))
        gate.require(alternate["current_checkpoint"] != current["checkpoint"], "fork expected")
        return dict(same_request_id_different_branch=True, only_native_snapshot="refused", same_snapshot_including_anchor="accepted_old_state",
                    correct_spend=1, rolled_back_spend=0, independent_custody_authenticated=False)


def lifecycle(binary, mode):
    with fresh(binary) as (base, owner):
        frozen, batch, draws = fixture(mode)
        head = advance(owner, frozen)
        events = frozen
        for i, (start, end) in enumerate(((0, 16), (16, 32)), 3):
            event = finite.Observe(batch[start:end])
            proof = None if draws is None else draws[end-1]
            if draws:
                for bad in (None, draws[end-2]):
                    with refused(ValueError, "independent draw"):
                        owner.apply(operation(i), head, event, bad)
            head = owner.apply(operation(i), head, event, proof)["current_checkpoint"]
            previous, events = pin(events), events + (event,)
            pure = finite.review(OWNER, events, previous=previous, expected=pin(events), draws=proof)
            gate.require(canonical(owner.status()["report"]) == canonical(pure), "cold replay mismatch")
        for i, event in enumerate((history.Stop(), history.Close()), 5):
            head = owner.apply(operation(i), head, event)["current_checkpoint"]
            events += (event,)
        final = owner.status()["report"]
        pure = finite.review(OWNER, events, previous=pin(events), expected=pin(events),
                             draws=None if draws is None else draws[-1])
        gate.require(canonical(final) == canonical(pure), "closed replay mismatch")
        gate.require(not any(v for k, v in final.items() if k.endswith(
            ("_authorized", "_admitted", "_activation", "_authenticated", "_committed"))),
            "authority unexpectedly enabled")
        with refused(ValueError):
            FiniteOwner(replace(OWNER, lifetime_alpha_ppm=49_999), owner.client, owner.objects).status()
        # Remove the first event, leaving the newest checkpoint and objects intact.
        first = owner.apply(operation(0), None, frozen[0])
        (base / "objects" / (first["event_root"] + ".json")).unlink()
        with refused(FileNotFoundError):
            owner.status()
        return dict(commits=owner.client.count(), exposure_count=final["exposed_identities"],
                    pure_equivalence=True, missing_ancestor="refused", unauthorized_effects=0,
                    draw_count=final["draws"]["count"], final=final["last_attempt"]["prefix"]["current"])


def run(binary):
    return dict(schema=NS + "/process-controls", protocol=PROTOCOL,
                source_sha256={name: sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                               for name in ("capacity_v3_owner_probe.rs", "capacity_v3_owner.py",
                                            "capacity_v3_owner_experiment.py")},
                fixed=lifecycle(binary, finite.FIXED), biased_draw_control=lifecycle(binary, finite.RANDOM),
                distinct_races=[races(binary, False) for _ in range(4)],
                identical_races=[races(binary, True) for _ in range(4)],
                exclusions=exclusions(binary), crashes=crashes(binary), rollback=rollback(binary))


if __name__ == "__main__":
    if len(sys.argv) == 8 and sys.argv[1] == "worker":
        worker(*sys.argv[2:])
    elif len(sys.argv) == 2:
        print(json.dumps(run(Path(sys.argv[1]).resolve(strict=True)), sort_keys=True, indent=2))
    else:
        raise SystemExit("supply compiled native probe path")
