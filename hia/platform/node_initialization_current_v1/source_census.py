"""Merged initialization and directory-sync input census using retained functions."""
from __future__ import annotations
import ast
import hashlib
from pathlib import Path
import re
import stat
import tomllib

COMMON = "hia/platform/node_init_marker_validation_v1/qualification_common.py"
COMMON_PIN = {"bytes": 41857, "sha256": "efdbb5c0f5a774d6b8be5b0507ad6fb91437a9fa8625d7e1e9b61421b7027a27"}
FUNCTIONS = ("regular", "source_path", "package_manifests", "_rust_include_literal",
             "_rust_include_tokens", "_rust_include_argument", "_rust_include_closure")
NODE = "trillionnium/crates/trnm-pon-node"
BOUNDARY = "trillionnium/crates/trnm-sqlite-io-boundary"
PREFIX = "hia/platform/node_initialization_current_v1/"
PLATFORMS = (
    PREFIX.rstrip("/"), "hia/platform/node_init_schema_validation_v1",
    "hia/platform/node_marker_metadata_statx_v1", "hia/platform/node_marker_open_v1",
    "hia/platform/node_path_metadata_statx_v1", "hia/platform/node_owner_lock_v1",
    "hia/platform/node_marker_create_v1", "hia/platform/node_path_exists_v1",
    "hia/platform/node_directory_permissions_v1", "hia/platform/node_directory_create_all_v1",
    "hia/platform/node_directory_metadata_statx_v1", "hia/platform/node_directory_joint27_v1",
    "hia/platform/node_db_metadata_statx_v1",
    "hia/platform/node_owner_metadata_statx_v1",
    "hia/platform/node_existing_owner_lock_v1",
    "hia/platform/node_readlink_v1",
    "hia/platform/node_getcwd_v1",
    "hia/platform/node_getcwd_fallback_v1",
    "hia/platform/node_getcwd_entries_v1",
    "hia/platform/node_effective_access_v1",
    "hia/platform/node_canonicalize_suffix_v1",
    "hia/platform/node_canonicalize_v1",
    "hia/platform/node_path_primitives_v1",
    "hia/platform/node_directory_names_v1", "hia/platform/node_directory_names29_v1",
    "hia/platform/node_directory_sync_v1", "hia/platform/node_init_guard_validation_v1",
    "hia/platform/node_init_path_validation_v1",
    "hia/platform/node_init_marker_validation_v1",
    "hia/platform/node_init_cleanup_v1", "hia/platform/node_init_io_v1",
    "hia/platform/sqlite_node_init_marker_encode",
    "hia/platform/tcp_frame_io_v1", "hia/platform/tcp_frame_composition_v1",
    "hia/platform/worker_pipe_borrowed_v1", "hia/platform/final_product_selection_v1",
)
DORMANT = {
    "trillionnium/crates/trnm-w1-tile-bridge/build.rs": (3193, "4475759c78c992d56ea5addbe59285c0acfd5cd4d495fafa9c7fa0a88e4613cb"),
    "trillionnium/crates/trnm-generation-prepare-boundary/build.rs": (3913, "55537e886c48fdc1faec05d75c5dbc8a204a214276a64f43778f2842a6d44b1b"),
}
GENERATED = tuple(BOUNDARY + "/native/" + name for name in
                  ("node_init_io_selfhost.hex", "node_init_io_selfhost.manifest.json", "node_init_io_binding.rs",
                   "node_directory_sync_selfhost.hex", "node_directory_sync_selfhost.manifest.json",
                   "node_directory_sync_binding.rs",
                   "node_db_metadata_statx_selfhost.hex", "node_db_metadata_statx_selfhost.manifest.json",
                   "node_db_metadata_statx_binding.rs",
                   "node_owner_metadata_statx_selfhost.hex", "node_owner_metadata_statx_selfhost.manifest.json",
                   "node_owner_metadata_statx_binding.rs",
                   "node_path_primitives_selfhost.hex", "node_path_primitives_selfhost.manifest.json",
                   "node_path_primitives_binding.rs",
                   "node_existing_owner_lock_selfhost.hex", "node_existing_owner_lock_selfhost.manifest.json",
                   "node_existing_owner_lock_binding.rs"))
GENERATED += tuple(BOUNDARY + "/native/tcp_frame_io" + suffix
                   for suffix in ("_archive.hex", "_manifest.json", "_binding.rs"))
GENERATED += tuple("trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain" + suffix
                   for suffix in ("_archive.hex", "_manifest.json", "_binding.rs"))
