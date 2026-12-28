"""Run the synthetic example with no outside routes, model release or execution."""
from collections import Counter
from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
EXAMPLE = Path("/fixture/example")
SIZE = 32_769
TOTAL = 4 * SIZE
PLANS = [
    "639e2d579dece2b9606c542da760c95cc958668c7436d7d53290327dd3ecd6ed"
    "5160d98ae2d13c3f70e9da7fe63e3abe49eb6980de843c9689bac72a85774ef1",
    "512ccc25baf9003f4886ee5ab620e355e70fcad85db409ba22801ac4604d74a3"
    "c730691b3a720a50b6bde1d115aa46afba7bbe9b262c0db22d92a22382d435a6",
]


def require(condition, label):
    if not condition:
        raise ValueError(label)


def isolated(binary, directory=None):
    """Expose only the example, the public fixtures and a disposable filesystem."""
    require(sys.platform == "linux", "Linux required")
    with TemporaryDirectory() as tmp:
        marker = Path(tmp) / "netns"
        marker.write_text(str(os.stat("/proc/self/ns/net").st_ino))
        cmd = ["bwrap", "--die-with-parent", "--unshare-net", "--unshare-pid", "--clearenv",
               "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--chdir", "/tmp"]
        for p in ("/usr", "/lib", "/lib64"):
            if Path(p).exists():
                cmd += ["--ro-bind", p, p]
        cmd += ["--ro-bind", str(binary), str(EXAMPLE), "--ro-bind", str(marker), "/fixture/netns"]
        files = [Path("scripts/cell_complete_version_vector.py"),
                 Path("formal/pon-nakamoto-v1/vectors/cell-version-content-v2.json")]
        files += [Path("scripts/cell_transition") / name for name in (
            "cell_transition.py", "journal.py", "test_cell_transition.py", Path(__file__).name)]
        if directory:
            files.append(Path("scripts/cell_transition/fixture_directory.py"))
        for rel in files:
            cmd += ["--ro-bind", str(HERE.parents[1] / rel), str(Path("/fixture") / rel)]
        subprocess.run(cmd + ["--", "/usr/bin/python3", "-ISB",
                               "/fixture/scripts/cell_transition/" + Path(__file__).name,
                               "--inside-" + directory if directory else "--inside"],
                       check=True, timeout=125)


def request(proc, msg):
    proc.stdin.write(msg + "\n")
    proc.stdin.flush()


def response(proc):
    with selectors.DefaultSelector() as poll:
        poll.register(proc.stdout, selectors.EVENT_READ)
        require(poll.select(15), "child stalled")
    row = proc.stdout.readline()
    require(row, "child exited before receipt")
    return json.loads(row)


