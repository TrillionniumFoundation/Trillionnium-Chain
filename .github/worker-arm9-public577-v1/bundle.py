"""Complete current-source transport for the explicitly disk-backed ARM route."""
from __future__ import annotations
import argparse, ast, gzip, hashlib, io, json, os, platform, re, stat
import subprocess, sys, tarfile, time, traceback, types
from pathlib import Path, PurePosixPath

if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
    raise RuntimeError("Optimized Python is forbidden")
sys.dont_write_bytecode = True
from legacy_host import canonical, encoded, ident, need, physical, put, read, unique

HERE = Path(__file__).resolve().parent
MOUNT = "/opt/trnm-arm9-public577-disk-v1"
REPOSITORY = "https://github.com/TrillionniumFoundation/Trillionnium-Chain.git"
TRANSPORT_BRANCH_PREFIX = "feature/chain-hia-native-arm9-public577-849732-"
PART_LIMIT = 32 << 20
MIN_WORKSPACE = 8 << 30
OUTPUT_BUDGET, OLD_SOURCE_BASELINE, METADATA_RESERVE = 840548352, 441208832, 67108864
CACHE_RESERVE = 2 << 30
SCHEMA = "trnm.worker-arm9-public577-source-capsule.v1"
CONFIG_SCHEMA = "trnm.worker-arm9-public577-source-transport.v1"
OWNER_SCHEMA = "trnm.subreaper-v3-after-x64-original-output-install.v1"
OWNER_STATUS = "PASS_EXACT_SUBREAPER_V3_TWO_AFTER_X64_AND_COMPLETE_ORIGINAL_READER"
OWNER_CONTROLLER = {"bytes": 31166, "sha256": "ee3f43145320031840681dcf1d3485ea4e7ea141df6747d062ef9bb78ef922ea"}
PUBLISHER_PATH = "hia/platform/worker_proc_arm_public577_source_v1/publish.py"
PUBLISHER_PIN = {"bytes": 87939, "sha256": "30d8954763b71d4de81001488468761921558db21709575f5783b9b6487b7351"}
HELPERS = {
    "original-flat-helper.py": ({"bytes": 9595, "sha256": "5e05b7d6dc1560df8fb12ea1debba5f58d73c3d8701744f0274cef0f31a0a256"},
                                ("pin", "blob", "fs", "read", "capture", "save")),
    "original-git-helper.py": ({"bytes": 6284, "sha256": "f7f9c08855b851157f785ba52138ad18ce6e9967938998fb1350272e54effde8"}, ("gitstate",)),
}


def environment():
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GIT_", "CARGO_", "RUST", "LD_", "PYTHON", "HIA_", "TRNM_"))}
    env.update(PYTHONDONTWRITEBYTECODE="1", LC_ALL="C", LANG="C", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")
    return env


def file_observation(path, *, git_object=False):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical input path")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and (git_object or before.st_nlink == 1), "regular input owner")
    digest = hashlib.sha256()
    blob = hashlib.sha1(b"blob " + str(before.st_size).encode() + b"\0", usedforsecurity=False)
    count = 0
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        need(physical(os.fstat(stream.fileno())) == physical(before), "opened input owner differs")
        for block in iter(lambda: stream.read(1 << 20), b""):
            count += len(block); digest.update(block); blob.update(block)
        need(physical(os.fstat(stream.fileno())) == physical(before), "input changed through descriptor")
    need(physical(path.lstat()) == physical(before) and count == before.st_size, "input interval differs")
    return {"bytes": count, "sha256": digest.hexdigest(), "mode": stat.S_IMODE(before.st_mode),
            "physical": list(physical(before)), "git_blob": blob.hexdigest()}


def content(row):
    return {key: row[key] for key in ("bytes", "sha256", "mode")}


def identity_fields(row):
    return {key: row[key] for key in ("bytes", "sha256")}


def load_helpers():
    module = types.ModuleType("exact_origin_owner_helpers")
    module.__dict__.update(Path=Path, os=os, sys=sys, json=json, hashlib=hashlib,
                           subprocess=subprocess, stat=stat, E=environment())
    watched = {}
    for name, (expected, names) in HELPERS.items():
        path = HERE / name; raw, mode = read(path)
        need(ident(raw) == expected and mode == 0o644, "original helper differs: " + name)
        watched[name] = file_observation(path)
        nodes = [node for node in ast.parse(raw).body if isinstance(node, ast.FunctionDef) and node.name in names]
        need(len(nodes) == len(names), "complete original helper functions required")
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), module.__dict__)
    return module, watched