WITNESS = BOUNDARY + "/unix_layout_witness.c"
WITNESS_PIN = {"bytes": 3256, "sha256": "c2951d602d504cb319be5367a8245b6e44a91f0a4f2ebf57f86599b289d1a2e1"}
WITNESS_GIT_BLOB = "68d25a4b68a112828721019b35b4c4414988ce29"

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def read(root, name):
    path = root / name
    require(root.is_absolute() and root.resolve() == root and path.resolve() == path
            and not Path(name).is_absolute() and Path(name).as_posix() == name
            and ".." not in Path(name).parts, "census source path is not canonical")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "census source is not one regular file")
    def frame(st):
        return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
                st.st_mtime_ns, st.st_ctime_ns)
    raw = path.read_bytes()
    require(frame(before) == frame(path.lstat()), "census source changed during read")
    return raw, frame(before)

def retained_functions(root):
    raw, frame = read(root, COMMON)
    require(identity(raw) == COMMON_PIN, "retained census reader source differs")
    tree = ast.parse(raw.decode(), filename=str(root / COMMON))
    definitions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in FUNCTIONS]
    require(tuple(node.name for node in definitions) == FUNCTIONS
            and all(not node.decorator_list for node in definitions), "retained census function roster differs")
    scope = {"Path": Path, "re": re, "stat": stat, "tomllib": tomllib, "NODE": NODE,
             "identity": identity, "require": require}
    exec(compile(ast.Module(body=definitions, type_ignores=[]), str(root / COMMON), "exec"), scope)
    require(read(root, COMMON) == (raw, frame), "retained census reader changed")
    return scope, (raw, frame)

def witness_binding(root):
    raw, _ = read(root, WITNESS)
    require(identity(raw) == WITNESS_PIN, "original C witness bytes differ")
    mode = stat.S_IMODE((root / WITNESS).lstat().st_mode)
    require(mode & 0o111 == 0, "original C witness is unexpectedly executable")
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(blob == WITNESS_GIT_BLOB, "original C witness Git blob identity differs")
    return {"path": WITNESS, **WITNESS_PIN, "git_mode": "100644",
            "git_blob": blob, "physical_mode": mode, "sqlite_io_qualification_claim": False}

def caller_sources(root, required=(), *, bound_inputs=()):
    root = Path(root)
    bound_inputs = set(bound_inputs)
    scope, before = retained_functions(root)
    names = set(required) | set(DORMANT) | {
        COMMON, PREFIX + "source_census.py", WITNESS, "AGENTS.md",
        "trillionnium/Cargo.toml", "trillionnium/Cargo.lock", "hia/components.json",
        "hia/toolchain.lock.json", "hia/tools/toolchain.py", "scripts/project-preflight.sh",
    }
    packages = scope["package_manifests"](root)
    allowed = set(DORMANT) | {BOUNDARY + "/build.rs"}
    for manifest, data in packages.items():
        names.add(manifest.relative_to(root).as_posix())
        package = manifest.parent
        build = data.get("package", {}).get("build")
        build_path = package / (build if isinstance(build, str) else "build.rs")
        if build is not False and build_path.exists():
            relative = build_path.relative_to(root).as_posix()
            require(relative in allowed, "unreviewed local build script: " + relative)
            names.add(relative)
        for directory in (package / "src", package / "native"):
            if directory.exists():
                for item in directory.rglob("*"):
                    if item.is_file() and not item.name.endswith(".hepta-lock"):
                        names.add(item.relative_to(root).as_posix())
        for item in package.glob("build*.rs"):
            names.add(item.relative_to(root).as_posix())
    for name in PLATFORMS:
        for item in (root / name).rglob("*"):
            if item.is_file() and not item.name.endswith(".hepta-lock") and "__pycache__" not in item.parts:
                names.add(item.relative_to(root).as_posix())
    for name in (".cargo/config", ".cargo/config.toml", "trillionnium/.cargo/config", "trillionnium/.cargo/config.toml"):
        if (root / name).exists():
            names.add(name)
    names = scope["_rust_include_closure"](root, names, (p.parent for p in packages))
    # Retained include_str!/include_bytes! inputs stay bound without becoming
    # new Rust code roots when a publication or qualifier consumes this census.
    names.update(bound_inputs)
    names.difference_update(GENERATED)
    require(not ((set(required) | bound_inputs) & set(GENERATED)), "generated publication source cycle")
    for name, (size, sha) in DORMANT.items():
        require(identity(read(root, name)[0]) == {"bytes": size, "sha256": sha},
                "dormant build script differs")
    witness_binding(root)
    for name in sorted(names):
        read(root, name)
    require(read(root, COMMON) == before, "retained census source interval changed")
    return tuple(sorted(names))
