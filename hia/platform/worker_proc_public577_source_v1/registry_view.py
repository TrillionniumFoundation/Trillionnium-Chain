"""Run unchanged registry collectors in a separately owned one-leaf source view.

The seed operation discovers inputs; it does not admit the old registry.  The
collection operation runs the original collector and its complete 280-input
guard.  Binding-only users retain their own original architecture-specific gate.
No result from this module is a native execution qualification.
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tempfile

from hia.platform.registry_observed_outcome_epoch_v1 import source_epoch as epoch
from hia.platform.worker_registry_current_v1 import collector as original
from hia.platform.worker_registry_current_v1 import dual_arch as dual
from hia.platform.worker_registry_current_v1 import source_history as registry
from . import source_history as history

ROOT = Path(__file__).resolve().parents[3]
SELF = "hia/platform/worker_proc_public577_source_v1/registry_view.py"
REGISTRY = "hia/components.json"
FROZEN = {
    "hia/platform/worker_registry_current_v1/collector.py":
        (16080, "7a0f922e092eed9931feb001e343625202334cdbb4a369703da9fab6739040b7"),
    "hia/platform/worker_registry_current_v1/dual_arch.py":
        (18766, "5c562e6cf499ffb5aa436cba5671771af4fecfb5ffaa392cfd5fe71d92174930"),
    "hia/platform/worker_registry_current_v1/source_history.py":
        (15447, "a58e5ad8809fdc84b805b1be82536d088c89640cabfe7bb39f095025724eef3a"),
    "hia/platform/worker_registry_current_v1/derive.py":
        (3043, "1a04cade5bfb960f8b1b048b534c5563d4eb3022d453342e88d307c89f9208a1"),
    "hia/platform/worker_profiles_dual_arch_v1/rebind.py":
        (18106, "72aeb5399c4c6a153fb37b8730506a6c4869d35f748e27de1d04102d8ca5102e"),
}
LOADED = Path(__file__).read_bytes()
need, identity = history.need, history.identity


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def relative(value):
    need(type(value) is str and value and not any(c in value for c in "\\\0\n\r"),
         "canonical registry-view source name required")
    path = PurePosixPath(value)
    need(not path.is_absolute() and str(path) == value
         and all(part not in (".", "..", ".git") for part in path.parts),
         "registry-view input cannot escape its source root")
    return value


def state(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns, value.st_uid, value.st_gid)


def read_bound(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path,
         "canonical registry-view file required")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         "single-link regular registry-view file required")
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        need(state(os.fstat(descriptor)) == state(before), "registry-view open owner differs")
        chunks = []
        remaining = before.st_size + 1
        while remaining:
            piece = os.read(descriptor, min(remaining, 1 << 20))
            if not piece:
                break
            chunks.append(piece)
            remaining -= len(piece)
        raw = b"".join(chunks)
        need(len(raw) == before.st_size and state(os.fstat(descriptor)) == state(before)
             and state(path.lstat()) == state(before), "registry-view file changed during read")
        return raw, state(before)
    finally:
        os.close(descriptor)


def pin(raw, owner):
    return {**identity(raw), "mode": stat.S_IMODE(owner[2])}


def root_context(root):
    index = Path(history.git(root, "rev-parse", "--git-path", "index").decode().strip())
    index = index if index.is_absolute() else root / index
    raw, owner = read_bound(index)
    directory = Path(history.git(root, "rev-parse", "--absolute-git-dir").decode().strip())
    need(directory.is_absolute() and directory.resolve(strict=True) == directory,
         "actual canonical Git directory required")
    files, directories = {}, {}
    for parent, children, names in os.walk(directory, followlinks=False):
        folder = Path(parent)
        need(folder.resolve(strict=True) == folder and not folder.is_symlink(),
             "Git metadata directory owner differs")
        directories[folder.relative_to(directory).as_posix()] = state(folder.stat())
        if folder == directory:
            children[:] = [name for name in children if name != "objects"]
        for name in children:
            item = folder / name
            need(item.resolve(strict=True) == item and not item.is_symlink(),
                 "Git metadata directory cannot be redirected")
        for name in names:
            item = folder / name
            files[item.relative_to(directory).as_posix()] = read_bound(item)
    alternate = directory / "objects/info/alternates"
    if alternate.exists() or alternate.is_symlink():
        files["objects/info/alternates"] = read_bound(alternate)
    return {
        "head": history.git(root, "rev-parse", "HEAD"),
        "tree": history.git(root, "rev-parse", "HEAD^{tree}"),
        "stage": history.git(root, "ls-files", "-s", "-z"),
        "flags": history.git(root, "ls-files", "-v", "-z"),
        "refs": history.git(root, "for-each-ref", "--format=%(refname) %(objectname)"),
        "index_path": str(index), "index_raw": raw, "index_owner": owner,
        "git_directory": str(directory), "metadata_files": files,
        "metadata_directories": directories,
    }


def executing_root(root):
    root = history.canonical_root(root)
    need(root == ROOT and Path(__file__).resolve(strict=True) == root / SELF,
         "registry view belongs to another source checkout")
    for module, path in (
        (original, "hia/platform/worker_registry_current_v1/collector.py"),
        (dual, "hia/platform/worker_registry_current_v1/dual_arch.py"),
        (registry, "hia/platform/worker_registry_current_v1/source_history.py"),
        (epoch, epoch.SELF),
    ):
        need(Path(module.__file__).resolve(strict=True) == root / path and module.ROOT == root,
             "registry-view dependency belongs to another checkout: " + path)
    need(original.retained is dual and dual.registry is registry,
         "the original registry collector dependency changed")
    return root


class Reader:
    def __init__(self, root):
        self.root = root
        self.before = {}

    def read(self, name):
        name = relative(name)
        if name in self.before:
            need(state((self.root / name).lstat()) == self.before[name][1],
                 "registry seed source interval changed: " + name)
            value = self.before[name]
        else:
            value = read_bound(self.root / name)
            self.before[name] = value
        raw, owner = value
        need(stat.S_IMODE(owner[2]) in (0o644, 0o755), "source Git permission class differs")
        return raw, pin(raw, owner)

    def unchanged(self):
        need({name: read_bound(self.root / name) for name in self.before} == self.before,
             "complete registry seed source-owner interval changed")


def check_frozen(reader):
    need(reader.read(SELF)[0] == LOADED, "executing registry-view module changed")
    for name, (length, digest) in FROZEN.items():
        raw, observed = reader.read(name)
        need(identity(raw) == {"bytes": length, "sha256": digest}
             and observed["mode"] == 0o644, "frozen registry reader changed: " + name)


def include_sources(raw):
    component = epoch.exact_json(raw)
    names = set()
    for name, included in component["includes"].items():
        names.add(relative("hia/" + name))
        names.update(relative("hia/" + row["source"]) for row in included)
    return names


def discover_seed(reader, *, component_raw=None):
    """The original dual.inputs and collector.snapshot name rules, without admission."""
    raw, _ = reader.read(dual.ROSTER)
    need(identity(raw)["sha256"] == dual.ROSTER_SHA256,
         "exact successor input contract differs")
    contract = json.loads(raw)
    need(contract["schema"] == "trnm.worker-dual-architecture-profile-inputs.v1"
         and contract["predecessor_commit"] == dual.history.PREDECESSOR
         and set(contract["profiles"]) == set(dual.OUTPUTS),
         "complete original profile roster differs")
    names = {name for row in contract["profiles"].values() for name in row["source_roster"]}
    names.update(contract["support"])
    names.update((dual.ROSTER, dual.HERE + "rebind.py", dual.HERE + "CONTRACT.md"))
    leaf = json.loads(reader.read("hia/tests/worker_shell_integration_inverse.json")[0])
    names.update(leaf["sources"])
    names.update(leaf["support"])
    actual_registry, _ = reader.read(REGISTRY)
    names.update(include_sources(actual_registry if component_raw is None else component_raw))
    need(not any(name.startswith(dual.CURRENT) for name in names),
         "active publication cannot be its own source input")
    names.update(registry.SOURCES)
    names, imported = dual.python_inputs(names)
    captured = {relative(name): reader.read(name) for name in sorted(names)}
    need(all(captured[name][0] == data for name, data in imported.items()),
         "project import source changed while its closure was captured")
    need(tuple(original.collector.FUNCTIONS) == original.FUNCTIONS,
         "exact eight collector functions required")
    names = set(captured) | set(original.EXTRA)
    prior = {}
    manifests = [dual.CURRENT + row["manifest"] for row in contract["profiles"].values()]
    manifests += [directory + stem + "_manifest.json" for directory, stem in original.INDEPENDENT]
    baseline_names = original.output_names(contract)
    need(len(baseline_names) == 44, "complete original fourteen-carrier baseline required")
    baseline = {name: reader.read(name) for name in baseline_names}
    for name in sorted(manifests):
        raw, observed = baseline[name]
        sources = json.loads(raw)["sources"]
        need(isinstance(sources, dict) and sources, "prior source union is absent: " + name)
        names.update(original.safe_name(source) for source in sources)
        prior[name] = {"manifest": observed, "sources": identity(dual.jb(sources)),
                       "source_count": len(sources)}
    need(not set(baseline_names).intersection(names), "publication cannot be its own source input")
    current = {relative(name): reader.read(name) for name in sorted(names)}
    need(all(current[name] == item for name, item in captured.items()),
         "retained input changed while capturing the complete current closure")
    return contract, current, prior, baseline


def capture_source_seed(root=ROOT):
    """Discover the full original source union and 44 separate output preimages."""
    root = executing_root(root)
    before = root_context(root)
    reader = Reader(root)
    error = None
    try:
        check_frozen(reader)
        return discover_seed(reader)
    except BaseException as exc:
        error = exc
        raise
    finally:
        try:
            reader.unchanged()
            need(root_context(root) == before, "source Git changed while discovering registry seed")
        except BaseException as failure:
            if error is None:
                raise
            error.add_note("Registry seed final interval also failed: " + repr(failure))


def complete_map(value):
    need(type(value) is dict and value, "complete captured registry-view byte map required")
    result = {}
    for name, item in value.items():
        relative(name)
        need(type(item) is tuple and len(item) == 2 and type(item[0]) is bytes
             and type(item[1]) is dict and set(item[1]) == {"bytes", "sha256", "mode"},
             "exact captured bytes/identity/mode tuple required")
        raw, observed = item
        need(type(observed["bytes"]) is int and type(observed["mode"]) is int
             and observed["mode"] in (0o644, 0o755)
             and identity(raw) == {key: observed[key] for key in ("bytes", "sha256")},
             "complete captured registry-view identity differs: " + name)
        result[name] = (raw, dict(observed))
    return result


def write_new(path, raw, mode):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    need(path.parent.resolve(strict=True) == path.parent and not path.exists()
         and not path.is_symlink(), "fresh owned view destination required")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fchmod(stream.fileno(), mode)
        observed = state(os.fstat(stream.fileno()))
    need(read_bound(path) == (raw, observed), "complete owned view write readback differs")


def view_inventory(root):
    result = {}
    for parent, directories, names in os.walk(root, followlinks=False):
        folder = Path(parent)
        need(folder.resolve(strict=True) == folder and not folder.is_symlink(),
             "owned registry view directory redirected")
        if folder == root:
            directories[:] = [name for name in directories if name != ".git"]
        for name in directories:
            path = folder / name
            need(path.resolve(strict=True) == path and not path.is_symlink(),
                 "owned registry view directory redirected")
        for name in names:
            path = folder / name
            result[path.relative_to(root).as_posix()] = read_bound(path)
    return result


def context_identity(value):
    return {
        "head": value["head"].decode().strip(), "tree": value["tree"].decode().strip(),
        **{name: identity(value[name]) for name in ("stage", "flags", "refs", "index_raw")},
        "index_owner": list(value["index_owner"]),
        "metadata": {name: {**identity(raw), "owner": list(owner)}
                     for name, (raw, owner) in value["metadata_files"].items()},
        "metadata_directories": {name: list(owner)
                                 for name, owner in value["metadata_directories"].items()},
    }


GATE_PROGRAM = '''import json,sys
from pathlib import Path
from hia.platform.worker_registry_current_v1 import collector,source_history
root=Path.cwd().resolve(strict=True)
assert collector.ROOT==collector.retained.ROOT==source_history.ROOT==root
assert Path(collector.__file__).resolve(strict=True)==root/"hia/platform/worker_registry_current_v1/collector.py"
assert Path(source_history.__file__).resolve(strict=True)==root/"hia/platform/worker_registry_current_v1/source_history.py"
request=json.loads(sys.stdin.buffer.read())
assert type(request) is dict and set(request)=={"operation","sources"}
assert request["operation"] in ("binding","snapshot")
result={}
if request["operation"]=="snapshot":
    contract,captured,prior,outputs=collector.snapshot()
    result={"contract":contract,"sources":{name:value[1] for name,value in captured.items()},
            "prior":prior,"outputs":list(outputs)}
result["binding"]=source_history.binding(request["sources"],root=root)
print(json.dumps(result,sort_keys=True,allow_nan=False))
'''


class RegistryView:
    """An owned source view; every returned value is provisional until context exit."""
    def __init__(self, root, current, execution, epoch_proof, baseline):
        self.root = root
        self.current = current
        self.execution = execution
        self.baseline = baseline
        self.source_map = {name: identity(raw) for name, (raw, _) in execution.items()}
        self.source_modes = {name: observed["mode"] for name, (_, observed) in execution.items()}
        self.epoch_proof = copy.deepcopy(epoch_proof)
        self.receipts = []
        self.interval = None
        self.active = True

    def _project_sources(self, sources):
        if sources is None:
            sources = {name: observed for name, (_, observed) in self.current.items()}
        need(type(sources) is dict and set(registry.SOURCES).issubset(sources)
             and set(registry.PATHS).issubset(sources)
             and set(sources).issubset(set(self.current) | set(self.baseline)),
             "complete original registry binding source domain required")
        result = {}
        for name, observed in sources.items():
            relative(name)
            need(type(observed) is dict and set(observed) in
                 ({"bytes", "sha256"}, {"bytes", "sha256", "mode"}),
                 "exact published source identity fields required")
            raw, current_pin = self.current[name] if name in self.current else self.baseline[name]
            expected = current_pin if "mode" in observed else identity(raw)
            need(observed == expected, "binding source does not name actual captured bytes: " + name)
            if name in self.current:
                view_raw, view_pin = self.execution[name]
            else:
                view_raw, owner = read_bound(self.root / name)
                view_pin = pin(view_raw, owner)
                need((view_raw, view_pin) == (raw, current_pin),
                     "explicit prior-profile dependency changed in the owned view: " + name)
            result[name] = dict(view_pin if "mode" in observed else identity(view_raw))
        need({name for name in result if result[name] != sources[name]} == {REGISTRY},
             "binding projection must change exactly components")
        return result

    def _run(self, operation, sources):
        need(self.active, "owned registry view is already closed")
        request = {"operation": operation, "sources": self._project_sources(sources)}
        environment = dict(os.environ, PYTHONPATH=str(self.root),
                           PYTHONDONTWRITEBYTECODE="1", GIT_NO_REPLACE_OBJECTS="1",
                           GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
        argv = [sys.executable, "-B", "-c", GATE_PROGRAM]
        completed = subprocess.run(argv, input=encoded(request), cwd=self.root,
                                   env=environment, capture_output=True, check=False)
        receipt = {
            "schema": "trnm.public577-registry-owned-original-source-gate.v1",
            "operation": operation, "argv": argv, "cwd": str(self.root),
            "returncode": completed.returncode, "request": identity(encoded(request)),
            "stdout": identity(completed.stdout), "stderr": identity(completed.stderr),
            "stdout_base64": base64.b64encode(completed.stdout).decode("ascii"),
            "stderr_base64": base64.b64encode(completed.stderr).decode("ascii"),
            "original_registry_guard_timeout_seconds": 180,
            "outer_timeout_added": False,
            "original_collector_snapshot_executed": operation == "snapshot",
            "original_280_guard_executed": operation == "snapshot" and completed.returncode == 0,
            "original_binding_and_derivation_executed": completed.returncode == 0,
            "native_executed": False, "execution_view_is_current_native_source": False,
        }
        self.receipts.append(receipt)
        need(completed.returncode == 0,
             "unchanged original registry source gate failed: " + encoded(receipt).decode())
        result = epoch.exact_json(completed.stdout)
        expected = {"binding"} if operation == "binding" else {
            "binding", "contract", "sources", "prior", "outputs"}
        need(type(result) is dict and set(result) == expected,
             "complete original registry gate result fields differ")
        return result, receipt

    def binding(self, current_sources=None):
        """Run the original binding/derive entry each time, including per-profile ARM calls."""
        result, _ = self._run("binding", current_sources)
        return result["binding"]

    def snapshot(self):
        return self._run("snapshot", None)


@contextmanager
def owned_registry_view(captured, epoch_inputs, epoch_proof, root=ROOT, *, baseline=None):
    """Copy complete source bytes, inverse only components, and retain both intervals.

