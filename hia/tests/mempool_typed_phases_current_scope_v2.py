"""Exact three-method typed successor and two physically bound source epochs."""
from __future__ import annotations

import hashlib
import importlib.util
import os
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parents[2]
CRATE = "trillionnium/crates/trnm-mempool/"
HISTORICAL = "hia/tests/test_mempool_typed_phases_v2.py"
CURRENT = "hia/tests/test_mempool_typed_phases_current_v2.py"
OBSERVER = "hia/tests/rust_mempool_typed_phases_v2_reference.rs"
MACHINE = "hia/src/mempool/typed_phases_v2.hepta"
ORIGINALS = {
    HISTORICAL: "93f378b925d7eedd93d78b56b5c797d1994b9943eebf1960de02dffbd954df57",
    OBSERVER: "5459536f1fb0be40508524e0dfc16eec1f1aa6a14c1ea764575c94b2b39ff63f",
    MACHINE: "db73be0ddde78c338db5b4830c3f28e3e5b9d47121a9ae213a886cf38e8c4024",
}
HISTORICAL_SOURCE = {
    CRATE + "build.rs": "1b2ea537d55cca4c6a894da59ae3b094d19f84419d4677732667ebb78b88bccf",
    CRATE + "durable_build.rs": "e5cda293b704cce111a9d7130030c03e98b6deae939c92af98b3e0d107a06b64",
    CRATE + "typed_metadata_build.rs": "5a06d399a0c6c216c5091af751090324efda14f1e1d6aeea0f7f0a1ef534c026",
}
CURRENT_SOURCE = {
    CRATE + "build.rs": "7f457b0ffd67867ab72eb95830b34af1233fc87f667ddc6e126a71e6429839a2",
    CRATE + "durable_build.rs": "c3da241fd7bced110690bd9277652182758d83325d5f719ddc2ae15a1193a69c",
    CRATE + "typed_metadata_build.rs": "5c92044d5a969ff851de12ed617f5ead573438abc12c1eabdc7fa702add46e3c",
}
CHANGED = frozenset(CURRENT_SOURCE)
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
HISTORICAL_MANIFEST = CRATE + "native/typed_metadata_v2_selfhost.manifest"
HISTORICAL_MANIFEST_SHA = "ee2c4f32475613842b0c4178349d0fab463ad66b4eeb4d0085df7bbbc4267312"
CURRENT_MANIFEST = CRATE + "native/current_source_v2.manifest"
PUBLISHER = CRATE + "native/current_source_v2_publish.py"
PRODUCTS = (
    ("qos", "mempool_qos_selfhost.hex", 17390,
     "ace3e82a8b553b340c131fdcbebed8165ec0d8730c21ede3fe46cfcf42b6a58e"),
    ("batch", "mempool_durable_batch_selfhost.hex", 25122,
     "03f7dbdebc7a10b27063c5506239517b7f631af28629fb4e4ff30bdd4c8e2fe4"),
    ("gc", "mempool_terminal_gc_selfhost.hex", 19168,
     "ac4c2a64673a9f4cbef052cd62a7a23a845fa7b2c88bd7ad989fa47ca94aaa2d"),
    ("typed", "typed_metadata_v2_selfhost.hex", 10302,
     "33ccc46c7d66171db69a9eba2aa23490ca11318a8eeba4cffa3b1445df15c2c5"),
)
PATCHES = (
    (b"class TypedPhasesNative(unittest.TestCase):",
     b"class CurrentTypedPhasesNativeV2(unittest.TestCase):", 1),
    (b'CRATE / "native/typed_metadata_v2_publish.py"',
     b'CRATE / "native/current_source_v2_publish.py"', 1),
    (b"return module.source_map()", b"return module.verify_sources()", 1),
    (b"        env.pop(PROFILE, None)\n",
     b'        env.pop(PROFILE, None)\n        env.pop("TRNM_MEMPOOL_CURRENT_SOURCE_PROFILE", None)\n', 2),
    (b'build_env = dict(env, **{PROFILE: "selfhost"}) if selected else env',
     b'build_env = dict(env, **{PROFILE: "selfhost", "TRNM_MEMPOOL_CURRENT_SOURCE_PROFILE": "typed-v2"}) if selected else env', 1),
    (b'native_env = dict(env, **{PROFILE: "selfhost"})',
     b'native_env = dict(env, **{PROFILE: "selfhost", "TRNM_MEMPOOL_CURRENT_SOURCE_PROFILE": "typed-v2"})', 1),
    (b'(SOURCE, lambda raw: raw + b"\\n", "source binding changed")',
     b'(SOURCE, lambda raw: raw + b"\\n", "unadmitted current M05 source delta")', 1),
    (b'CRATE / "native/typed_metadata_v2_selfhost.manifest"',
     b'CRATE / "native/current_source_v2.manifest"', 1),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def snapshot(value):
    return tuple(getattr(value, name) for name in (
        "st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))


def physical(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path,
            "M05 source must use its canonical physical path")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "M05 source must be a single regular file")
    require(before.st_size <= 16 * 1024 * 1024, "M05 source size exceeds physical bound")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        opened = os.fstat(stream.fileno())
        require(snapshot(before) == snapshot(opened), "M05 source changed at open")
        raw = stream.read(before.st_size + 1)
        require(snapshot(opened) == snapshot(os.fstat(stream.fileno())),
                "M05 source changed while reading")
    after = path.lstat()
    require(path.resolve(strict=True) == path and snapshot(before) == snapshot(after),
            "M05 source physical interval changed")
    require(len(raw) == before.st_size, "M05 source read length differs")
    return raw, {**identity(raw), "mode": stat.S_IMODE(before.st_mode), "physical": snapshot(before)}


def pin(path):
    return physical(path)[1]


def read(path):
    return physical(path)[0]


def unchanged(root, pins):
    for name, before in pins.items():
        require(pin(Path(root) / name) == before, "M05 source physical interval changed: " + name)


def successor(original):
    require(identity(original)["sha256"] == ORIGINALS[HISTORICAL],
            "Complete historical M05 typed suite required")
    result = original
    for before, after, count in PATCHES:
        require(result.count(before) == count, "Ambiguous finite M05 successor edit")
        result = result.replace(before, after)
    return result


def verify(root=ROOT):
    root = Path(root)
    before = {name: pin(root / name) for name in (*ORIGINALS, CURRENT)}
    require(all(value["mode"] == 0o644 for value in before.values()), "M05 typed suite source mode differs")
    for name, expected in ORIGINALS.items():
        require(before[name]["sha256"] == expected, "Complete original M05 source changed: " + name)
    require(read(root / CURRENT) == successor(read(root / HISTORICAL)),
            "Complete three-method M05 successor differs")
    unchanged(root, before)
    return {"status": "PASS_COMPLETE_THREE_METHOD_SUCCESSOR", "finite_edits": len(PATCHES),
            "edit_sites": sum(count for _, _, count in PATCHES), "sources": before}


def historical_source(name, current):
    require(name in CHANGED and identity(current)["sha256"] == CURRENT_SOURCE[name],
            "Complete current M05 selector source required")
    result = current
    if name == CRATE + "build.rs":
        for block in (b"mod current_source_build;\n", b"    current_source_build::profile();\n"):
            require(result.count(block) == 1, "Ambiguous current M05 dispatcher edit")
            result = result.replace(block, b"")
    label = {CRATE + "build.rs": "qos", CRATE + "durable_build.rs": "durable",
             CRATE + "typed_metadata_build.rs": "typed"}[name]
    block = ('        if !crate::current_source_build::select("' + label
             + '") {\n            selected::configure();\n        }').encode()
    require(result.count(block) == 1, "Ambiguous current M05 selection edit")
    result = result.replace(block, b"        selected::configure();")
    require(identity(result)["sha256"] == HISTORICAL_SOURCE[name],
            "Historical M05 reconstruction differs from retained source")
    return result


def archive(root, product):
    _, name, size, sha = product
    encoded = read(Path(root) / (CRATE + "native/" + name))
    stripped = encoded.strip()
    require(re.fullmatch(b"[0-9a-f]+", stripped) is not None and len(stripped) % 2 == 0,
            "M05 archive encoding differs")
    raw = bytes.fromhex(stripped.decode())
    require(identity(raw) == {"bytes": size, "sha256": sha}, "M05 retained archive changed")


def publication(root=ROOT):
    root = Path(root)
    read(root / PUBLISHER)
    spec = importlib.util.spec_from_file_location("m05_current_route_publisher", root / PUBLISHER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    expected = module.verify_sources()
    require(len(expected) == 91 and list(expected) == sorted(expected),
            "Complete current M05 source roster differs")
    names = [*expected, CURRENT_MANIFEST, *(CRATE + "native/" + row[1] for row in PRODUCTS)]
    before = {name: pin(root / name) for name in names}
    require(expected == {name: {key: before[name][key] for key in ("bytes", "sha256")}
                         for name in expected}, "Current M05 source identity differs")
    rows = ["trnm-mempool-current-source-selfhost-v2", "compiler " + COMPILER]
    for label, name, size, sha in PRODUCTS:
        archive(root, (label, name, size, sha))
        rows.append(f"archive {label} {size} {sha}")
    rows.extend(f"source {value['bytes']} {value['sha256']} {name}"
                for name, value in expected.items())
    require(read(root / CURRENT_MANIFEST) == ("\n".join(rows) + "\n").encode(),
            "Complete current M05 publication manifest differs")
    unchanged(root, before)
    return before


def historical_publication(root=ROOT):
    root = Path(root)
    raw = read(root / HISTORICAL_MANIFEST)
    require(identity(raw)["sha256"] == HISTORICAL_MANIFEST_SHA,
            "Retained historical M05 manifest changed")
    lines = raw.decode().splitlines()
    expected = ["trnm-mempool-typed-phases-selfhost-v2", "compiler " + COMPILER,
                f"archive {PRODUCTS[-1][2]} {PRODUCTS[-1][3]}"]
    require(lines[:3] == expected and len(lines) == 23, "Historical M05 publication roster differs")
    paths = []
    before = {HISTORICAL_MANIFEST: pin(root / HISTORICAL_MANIFEST)}
    for row in lines[3:]:
        prefix, size, sha, name = row.split(" ", 3)
        require(prefix == "source" and size == str(int(size))
                and re.fullmatch(r"[0-9a-f]{64}", sha) is not None
                and not Path(name).is_absolute() and ".." not in Path(name).parts
                and Path(name).as_posix() == name, "Historical M05 source row differs")
        observed = pin(root / name)
        require((observed["bytes"], observed["sha256"]) == (int(size), sha),
                "Historical M05 source binding differs: " + name)
        paths.append(name)
        before[name] = observed
    require(paths == sorted(set(paths)), "Historical M05 source order differs")
    archive(root, PRODUCTS[-1])
    unchanged(root, before)
    return before