def validate_pin(row, *, with_mode=False):
    keys = {"bytes", "sha256", "mode"} if with_mode else {"bytes", "sha256"}
    need(type(row) is dict and set(row) == keys, "exact file identity fields")
    need(type(row["bytes"]) is int and row["bytes"] >= 0, "nonnegative file length")
    need(type(row["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]), "canonical SHA256")
    if with_mode:
        need(type(row["mode"]) is int and 0 <= row["mode"] <= 0o777, "ordinary permission bits")


def validate_flat_map(rows):
    fields = {"bytes", "sha256", "dev", "ino", "mode", "nlink", "uid", "gid", "mtime_ns", "ctime_ns", "git_blob"}
    need(type(rows) is dict and bool(rows), "complete nonempty origin source map")
    for name, row in rows.items():
        canonical(name)
        need(not name.startswith(".git/") and name != ".git", "source domain excludes Git metadata")
        need(type(row) is dict and set(row) == fields, "exact original flat eleven fields")
        validate_pin(identity_fields(row))
        need(all(type(row[k]) is int and row[k] >= 0 for k in fields - {"sha256", "git_blob"}), "integer physical fields")
        need(row["mode"] in (0o644, 0o755) and row["nlink"] == 1, "ordinary single-link source")
        need(re.fullmatch(r"[0-9a-f]{40}", row["git_blob"]) is not None, "actual Git blob identity")
    return rows


def directory_files(root):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root and root.is_dir(), "canonical directory")
    paths = {}
    for directory, dirs, files in os.walk(root, followlinks=False):
        dirs.sort()
        for name in dirs:
            child = Path(directory) / name
            need(child.resolve(strict=True) == child and stat.S_ISDIR(child.lstat().st_mode), "linked directory refused")
        for name in sorted(files):
            path = Path(directory) / name; paths[canonical(path.relative_to(root).as_posix())] = path
    return paths


def git_metadata(root, helper):
    rows = {}
    for name, path in directory_files(Path(root) / ".git").items():
        if name.startswith("objects/") and name != "objects/info/alternates":
            continue
        raw, state = helper.read(path); rows[name] = {**ident(raw), "physical": state}
    return rows


def git(root, *args, timeout=30, data=None):
    p = subprocess.run(["git", "--no-replace-objects", *map(str, args)], cwd=root,
                       env=environment(), input=data, capture_output=True, timeout=timeout)
    need(p.returncode == 0, "actual read-only Git command failed: " + repr((args, p.returncode, p.stderr)))
    return p.stdout


def git_layout(root, *, independent):
    root = Path(root); directory = root / ".git"
    need(root.resolve(strict=True) == root and directory.resolve(strict=True) == directory
         and directory.is_dir(), "ordinary source-local Git directory required")
    for name in ("commondir", "index.lock"):
        need(not os.path.lexists(directory / name), "shared or active Git metadata refused: " + name)
    original = file_observation(directory / "config")
    config = git(root, "config", "--file", directory / "config", "--no-includes", "--null", "--list")
    allowed = {b"core.repositoryformatversion", b"core.filemode", b"core.bare", b"core.logallrefupdates",
               b"core.sparsecheckout", b"core.sparsecheckoutcone", b"remote.origin.url", b"remote.origin.fetch"}
    for item in config.split(b"\0"):
        if item:
            need(item.partition(b"\n")[0].lower() in allowed, "external or unreviewed Git configuration")
    need(git(root, "remote", "get-url", "origin").decode().strip() == REPOSITORY, "canonical source origin")
    layout = git(root, "rev-parse", "--path-format=absolute", "--show-toplevel", "--absolute-git-dir",
                 "--git-common-dir", "--git-path", "objects").decode().splitlines()
    need(layout == list(map(str, (root, directory, directory, directory / "objects"))), "redirected Git layout")
    if independent:
        for name in ("alternates", "http-alternates"):
            need(not os.path.lexists(directory / "objects/info" / name), "external object database refused")
    need(file_observation(directory / "config") == original, "Git configuration interval")
    return {"paths": layout, "config": identity_fields(original), "independent": independent}


def object_listing(root):
    raw = git(root, "cat-file", "--batch-all-objects", "--batch-check=%(objectname) %(objecttype) %(objectsize)", timeout=600)
    rows = {}; previous = ""
    for line in raw.splitlines(keepends=True):
        need(line.endswith(b"\n"), "complete object listing")
        fields = line[:-1].decode("ascii").split(" ")
        need(len(fields) == 3, "complete object metadata")
        oid, kind, size = fields
        need(re.fullmatch(r"[0-9a-f]{40}", oid) and oid > previous
             and kind in ("blob", "tree", "commit", "tag") and size.isdecimal(), "canonical object listing")
        rows[oid] = (kind, int(size)); previous = oid
    need(bool(rows), "nonempty genuine object store")
    return raw, rows


def raw_git_context(root):
    specs = {"head": ("rev-parse", "HEAD"), "tree": ("rev-parse", "HEAD^{tree}"),
             "branch": ("symbolic-ref", "HEAD"), "stage": ("ls-files", "--stage", "-z"),
             "flags": ("ls-files", "-v", "-z"), "refs": ("show-ref",),
             "status": ("status", "--porcelain=v1", "--untracked-files=all")}
    rows = {name: git(root, *args, timeout=180 if name == "status" else 60) for name, args in specs.items()}
    rows["index"] = read(Path(root) / ".git/index")[0]
    return rows


def resource_plan(records):
    allocated = lambda row: ((row["bytes"] + 4095) // 4096) * 4096
    total = sum(allocated(row) for row in records.values())
    source = sum(allocated(row) for name, row in records.items()
                 if name.startswith("source/") and not name.startswith("source/.git/"))
    growth = max(0, source - OLD_SOURCE_BASELINE)
    required = max(MIN_WORKSPACE, total + OUTPUT_BUDGET + growth + METADATA_RESERVE + CACHE_RESERVE)
    return {"schema": "trnm.worker-arm9-public577-disk-resource-profile.v1", "workspace_backing": "disk",
            "minimum_workspace_free_bytes": MIN_WORKSPACE, "complete_transport_allocated_bytes": total,
            "complete_source_allocated_bytes": source, "original_complete_output_budget": OUTPUT_BUDGET,
            "new_retained_view_growth": growth, "additional_metadata_reserve": METADATA_RESERVE,
            "explicit_offline_cache_reserve": CACHE_RESERVE, "required_workspace_free_before": required,
            "memory_max": 6442450944, "memory_swap_max": 6442450944,
            "cpu_max": "200000 100000", "pids_max": 2048, "old_three_gib_tmpfs_qualification_claimed": False}


def disk_profile(path, *, required):
    path = Path(path)
    need(platform.system() == "Linux" and platform.machine() == "aarch64"
         and os.sysconf("SC_PAGE_SIZE") == 4096, "actual original native Linux ARM/page requirements")
    fs = os.statvfs(path)
    need(not fs.f_flag & (os.ST_NOEXEC | os.ST_RDONLY), "executable writable disk workspace required")
    kind = subprocess.run(["stat", "-f", "-c", "%T", str(path)], check=True,
                          capture_output=True, timeout=30, env=environment()).stdout.decode().strip()
    need(kind not in ("tmpfs", "ramfs"), "new profile requires disk backing")
    free = fs.f_bavail * fs.f_frsize; need(free >= required, "actual complete disk capacity gate")
    cgroot = Path("/sys/fs/cgroup")
    cg = {name: (cgroot / name).read_text().strip() for name in
          ("memory.current", "memory.peak", "memory.max", "memory.events", "memory.swap.max", "pids.max", "cpu.max")}
    need(cg["memory.max"] == cg["memory.swap.max"] == "6442450944"
         and cg["pids.max"] == "2048" and cg["cpu.max"] == "200000 100000", "original dedicated cgroup limits")
    return {"filesystem_type": kind, "available_bytes": free, "required_bytes": required, "cgroup": cg}


def owner_document(raw, source_raw):
    owner = json.loads(raw, object_pairs_hook=unique)
    need(owner["schema"] == OWNER_SCHEMA and owner["status"] == OWNER_STATUS,
         "completed actual Subreaper-two owner required")
    need(owner["source_install_complete"] is True and owner["git_written"] is False
         and owner["commit_created"] is False and owner["native_executed_by_installer"] is False
         and owner["all_other_source_physical_states_unchanged"] is True
         and owner["full_git_semantic_and_metadata_interval_unchanged"] is True
         and owner["expected_head_and_tree_unchanged"] is True, "complete actual predecessor flags")
    need(identity_fields(owner["controller"]) == OWNER_CONTROLLER, "reviewed actual predecessor controller")
    need(ident(source_raw) == owner["source_after"], "complete original source-after bytes")
    sources = validate_flat_map(json.loads(source_raw, object_pairs_hook=unique))
    need(len(sources) == owner["source_count"] == owner["expected_source_count"], "actual complete source count")
    need(owner["original_source_count"] == 117 and owner["original_qualification_case_counts"] == [9, 18, 20],
         "original Subreaper qualification denominator")
    need(set(owner["output_before_after"]) == set(owner["all_output_owner_states"])
         == {"trillionnium/crates/trnm-worker-agent/native/worker_subreaper_selfhost." + ext
             for ext in ("manifest", "hex")}, "complete two Subreaper products")
    for name, row in owner["output_before_after"].items():
        need(row["after"] == sources[name], "actual predecessor output afterimage")
    need(identity_fields(sources[PUBLISHER_PATH]) == PUBLISHER_PIN, "unchanged admitted ARM producer")
    return owner, sources



RECOVERY_CONTROLLER = {"bytes": 31870, "sha256": "f463b018c0efda634f99671cf7b66321e4383b71d5f5e8aa38c6838ec79c6841"}
RECOVERY_PACKET = {"bytes": 50796, "sha256": "c23083e2f197f2fa9d46214cb25b8413087e966d0b77740b4713f5ea4bc30b5a"}
RECOVERY_PACKET_PATH = "/run/media/qian-qi/TOSHIBA_DEV_1TB/trnm-oracle-subreaper-cache-recovery-849732-r1/fixture92bb-genuine-objects-r1/exact-additions-packet-r2/manifest.json"
RECOVERY_ORIGIN_NAMES = (
    "object-recovery-result.json", "object-recovery-packet.json",
    "recovery-source-after.json", "subreaper-source-before.json",
    "recovery-git-after.json", "recovery-git-metadata-after.json",
    "recovery-available-before.raw", "recovery-available-after.raw",
    "recovery-missing-before.tsv", "recovery-missing-after.tsv",
    "recovery-known-missing.tsv", "recovery-fsck-before.stdout.raw",
    "recovery-fsck-before.stderr.raw", "recovery-fsck-before.command.json",
    "recovery-fsck-after.stdout.raw", "recovery-fsck-after.stderr.raw",
    "recovery-fsck-after.command.json", "recovery-fixture-proof.json",
    "recovery-object-stores-before.json", "recovery-object-stores-after.json",
    "donor-source-object-list.raw", "donor-private-object-list.raw",
)


def parse_available_bytes(raw):
    rows = {}; previous = ""
    for line in raw.splitlines(keepends=True):
        need(line.endswith(b"\n"), "complete available-object line")
        fields = line[:-1].decode("ascii").split(" ")
        need(len(fields) == 3, "exact available-object fields")
        oid, kind, size = fields
        need(re.fullmatch(r"[0-9a-f]{40}", oid) and oid > previous
             and kind in ("blob", "tree", "commit", "tag")
             and size.isdecimal() and str(int(size)) == size, "canonical available-object row")
        rows[oid] = (kind, int(size)); previous = oid
    need(rows, "nonempty available-object set")
    return rows


def parse_missing_bytes(raw):
    rows = {}; previous = ""
    for line in raw.splitlines(keepends=True):
        need(line.endswith(b"\n"), "complete missing-object line")
        fields = line[:-1].decode("ascii").split(" ")
        need(len(fields) == 2, "exact missing-object fields")
        kind, oid = fields
        need(kind == "blob" and re.fullmatch(r"[0-9a-f]{40}", oid) and oid > previous,
             "canonical retained missing-blob row")
        rows[oid] = kind; previous = oid
    return rows


def validate_recovery_header(recovery, packet, owner):
    need(recovery["schema"] == "trnm.subreaper-fixture92bb-genuine-object-additions-preserved-history-gaps.v1"
         and recovery["status"] == "PASS_GENUINE_OBJECT_ADDITIONS_WITH_PRESERVED_RESIDUAL_HISTORY_GAPS"
         and identity_fields(recovery["controller"]) == RECOVERY_CONTROLLER,
         "actual reviewed successful add-only recovery required")
    for key in ("restoration_complete", "candidate_gates_complete", "exact_new_object_set_installed",
                "complete_source_interval_unchanged", "git_semantics_raw_index_and_nonobject_metadata_unchanged",
                "original_helpers_packet_and_external_inputs_unchanged",
                "preexisting_object_files_full_bytes_and_physical_unchanged", "residual_missing_exactly_preserved",
                "git_object_write_attempted", "git_objects_written"):
        need(recovery[key] is True, "complete actual object recovery gate: " + key)
    for key in ("source_written", "index_or_refs_written", "nonobject_git_metadata_written",
                "alternates_written", "native_executed", "production_activation", "whole_git_connectivity_complete"):
        need(recovery[key] is False, "strict recovery scope: " + key)
    need(recovery["failures"] == [], "recovery failure evidence cannot grant admission")
    need((recovery["source"], recovery["expected_head"], recovery["expected_tree"])
         == (owner["source"], owner["expected_head"], owner["expected_tree"]),
         "actual recovery/Subreaper source identity")
    need(recovery["source_count"] == recovery["expected_source_count"] == owner["source_count"],
         "actual unchanged source denominator")
    need(packet["schema"] == "trnm.subreaper-fixture92bb-exact-genuine-object-additions-packet.v1"
         and packet["status"] == "PREPARED_GENUINE_EXACT_OBJECT_ADDITIONS_WITH_KNOWN_BASELINE_FSCK_FAILURE"
         and (packet["source"], packet["expected_head"], packet["expected_tree"])
         == (owner["source"], owner["expected_head"], owner["expected_tree"]),
         "complete fixed genuine additions packet")
    return recovery

def verify_recovery_origin(origin):
    """Verify original raw receipts; this never claims complete history or native."""
    def raw(name, expected=None):
        body = origin["origin/" + name]
        need(type(body) is bytes, "complete original evidence bytes")
        if expected is not None:
            need(ident(body) == identity_fields(expected), "complete original evidence pin: " + name)
        return body
    def doc(name, expected=None):
        return json.loads(raw(name, expected), object_pairs_hook=unique)
    owner, current = owner_document(raw("subreaper-result.json"), raw("source-after.json"))
    recovery = doc("object-recovery-result.json")
    packet = doc("object-recovery-packet.json", RECOVERY_PACKET)
    validate_recovery_header(recovery, packet, owner)
    prior = validate_flat_map(doc("recovery-source-after.json", recovery["source_after"]))
    need(ident(raw("recovery-source-after.json")) == recovery["source_before"] == owner["source_before"],
         "complete original source unchanged through object recovery")
    need(raw("subreaper-source-before.json", owner["source_before"]) == raw("recovery-source-after.json"),
         "full recovery after to actual Subreaper before")
    need(set(prior) == set(current) and len(prior) == recovery["source_count"], "complete source domain continuity")
    products = set(owner["output_before_after"])
    for name in current:
        if name in products:
            need(owner["output_before_after"][name] == {"before": prior[name], "after": current[name]},
                 "exact original Subreaper before/after owner")
        else:
            need(prior[name] == current[name], "source outside the two Subreaper products changed")
    for stem in ("git", "git-metadata"):
        key = stem.replace("-", "_")
        need(recovery[key + "_before"] == recovery[key + "_after"]
             == owner[key + "_before"] == owner[key + "_after"], "full Git receipt continuity")
        need(raw("recovery-" + stem + "-after.json", recovery[key + "_after"])
             == raw(stem + "-after.json", owner[key + "_after"]), "whole original Git maps")
    before_raw = raw("recovery-available-before.raw", recovery["available_before"])
    after_raw = raw("recovery-available-after.raw", recovery["available_after"])
    before = parse_available_bytes(before_raw); after = parse_available_bytes(after_raw)
    need(ident(before_raw) == identity_fields(packet["support"]["source_available_before"])
         and ident(after_raw) == identity_fields(packet["support"]["union_available_after"]),
         "fixed packet and actual complete listings")
    objects = packet["objects"]; repaired = packet["retained_genuine_attributes"]
    need(len(before) == packet["source_available_count"] == 110114
         and len(after) == packet["union_available_count"] == 110174
         and len(objects) == packet["added_object_count"] == 60, "exact actual available-object counts")
    need(set(after) - set(before) == set(objects)
         and all(after[oid] == row for oid, row in before.items()), "only complete declared genuine additions")
    need(recovery["new_object_ids"] == sorted(objects)
         and set(recovery["installed_objects"]) == set(recovery["actual_new_objects"]) == set(objects)
         and recovery["installed_object_count_observed"] == 60, "actual installed complete additions")
    need(repaired == sorted(set(repaired)) and len(repaired) == 18 and set(repaired) <= set(objects)
         and recovery["declared_missing_repaired"] == repaired, "only the original eighteen repaired gaps")
    need({kind: sum(row["type"] == kind for row in objects.values()) for kind in ("blob", "commit", "tree")}
         == packet["added_object_types"] == {"blob": 19, "commit": 1, "tree": 40}, "complete genuine object types")
    for oid, row in objects.items():
        need(after[oid] == (row["type"], row["bytes"])
             and row["origin"] == ("retained_genuine_m05_attributes" if oid in repaired else "genuine92bb_normal_git_fetch"),
             "declared object type, length and origin")
        need(identity_fields(recovery["actual_new_objects"][oid]) == identity_fields(row["loose"])
             and identity_fields(recovery["installed_objects"][oid]) == identity_fields(row["loose"]),
             "actual published loose-object bytes")
    before_missing_raw = raw("recovery-missing-before.tsv", recovery["fsck_before"]["missing_listing"])
    after_missing_raw = raw("recovery-missing-after.tsv", recovery["fsck_after"]["missing_listing"])
    known_raw = raw("recovery-known-missing.tsv", recovery["known_residual_missing_listing"])
    need(ident(known_raw) == identity_fields(packet["support"]["known_missing_blob_domain"]),
         "fixed complete known-gap domain")
    missing_before = parse_missing_bytes(before_missing_raw)
    missing_after = parse_missing_bytes(after_missing_raw); known = parse_missing_bytes(known_raw)
    need(missing_after == known and len(known) == packet["known_missing_blobs"] == 55821
         and len(missing_before) == recovery["before_missing_count"] == 55839
         and recovery["after_missing_count"] == 55821, "exact retained historical missing domain")
    need(missing_before == {**known, **{oid: "blob" for oid in repaired}}
         and not set(known) & set(after), "only original eighteen gaps repaired; no new or hidden gap")

    for side, expected_return in (("before", 3), ("after", 2)):
        item = recovery["fsck_" + side]; command = item["command"]
        stdout = raw("recovery-fsck-" + side + ".stdout.raw", command["stdout"])
        stderr = raw("recovery-fsck-" + side + ".stderr.raw", command["stderr"])
        need(doc("recovery-fsck-" + side + ".command.json") == command,
             "original full fsck command receipt unchanged")
        need(command["argv"] == ["git", "--no-replace-objects", "fsck", "--full", "--strict"]
             and command["cwd"] == owner["source"] and command["timeout_seconds"] == 180
             and command["returncode"] == expected_return and item["whole_git_connectivity_complete"] is False,
             "preserved actual diagnostic scope and original budget")
        found = {}; errors = []
        for line in (stdout + stderr).decode("utf-8").splitlines():
            if line.startswith("missing "):
                _, kind, oid = line.split()
                need(kind == "blob" and re.fullmatch(r"[0-9a-f]{40}", oid)
                     and (oid not in found or found[oid] == kind), "complete actual diagnostic missing row")
                found[oid] = kind
            if line.startswith(("error:", "fatal:", "error in ")):
                errors.append(line)
        need(found == (missing_before if side == "before" else missing_after)
             and errors == item["nonmissing_error_lines"] and item["missing_count"] == len(found),
             "full diagnostic bytes agree with declared gaps")
        if side == "after": need(not errors, "no additional recovery error")
    gate = recovery["original_fixture_source_gate"]
    need(gate["complete_original_nine_declarations_compared"] is True
         and gate["original_function_executed"] is True and gate["native_executed"] is False
         and gate["historical_ancestor_gate_added"] is False, "original fixture gate scope")
    raw("recovery-fixture-proof.json", gate["proof"])
    for side in ("before", "after"):
        raw("recovery-object-stores-" + side + ".json", recovery["object_stores_" + side])
    negative = doc("genuine-git-negative-result.json")
    need(negative["schema"] == "trnm.m05-original-two-negative-private-copy.v3"
         and negative["status"] == "PASS_ORIGINAL_TWO_M05_NEGATIVE_METHODS_IN_COMPLETE_PRIVATE_COPY"
         and negative["available_git_objects_independent"] is True
         and negative["complete_private_git_interval_unchanged"] is True
         and negative["copy_git_interval_unchanged"] is True, "actual original independent Git donor receipt")
    donor = doc("independent-git-object-copy.json", negative["independent_git_object_copy"])
    need(donor["schema"] == "trnm.m05-private-available-git-object-copy.v2"
         and donor["status"] == "PASS_ALL_AVAILABLE_GIT_OBJECTS_COPIED_INDEPENDENTLY"
         and donor["source"] == owner["source"] and donor["private_has_no_alternate_objects"] is True
         and donor["original_fsck_objects_validation_retained"] is True
         and donor["source_available_object_set_interval_unchanged"] is True
         and donor["unavailable_objects_reconstructed"] is False, "actual donor available-object scope")
    donor_source_raw = raw("donor-source-object-list.raw", donor["source_object_list"])
    need(donor_source_raw == before_raw and ident(donor_source_raw) == identity_fields(donor["source_object_list_after"]),
         "old donor source listing equals actual recovery preimage")
    donor_private_raw = raw("donor-private-object-list.raw", donor["private_object_list"])
    need(ident(donor_private_raw) == identity_fields(donor["expected_private_object_list"]),
         "original independent donor object listing")
    attributes = doc("genuine-attribute-packet.json", negative["genuine_missing_attributes_packet"])
    need(attributes["schema"] == "trnm.m05-genuine-missing-attributes-packet.v1"
         and len(attributes["files"]) == 18, "original genuine eighteen attributes")
    extra = {}
    for row in attributes["files"]:
        oid = row["oid"]
        need(oid in repaired and oid not in extra
             and row["url"] == "https://api.github.com/repos/TrillionniumFoundation/Trillionnium-Chain/git/blobs/" + oid,
             "exact original attribute provenance")
        body = __import__("base64").b64decode(row["content_base64"], validate=True)
        need(ident(body) == identity_fields(row)
             and hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body, usedforsecurity=False).hexdigest() == oid,
             "complete original genuine attribute blob")
        extra[oid] = ("blob", len(body))
    need(parse_available_bytes(donor_private_raw) == {**before, **extra}
         and len(before) + len(extra) == donor["private_object_count"]
         and donor["genuine_extra_object_ids"] == sorted(extra), "entire exact original donor object domain")
    return {"available": after, "available_raw": after_raw, "packet": packet, "recovery": recovery,
            "donor": donor, "owner": owner, "residual_missing": known,
            "whole_git_connectivity_complete": False}


def verify_independent_recovery_copy(origin, admitted):
    copy = json.loads(origin["origin/current-independent-object-copy.json"], object_pairs_hook=unique)
    need(copy["schema"] == "trnm.worker-arm9-public577-current-available-object-copy.v1"
         and copy["status"] == "PASS_COMPLETE_ACTUAL_AVAILABLE_OBJECTS_WITH_PRESERVED_HISTORY_GAPS"
         and copy["source_written"] is False and copy["original_donor_written"] is False
         and copy["whole_git_connectivity_complete"] is False and copy["native_started"] is False,
         "independent current copy explicit scope")
    need(copy["available_object_count"] == len(admitted["available"])
         and copy["residual_missing_count"] == len(admitted["residual_missing"])
         and copy["actual_recovery"] == ident(origin["origin/object-recovery-result.json"])
         and copy["actual_subreaper_owner"] == ident(origin["origin/subreaper-result.json"])
         and copy["available_object_list"] == ident(admitted["available_raw"])
         and origin["origin/independent-object-list.raw"] == admitted["available_raw"],
         "current independent object copy complete bindings")
    donor = admitted["donor"]; command = copy["index_pack"]
    need(copy["original_pack"] == donor["pack"]
         and command["argv"] == ["git", "--no-replace-objects", "index-pack", "--stdin", "--fsck-objects",
                                  "--max-input-size=" + str(donor["pack"]["bytes"])]
         and command["timeout_seconds"] is None and command["returncode"] == 0,
         "actual original full pack validation retained")
    for stream in ("stdout", "stderr"):
        need(ident(origin["origin/current-index-pack." + stream + ".raw"]) == command[stream],
             "complete current index-pack raw stream")
    need(json.loads(origin["origin/current-index-pack.command.json"], object_pairs_hook=unique) == command,
         "actual index-pack command result")
    return copy


def check_manifest(value):
    fields = {"schema", "repository", "source", "predecessor", "physical_sources", "transport_records",
              "origin_source_after", "git_context", "independent_object_list", "resource_profile",
              "new_execution_environment", "origin_physical_identity_transferred", "native_started"}
    need(type(value) is dict and set(value) == fields and value["schema"] == SCHEMA
         and value["repository"] == REPOSITORY, "exact new source manifest")
    need(value["new_execution_environment"] is True and value["origin_physical_identity_transferred"] is False
         and value["native_started"] is False, "explicit transport-only scope")
    source = value["source"]
    need(set(source) == {"original_root", "head", "tree", "branch", "file_count", "working_tree_clean"}, "source identity fields")
    for field in ("head", "tree"):
        need(type(source[field]) is str and re.fullmatch(r"[0-9a-f]{40}", source[field]), "actual source Git identity")
    need(type(source["working_tree_clean"]) is bool and type(source["file_count"]) is int, "observed source state")
    need(source["branch"].startswith("refs/heads/") and
         re.fullmatch(r"(feature|fix|chore|docs|test)/chain-[a-z0-9][a-z0-9._-]*", source["branch"][11:]), "actual allowed source branch")
    files = value["physical_sources"]; records = value["transport_records"]
    need(type(files) is dict and len(files) == source["file_count"] > 117 and type(records) is dict, "complete source domain")
    for name, row in files.items():
        canonical(name); validate_pin(row, with_mode=True)
        need(row["mode"] in (0o644, 0o755) and not name.startswith(".git/") and name != ".git", "source path class")
        need(records.get("source/" + name) == row, "source missing from complete transport")
    for name, row in records.items():
        canonical(name); validate_pin(row, with_mode=True)
        need(name.startswith(("source/", "origin/")), "explicit capsule roots only")
        need(name not in ("source/.git/objects/info/alternates", "source/.git/objects/info/http-alternates",
                          "source/.git/commondir", "source/.git/index.lock"), "portable independent Git layout")
    materialized = {n[7:] for n in records if n.startswith("source/") and not n.startswith("source/.git/")}
    need(materialized == set(files), "no omitted or foreign physical source")
    need({"source/.git/HEAD", "source/.git/index", "source/.git/config", "origin/subreaper-result.json",
          "origin/source-after.json", "origin/git-after.json", "origin/git-metadata-after.json",
          "origin/independent-object-list.raw", "origin/independent-git-object-copy.json",
          "origin/genuine-git-negative-result.json", "origin/genuine-attribute-packet.json"} <= set(records), "complete source/Git/owner inputs")
    need({"origin/" + name for name in RECOVERY_ORIGIN_NAMES} | {
        "origin/current-independent-object-copy.json", "origin/current-index-pack.command.json",
        "origin/current-index-pack.stdout.raw", "origin/current-index-pack.stderr.raw"} <= set(records),
        "complete actual sixty-object recovery and preserved history-gap evidence")
    need(identity_fields(records["origin/subreaper-result.json"]) == value["predecessor"]
         and identity_fields(records["origin/source-after.json"]) == value["origin_source_after"]
         and identity_fields(records["origin/independent-object-list.raw"]) == value["independent_object_list"], "exact origin evidence pins")
    need(resource_plan(records) == value["resource_profile"], "complete measured disk resource formula")
    need(set(value["git_context"]) == {"head", "tree", "branch", "stage", "flags", "refs", "status", "index"}, "complete raw Git context")
    for key, pin in value["git_context"].items():
        validate_pin(pin)
        need(identity_fields(records["origin/git-context/" + key + ".raw"]) == pin, "complete actual Git raw streams")
    return value


def verify_archive(archive, expected_manifest, *, destination=None, expected_archive=None):
    before = file_observation(archive)
    if expected_archive is not None:
        need(identity_fields(before) == expected_archive, "complete compressed archive bytes")
    seen = set(); manifest = None
    with os.fdopen(os.open(archive, os.O_RDONLY | os.O_NOFOLLOW), "rb") as incoming:
        need(list(physical(os.fstat(incoming.fileno()))) == before["physical"], "archive owner before parse")
        with gzip.GzipFile(fileobj=incoming, mode="rb") as zipped:
            with tarfile.open(fileobj=zipped, mode="r|") as tar:
                for member in tar:
                    name = canonical(member.name)
                    need(member.isfile() and name not in seen and not member.pax_headers
                         and member.uid == member.gid == 0 and member.mtime == 0
                         and 0 <= member.mode <= 0o777, "distinct exact ordinary capsule member")
                    seen.add(name); stream = tar.extractfile(member)
                    if manifest is None:
                        need(name == "source-manifest.json" and member.size == expected_manifest["bytes"]
                             and member.size <= 64 << 20 and member.mode == 0o644, "first bounded source manifest")
                        raw = stream.read(); need(ident(raw) == expected_manifest, "exact source manifest bytes")
                        manifest = check_manifest(json.loads(raw, object_pairs_hook=unique))
                        if destination is not None:
                            disk_profile(destination.parent, required=manifest["resource_profile"]["required_workspace_free_before"])
                            put(destination / name, raw)
                        continue
                    need(name in manifest["transport_records"], "unlisted capsule member")
                    expected = manifest["transport_records"][name]
                    need(member.size == expected["bytes"] and member.mode == expected["mode"], "member size/mode")
                    target = None; output = None
                    if destination is not None:
                        target = destination / name; target.parent.mkdir(parents=True, exist_ok=True)
                        need(target.parent.resolve(strict=True) == target.parent, "canonical owned extraction parent")
                        output = os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, member.mode), "wb")
                    digest = hashlib.sha256(); count = 0
                    try:
                        for block in iter(lambda: stream.read(1 << 20), b""):
                            count += len(block); need(count <= member.size, "bounded member")
                            digest.update(block)
                            if output is not None: output.write(block)
                        if output is not None:
                            output.flush(); os.fchmod(output.fileno(), member.mode); os.fsync(output.fileno())
                    finally:
                        if output is not None: output.close()
                    need({"bytes": count, "sha256": digest.hexdigest()} == identity_fields(expected), "complete capsule member bytes")
                    if target is not None:
                        need(content(file_observation(target)) == expected, "complete extracted file readback")
                need(manifest is not None and seen == set(manifest["transport_records"]) | {"source-manifest.json"}, "whole capsule roster")
            # tarfile may prefetch the zero record padding. Consume and check it
            # rather than treating valid tar blocking as a second payload.
            pending = tar.fileobj.buf
            need(not pending.strip(b"\0"), "unexpected buffered archive suffix")
            for padding in iter(lambda: zipped.read(1 << 20), b""):
                need(not padding.strip(b"\0"), "unexpected decompressed archive suffix")
        need(not incoming.read(1), "unexpected compressed archive suffix")
        need(list(physical(os.fstat(incoming.fileno()))) == before["physical"], "archive descriptor interval")
    need(file_observation(archive) == before, "whole archive physical/content interval")
    return manifest