Failure preserves the independent temporary directory and its original gate
streams in the raised diagnostic.  Binding-only users do not gain an original
280-input guard result; they must run their architecture's existing guard.
"""
    root = executing_root(root)
    need(__debug__ and not os.environ.get("PYTHONOPTIMIZE"), "optimized source validation refused")
    current = complete_map(captured)
    predecessor = {} if baseline is None else complete_map(baseline)
    need(not set(current).intersection(predecessor), "baseline outputs cannot become source inputs")
    need(set(FROZEN).issubset(current) and SELF in current
         and set(epoch.SOURCES).issubset(current) and len(epoch.SOURCES) == 8,
         "complete explicit original and epoch helper source closure required")
    provided = complete_map(epoch_inputs)
    need(set(provided) == set(epoch.SOURCES), "only the exact eight epoch leaves are admitted")
    context_before = root_context(root)
    reader = Reader(root)
    folder = None
    view = None
    view_before = view_git_before = None
    primary = None
    try:
        check_frozen(reader)
        for name, item in {**current, **predecessor}.items():
            need(reader.read(name) == item, "actual registry-view input differs: " + name)
        head = context_before["head"].decode().strip()
        verified_inputs, verified_proof = epoch.execution_view_inputs(
            root, {name: current[name] for name in epoch.SOURCES}, head)
        need(provided == verified_inputs and epoch_proof == verified_proof,
             "provided registry execution inputs do not match the actual complete helper proof")
        need({name for name in provided if provided[name] != current[name]} == {REGISTRY},
             "only components may differ in the registry execution view")
        execution = {name: (raw, dict(observed)) for name, (raw, observed) in current.items()}
        execution.update(provided)
        need(all(execution[name] == current[name] for name in history.PATHS),
             "registry-only collection must keep all three physical current callers")
        objects = Path(history.git(root, "rev-parse", "--git-path", "objects").decode().strip())
        objects = objects if objects.is_absolute() else root / objects
        need(objects.resolve(strict=True) == objects and objects.is_dir(), "canonical source objects required")
        shallow = Path(history.git(root, "rev-parse", "--git-path", "shallow").decode().strip())
        shallow = shallow if shallow.is_absolute() else root / shallow
        shallow_bytes = read_bound(shallow)[0] if shallow.exists() else None
        folder = Path(tempfile.mkdtemp(prefix="worker-public577-registry-owned-")).resolve(strict=True)
        need(not folder.is_relative_to(root) and not root.is_relative_to(folder),
             "registry execution view must be outside the live source")
        source = folder / "source"
        source.mkdir(mode=0o700)
        history.git(source, "init", "-q", "-b", "feature/chain-hia-native")
        write_new(source / ".git/objects/info/alternates", (str(objects) + "\n").encode(), 0o644)
        if shallow_bytes is not None:
            write_new(source / ".git/shallow", shallow_bytes, 0o644)
        history.git(source, "update-ref", "refs/heads/feature/chain-hia-native", head)
        history.git(source, "read-tree", head)
        (source / ".git/index").chmod(0o644)
        for name, (raw, observed) in sorted({**execution, **predecessor}.items()):
            write_new(source / name, raw, observed["mode"])
        view_before = view_inventory(source)
        need(set(view_before) == set(execution) | set(predecessor), "owned view file roster differs")
        view_git_before = root_context(source)
        need(view_git_before["head"] == context_before["head"]
             and view_git_before["tree"] == context_before["tree"],
             "owned view must retain the genuine actual commit and tree")
        view = RegistryView(source, current, execution, epoch_proof, predecessor)
        yield view
    except BaseException as exc:
        primary = exc
        raise
    finally:
        interval_error = None
        try:
            reader.unchanged()
            need(root_context(root) == context_before, "actual source Git/index interval changed")
            need(captured == current and epoch_inputs == provided
                 and (baseline is None or baseline == predecessor),
                 "caller-owned source maps changed during registry execution")
            if view is not None:
                need(epoch_proof == view.epoch_proof, "caller-owned epoch proof changed")
                need(view_inventory(view.root) == view_before,
                     "complete owned registry-view source interval changed")
                need(root_context(view.root) == view_git_before,
                     "owned registry-view Git/index interval changed")
                view.interval = {
                    "source_files": len(current), "separate_baseline_files": len(predecessor),
                    "source_git": context_identity(context_before),
                    "view_git": context_identity(view_git_before),
                    "source_and_baseline_full_owner_interval_unchanged": True,
                    "view_full_owner_and_git_interval_unchanged": True,
                    "source_index_or_ref_written": False, "native_executed": False,
                }
        except BaseException as failure:
            interval_error = failure
        finally:
            if view is not None:
                view.active = False
        if primary is None and interval_error is None and folder is not None:
            shutil.rmtree(folder)
        elif folder is not None:
            if primary is not None:
                primary.add_note("Owned registry failure view retained at " + str(folder))
            if interval_error is not None:
                interval_error.add_note("Owned registry failure view retained at " + str(folder))
        if interval_error is not None:
            if primary is None:
                raise interval_error
            primary.add_note("Registry view final interval also failed: " + repr(interval_error))


def verify_collection(captured, epoch_inputs, epoch_proof, contract, prior, baseline, root=ROOT):
    """Run and compare the full unchanged x64 collection and original binding.

