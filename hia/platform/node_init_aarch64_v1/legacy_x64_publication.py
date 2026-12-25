"""Classify the two fixed retained inputs for aggregate x64 Node publication.

The emitted manifest and Rust binding retain every real source path.  A
lossless, in-memory type namespace permits the unchanged original validators
to check all their non-classification assertions.  The literal original
validator still refuses these two native-directory paths.  This module does
not execute or qualify the separate historical reserve-growth profile.
"""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import re
import stat

CLASSIFIER_PATH = "hia/platform/node_init_aarch64_v1/legacy_x64_publication.py"
PUBLISHER_PATH = "hia/platform/node_init_schema_validation_v1/install_publication.py"
PUBLISHER_PIN = (32627, "a50792f4c3ae74866d877422e591da1d7aaafc03f206b1e6be718b30487487fc")
NATIVE = "trillionnium/crates/trnm-sqlite-io-boundary/native/"
CLASSIFIED_PREFIX = "retained-publication-inputs/"
RETAINED_INPUTS = {
    NATIVE + "reserve_growth_selfhost.hex": {
        "bytes": 18801,
        "sha256": "b5168a4da457a32b8da52d8543db1532d55fd3e8607e6b2feafe50cdb674c98a",
    },
    NATIVE + "reserve_growth_selfhost.manifest": {
        "bytes": 2340,
        "sha256": "d0991a2e4e4068e06fc52220910ebc211f58117b14e9d8abaf2afc758dbedda2",
    },
}
RESERVE_ARCHIVE = {
    "bytes": 9400,
    "sha256": "5a590c281c0100b886245ecaca124d7ef35be67ebfd54013c5578f3c3c141503",
}
RESERVE_SOURCE_PATHS = (
    "hia/components.json",
    "hia/platform/sqlite_reserve_growth_v1/CONTRACT.md",
    "hia/platform/sqlite_reserve_growth_v1/build_static.py",
    "hia/platform/sqlite_reserve_growth_v1/original_oracle.rs",
    "hia/platform/sqlite_reserve_growth_v1/qualify.py",
    "hia/platform/sqlite_reserve_growth_v1/step.hepta",
    "hia/toolchain.lock.json",
    "hia/tools/toolchain.py",
    "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml",
    "trillionnium/crates/trnm-sqlite-io-boundary/build.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_reserve_growth.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/ledger.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/ledger_selected.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/ledger_selected_tests.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/vfs.rs",
)
SOURCE_GROUPS = ("source_files", "support_files", "tooling_files", "caller_sources")
CURRENT_OUTPUTS = tuple(
    NATIVE + stem + tail
    for stem in ("node_init_io", "node_directory_sync")
    for tail in ("_selfhost.hex", "_selfhost.manifest.json", "_binding.rs")
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _publisher(root):
    import hashlib
    root = Path(root).absolute()
    path = root / PUBLISHER_PATH
    require(path.resolve() == path and root.resolve() == root,
            "linked or noncanonical legacy publisher path")
    before = path.stat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "legacy publisher is not one regular file")
    raw = path.read_bytes()
    require((len(raw), hashlib.sha256(raw).hexdigest()) == PUBLISHER_PIN,
            "unchanged legacy publisher differs")
    spec = importlib.util.spec_from_file_location("_node_init_aggregate_legacy_publisher", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
            and path.read_bytes() == raw, "legacy publisher changed during import")
    return root, module