def check_config(path):
    raw, mode = read(path); value = json.loads(raw, object_pairs_hook=unique)
    need(type(value) is dict and set(value) == {"schema", "archive", "source_manifest", "parts", "predecessor",
         "source_head", "source_tree", "resource_profile", "source_file_count"} and value["schema"] == CONFIG_SCHEMA,
         "exact complete current transport configuration")
    need(mode == 0o644, "transport configuration permissions")
    for key in ("archive", "source_manifest", "predecessor"):
        validate_pin(value[key])
    for key in ("source_head", "source_tree"):
        need(type(value[key]) is str and re.fullmatch(r"[0-9a-f]{40}", value[key]), "actual source identity, never a placeholder")
    need(type(value["parts"]) is list and bool(value["parts"]), "complete archive parts")
    total = 0
    for number, row in enumerate(value["parts"]):
        need(set(row) == {"path", "bytes", "sha256"}, "exact transport part fields")
        need(row["path"] == "capsule/part-%05d.bin" % number, "exact ordered task transport names")
        validate_pin(identity_fields(row)); need(0 < row["bytes"] <= PART_LIMIT, "bounded nonempty Git transport part")
        if number != len(value["parts"]) - 1: need(row["bytes"] == PART_LIMIT, "complete nonfinal part")
        total += row["bytes"]
    need(total == value["archive"]["bytes"], "whole archive byte extent")
    return value, ident(raw)