The returned legacy binding describes the 817317 execution view.  A publisher
must separately retain epoch.publication_binding(epoch_proof) for its actual
855b source map.  This function does not relabel the old binding as current.
"""
    root = executing_root(root)
    current = complete_map(captured)
    output_before = complete_map(baseline)
    reader = Reader(root)
    before = root_context(root)
    primary = None
    result = None
    try:
        check_frozen(reader)
        original_contract, seed, expected_prior, expected_baseline = discover_seed(reader)
        need(encoded(original_contract) == encoded(contract)
             and encoded(expected_prior) == encoded(prior)
             and expected_baseline == output_before,
             "complete original seed contract, prior manifests or baseline changed")
        need(set(seed).issubset(current)
             and all(current[name] == item for name, item in seed.items()),
             "complete original current source union is missing or changed")
        need(set(output_before) == set(original.output_names(contract))
             and len(output_before) == 44 and not set(output_before).intersection(current),
             "exact separate 44-output preimage required")
        need(set(epoch_inputs) == set(epoch.SOURCES) and REGISTRY in epoch_inputs,
             "exact independent eight-leaf registry execution input map required")
        view_registry = epoch_inputs[REGISTRY][0]
        view_contract, selected_view, view_prior, view_baseline = discover_seed(
            reader, component_raw=view_registry)
        need(encoded(view_contract) == encoded(contract)
             and encoded(view_prior) == encoded(prior) and view_baseline == output_before,
             "registry-only view changed original contract or prior outputs")
        current_includes = include_sources(current[REGISTRY][0])
        view_includes = include_sources(view_registry)
        added, removed = current_includes - view_includes, view_includes - current_includes
        current_only, view_only = set(seed) - set(selected_view), set(selected_view) - set(seed)
        need(current_only.issubset(added) and view_only.issubset(removed)
             and set(selected_view).issubset(current),
             "legacy source domain differs beyond the exact two components include domains")
        reader.unchanged()
        need(root_context(root) == before, "source interval changed before original collection")
        with owned_registry_view(current, epoch_inputs, epoch_proof, root=root,
                                 baseline=output_before) as view:
            observed, receipt = view.snapshot()
            actual_contract = copy.deepcopy(observed["contract"])
            need(type(actual_contract) is dict and "registry_current_source_proof" in actual_contract,
                 "the original collector did not return its actual registry guard proof")
            guard = actual_contract.pop("registry_current_source_proof")
            need(encoded(actual_contract) == encoded(contract),
                 "complete original collector contract differs")
            need(guard["schema"] == "trnm.worker-current-registry-actual-original-guard.v1"
                 and guard["kind"] == "x64" and type(guard["original_guard_count"]) is int
                 and guard["original_guard_count"] == 280
                 and type(guard["original_guard_returncode"]) is int
                 and guard["original_guard_returncode"] == 0
                 and guard["physical_current_interval_unchanged"] is True
                 and guard["historical_guard_is_current_native_qualification"] is False,
                 "complete actual original 280-input guard evidence is required")
            expected_sources = {name: view.execution[name][1] for name in selected_view}
            need(encoded(observed["sources"]) == encoded(expected_sources),
                 "complete old snapshot source map differs from its actual execution bytes")
            need(encoded(observed["prior"]) == encoded(prior)
                 and observed["outputs"] == list(original.output_names(contract)),
                 "complete old snapshot prior or output roster differs")
            need(guard["current_inputs"] == {
                name: identity(view.execution[name][0]) for name in registry.PATHS},
                "actual original registry guard executed on different component bytes")
            result = {
                "schema": "trnm.public577-registry-original-collection-context.v1",
                "binding": observed["binding"],
                "source_map": copy.deepcopy(view.source_map),
                "source_modes": copy.deepcopy(view.source_modes),
                "legacy_snapshot_sources": observed["sources"],
                "legacy_snapshot_prior": observed["prior"],
                "legacy_snapshot_outputs": observed["outputs"],
                "source_gate": receipt,
                "original_registry_guard": guard,
                "epoch_proof": copy.deepcopy(epoch_proof),
                "include_domains": {
                    "current": sorted(current_includes), "execution_view": sorted(view_includes),
                    "added": sorted(added), "removed": sorted(removed),
                    "effective_current_only_sources": sorted(current_only),
                    "effective_view_only_sources": sorted(view_only),
                },
                "actual_current_source_map": {name: identity(raw)
                                              for name, (raw, _) in current.items()},
                "three_caller_bytes_retained_as_current": True,
                "legacy_binding_describes_execution_view_only": True,
                "native_executed": False,
                "execution_view_is_current_native_source": False,
            }
        need(view.interval is not None and not view.active,
             "owned collection view did not complete its full interval")
        result["interval"] = view.interval
        return result
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            reader.unchanged()
            need(root_context(root) == before,
                 "actual source or raw Git/index changed across registry collection")
        except BaseException as failure:
            if primary is None:
                raise
            primary.add_note("Complete registry collection final interval also failed: " + repr(failure))
