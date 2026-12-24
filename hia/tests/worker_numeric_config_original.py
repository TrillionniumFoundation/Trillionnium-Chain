"""Compile eight byte-exact actual Worker declarations for the numeric v2 oracle.

This is a declaration-level functional oracle, not a complete Worker execution.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[2]
MAIN = Path("trillionnium/crates/trnm-worker-agent/src/main.rs")
HARNESS = Path("hia/tests/rust_worker_numeric_config_reference.rs")
ADMITTED_MAIN_SHA256 = {
    "285748d9e78721ce93c5111d8419dd37c6d7b894fe3c1aa64eb22f637de27ea9",
    "921e3c287ee0a18a49e3c4e3e9864b122f8931dd5a63557294d637a24a83819f",
}
FUNCTIONS = {
    "is_invisible_filler": "a0be86cb3b37b4bfbbf2eafc691482b5940fd01bece9eaff09c13d08882f3642",
    "is_receipt_quote_wrapper": "ec83bbccf50ef7b6595ad1e9e3acaa19fa3cf1ab42df6302f6a9bde6d00919a0",
    "normalize_config_numeric_value": "f7bff52314925f7bcbc6c4386cf57dc36c51a7fd46b3239ed24f63ee92991ae8",
    "parse_u32_with_min": "65b5acf0f26113b44051b39bd45c4738ca07c24a04f33f8bc91df3e01b73cf5c",
    "parse_u64_with_min": "b1b919ca3374a890b234adc2350cf4cbfe94113572cbead053f8ef7cadcf3f93",
    "resolve_u32": "9b708f4ff9ac5d6055ee9fb4cc4ec4c0baecf38c2a5db4a25d2d1c4181d6de2a",
    "resolve_u64": "5a7e7798904f15ad15195d8475f301691aa2a1a7c8c4ab115bc05387a1300cbb",
    "trim_config_numeric_value": "6f9769664e38d421cc67ac85bcbdc7e1b35564acd626ca0ee2f7289a8dd33cb8"
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def canonical_declarations(raw):
    """Normalize only the two explicit retained declaration names, never bodies."""
    result = {}
    selected = b"fn resolve_u32_original(" in raw or b"fn resolve_u64_original(" in raw
    for name, expected in FUNCTIONS.items():
        retained = selected and name in ("resolve_u32", "resolve_u64")
        active_name = name + "_original" if retained else name
        marker = ("fn " + active_name + "(").encode()
        require(raw.count(marker) == 1, "Actual numeric declaration absent or duplicated: " + name)
        if retained:
            require(raw.count(("fn " + name + "(").encode()) == 1,
                    "Actual numeric dispatch absent or duplicated: " + name)
        start = raw.index(marker)
        result[name] = raw[start:raw.index(b"\n}", start) + 2]
        if retained:
            result[name] = result[name].replace(marker, ("fn " + name + "(").encode(), 1)
        require(identity(result[name])["sha256"] == expected,
                "Actual original numeric declaration differs: " + name)
    return result


def declarations(raw):
    result = canonical_declarations(raw)
    if identity(raw)["sha256"] not in ADMITTED_MAIN_SHA256:
        from hia.tests.worker_numeric_config_main_original import recover_clock_worker_main
        try:
            recovered = recover_clock_worker_main(raw)
        except ValueError as error:
            raise ValueError("Complete current Worker main differs from its exact numeric projection") from error
        require(identity(recovered)["sha256"] ==
                "921e3c287ee0a18a49e3c4e3e9864b122f8931dd5a63557294d637a24a83819f",
                "Complete current Worker main differs from the frozen clock predecessor")
    return result


CALLER = "resolve_tx_retry_policy_from_sources"
CALLER_SHA256 = "d12b6af6e86ec25cd34c4aa72734ed09c3162fa7051f917dc1181bad8e3f6575"
CALLER_TEST = "trillionnium/crates/trnm-worker-agent/src/tests_numeric_config.rs"


def caller_declaration(raw, retained=False):
    name = CALLER + ("_original" if retained else "")
    marker = ("pub(crate) fn " + name + "(").encode()
    require(raw.count(marker) == 1, "Actual numeric policy caller absent or duplicated")
    start = raw.index(marker)
    value = raw[start:raw.index(b"\n}", start) + 2]
    if retained:
        require(not re.search(rb"\bresolve_u(?:32|64)\(", value),
                "Original numeric policy caller reaches a selected resolver")
        value = value.replace(marker, ("pub(crate) fn " + CALLER + "(").encode(), 1)
        for sibling in (b"resolve_u32", b"resolve_u64"):
            value = re.sub(rb"\b" + sibling + rb"_original(?=\()", sibling, value)
    require(identity(value)["sha256"] == CALLER_SHA256,
            "Actual original numeric policy caller differs")
    return value


def caller_binding(root):
    root = Path(root)
    active = caller_declaration(ordinary_file(root / MAIN))
    retained = ordinary_file(root / CALLER_TEST)
    require(caller_declaration(retained, True) == active,
            "Retained numeric policy caller differs from its actual original")
    return {"declaration_sha256": CALLER_SHA256, "test_source": identity(retained),
            "only_explicit_identifier_renames": True}


def ordinary_file(path):
    path = Path(path)
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(p.is_symlink() for p in (path, *path.parents)),
            "Original numeric input is missing or aliased")
    return path.read_bytes()


def binding(root=ROOT):
    raw = ordinary_file(Path(root) / MAIN)
    declarations(raw)
    result = {"active_file": identity(raw), "declarations": dict(FUNCTIONS),
            "guard": identity(ordinary_file(Path(__file__))),
            "scope": "eight exact actual Worker declarations; no complete Worker execution claimed"}
    if b"fn resolve_u32_original(" in raw:
        from hia.tests import worker_numeric_config_main_original as inverse
        result["numeric_inverse"] = inverse.binding()
        result["actual_transaction_policy_caller"] = caller_binding(root)
    return result


def extra_sources(root):
    if b"fn resolve_u32_original(" not in ordinary_file(Path(root) / MAIN):
        return {}
    return {name: identity(ordinary_file(Path(root) / name)) for name in (
        "hia/tests/worker_numeric_config_main_original.py", CALLER_TEST)}


def fixture_bytes(cases):
    chunks = [b"WNCREF02", struct.pack("<Q", len(cases))]
    for case in cases:
        width, cli, text = case["width"], case["cli"], case["text"]
        default, minimum = case["default"], case["minimum"]
        require(width in (32, 64), "Unknown original fixture width")
        cap = (1 << width) - 1
        numbers = [default, minimum] + ([] if cli is None else [cli])
        require(all(type(value) is int and 0 <= value <= cap for value in numbers),
                "Original fixture is outside its genuine typed domain")
        require(text is None or isinstance(text, str), "Original environment is not optional UTF-8")
        raw = b"" if text is None else text.encode("utf-8")
        chunks.append(struct.pack("<BBBBQQQQ", width, cli is not None, text is not None, 0,
                                  default, minimum, 0 if cli is None else cli, len(raw)))
        chunks.append(raw)
    return b"".join(chunks)


class OriginalNumericReference:
    def __init__(self, evidence, root=ROOT):
        self.root = Path(root)
        self.evidence = Path(evidence)
        self.evidence.mkdir(parents=True, exist_ok=False)
        self.commands = []
        main = ordinary_file(self.root / MAIN)
        functions = declarations(main)
        harness = ordinary_file(self.root / HARNESS)
        self.before = {MAIN.as_posix(): identity(main), HARNESS.as_posix(): identity(harness),
                       "hia/tests/worker_numeric_config_original.py": identity(ordinary_file(Path(__file__)))}
        self.before.update(extra_sources(self.root))
        manifest_names = ("trillionnium/Cargo.toml", "trillionnium/crates/trnm-worker-agent/Cargo.toml")
        manifests = [ordinary_file(self.root / name) for name in manifest_names]
        self.before.update({name: identity(raw) for name, raw in zip(manifest_names, manifests)})
        workspace, package = [tomllib.loads(raw.decode()) for raw in manifests]
        edition = package["package"]["edition"]
        if isinstance(edition, dict):
            require(edition == {"workspace": True}, "Worker edition inheritance differs")
            edition = workspace["workspace"]["package"]["edition"]
        require(isinstance(edition, str), "Worker edition is not an explicit manifest value")
        save(self.evidence / "source-before.json", self.before)
        save(self.evidence / "original-binding.json", binding(self.root))
        self.env = {key: value for key, value in os.environ.items()
                    if not (key.startswith("TRNM_") and key.endswith("_PROFILE"))
                    and key not in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "LD_PRELOAD", "LD_AUDIT")}
        rustc = self.env.get("RUSTC", "rustc")
        version = self.run("pinned-rustc", [rustc, "--version"], 15)
        pin = tomllib.loads((self.root / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
        require(version.decode().split()[:2] == ["rustc", pin], "The numeric oracle requires project-pinned Rust")
        self.source = self.evidence / "actual-worker-numeric-reference.rs"
        self.binary = self.evidence / "actual-worker-numeric-reference"
        self.source.write_bytes(b"\n\n".join(functions.values()) + b"\n\n" + harness)
        self.run("compile-actual-declarations", [rustc, "--edition=" + edition, "-C", "opt-level=0", "-C", "debuginfo=0",
                  str(self.source), "-o", str(self.binary)], 120)
        self.binary_identity = identity(self.binary.read_bytes())
        save(self.evidence / "reference-artifacts.json", {
            "source": identity(self.source.read_bytes()), "binary": self.binary_identity,
            "genuine_actual_declarations": dict(FUNCTIONS), "native_linked": False,
            "complete_worker_execution_claimed": False})

    def run(self, name, argv, timeout, request=None):
        folder = self.evidence / (str(len(self.commands)).zfill(3) + "-" + name)
        folder.mkdir()
        row = {"name": name, "argv": list(map(str, argv)), "cwd": str(self.root),
               "exit_code": None, "timed_out": False, "timeout_seconds": timeout}
        save(folder / "command.json", row)
        if request is not None:
            (folder / "stdin.raw").write_bytes(request)
        with ((folder / "stdin.raw").open("rb") if request is not None else open(os.devnull, "rb")) as inp, \
                (folder / "stdout.raw").open("xb") as out, (folder / "stderr.raw").open("xb") as err:
            child = subprocess.Popen(row["argv"], cwd=self.root, env=self.env, stdin=inp,
                                     stdout=out, stderr=err, start_new_session=True)
            row["pid"] = child.pid
            save(folder / "command.json", row)
            try:
                row["exit_code"] = child.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                row["timed_out"] = True
                os.killpg(child.pid, signal.SIGKILL)
                row["exit_code"] = child.wait()
        stdout = (folder / "stdout.raw").read_bytes()
        row.update(stdout=identity(stdout), stderr=identity((folder / "stderr.raw").read_bytes()))
        self.commands.append(row)
        save(folder / "command.json", row)
        save(self.evidence / "commands.json", self.commands)
        require(row["exit_code"] == 0 and not row["timed_out"], "Actual numeric oracle command failed: " + str(folder))
        return stdout

    def observe(self, cases, label):
        require(identity(self.binary.read_bytes()) == self.binary_identity, "Actual original oracle executable changed")
        request = fixture_bytes(cases)
        output = self.run("observe-" + label, [str(self.binary)], 120, request)
        require(output[:8] == b"WNCOUT02" and len(output) == 16 + len(cases) * 8
                and struct.unpack_from("<Q", output, 8)[0] == len(cases),
                "Actual original numeric observation extent differs")
        values = list(struct.unpack_from("<" + "Q" * len(cases), output, 16))
        require(identity(self.binary.read_bytes()) == self.binary_identity, "Actual original executable changed during observations")
        self.unchanged()
        save(self.evidence / (label + "-result.json"), {
            "status": "PASS", "actual_original_cases": len(cases), "request": identity(request),
            "observations": identity(output), "values": values, "binary": self.binary_identity,
            "source_unchanged": True, "genuine_actual_declarations": dict(FUNCTIONS),
            "native_linked": False, "complete_worker_execution_claimed": False})
        return values

    def unchanged(self):
        after = {name: identity(ordinary_file(self.root / name)) for name in self.before}
        save(self.evidence / "source-after.json", after)
        require(after == self.before, "Actual original numeric source changed")
