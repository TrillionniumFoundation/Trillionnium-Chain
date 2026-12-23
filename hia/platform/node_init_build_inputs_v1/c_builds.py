"""Read-only verification of the eight retained C-producing build stages."""
from __future__ import annotations
import json
import os
from pathlib import Path
import re

SCHEMA = "trnm.node-init.c-build-witnesses.v1"
ROLES = (("ordinary-build", "ordinary"), ("unit-build", "unit"),
         ("integration-build", "integration"), ("strict-clippy", "clippy"))
LABELS = tuple(mode + "-" + action for mode in ("default", "selected")
               for action, _ in ROLES)


def error_record(error):
    return {"type": type(error).__name__, "message": str(error)}


class Readback:
    """Keep first-read identities, exact captures and an explicit final read."""
    def __init__(self, policy, capture_root):
        self.policy = policy
        self.capture_root = Path(capture_root)
        policy.require(self.capture_root.is_absolute()
                       and self.capture_root.parent.resolve() == self.capture_root.parent
                       and self.capture_root.parent.is_dir()
                       and not self.capture_root.exists()
                       and not self.capture_root.is_symlink(), "C captures must be new and canonical")
        self.capture_root.mkdir(mode=0o700)
        self.inputs = {}
        self.captures = {}

    def read(self, path, capture=None):
        path = Path(path)
        raw = self.policy.regular_bytes(path)
        pin = self.policy.identity(raw)
        key = str(path)
        self.policy.require(key not in self.inputs or self.inputs[key] == pin,
                            "C input changed between reads: " + key)
        self.inputs.setdefault(key, pin)
        if capture is not None:
            target = self.capture_root / capture
            self.policy.require(not Path(capture).is_absolute()
                                and ".." not in Path(capture).parts, "C capture name escapes")
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                self.policy.require(self.policy.identity(self.policy.regular_bytes(target)) == pin,
                                    "C capture identity differs")
            else:
                with target.open("xb") as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
            self.captures[str(target)] = pin
        return raw, {"path": key, **pin}

    def finish(self):
        failures = []
        for role, rows in (("input", self.inputs), ("capture", self.captures)):
            for name, pin in sorted(rows.items()):
                try:
                    self.policy.require(
                        self.policy.identity(self.policy.regular_bytes(Path(name))) == pin,
                        "C " + role + " changed before final readback: " + name)
                except BaseException as error:
                    failures.append({"role": role, "path": name, **error_record(error)})
        return {"inputs_unchanged": not any(x["role"] == "input" for x in failures),
                "captures_unchanged": not any(x["role"] == "capture" for x in failures),
                "errors": failures}