@contextmanager
def child(folder, **job):
    with subprocess.Popen([str(EXAMPLE)], cwd=folder, text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            request(proc, json.dumps(job, separators=(",", ":")))
            yield proc
            require(proc.wait(timeout=10) == 0, "role failed")
        finally:
            if proc.poll() is None:
                proc.kill()


def once(folder, **job):
    with child(folder, **job) as proc:
        return response(proc)


@contextmanager
def providers(root, releases, roster):
    ports, peers, consumers = {}, {}, []
    with ExitStack() as stack:
        for peer in roster:
            worker = stack.enter_context(child(root / f"peer{peer}", op="serve",
                                               peer=peer, releases=releases))
            peers[peer] = worker
            row = response(worker)
            require(row["peer"] == peer, "provider")
            for version in (0, 1):
                owned = [i for g, i, _ in row["inventory"] if g == version]
                require(0 < len(owned) < 4, "partial provider store")
            for g, i, port in row["inventory"]:
                ports[g, i, peer] = port
        require(len(ports) == len(set(ports.values())), "separate listeners")
        expected = []
        yield ports, consumers, expected
        services = []
        for p in peers.values():
            request(p, "STOP")
            report = response(p)
            services.extend(report["usage"])
            if expected:
                actual = Counter(map(tuple, report["served"]))
                require(actual == Counter((g, i) for g, i, who in expected if p is peers[who]),
                        "publisher read accounting")
        for sent, received in (("tx", "rx"), ("rx", "tx"), ("connections", "connections")):
            require(sum(row[sent] for row in services) == sum(row[received] for row in consumers),
                    "bidirectional socket accounting")


def exercise(root, directory=None):
    sys.path.insert(0, str(HERE))
    from journal import Journal
    from test_cell_transition import fixture, VECTOR

    original = json.loads(VECTOR.read_bytes())
    declarations = []
    for seed, generation in ((21, 2), (84, 3)):
        wire, pin, _ = fixture(seed, generation)
        declarations.append({"wire": wire.hex(), "pin": pin.hex()})
    require(declarations[0]["wire"] == original["wire_hex"]
            and declarations[0]["pin"] == original["commitment_sha512"], "repository vector")
    for i in range(3):
        (root / f"peer{i}").mkdir()
    releases = once(root, op="prepare", releases=declarations)["releases"]
    for item, spec, plan in zip(declarations, releases, PLANS, strict=True):
        require(item["pin"] == spec["pin"] and item["wire"] == spec["wire"]
                and plan == spec["plan"], "complete version and mapping pins")
    pins = [bytes.fromhex(spec["pin"]) for spec in releases]
    journal_path = root / "local.sqlite"
    journal = Journal.create(journal_path, 5 * SIZE)
    receipts = []

    discovery = []
    by_content = directory == "content"

    @contextmanager
    def present(roster):
        with providers(root, releases, roster) as (observed, consumers, requests):
            if directory:
                from fixture_directory import replay
                resolved, report = replay(releases, observed, content=by_content)
                discovery.append(dict(roster=list(roster), **report))
            else:
                resolved = observed
            reverse = {port: role for role, port in observed.items()}
            yield resolved, consumers, reverse, requests
            if by_content:
                discovery[-1]["observed_members"] = len(requests)
                discovery[-1]["observed_ports"] = len(set(requests))

    def fetch(name, version, *, reuse=False, hold=False, offline=False):
        """Use an explicit owner for each member. A cached member needs no socket."""
        folder = root / name
        if not (reuse or offline):
            folder.mkdir()
        route, selected = [], set()
        reused = reordered = 0
        for i, item in enumerate(releases[version]["bindings"]):
            cached = reuse and any(b["manifest"] == item["manifest"] for b in releases[0]["bindings"])
            if cached or offline:
                route.append(0)
                continue
            if by_content:
                route.append(ports.select(item))
                continue
            choices = sorted(p for g, j, p in ports if (g, j) == (version, i))
            preferred = ([2, 0, 1, 0] if version == 0 else [2, 1, 0, 0])[i]
            peer = preferred if preferred in choices else choices[-1]
            selected.add(peer)
            route.append(ports[version, i, peer])
        # Only the test observer uses inventory labels, after all ports were selected.
        if by_content:
            for i, port in enumerate(route):
                if port:
                    g, j, peer = reverse[port]
                    requests.append((g, j, peer))
                    selected.add(peer)
                    reused += int(g != version)
                    reordered += int(j != i)
        job = dict(op="consume", spec=releases[version], ordinal=len(receipts) + 1,
                   readonly=offline, hold=hold, export=name == "primary", ports=route)
        receipts.append(None)
        index = len(receipts) - 1
        if not (reuse or offline or by_content):
            require(selected == set(roster), "all planned providers contribute")

        def validate(row):
            need_bytes = 0 if offline else (SIZE if reuse else TOTAL)
            downloaded = sum(part["bytes"] for part in row["members"])
            cached = sum(part["cached"] for part in row["members"])
            require(downloaded == need_bytes and cached == (9 if reuse else 0), "acquisition")
            require(row["usage"]["connections"] == need_bytes // SIZE, "socket count")
            require(row["total_bytes"] == TOTAL and row["total_chunks"] == 12
                    and row["release_readbacks"] == row["tcv2_scans"] == 1
                    and row["plan"] == PLANS[version] and row["tcv2"] == pins[version].hex(),
                    "ordered complete readback")
            if not offline:
                consumers.append(row["usage"])
            receipts[index] = dict(request=name, version=version, providers=sorted(selected),
                                   downloaded=downloaded, cached=cached, **row["usage"])
            if by_content:
                receipts[index].update(other_generation=reused, other_index=reordered)
        if hold:
            return child(folder, **job), validate
        validate(once(folder, **job))

    def switch(revision, version):
        path = root / "primary" / "ready"

        def copy(key):
            return (path / key.legacy.hex()).read_bytes()

        receipt = journal.switch(revision, bytes.fromhex(releases[version]["wire"]), pins[version], copy)
        require(receipt.payload_readback_bytes == TOTAL
                and receipt.fetched_bytes == (SIZE if revision else TOTAL), "TCJ1 acquisition")
        reopened = Journal.open(journal_path, 5 * SIZE, revision + 1, pins[version])
        with reopened.read() as current:
            require(current.pin == pins[version] and current.revision == revision + 1, "reopen")
        for piece in path.iterdir():
            piece.unlink()
        path.rmdir()

    roster = (0, 1, 2)
    with present(roster) as (ports, consumers, reverse, requests):
        fetch("primary", 0)
        switch(0, 0)
        with journal.read() as retained:
            old = dict(retained.files)
            pending, validate = fetch("overlap", 0, hold=True)
            with pending as reader:
                first = response(reader)
                require(first["root"] == pins[0].hex() and first["held_first"]["bytes"] == SIZE,
                        "first member of the older version")
                fetch("primary", 1, reuse=True)
                switch(1, 1)
                require(retained.revision == 1 and dict(retained.files) == old, "retained reader")
                fetch("fresh-after-switch", 0)
                request(reader, "RESUME")
                validate(response(reader))
    # No peers are running. Read the old version from the merged receiver cache.
    fetch("primary", 0, offline=True)
    switch(2, 0)
    with journal.read() as active:
        require(active.revision == 3 and dict(active.files) == old, "rollback under a new revision")
    for omitted in (0, 1, 2):
        roster = tuple(p for p in range(3) if p != omitted)
        with present(roster) as (ports, consumers, reverse, requests):
            for version in (0, 1):
                fetch(f"pair-without-{omitted}-{version}", version)
    if directory:
        require(len(discovery) == 4, "all provider sets")
    extra = {"directory": discovery} if directory else {}
    print(json.dumps(dict(revisions=[1, 2, 3], versions=[0, 1, 0], reads=receipts,
                          loopback_only=True, production=False, independent_operators=0, **extra),
                     sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] in ("--directory", "--content"):
        isolated(Path(sys.argv[2]).resolve(strict=True), directory=sys.argv[1][2:])
    elif len(sys.argv) != 2:
        raise SystemExit("supply [--directory|--content] and the cell_local_swarm example path")
    elif sys.argv[1] in ("--inside", "--inside-directory", "--inside-content"):
        require(int(Path("/fixture/netns").read_text()) != os.stat("/proc/self/ns/net").st_ino,
                "new network namespace required")
        with TemporaryDirectory(dir="/tmp") as work:
            exercise(Path(work), directory=sys.argv[1].partition("--inside-")[2] or None)
    else:
        isolated(Path(sys.argv[1]).resolve(strict=True))