def concatenate_parts(config, base, target):
    digest = hashlib.sha256(); total = 0; observed = {}
    with target.open("xb") as output:
        for row in config["parts"]:
            path = base / row["path"]; before = file_observation(path)
            need(identity_fields(before) == identity_fields(row) and before["mode"] == 0o644, "complete committed transport part")
            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as incoming:
                need(list(physical(os.fstat(incoming.fileno()))) == before["physical"], "part descriptor owner")
                for block in iter(lambda: incoming.read(1 << 20), b""):
                    output.write(block); digest.update(block); total += len(block)
                need(list(physical(os.fstat(incoming.fileno()))) == before["physical"], "part descriptor interval")
            need(file_observation(path) == before, "transport part physical/content interval")
            observed[row["path"]] = before
        output.flush(); os.fchmod(output.fileno(), 0o644); os.fsync(output.fileno())
    need({"bytes": total, "sha256": digest.hexdigest()} == config["archive"], "complete concatenated archive")
    return observed


def check_preparation(path, config):
    raw, mode = read(path); value = json.loads(raw, object_pairs_hook=unique)
    need(mode == 0o644 and value["schema"] == "trnm.worker-arm9-public577-source-packet-preparation.v1"
         and value["status"] == "PASS_COMPLETE_CURRENT_SOURCE_GIT_PACKET_AFTER_SUBREAPER_OWNER",
         "actual completed source packet preparation required")
    need(value["source_written"] is False and value["source_git_written"] is False
         and value["native_started"] is False and value["original_dev_preflight_passed"] is True
         and value["complete_source_git_interval_unchanged"] is True
         and value["complete_exit_interval_unchanged"] is True,
         "complete actual packet source/input interval")
    need(value["source_configuration"] == ident(encoded(config))
         and value["source_manifest"] == config["source_manifest"]
         and value["archive"] == config["archive"] and value["parts"] == config["parts"]
         and value["predecessor"] == config["predecessor"]
         and value["source_count"] == config["source_file_count"]
         and value["source_head"] == config["source_head"] and value["source_tree"] == config["source_tree"]
         and value["resource_profile"] == config["resource_profile"], "exact completed packet/configuration relation")
    need(value["preparation_controller"] == ident(read(HERE / "prepare_source.py")[0]),
         "actual reviewed preparation controller bytes")
    return value, ident(raw)