def collect(policy, root, native_output, native_report, capture_root):
    """Observe all eight labels without executing or changing any build."""
    root, native_output = Path(root), Path(native_output)
    policy.require(root.is_absolute() and root.resolve() == root, "C source root is not canonical")
    policy.require(native_output.is_absolute() and native_output.resolve() == native_output,
                   "C native output is not canonical")
    policy.require(not Path(capture_root).is_relative_to(root)
                   and not Path(capture_root).is_relative_to(native_output),
                   "C captures must be outside source and native inputs")
    audit = Readback(policy, capture_root)
    result = {"schema": SCHEMA, "expected_builds": 8, "observed_qualified_builds": 0,
              "all_eight_c_qualified": False, "builds": [],
              "general_sqlite_bounded_api_qualified": False,
              "native_commands_executed_by_this_check": 0}
    owner_error = None
    try:
        raw, owner_pin = audit.read(root / policy.BUILD, "source/build.rs")
        policy.require({k: owner_pin[k] for k in ("bytes", "sha256")} == policy.BUILD_PIN,
                       "C build owner is not the reviewed source")
        source = raw.decode("utf-8")
        def constant(name):
            values = re.findall(r"const\s+" + re.escape(name)
                                + r'\s*:\s*&str\s*=\s*"([^"]+)"\s*;', source)
            policy.require(len(values) == 1, "C build constant differs: " + name)
            return values[0]
        fence, amalgamation = constant("BUILD_FENCE"), constant("AMALGAMATION_SHA256")
        result["build_owner"] = owner_pin
    except BaseException as error:
        owner_error = error
        result["build_owner_error"] = error_record(error)

    commands = native_report.get("commands", []) if isinstance(native_report, dict) else []
    if not isinstance(commands, list):
        result["command_roster_error"] = "Original commands is not a list"
        commands = []

    def succeeded(record):
        policy.require(type(record.get("returncode")) is int and record["returncode"] == 0
                       and record.get("timed_out") is False
                       and record.get("launch_error") is None, "Original command did not succeed")

    def command_stdout(record, capture):
        receipt = record["stdout"]
        path = Path(receipt["path"])
        policy.require(path.is_absolute() and path.is_relative_to(native_output),
                       "Original command stream leaves its native output")
        raw, pin = audit.read(path, capture)
        policy.require({k: pin[k] for k in ("bytes", "sha256")}
                       == {k: receipt[k] for k in ("bytes", "sha256")},
                       "Original command stream changed")
        return raw, pin

    for mode in ("default", "selected"):
        for action, role in ROLES:
            label = mode + "-" + action
            matches = [row for row in commands
                       if isinstance(row, dict) and row.get("label") == label]
            item = {"label": label, "status": "NOT_REACHED", "c_qualified": False}
            try:
                policy.require(matches, "Original C-producing build was not reached")
                item["status"] = "FAIL"
                policy.require(len(matches) == 1, "Original C-producing command is duplicated")
                if owner_error is not None:
                    raise owner_error
                record = matches[0]
                succeeded(record)
                metadata_records = [row for row in commands if isinstance(row, dict)
                                    and row.get("label") == mode + "-metadata"]
                policy.require(len(metadata_records) == 1, "Original metadata command missing or duplicated")
                succeeded(metadata_records[0])
                original_metadata_raw, original_metadata_pin = command_stdout(
                    metadata_records[0], "metadata/" + mode + "/command-stdout.raw")
                metadata_raw, metadata_pin = audit.read(
                    native_output / mode / "cargo-metadata.json",
                    "metadata/" + mode + "/cargo-metadata.json")
                metadata = policy.strict_json(metadata_raw)
                original_metadata = policy.strict_json(original_metadata_raw)
                canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                policy.require(canonical(metadata) == canonical(original_metadata),
                               "Derived metadata differs from original command JSON")
                item["metadata"] = metadata_pin
                item["metadata_command_stdout"] = original_metadata_pin
                boundary = [p["id"] for p in metadata["packages"]
                            if p.get("name") == "trnm-sqlite-io-boundary"]
                policy.require(len(boundary) == 1, "Boundary package is absent or duplicated")
                stdout_raw, stdout_pin = command_stdout(record, label + "/cargo-stdout.raw")
                item["actual_stdout"] = stdout_pin
                events = [policy.strict_json(line) for line in stdout_raw.splitlines() if line.strip()]
                bindings = [row for row in events
                            if row.get("reason") == "build-script-executed"
                            and row.get("package_id") == boundary[0]]
                policy.require(len(bindings) == 1, "Expected one actual boundary build event")
                event = bindings[0]
                item["cargo_event"] = event
                out_dir = Path(event["out_dir"])
                target = native_output / "targets" / mode / role
                policy.require(out_dir.is_absolute() and out_dir.resolve() == out_dir
                               and out_dir.is_relative_to(target),
                               "Actual C build output leaves the original dedicated target")
                output_raw, output_pin = audit.read(
                    out_dir.parent / "output", label + "/build-script-output.raw")
                item["actual_output"] = output_pin
                lines = output_raw.decode("utf-8").splitlines()
                required = ("cargo:rustc-cfg=trnm_sqlite_layout_witness",
                            "cargo:rustc-env=TRNM_SQLITE3_BUILD_FENCE=" + fence,
                            "cargo:rustc-env=TRNM_SQLITE3_AMALGAMATION_SHA256=" + amalgamation)
                item["required_markers"] = list(required)
                policy.require(all(lines.count(line) == 1 for line in required),
                               "Actual C qualified markers missing or duplicated")
                policy.require("trnm_sqlite_layout_witness" in event.get("cfgs", []),
                               "Actual Cargo event lacks C witness cfg")
                policy.require("static=trnm_sqlite_layout_witness" in event.get("linked_libs", [])
                               and any(path.removeprefix("native=") == str(out_dir)
                                       for path in event.get("linked_paths", [])),
                               "Actual Cargo event does not link the C witness archive")
                policy.require(not any("TRNM_SQLITE3_UNQUALIFIED_REASON" in line
                                       or "SQLite I/O boundary UNQUALIFIED" in line for line in lines),
                               "Original optional C witness was unqualified")
                archive_raw, archive_pin = audit.read(
                    out_dir / "libtrnm_sqlite_layout_witness.a",
                    label + "/libtrnm_sqlite_layout_witness.a")
                item["actual_archive"] = archive_pin
                policy.require(archive_raw.startswith(b"!<arch>\n") and len(archive_raw) > 8,
                               "Actual C archive is not a normal ar archive")
                item.update(status="PASS", c_qualified=True)
            except BaseException as error:
                item["error"] = error_record(error)
            result["builds"].append(item)
    final = audit.finish()
    result.update(input_files=audit.inputs, capture_files=audit.captures, final_readback=final,
                  observed_qualified_builds=sum(row["c_qualified"] for row in result["builds"]))
    result["all_eight_c_qualified"] = (
        tuple(row["label"] for row in result["builds"]) == LABELS
        and all(row["c_qualified"] for row in result["builds"])
        and final["inputs_unchanged"] and final["captures_unchanged"])
    result["status"] = "PASS" if result["all_eight_c_qualified"] else "FAIL"
    return result