class Publisher:
    """Keep the full original six-generation checks and all physical inputs."""

    def __init__(self, root):
        self.root, self.legacy = _publisher(root)
        require(not set(RETAINED_INPUTS).intersection(self.legacy.REQUIRED_CALLERS),
                "legacy mandatory-source classification changed")
        self.REQUIRED_CALLERS = tuple(sorted(set(self.legacy.REQUIRED_CALLERS)
                                            | {CLASSIFIER_PATH}))
        self.archive_members = self.legacy.archive_members
        self.validate_archive = self.legacy.validate_archive
        self.retained_contract = self._retained_interval()

    def _retained_interval(self):
        raw = {}
        for name, wanted in RETAINED_INPUTS.items():
            raw[name] = self.legacy.read_regular(self.root, name)
            require(self.legacy.identity(raw[name]) == wanted,
                    "retained publication input differs: " + name)
        encoded = raw[NATIVE + "reserve_growth_selfhost.hex"]
        archive = bytes.fromhex(encoded.decode("ascii"))
        require(encoded == (archive.hex() + "\n").encode("ascii")
                and self.legacy.identity(archive) == RESERVE_ARCHIVE,
                "retained reserve archive encoding differs")
        lines = raw[NATIVE + "reserve_growth_selfhost.manifest"].decode("ascii").splitlines()
        require(lines[:3] == [
            "trnm-sqlite-reserve-growth-selfhost-v1",
            "compiler " + self.legacy.COMPILER_SHA256,
            "archive " + str(RESERVE_ARCHIVE["bytes"]) + " " + RESERVE_ARCHIVE["sha256"],
        ], "retained reserve manifest header or archive differs")
        sources = {}
        for line in lines[3:]:
            parts = line.split(" ")
            require(len(parts) == 4 and parts[0] == "source",
                    "malformed retained source declaration")
            _, size, digest, name = parts
            self.legacy.relative_name(name)
            require(re.fullmatch(r"0|[1-9][0-9]*", size) is not None
                    and re.fullmatch(r"[0-9a-f]{64}", digest) is not None
                    and name not in sources, "malformed retained source identity")
            require(not name.startswith(NATIVE) and not name.startswith(CLASSIFIED_PREFIX)
                    and name not in CURRENT_OUTPUTS, "retained publication dependency backedge")
            sources[name] = {"bytes": int(size), "sha256": digest}
        require(tuple(sources) == RESERVE_SOURCE_PATHS,
                "retained reserve dependency roster differs")
        return {
            "fixed_inputs": copy.deepcopy(RETAINED_INPUTS),
            "archive": copy.deepcopy(RESERVE_ARCHIVE),
            "historical_source_identities": sources,
            "historical_source_identities_are_current_qualification": False,
            "current_output_backedge": False,
        }

    def _view_name(self, name):
        self.legacy.relative_name(name)
        require(not name.startswith(CLASSIFIED_PREFIX), "reserved classification namespace")
        return CLASSIFIED_PREFIX + name if name in RETAINED_INPUTS else name

    def _physical_name(self, name):
        if name.startswith(CLASSIFIED_PREFIX):
            original = name.removeprefix(CLASSIFIED_PREFIX)
            require(original in RETAINED_INPUTS, "unknown classified input")
            return original
        return name

    def _source_view(self, source_map):
        require(isinstance(source_map, dict) and source_map, "empty source binding")
        require(set(RETAINED_INPUTS) <= set(source_map), "complete retained input pair missing")
        result = {}
        for name, row in source_map.items():
            view_name = self._view_name(name)
            require(not name.startswith(NATIVE)
                    or (name in RETAINED_INPUTS and row == RETAINED_INPUTS[name]),
                    "generated publication source cycle")
            require(view_name not in result, "source classification collision")
            result[view_name] = copy.deepcopy(row)
        self.legacy.validate_source_map(result)
        require({self._physical_name(n): row for n, row in result.items()} == source_map,
                "source classification is not lossless")
        return result

    def _manifest_view(self, manifest, inverse=False):
        if not isinstance(manifest, dict):
            return copy.deepcopy(manifest)
        result = copy.deepcopy(manifest)
        rename = self._physical_name if inverse else self._view_name
        for key in SOURCE_GROUPS:
            group = result.get(key)
            if isinstance(group, dict):
                renamed = {rename(name): row for name, row in group.items()}
                require(len(renamed) == len(group), "manifest classification collision")
                result[key] = renamed
        for key, value in result.items():
            if key.startswith("prior_") and key.endswith("_manifest"):
                result[key] = self._manifest_view(value, inverse=inverse)
        return result

    def _raw_manifest_views(self, manifest_raw):
        require(isinstance(manifest_raw, bytes), "manifest bytes required")
        require(CLASSIFIED_PREFIX.encode() not in manifest_raw,
                "reserved classification namespace")
        manifest = self.legacy.parse_json(manifest_raw, "aggregate legacy manifest")
        view = self._manifest_view(manifest)
        view_raw = manifest_raw
        for name in RETAINED_INPUTS:
            old = json.dumps(name).encode() + b":"
            new = json.dumps(CLASSIFIED_PREFIX + name).encode() + b":"
            require(old in view_raw, "retained source omitted from raw manifest")
            view_raw = view_raw.replace(old, new)
        require(self.legacy.parse_json(view_raw, "classified legacy manifest") == view,
                "raw and structured classifications differ")
        restored = view_raw
        for name in RETAINED_INPUTS:
            old = json.dumps(CLASSIFIED_PREFIX + name).encode() + b":"
            new = json.dumps(name).encode() + b":"
            restored = restored.replace(old, new)
        require(restored == manifest_raw
                and self._manifest_view(view, inverse=True) == manifest,
                "manifest classification is not byte-exactly invertible")
        return manifest, view, view_raw

    def validate_static_manifest(self, manifest, source_map, callers):
        require(self._retained_interval() == self.retained_contract,
                "retained input interval changed")
        view_sources = self._source_view(source_map)
        require(len(callers) == len(set(callers)), "duplicate caller source")
        require(set(self.REQUIRED_CALLERS) <= set(callers),
                "complete aggregate mandatory caller roster missing")
        require(set(RETAINED_INPUTS) <= set(callers), "retained inputs are not complete callers")
        view_callers = tuple(self._view_name(name) for name in callers)
        view_manifest = self._manifest_view(manifest)
        require(self._manifest_view(view_manifest, inverse=True) == manifest,
                "manifest classification is not lossless")
        merged = self.legacy.validate_static_manifest(view_manifest, view_sources, view_callers)
        physical = {self._physical_name(name): row for name, row in merged.items()}
        require(physical == source_map, "classified validation omitted physical inputs")
        require(self._retained_interval() == self.retained_contract,
                "retained input interval changed")
        return physical

    def validate_raw_manifest(self, manifest_raw, source_map, callers):
        manifest, _, _ = self._raw_manifest_views(manifest_raw)
        return self.validate_static_manifest(manifest, source_map, callers)

    @staticmethod
    def _binding_source_suffix(source_map):
        lines = ["pub const SOURCES: &[(&str, usize, &str)] = &["]
        for name, value in sorted(source_map.items()):
            lines.extend((
                "    (",
                "        " + json.dumps(name, ensure_ascii=False) + ",",
                "        " + str(value["bytes"]) + ",",
                '        "' + value["sha256"] + '",',
                "    ),",
            ))
        lines.extend(("];", ""))
        return "\n".join(lines).encode("utf-8")

    def _restore_binding_paths(self, generated, source_map, view_sources):
        expected = self._binding_source_suffix(view_sources)
        marker = b"pub const SOURCES: &[(&str, usize, &str)] = &[\n"
        require(generated.count(marker) == 1 and generated.endswith(expected),
                "legacy binding source suffix differs")
        prefix = generated[:-len(expected)]
        require(CLASSIFIED_PREFIX.encode() not in prefix,
                "classified path appears outside source binding")
        actual = self._binding_source_suffix(source_map)
        result = prefix + actual
        require(result[:-len(actual)] == prefix
                and CLASSIFIED_PREFIX.encode() not in result,
                "physical binding restoration changed the prefix or retained a view path")
        return result

    def render_binding(self, manifest_raw, source_map):
        manifest, _, _ = self._raw_manifest_views(manifest_raw)
        self.validate_static_manifest(manifest, source_map, tuple(manifest["caller_sources"]))
        view_sources = self._source_view(source_map)
        generated = self.legacy.render_binding(manifest_raw, view_sources)
        return self._restore_binding_paths(generated, source_map, view_sources)
