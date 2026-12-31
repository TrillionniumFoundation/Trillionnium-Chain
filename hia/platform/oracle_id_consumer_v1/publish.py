"""Publish the tested HIA ID callable for the ordinary Oracle source and feed validators."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import stat
import subprocess
import tempfile

from hia.platform.oracle_id_callable_v1 import static_build as native

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/oracle_id_consumer_v1/"
CRATE = "trillionnium/crates/trnm-oracle/"
LOADER = CRATE + "build.rs"
CALLER = CRATE + "src/lib.rs"
ADAPTER = CRATE + "src/id_hia.rs"
NATIVE = CRATE + "native/"
MANIFEST = "oracle_id_selfhost.manifest"
HEX = "oracle_id_selfhost.hex"
OUTPUTS = (MANIFEST, HEX)
COMPILER = {"bytes": 673903, "sha256": native.COMPILER_SHA256}
ARCHIVE = {"bytes": 33998, "sha256": "e7bf3cd1ebe6ef98d9ab4bc82c2ff96d5d3d06d03793fa8e6d8c3db3c8d27502"}
TOOLCHAIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
ORIGINAL_CRATE = {"bytes": 137263, "sha256": "44a3913d7cbf682912147ef41e7f8be53e6130c1219a65ff9e1440ac697621ad"}
ADAPTER_SHA256 = "bdb9739f5702d9ba472b7cc45d34bd8e7cf85e16e34435db969fcedd4e97b790"
SOURCES = tuple(sorted(set(native.ROSTER) | {
    PREFIX + "publish.py", PREFIX + "qualify.py", PREFIX + "CONTRACT.md",
    "hia/tests/test_oracle_id_consumer.py", LOADER, ADAPTER,
}))


def require(ok, message):
    if not ok:
        raise ValueError("Oracle ID publication: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def relative(name):
    require(type(name) is str and name and PurePosixPath(name).as_posix() == name
            and not PurePosixPath(name).is_absolute() and ".." not in name.split("/")
            and not any(char in name for char in "\\\r\n\0 \t"), "noncanonical relative input")
    return name


def file_state(info):
    return tuple(getattr(info, key) for key in ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid",
                                               "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))


def read_file(path, limit=16 << 20):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "noncanonical or linked input")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
            "bounded single regular file required")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "input changed before read")
        raw = stream.read(limit + 1)
        require(len(raw) == before.st_size and len(raw) <= limit, "input extent changed")
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "input changed during read")
    require(file_state(path.lstat()) == file_state(before), "input path changed during read")
    return raw


def loader_sources(raw):
    matches = re.findall(rb"\bconst\s+SOURCES\s*:\s*&\[&str\]\s*=\s*&\[(.*?)\];", raw, re.S)
    require(len(matches) == 1, "one literal loader source roster required")
    text = matches[0].decode("utf-8")
    require(re.fullmatch(r'(?:\s*"[a-zA-Z0-9_./-]+"\s*,)*\s*', text) is not None,
            "loader source roster contains nonliteral tokens")
    names = tuple(relative(name) for name in re.findall(r'"([^"]+)"', text))
    require(names == SOURCES and len(names) == 31, "exact sorted 31-input loader roster required")
    require(not set(names).intersection(NATIVE + name for name in OUTPUTS), "publication cannot bind itself")
    return names


def source_names(root=ROOT):
    root = Path(root)
    names = loader_sources(read_file(root / LOADER))
    require(set(native.source_map(root)) <= set(names), "retained callable input was omitted")
    caller_contract(read_file(root / CALLER))
    require(identity(read_file(root / ADAPTER))["sha256"] == ADAPTER_SHA256,
            "reviewed ordinary Oracle adapter changed")
    return names


def _restore_policy_selection(raw):
    """Invert only the exact independent policy selection."""
    wiring = b'\n#[cfg(all(feature = "oracle-policy-candidate", not(oracle_policy_hia)))]\ncompile_error!("oracle-policy-candidate requires the validated native build profile");\n#[cfg(all(oracle_policy_hia, not(feature = "oracle-policy-candidate")))]\ncompile_error!("oracle_policy_hia requires oracle-policy-candidate");\n#[cfg(oracle_policy_hia)]\nmod policy_hia;\n'
    guard = b'    #[cfg(not(oracle_policy_hia))]\n'
    original = b'    pub fn validate(&self) -> Result<(), OracleError> {\n        if self.min_sources == 0 {\n            return Err(OracleError::InvalidPolicy("min_sources must be > 0"));\n        }\n        if self.max_staleness_ms == 0 {\n            return Err(OracleError::InvalidPolicy("max_staleness_ms must be > 0"));\n        }\n        if self.max_deviation_bps > MAX_DEVIATION_BPS_CAP {\n            return Err(OracleError::InvalidPolicy(\n                "max_deviation_bps must be <= 10000",\n            ));\n        }\n        if self.max_update_rate_per_window == 0 {\n            return Err(OracleError::InvalidPolicy(\n                "max_update_rate_per_window must be > 0",\n            ));\n        }\n        if self.min_sources > self.max_update_rate_per_window {\n            return Err(OracleError::InvalidPolicy(\n                "min_sources must be <= max_update_rate_per_window",\n            ));\n        }\n        Ok(())\n    }\n'
    forward = b'\n    #[cfg(oracle_policy_hia)]\n    pub fn validate(&self) -> Result<(), OracleError> {\n        policy_hia::validate(self)\n    }\n'
    if b"oracle_policy_hia" not in raw and b"oracle-policy-candidate" not in raw:
        return raw
    require(raw.count(wiring) == 1, "one exact ordinary Oracle policy selection block required")
    require(raw.count(guard + original + forward) == 1,
            "unchanged original policy method and exact native forwarder required")
    return raw.replace(wiring, b"", 1).replace(guard + original + forward, original, 1)


def _restore_deviation_selection(raw):
    """Invert exactly the native scalar alias and both retained Rust declarations."""
    if b"oracle_deviation_hia" not in raw and b"oracle-deviation-candidate" not in raw:
        return raw
    wiring = (
        b'\n#[cfg(all(feature = "oracle-deviation-candidate", not(oracle_deviation_hia)))]\n'
        b'compile_error!("oracle-deviation-candidate requires the validated native build profile");\n'
        b'#[cfg(all(oracle_deviation_hia, not(feature = "oracle-deviation-candidate")))]\n'
        b'compile_error!("oracle_deviation_hia requires oracle-deviation-candidate");\n'
        b'#[cfg(oracle_deviation_hia)]\n'
        b'mod deviation_hia;\n'
        b'#[cfg(oracle_deviation_hia)]\n'
        b'use deviation_hia::{deviation_bps, deviation_reaches_boundary};\n'
    )
    require(raw.count(wiring) == 1, "one exact ordinary Oracle deviation selection block required")
    restored = raw.replace(wiring, b"", 1)
    guard = b"#[cfg(not(oracle_deviation_hia))]\n"
    require(restored.count(guard) == 2, "two original deviation declaration guards required")
    for name in ("deviation_bps", "deviation_reaches_boundary"):
        guarded = guard + b"fn " + name.encode() + b"("
        require(restored.count(guarded) == 1, "one original guarded deviation declaration required")
        restored = restored.replace(guarded, b"fn " + name.encode() + b"(", 1)
    return restored


def _restore_snapshot_selection(raw):
    """Invert only the exact snapshot guard selection and retained original method."""
    if b"oracle_snapshot_hia" not in raw and b"oracle-snapshot-candidate" not in raw:
        return raw
    wiring = b"\n#[cfg(all(feature = \"oracle-snapshot-candidate\", not(oracle_snapshot_hia)))]\ncompile_error!(\"oracle-snapshot-candidate requires the validated native build profile\");\n#[cfg(all(oracle_snapshot_hia, not(feature = \"oracle-snapshot-candidate\")))]\ncompile_error!(\"oracle_snapshot_hia requires oracle-snapshot-candidate\");\n#[cfg(oracle_snapshot_hia)]\nmod snapshot_hia;\n#[cfg(oracle_snapshot_hia)]\nuse snapshot_hia::{\n    sample_count as validate_sample_count_against_sources, window as validate_snapshot_window,\n};\n"
    original = b"    pub fn validate_snapshot(\n        &self,\n        snapshot: &OracleSnapshot,\n        now_ts_ms: u64,\n    ) -> Result<(), OracleError> {\n        self.validate()?;\n\n        validate_canonical_feed_id(&snapshot.feed_id)?;\n        validate_snapshot_window(\n            snapshot.window_start_ms,\n            snapshot.window_end_ms,\n            snapshot.snapshot_ts_ms,\n        )?;\n\n        validate_snapshot_sources(snapshot)?;\n\n        snapshot.validate_hash()?;\n\n        if snapshot.snapshot_ts_ms > now_ts_ms {\n            return Err(OracleError::FutureSnapshot {\n                snapshot_ts_ms: snapshot.snapshot_ts_ms,\n                now_ts_ms,\n            });\n        }\n\n        if now_ts_ms.saturating_sub(snapshot.snapshot_ts_ms) > self.max_staleness_ms {\n            return Err(OracleError::StaleSnapshot {\n                snapshot_ts_ms: snapshot.snapshot_ts_ms,\n                now_ts_ms,\n                max_staleness_ms: self.max_staleness_ms,\n            });\n        }\n\n        validate_sample_count_against_sources(\n            snapshot.sample_count,\n            snapshot.sources.len() as u32,\n        )?;\n\n        if snapshot.sources.len() < self.min_sources as usize\n            || snapshot.sample_count < self.min_sources\n        {\n            return Err(OracleError::InsufficientSources {\n                min_sources: self.min_sources,\n                actual_sources: snapshot.sources.len() as u32,\n                sample_count: snapshot.sample_count,\n            });\n        }\n\n        if snapshot.sample_count > self.max_update_rate_per_window {\n            return Err(OracleError::UpdateRateExceeded {\n                sample_count: snapshot.sample_count,\n                max_update_rate_per_window: self.max_update_rate_per_window,\n            });\n        }\n\n        if let Some(median) = snapshot.median {\n            let deviation = deviation_bps(snapshot.value, median);\n            if deviation_reaches_boundary(deviation, self.max_deviation_bps) {\n                return Err(OracleError::DeviationExceeded {\n                    deviation_bps: deviation,\n                    max_deviation_bps: self.max_deviation_bps,\n                });\n            }\n        }\n\n        Ok(())\n    }\n"
    forward = b"\n    #[cfg(oracle_snapshot_hia)]\n    pub fn validate_snapshot(\n        &self,\n        snapshot: &OracleSnapshot,\n        now_ts_ms: u64,\n    ) -> Result<(), OracleError> {\n        self.validate()?;\n\n        validate_canonical_feed_id(&snapshot.feed_id)?;\n        validate_snapshot_window(\n            snapshot.window_start_ms,\n            snapshot.window_end_ms,\n            snapshot.snapshot_ts_ms,\n        )?;\n\n        validate_snapshot_sources(snapshot)?;\n\n        snapshot.validate_hash()?;\n\n        snapshot_hia::freshness(snapshot.snapshot_ts_ms, now_ts_ms, self.max_staleness_ms)?;\n\n        validate_sample_count_against_sources(\n            snapshot.sample_count,\n            snapshot.sources.len() as u32,\n        )?;\n\n        snapshot_hia::quorum(\n            self.min_sources,\n            snapshot.sources.len(),\n            snapshot.sample_count,\n        )?;\n        snapshot_hia::rate(snapshot.sample_count, self.max_update_rate_per_window)?;\n\n        if let Some(median) = snapshot.median {\n            let deviation = deviation_bps(snapshot.value, median);\n            if deviation_reaches_boundary(deviation, self.max_deviation_bps) {\n                return Err(OracleError::DeviationExceeded {\n                    deviation_bps: deviation,\n                    max_deviation_bps: self.max_deviation_bps,\n                });\n            }\n        }\n\n        Ok(())\n    }\n"
    guard = b"    #[cfg(not(oracle_snapshot_hia))]\n"
    require(raw.count(wiring) == 1, "one exact ordinary Oracle snapshot selection block required")
    require(raw.count(guard + original + forward) == 1,
            "unchanged original snapshot method and exact native guard positions required")
    restored = raw.replace(wiring, b"", 1).replace(guard + original + forward, original, 1)
    declaration_guard = b"#[cfg(not(oracle_snapshot_hia))]\n"
    require(restored.count(declaration_guard) == 2, "two original snapshot declaration guards required")
    for name in ("validate_snapshot_window", "validate_sample_count_against_sources"):
        guarded = declaration_guard + b"fn " + name.encode() + b"("
        require(restored.count(guarded) == 1, "one original guarded snapshot declaration required")
        restored = restored.replace(guarded, b"fn " + name.encode() + b"(", 1)
    return restored


def _restore_observed_outcome_selection(raw):
    """Invert only the exact result classifier selection and complete report method."""
    if b"oracle_observed_outcome_hia" not in raw and b"oracle-observed-outcome-candidate" not in raw:
        return raw
    wiring = b'\n#[cfg(all(\n    feature = "oracle-observed-outcome-candidate",\n    not(oracle_observed_outcome_hia)\n))]\ncompile_error!("oracle-observed-outcome-candidate requires the validated native build profile");\n#[cfg(all(\n    oracle_observed_outcome_hia,\n    not(feature = "oracle-observed-outcome-candidate")\n))]\ncompile_error!("oracle_observed_outcome_hia requires oracle-observed-outcome-candidate");\n#[cfg(oracle_observed_outcome_hia)]\nmod observed_outcome_hia;\n'
    guard = b'#[cfg(not(oracle_observed_outcome_hia))]\n'
    original = b'pub fn validate_snapshot_observed(\n    policy: &OraclePolicy,\n    snapshot: &OracleSnapshot,\n    now_ts_ms: u64,\n) -> OracleValidationReport {\n    let mut observation = OracleValidationObservation {\n        stale_reject_total: 0,\n        quorum_reject_total: 0,\n        drift_reject_total: 0,\n        accepted_total: 0,\n    };\n\n    let result = policy.validate_snapshot(snapshot, now_ts_ms);\n    let error = match &result {\n        Ok(()) => {\n            observation.accepted_total = 1;\n            None\n        }\n        Err(OracleError::StaleSnapshot { .. })\n        | Err(OracleError::FutureSnapshot { .. })\n        | Err(OracleError::InvalidWindow { .. })\n        | Err(OracleError::InvalidWindowTimestamp { .. }) => {\n            observation.stale_reject_total = 1;\n            Some("stale".to_string())\n        }\n        Err(OracleError::EmptyFeedId)\n        | Err(OracleError::NonCanonicalFeedId { .. })\n        | Err(OracleError::EmptySourceId)\n        | Err(OracleError::NonCanonicalSourceId { .. })\n        | Err(OracleError::InsufficientSources { .. })\n        | Err(OracleError::InconsistentSampleCount { .. })\n        | Err(OracleError::InvalidSampleCount)\n        | Err(OracleError::DuplicateSources)\n        | Err(OracleError::NonCanonicalSourceOrdering { .. })\n        | Err(OracleError::EmptySnapshotHash)\n        | Err(OracleError::NonCanonicalSnapshotHash { .. })\n        | Err(OracleError::InvalidSnapshotHashFormat { .. }) => {\n            observation.quorum_reject_total = 1;\n            Some("quorum".to_string())\n        }\n        Err(err @ OracleError::SnapshotHashMismatch { .. }) => {\n            observation.quorum_reject_total = 1;\n            Some(err.to_string())\n        }\n        Err(OracleError::DeviationExceeded { .. }) => {\n            observation.drift_reject_total = 1;\n            Some("drift".to_string())\n        }\n        Err(OracleError::UpdateRateExceeded { .. }) => Some("rate".to_string()),\n        Err(err) => Some(err.to_string()),\n    };\n\n    OracleValidationReport {\n        ok: result.is_ok(),\n        now_ts_ms,\n        metrics: OracleValidationMetrics {\n            oracle_stale_reject_total: observation.stale_reject_total,\n            oracle_quorum_reject_total: observation.quorum_reject_total,\n            oracle_drift_reject_total: observation.drift_reject_total,\n            oracle_source_cardinality: canonical_source_cardinality(snapshot),\n            accepted_total: observation.accepted_total,\n            sample_count: 1,\n        },\n        observation,\n        error,\n    }\n}\n'
    forward = b'\n#[cfg(oracle_observed_outcome_hia)]\npub fn validate_snapshot_observed(\n    policy: &OraclePolicy,\n    snapshot: &OracleSnapshot,\n    now_ts_ms: u64,\n) -> OracleValidationReport {\n    let result = policy.validate_snapshot(snapshot, now_ts_ms);\n    let (observation, error) = observed_outcome_hia::classify(&result);\n\n    OracleValidationReport {\n        ok: result.is_ok(),\n        now_ts_ms,\n        metrics: OracleValidationMetrics {\n            oracle_stale_reject_total: observation.stale_reject_total,\n            oracle_quorum_reject_total: observation.quorum_reject_total,\n            oracle_drift_reject_total: observation.drift_reject_total,\n            oracle_source_cardinality: canonical_source_cardinality(snapshot),\n            accepted_total: observation.accepted_total,\n            sample_count: 1,\n        },\n        observation,\n        error,\n    }\n}\n'
    require(raw.count(wiring) == 1, "one exact ordinary Oracle observed outcome selection block required")
    require(raw.count(guard + original + forward) == 1,
            "unchanged original observed method and exact one-call native forwarder required")
    return raw.replace(wiring, b"", 1).replace(guard + original + forward, original, 1)


def caller_contract(raw):
    """Invert only the explicit selection wiring and retain the whole Rust crate."""
    raw = _restore_observed_outcome_selection(raw)
    raw = _restore_deviation_selection(raw)
    raw = _restore_snapshot_selection(raw)
    raw = _restore_policy_selection(raw)
    wiring = (
        b'\n#[cfg(all(feature = "oracle-id-candidate", not(oracle_id_hia)))]\n'
        b'compile_error!("oracle-id-candidate requires the validated native build profile");\n'
        b'#[cfg(all(oracle_id_hia, not(feature = "oracle-id-candidate")))]\n'
        b'compile_error!("oracle_id_hia requires oracle-id-candidate");\n'
        b'#[cfg(oracle_id_hia)]\n'
        b'mod id_hia;\n'
        b'#[cfg(oracle_id_hia)]\n'
        b'use id_hia::{feed as validate_canonical_feed_id, source as validate_canonical_source_id};\n'
    )
    require(raw.count(wiring) == 1, "one exact ordinary Oracle selection block required")
    restored = raw.replace(wiring, b"", 1)
    guard = b"#[cfg(not(oracle_id_hia))]\n"
    require(restored.count(guard) == 3, "three original declaration guards required")
    for name in ("contains_non_canonical_id_chars", "validate_canonical_source_id",
                 "validate_canonical_feed_id"):
        selected = guard + b"fn " + name.encode() + b"("
        require(restored.count(selected) == 1, "one original guarded declaration required")
        restored = restored.replace(selected, b"fn " + name.encode() + b"(", 1)
    require(identity(restored) == ORIGINAL_CRATE,
            "original whole Oracle crate, validation order or tests changed")
    return {"restored_original_crate": identity(restored),
            "original_declarations_sha256": native.ORIGINAL_DECLARATIONS}


def capture(root, names):
    return {name: identity(read_file(Path(root) / relative(name))) for name in names}


def source_modes(root, names):
    modes = {name: stat.S_IMODE((Path(root) / name).lstat().st_mode) for name in names}
    require(set(modes.values()) <= {0o644, 0o755}, "source mode is not a Git regular-file mode")
    return modes


def archive_member(raw):
    return native.archive_object(raw)


def inspect_archive(raw):
    require(identity(raw) == ARCHIVE, "qualified native archive bytes differ")
    obj = archive_member(raw)
    code = native.elf_object(obj, native.SYMBOL)
    return {"archive": identity(raw), "object": identity(obj), "text": identity(code),
            "symbol": native.SYMBOL, "member": native.MEMBER, "undefined_imports": [], "relocations": 0}


def manifest_bytes(sources, archive):
    require(tuple(sources) == SOURCES, "manifest source roster or order differs")
    for value in sources.values():
        require(set(value) == {"bytes", "sha256"} and type(value["bytes"]) is int
                and 0 <= value["bytes"] <= 16 << 20
                and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None,
                "manifest source identity is malformed")
    observed = inspect_archive(archive)["archive"]
    rows = ["trnm-oracle-id-selfhost-v1", "compiler " + COMPILER["sha256"],
            f"archive {observed['bytes']} {observed['sha256']}"]
    rows.extend(f"source {value['bytes']} {value['sha256']} {name}" for name, value in sources.items())
    return ("\n".join(rows) + "\n").encode()


def verify_existing(root=ROOT):
    root = Path(root); names = source_names(root)
    sources = capture(root, names); modes = source_modes(root, names)
    raw = read_file(root / NATIVE / HEX)
    require(len(raw) == ARCHIVE["bytes"] * 2 and re.fullmatch(rb"[0-9a-f]+", raw) is not None,
            "noncanonical archive hex")
    archive = bytes.fromhex(raw.decode("ascii"))
    require(read_file(root / NATIVE / MANIFEST) == manifest_bytes(sources, archive),
            "published source/archive manifest differs")
    require(capture(root, names) == sources and source_modes(root, names) == modes,
            "source changed during publication readback")
    return {"sources": sources, "source_modes": modes, "native": inspect_archive(archive),
            "outputs": {NATIVE + name: identity(read_file(root / NATIVE / name)) for name in OUTPUTS}}


def previous_files(root, names):
    result = {}
    for name in names:
        path = Path(root) / relative(name)
        if path.exists() or path.is_symlink():
            raw = read_file(path)
            require(stat.S_IMODE(path.lstat().st_mode) == 0o644,
                    "publication output mode must be 0644")
            result[name] = raw
        else:
            result[name] = None
    return result


def install_files(root, files, baseline, validate):
    require(set(files) == set(baseline) == {NATIVE + name for name in OUTPUTS},
            "publication output roster differs")
    require(callable(validate), "transactional publication validator required")
    root = Path(root)
    require(root.resolve(strict=True) == root and root.is_dir(), "canonical repository root required")
    crate = root / CRATE
    require(crate.resolve(strict=True) == crate and crate.is_dir(), "canonical existing crate required")
    parent = root / NATIVE
    staged, staged_states, installed, created_parent, succeeded = {}, {}, {}, None, False
    primary_error, cleanup_notes = None, []

    def observe(name):
        path = root / name
        if not path.exists() and not path.is_symlink():
            return None, None
        state = file_state(path.lstat())
        raw = previous_files(root, [name])[name]
        require(file_state(path.lstat()) == state, "publication changed during ownership capture")
        return raw, state

    def discard_temporary(path, raw, owner):
        try:
            if not path.exists() and not path.is_symlink():
                return
            require(owner is not None, "temporary publication owner was not captured")
            require(file_state(path.lstat()) == owner and read_file(path) == raw
                    and file_state(path.lstat()) == owner, "temporary publication ownership changed")
            path.unlink()
        except BaseException as cleanup_error:
            cleanup_notes.append("temporary cleanup refused for " + str(path) + ": " + repr(cleanup_error))

    try:
        baseline_states = {name: observe(name) for name in files}
        require({name: value[0] for name, value in baseline_states.items()} == baseline,
                "publication changed before installation")
        if not parent.exists() and not parent.is_symlink():
            parent.mkdir(mode=0o755)
            parent.chmod(0o755)
            observed = parent.lstat()
            created_parent = (observed.st_dev, observed.st_ino)
        require(parent.resolve(strict=True) == parent and parent.is_dir(),
                "noncanonical publication parent")
        for name, raw in files.items():
            path = root / name
            require(path.parent == parent, "publication leaves its declared native directory")
            descriptor, temporary = tempfile.mkstemp(prefix=".oracle-id-", dir=parent)
            staged[name] = Path(temporary)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
                prepared_state = file_state(os.fstat(stream.fileno()))
            require(read_file(staged[name]) == raw and file_state(staged[name].lstat()) == prepared_state,
                    "staged publication ownership changed")
            staged_states[name] = prepared_state
        require({name: observe(name) for name in files} == baseline_states,
                "publication changed while staging")
        for name in files:
            require(observe(name) == baseline_states[name],
                    "publication changed during installation")
            require(read_file(staged[name]) == files[name]
                    and file_state(staged[name].lstat()) == staged_states[name],
                    "staged publication ownership changed")
            os.replace(staged[name], root / name)
            installed[name] = None
            observed = observe(name)
            require(observed[0] == files[name] and observed[1][:-1] == staged_states[name][:-1],
                    "installed publication ownership differs")
            installed[name] = observed
        require(all(observe(name) == state for name, state in installed.items()),
                "installed publication readback differs")
        require(validate() is True, "complete transactional publication validation refused")
        require(all(observe(name) == state for name, state in installed.items()),
                "publication changed during complete validation")
        succeeded = True
    except BaseException as error:
        primary_error = error
        conflicts = []
        for name in reversed(installed):
            path = root / name
            try:
                if installed[name] is None or observe(name) != installed[name]:
                    conflicts.append(name)
                    continue
                if baseline[name] is None:
                    path.unlink()
                else:
                    descriptor, temporary = tempfile.mkstemp(
                        prefix=".oracle-id-rollback-", dir=parent)
                    temporary = Path(temporary)
                    temporary_state = None
                    try:
                        with os.fdopen(descriptor, "wb") as stream:
                            stream.write(baseline[name]); stream.flush()
                            os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
                            prepared_state = file_state(os.fstat(stream.fileno()))
                        require(read_file(temporary) == baseline[name]
                                and file_state(temporary.lstat()) == prepared_state,
                                "rollback temporary publication ownership changed")
                        temporary_state = prepared_state
                        if observe(name) != installed[name]:
                            conflicts.append(name)
                            continue
                        require(read_file(temporary) == baseline[name]
                                and file_state(temporary.lstat()) == temporary_state,
                                "rollback temporary publication ownership changed")
                        os.replace(temporary, path)
                        restored = observe(name)
                        require(restored[0] == baseline[name] and restored[1][:-1] == temporary_state[:-1],
                                "restored publication ownership differs")
                    finally:
                        discard_temporary(temporary, baseline[name], temporary_state)
            except BaseException as rollback_error:
                error.add_note("Oracle id rollback refused for " + name + ": " + repr(rollback_error))
        if conflicts:
            error.add_note("refusing rollback over concurrent publication change: " + ", ".join(conflicts))
        raise
    finally:
        for name, path in staged.items():
            discard_temporary(path, files[name], staged_states.get(name))
        try:
            if not succeeded and created_parent is not None and parent.exists() and not parent.is_symlink():
                observed = parent.lstat()
                if ((observed.st_dev, observed.st_ino) == created_parent and parent.is_dir()
                        and not any(parent.iterdir())):
                    parent.rmdir()
        except BaseException as cleanup_error:
            cleanup_notes.append("publication directory cleanup refused: " + repr(cleanup_error))
        if cleanup_notes:
            if primary_error is None:
                raise ValueError("publication temporary cleanup refused: " + "; ".join(cleanup_notes))
            for note in cleanup_notes:
                primary_error.add_note(note)


def toolchain_identity():
    root = Path(os.environ["HIA_TOOLCHAIN_ROOT"]).absolute()
    require(root.resolve(strict=True) == root, "canonical pinned toolchain root required")
    head = subprocess.check_output(["git", "--no-replace-objects", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "--no-replace-objects", "-C", str(root), "status", "--porcelain=v1", "--untracked-files=no"])
    require(head == TOOLCHAIN and not dirty, "clean pinned f33d toolchain required")
    return {"path": str(root), "commit": head, "tracked_clean": True}


def build(output, compiler=None, *, install=False):
    out = Path(output).absolute()
    require(out.resolve() == out and not out.exists() and not out.is_symlink()
            and not out.is_relative_to(ROOT), "fresh canonical external publication output required")
    out.mkdir(parents=True)
    result = {"schema": "trnm.oracle-id-consumer.publication.v1", "status": "FAIL",
              "profile": "selfhost", "installed": False, "ordinary_oracle_selected": False,
              "whole_oracle_qualified": False, "production_activation": False}
    try:
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "native Linux x86_64 producer required")
        require(native.ROOT == ROOT, "callable producer belongs to another checkout")
        preflight = subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT,
                                   capture_output=True, timeout=120)
        for label in ("stdout", "stderr"):
            (out / ("preflight." + label + ".raw")).write_bytes(getattr(preflight, label))
        result["preflight"] = {"returncode": preflight.returncode}
        require(preflight.returncode == 0, "project preflight refused")
        names = source_names(); sources = capture(ROOT, names); modes = source_modes(ROOT, names)
        result.update(source_before=sources, source_modes_before=modes)
        compiler = Path(compiler or os.environ["HIA_NATIVE_COMPILER"]).absolute()
        compiler_raw = read_file(compiler)
        require(identity(compiler_raw) == COMPILER, "sealed native compiler identity differs")
        toolchain = toolchain_identity()
        result.update(compiler={"path": str(compiler), **COMPILER}, toolchain=toolchain)
        baseline = previous_files(ROOT, (NATIVE + name for name in OUTPUTS))
        built = native.build(out / "native", compiler=compiler, root=ROOT)
        require(built["status"] == "PASS_STATIC_BUILD" and built["original_declarations_sha256"] == native.ORIGINAL_DECLARATIONS
                and built["ordinary_oracle_selected"] is False, "retained callable emission differs")
        require(built["source_map"] == {name: sources[name] for name in native.ROSTER}, "callable source interval differs")
        archive = read_file(out / "native" / native.ARCHIVE)
        result["native"] = inspect_archive(archive)
        files = {NATIVE + MANIFEST: manifest_bytes(sources, archive), NATIVE + HEX: archive.hex().encode()}
        publication = out / "publication"; publication.mkdir()
        for name, raw in files.items():
            path = publication / Path(name).name; path.write_bytes(raw); path.chmod(0o644)
            require(read_file(path) == raw, "generated publication readback differs")
        result["original_builder_receipt"] = {"path": "native/result.json", **identity(read_file(out / "native/result.json"))}
        require(read_file(compiler) == compiler_raw and toolchain_identity() == toolchain, "compiler/toolchain interval changed")
        result.update(source_after=capture(ROOT, names), source_modes_after=source_modes(ROOT, names))
        require(result["source_after"] == sources and result["source_modes_after"] == modes, "source interval changed during emission")
        if install:
            def validate_installed():
                observed = verify_existing()
                require(observed["sources"] == sources and observed["source_modes"] == modes,
                        "installed source binding or modes differ")
                return True
            install_files(ROOT, files, baseline, validate_installed)
            result["installed"] = True
        result.update(status="EMITTED_AND_VALIDATED_ORACLE_ID_ARCHIVE", outputs={name: identity(raw) for name, raw in files.items()})
        return result
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        (out / "result.json").write_bytes(encoded(result))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    result = build(args.output, args.compiler, install=args.install)
    print(json.dumps({"status": result["status"], "installed": result["installed"], "output": str(args.output)}))


if __name__ == "__main__":
    main()