def extract_main(args):
    helper, watched = load_helpers()
    mount = Path(MOUNT)
    need(mount.resolve(strict=True) == mount and mount.is_dir(), "owned native mount")
    dest = mount / "final-source-r1"
    need(not os.path.lexists(dest), "fresh source extraction")
    output = mount / "evidence/source-extraction-r1"; output.mkdir(parents=True)
    config, config_pin = check_config(args.configuration)
    report = {"schema": "trnm.worker-arm9-public577-complete-source-extraction.v1", "status": "FAIL_PRESERVED",
              "native_started": False, "origin_physical_identity_transferred": False, "source_configuration": config_pin}
    try:
        disk_profile(mount, required=config["resource_profile"]["required_workspace_free_before"])
        dest.mkdir(mode=0o700)
        manifest = verify_archive(args.archive, config["source_manifest"], destination=dest, expected_archive=config["archive"])
        need(manifest["resource_profile"] == config["resource_profile"] and manifest["predecessor"] == config["predecessor"]
             and manifest["source"]["head"] == config["source_head"] and manifest["source"]["tree"] == config["source_tree"]
             and manifest["source"]["file_count"] == config["source_file_count"], "configuration/source manifest relation")
        source = dest / "source"; git_layout(source, independent=True)
        owner, original = owner_document(read(dest / "origin/subreaper-result.json")[0], read(dest / "origin/source-after.json")[0])
        need(owner["source"] == manifest["source"]["original_root"]
             and owner["expected_head"] == manifest["source"]["head"] and owner["expected_tree"] == manifest["source"]["tree"], "actual owner/source identity")
        need({name: content(row) for name, row in original.items()} == manifest["physical_sources"], "complete origin map bytes/modes")
        before = helper.capture(source); gb = git_metadata(source, helper); raw_context = raw_git_context(source)
        need({name: content(row) for name, row in before.items()} == manifest["physical_sources"], "all extracted physical sources")
        need({name: ident(raw) for name, raw in raw_context.items()} == manifest["git_context"], "actual source Git/raw index preserved")
        listed, rows = object_listing(source)
        need(ident(listed) == manifest["independent_object_list"]
             and listed == read(dest / "origin/independent-object-list.raw")[0], "complete independent genuine object inventory")
        origin = {}; origin_watch = {}
        for name, row in manifest["transport_records"].items():
            if name.startswith("origin/"):
                path = dest / name; origin_watch[name] = file_observation(path)
                body, mode = read(path)
                need({**ident(body), "mode": mode} == row, "complete extracted origin record")
                origin[name] = body
        admitted = verify_recovery_origin(origin); verify_independent_recovery_copy(origin, admitted)
        need(rows == admitted["available"], "all actual available objects from the successful recovery")
        for name in sorted(directory_files(source / ".git/objects")):
            if name.endswith(".idx"):
                raw = git(source, "verify-pack", "-v", source / ".git/objects" / name, timeout=600)
                put(output / ("verified-pack-" + Path(name).stem + ".raw"), raw)
        p = subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=source,
                           env=environment(), capture_output=True, timeout=120)
        put(output / "preflight.stdout.raw", p.stdout); put(output / "preflight.stderr.raw", p.stderr)
        need(p.returncode == 0, "original copied-source dev preflight")
        need(helper.capture(source) == before and git_metadata(source, helper) == gb
             and raw_git_context(source) == raw_context, "complete extraction/preflight physical/Git interval")
        need(all(file_observation(dest / name) == row for name, row in origin_watch.items()),
             "complete extracted recovery/owner evidence interval")
        put(dest / "physical-source-manifest.json", encoded(before))
        put(output / "source-before.json", encoded(before)); put(output / "git-before.json", encoded(gb))
        report.update(status="PASS_COMPLETE_CURRENT_SOURCE_AND_INDEPENDENT_GIT_ON_NATIVE_ARM",
                      head=manifest["source"]["head"], tree=manifest["source"]["tree"], source_file_count=len(before),
                      object_count=len(rows), source_manifest=config["source_manifest"], predecessor=config["predecessor"],
                      physical_source_manifest=ident(encoded(before)), original_dev_preflight_passed=True,
                      source_git_interval_unchanged=True, new_physical_epoch=True, full_git_blob_checkout_qualified=False,
                      whole_git_connectivity_complete=False, retained_missing_blob_count=len(admitted["residual_missing"]),
                      actual_object_recovery=ident(origin["origin/object-recovery-result.json"]))
    except BaseException:
        report["error"] = traceback.format_exc()
    finally:
        try:
            need(all(file_observation(HERE / name) == row for name, row in watched.items()), "helper interval")
        except BaseException:
            report.update(status="FAIL_PRESERVED", helper_interval_error=traceback.format_exc())
        put(output / "result.json", encoded(report)); print(json.dumps(report, sort_keys=True), flush=True)
    return 0 if report["status"].startswith("PASS_") else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--configuration", type=Path, required=True)
    raise SystemExit(extract_main(parser.parse_args()))
