"""Fresh HIA native observations against unchanged original persisted-Ack bodies.

Only ordinary valid values and private buffer admission are exercised. Historical
loader mutations and unqualified original panic behavior are outside this suite.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
OWN = "hia/platform/worker_persisted_ack_values_v2"
MAIN = ROOT / "trillionnium/crates/trnm-worker-agent/src/main.rs"
MAIN_SHA = "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d"
RUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"
FUNCTIONS = (
    "is_receipt_quote_wrapper", "is_receipt_bracket_wrapper", "is_invisible_filler",
    "normalize_candidate_tx_hash", "parse_tx_hash", "normalize_persisted_tx_hash",
    "persisted_ack_hashes_for_task",
)
FILL = b"\xa7"
U64 = (1 << 64) - 1
SCALARS = 2440
BAD, SHORT, WORKSPACE = 0xffffffff, 0xfffffffe, 0xfffffffb


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def source_inputs():
    paths = [
        MAIN, ROOT / OWN / "build.py", ROOT / OWN / "reference.rs", ROOT / OWN / "README.md",
        Path(__file__), ROOT / "hia/tools/generate_worker_persisted_ack_values_v2.py",
        ROOT / "hia/tools/toolchain.py", ROOT / "hia/components.json",
        ROOT / "hia/src/worker_agent/persisted_ack_normalize_v2.hepta",
        ROOT / "hia/src/worker_agent/persisted_ack_select_v2.hepta",
        ROOT / "hia/src/worker_agent/persisted_ack_measure_v2.hepta",
        ROOT / "hia/src/worker_agent/journal_ack_record_decode.hepta",
        ROOT / "hia/src/worker_agent/adapter_tx_receipt.hepta",
        ROOT / "hia/src/worker_agent/persisted_ack_span.hepta",
        ROOT / "hia/src/codec/json_primitives.hepta",
        ROOT / "hia/src/crypto/sha256_stream.hepta",
    ]
    return {p.relative_to(ROOT).as_posix(): identity(p) for p in paths}


def original_source():
    from hia.tests.worker_retry_main_original import read_original_main
    raw = read_original_main(MAIN)
    if sha(raw) != MAIN_SHA:
        raise AssertionError("Exact original worker main source changed")
    driver = (ROOT / OWN / "reference.rs").read_bytes()
    functions = {}
    for name in FUNCTIONS:
        matches = re.findall(rb"(?ms)^(?:pub\(crate\) )?fn " + name.encode() + rb"\(.*?^\}\n", raw)
        marker = b"// ORIGINAL_" + name.upper().encode()
        if len(matches) != 1 or driver.count(marker) != 1:
            raise AssertionError("Ambiguous original declaration: " + name)
        functions[name] = matches[0]
        driver = driver.replace(marker, matches[0])
    return driver, functions


def compile_original(directory):
    from hia.tests.worker_retry_main_original import original_main_binding
    main_binding = original_main_binding(ROOT)
    driver, functions = original_source()
    path = directory / "original.rs"
    path.write_bytes(driver)
    rustc = Path(os.environ["TRNM_HIA_RUSTC"])
    if not rustc.is_absolute() or any(p.is_symlink() for p in (rustc, *rustc.parents)):
        raise AssertionError("Use the real pinned Rust compiler")
    before = identity(rustc)
    version = subprocess.check_output([str(rustc), "-Vv"], timeout=15)
    if (not version.startswith(b"rustc 1.95.0 ")
            or ("commit-hash: " + RUST_COMMIT + "\n").encode() not in version
            or b"host: x86_64-unknown-linux-gnu\n" not in version):
        raise AssertionError("Pinned Rust standard library compiler required")
    (directory / "original-rustc-version.raw").write_bytes(version)
    output = directory / "original.elf"
    argv = [str(rustc), "--edition=2021", "-O", "-Dwarnings", str(path), "-o", str(output)]
    p = subprocess.run(argv, capture_output=True, timeout=60)
    (directory / "original-build.stdout.raw").write_bytes(p.stdout)
    (directory / "original-build.stderr.raw").write_bytes(p.stderr)
    if p.returncode or p.stdout or p.stderr or identity(rustc) != before:
        raise AssertionError("Unchanged original observer build failed: " + p.stderr.decode(errors="replace"))
    if original_source() != (driver, functions) or original_main_binding(ROOT) != main_binding:
        raise AssertionError("Original source changed during build")
    save(directory / "original-build.json", {
        "argv": argv, "exit_code": p.returncode, "compiler": before, "artifact": identity(output),
        "original_main_binding": main_binding, "main_sha256": MAIN_SHA,
        "functions": {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in functions.items()},
        "original_functions_unchanged": True, "preceding_read_boundary": "typed fixture",
        "whole_original_journal_recompiled": False, "panic_equivalence_claimed": False,
    })
    return {"path": str(output), "identity": identity(output)}


def option(value):
    if value is None:
        return b"\0" + struct.pack("<Q", 0)
    raw = value.encode("utf-8")
    return b"\1" + struct.pack("<Q", len(raw)) + raw


def options(raw, expected, fields=1):
    if len(raw) < 8 or struct.unpack_from("<Q", raw)[0] != expected:
        raise AssertionError("Original response count differs")
    at = 8
    values = []
    for _ in range(expected * fields):
        tag = raw[at]
        size = struct.unpack_from("<Q", raw, at + 1)[0]
        at += 9
        text = raw[at:at + size]
        at += size
        if len(text) != size or tag not in (0, 1) or not tag and size:
            raise AssertionError("Original observer option framing differs")
        values.append(text.decode("utf-8") if tag else None)
    if at != len(raw):
        raise AssertionError("Original observer returned trailing bytes")
    return values


def observe_original(request, directory, mode, data, source=None):
    row = request["original"]
    if identity(row["path"]) != row["identity"]:
        raise AssertionError("Original observer changed")
    argv = [row["path"], mode]
    if source is not None:
        argv.append(str(source))
    p = subprocess.run(argv, input=data, capture_output=True, timeout=240)
    (directory / "original-stdin.raw").write_bytes(data)
    (directory / "original-stdout.raw").write_bytes(p.stdout)
    (directory / "original-stderr.raw").write_bytes(p.stderr)
    save(directory / "original-command.json", {
        "argv": argv, "exit_code": p.returncode, "stdin_sha256": sha(data),
        "stdout_sha256": sha(p.stdout), "stderr_sha256": sha(p.stderr),
    })
    if p.returncode or p.stderr:
        raise AssertionError("Original ordinary-value observer failed")
    return p.stdout


def libraries(request):
    import fcntl
    result = {}
    for role, row in request["libraries"].items():
        data = Path(row["path"]).read_bytes()
        if {"bytes": len(data), "sha256": sha(data)} != row["identity"]:
            raise AssertionError("Native compiler product changed")
        fd = os.memfd_create("trnm-persisted-hia-ordinary", os.MFD_ALLOW_SEALING)
        try:
            at = 0
            while at < len(data):
                written = os.write(fd, data[at:])
                if written <= 0:
                    raise OSError("short native product capture")
                at += written
            fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
            library = ctypes.CDLL("/proc/self/fd/" + str(fd))
        except BaseException:
            os.close(fd)
            raise
        function = library.f0
        function.argtypes = (ctypes.c_void_p, ctypes.c_uint64) * 3
        function.restype = ctypes.c_uint64
        # Keep descriptor paths distinct until the native-only process exits.
        # Reusing one /proc/self/fd pathname can alias dlopen's path cache.
        result[role] = (library, function, fd)
    return result


def invoke(function, raw, capacity, workspace, *, seed=b"", work_region=None, unchanged=False):
    if len(seed) > capacity:
        raise AssertionError("Observer output seed does not fit")
    source = ctypes.create_string_buffer(max(1, len(raw)) + 17)
    ctypes.memset(source, 0xa7, ctypes.sizeof(source))
    if raw:
        ctypes.memmove(source, raw, len(raw))
    out = ctypes.create_string_buffer(max(1, capacity) + 17)
    work = ctypes.create_string_buffer(max(1, workspace) + 17)
    ctypes.memset(out, 0xa7, ctypes.sizeof(out))
    ctypes.memset(work, 0xa7, ctypes.sizeof(work))
    if seed:
        ctypes.memmove(out, seed, len(seed))
    status = function(source, len(raw), out, capacity, work, workspace)
    if status >> 32:
        raise AssertionError("Ordinary live owned native call failed its ABI")
    if ctypes.string_at(source, len(raw)) != raw:
        raise AssertionError("Native kernel changed borrowed input")
    for buffer, length in ((source, max(1, len(raw))), (out, max(1, capacity)), (work, max(1, workspace))):
        if ctypes.string_at(ctypes.addressof(buffer) + length, 17) != FILL * 17:
            raise AssertionError("Native kernel changed an allocation guard")
    if work_region is not None and workspace > work_region:
        if ctypes.string_at(ctypes.addressof(work) + work_region, workspace - work_region) != FILL * (workspace - work_region):
            raise AssertionError("Native kernel changed unused workspace suffix")
    if unchanged and ctypes.string_at(work, workspace) != FILL * workspace:
        raise AssertionError("Admission failure changed workspace")
    return status, ctypes.string_at(out, capacity)


def descriptor(output, at, source):
    raw = output[at:at + 160]
    if len(raw) != 160:
        raise AssertionError("Incomplete HIA value descriptor")
    tag, offset, size, reserved = struct.unpack_from("<4Q", raw)
    if reserved:
        raise AssertionError("Descriptor reserved word changed")
    if tag == 0:
        if raw != b"\0" * 160:
            raise AssertionError("Noncanonical absent descriptor")
        return None
    if tag == 1:
        if offset or not 8 <= size <= 128 or raw[32 + size:] != b"\0" * (128 - size):
            raise AssertionError("Noncanonical normalized descriptor")
        value = raw[32:32 + size]
        if any(byte not in b"0123456789abcdef" for byte in value):
            raise AssertionError("HIA normalized value is not lowercase ASCII hex")
    elif tag == 2:
        if offset > len(source) or size > len(source) - offset or not size or raw[32:] != b"\0" * 128:
            raise AssertionError("Noncanonical full-span descriptor")
        value = source[offset:offset + size]
    else:
        raise AssertionError("Unknown HIA value descriptor tag")
    return value.decode("utf-8")


def normal_values(prefixes):
    values = [
        "", " \t\r\n", "\u200b\u2060\ufeff", "opaque:λ:🙂", "opaque\0inside",
        "ABCDEFGH", "1234567", "ABCD1234", "0xABCD1234", "0XABCDEF12", "a" * 128, "a" * 129,
        "a" * 7, "0x" + "F" * 128, "0x" + "F" * 129, "0x1234567",
        "\u2003\u2060 ABCD1234 \ufeff", "( \u2003ABCD1234\u2003 )",
        "【\t0XABCDEF12\t】", "“ABCD1234”", "；ABCD1234。",
        r'\"ABCD1234\"', r'\" \"', r'\"not a hash\"',
        "TX_HASH=11111111 tx_hash=ABCDEF12", "tx_hash=bad tx_hash=ABCD1234",
        "“tx_hash” ： “0XABCDEF12”", "tx—hash＝ABCD1234",
        "transaction\u2003hash : ABCD1234", "tx_\u200bhash=ABCD1234",
        "receipt tx_hash=ABCD1234 rest transaction_hash=11111111",
        "tx_hash=1234567 tx_hash=ABCDEF12", "tx_hash=0X" + "A" * 128,
    ]
    for prefix in prefixes:
        values.append(prefix + "0XABCDEF12")
        values.append(prefix + "（“ABCDEF12”） trailing")
    wrappers = "\"'“”‘’«»‹›〈〉《》⟨⟩「」『』()[]{}<>（）［］｛｝＜＞【】〔〕〖〗,;.:，；。：" + chr(96)
    for wrap in wrappers:
        values.append(wrap + " ABCD1234 " + wrap)
    for space in ("\t", "\n", "\r", "\x85", "\xa0", "\u1680", "\u2000", "\u2003", "\u2028", "\u2029", "\u202f", "\u205f", "\u3000"):
        values += [space + "ABCD1234" + space, "(" + space + "ABCD1234" + space + ")"]
    return values


def normalize_observe(request, products, directory, values):
    directory.mkdir()
    data = struct.pack("<Q", len(values)) + b"".join(option(value) for value in values)
    expected = options(observe_original(request, directory, "normalize", data), len(values))
    rows = []
    for index, (value, wanted) in enumerate(zip(values, expected, strict=True)):
        raw = value.encode("utf-8")
        needed = SCALARS + 4 * len(raw)
        started = time.monotonic()
        code, output = invoke(products["normalize"][1], raw, 173, needed + 13, work_region=needed)
        actual = descriptor(output, 0, raw)
        if code or actual != wanted or output[160:] != FILL * 13:
            raise AssertionError("HIA normalization differs from unchanged original at case " + str(index))
        rows.append({"input_bytes": len(raw), "input_sha256": sha(raw), "output_tag": struct.unpack_from("<Q", output)[0],
                     "output_bytes": 0 if actual is None else len(actual.encode()), "seconds": time.monotonic() - started})
    save(directory / "observations.json", rows)
    return {"cases": len(rows), "maximum_input_bytes": max(map(lambda row: row["input_bytes"], rows), default=0),
            "zero_differences": True}


def row(task, commit=None, reveal=None, status="accepted", reason=None):
    return {"ts_unix_ms": (1 << 128) - 1, "task_id": task, "status": status,
            "commit_tx_hash": commit, "reveal_tx_hash": reveal, "reason_code": reason, "run_id": "run-雪"}


def typed_view(function, records, directory):
    entries = []
    journal = bytearray()
    oracle = bytearray(b"WJPOR02\0" + struct.pack("<Q", len(records)))
    cache = {}
    for index, record in enumerate(records):
        encoded = json.dumps(record, ensure_ascii=False, separators=(",", ":")).encode()
        if encoded not in cache:
            status, output = invoke(function, encoded, len(encoded) + 1024, len(encoded))
            if status or output[:8] != b"WJACKR01":
                raise AssertionError("Actual full Ack decoder refused ordinary record")
            length = struct.unpack_from("<Q", output, 8)[0]
            if not 256 <= length <= len(encoded) + 1024:
                raise AssertionError("Actual Ack decoder packet extent differs")
            cache[encoded] = output[:length]
        entries.append((index + 1, len(journal), len(encoded), cache[encoded]))
        journal.extend(encoded + b"\n")
        oracle.extend(struct.pack("<Q", record["task_id"]) + option(record["commit_tx_hash"]) + option(record["reveal_tx_hash"]))
    count = len(entries)
    blob = bytearray(160 + 40 * count)
    for index, (physical, offset, raw_length, packet) in enumerate(entries):
        blob.extend(b"\0" * (-len(blob) % 8))
        start = len(blob)
        struct.pack_into("<5Q", blob, 160 + index * 40, physical, offset, raw_length, start, len(packet))
        blob.extend(packet)
    size = len(blob)
    allocation_base = 160 if count == 0 else 160 + 2095 * count + len(journal)
    allocation = (allocation_base + 4095) & ~4095
    header = [int.from_bytes(b"WJTRD01\0", "little"), size, 1, count, len(journal), count, 160, 40,
              160 + 40 * count, 256, 64 << 20, 100000, 1, allocation, 1, len(journal), 0, 0, 0, 0]
    struct.pack_into("<20Q", blob, 0, *header)
    (directory / "journal.raw").write_bytes(journal)
    (directory / "typed-view.raw").write_bytes(blob)
    (directory / "oracle-records.raw").write_bytes(oracle)
    return bytes(blob), {"records": count, "actual_decoder_calls": len(cache),
                         "raw_journal_bytes": len(journal), "typed_view_bytes": len(blob)}


def select_observe(request, products, directory, records, queries):
    directory.mkdir()
    blob, proof = typed_view(products["decode"][1], records, directory)
    data = struct.pack("<Q", len(queries)) + b"".join(struct.pack("<Q", task) for task in queries)
    expected = options(observe_original(request, directory, "select", data, directory / "oracle-records.raw"), len(queries), 2)
    outputs = []
    for index, task in enumerate(queries):
        maximum = max((len(value.encode()) for record in records if record["task_id"] == task
                       for value in (record["commit_tx_hash"], record["reveal_tx_hash"]) if value is not None), default=0)
        needed = SCALARS + 4 * maximum
        seed = struct.pack("<Q", task)
        measured, measurement = invoke(products["measure"][1], blob, 45, 0, seed=seed, unchanged=True)
        if (measured or measurement[:8] != seed or measurement[8:16] != b"WJPAM02\0"
                or struct.unpack_from("<2Q", measurement, 16) != (maximum, needed)
                or measurement[32:] != FILL * 13):
            raise AssertionError("HIA workspace measurement differs from typed fixture sizes")
        allocated = struct.unpack_from("<Q", measurement, 24)[0]
        code, output = invoke(products["select"][1], blob, 349, allocated + 13, seed=seed, work_region=allocated)
        if code or output[:8] != seed or output[8:16] != b"WJPAK02\0" or output[336:] != FILL * 13:
            raise AssertionError("HIA selection call or fixed output envelope differs")
        actual = [descriptor(output, 16, blob), descriptor(output, 176, blob)]
        if actual != expected[index * 2:index * 2 + 2]:
            raise AssertionError("HIA latest matching task slots differ from unchanged original")
        outputs.append({"task": task, "commit": actual[0], "reveal": actual[1]})
    save(directory / "observations.json", outputs)
    return {"queries": len(queries), **proof, "zero_differences": True}, blob


def selection_cases():
    cases = [
        ([], [0, U64]),
        ([row(1, "11111111", None), row(1, None, "22222222", "rejected")], [0, 1]),
        ([row(1, "11111111", "22222222"), row(1, " \u200b ", "", "pending")], [1]),
        ([row(1, "11111111", "22222222"), row(2, "33333333", "44444444"), row(1, "55555555", None)], [1, 2, 3]),
        ([row(U64, "opaque雪", None, "rejected"), row(U64, None, "( ABCD1234 )", "")], [U64, 0]),
        ([row(0, None, None), row(0, "0XABCDEF12", " \t ", "accepted\0"), row(0, None, "abcdef34")], [0, 1 << 63]),
        ([row(1 << 63, r'\" ABcd1234 \"', "tx_hash=ABCDEF12"), row(0, "11111111", None)], [1 << 63, 0, U64]),
    ]
    rng = random.Random(0xacc70002)
    values = [None, "", "\u200b \t", "ABCD1234", "0X1234ABCD", "( \u2003ABCD1234 )",
              "opaque-λ-🙂", "tx_hash=bad tx_hash=ABCDEF12", r'\"opaque hash\"']
    ids = [0, 1, U64, 1 << 63, 1 << 32, 17]
    for _ in range(24):
        records = [row(rng.choice(ids), rng.choice(values), rng.choice(values), rng.choice(["accepted", "rejected", "", "pending"]))
                   for _ in range(rng.randrange(1, 40))]
        cases.append((records, ids))
    return cases


def admission_observe(request, products, directory):
    result, blob = select_observe(request, products, directory / "baseline",
                                  [row(7, "ABCD1234", None), row(7, None, "0XABCDEF12", "rejected")], [7])
    normal = b"( ABCD1234 )"
    checks = 0
    for role, source, minimum, need, seed in (
        ("normalize", normal, 160, SCALARS + 4 * len(normal), b""),
        ("select", blob, 336, SCALARS + 4 * len("0XABCDEF12"), struct.pack("<Q", 7)),
    ):
        for capacity in (0, 1, minimum - 1):
            initial = seed[:capacity]
            status, out = invoke(products[role][1], source, capacity, need, seed=initial, unchanged=True)
            if status != SHORT or out != initial + FILL * (capacity - len(initial)):
                raise AssertionError("Short output was changed")
            checks += 1
        for workspace in (0, 1, SCALARS - 1, need - 1):
            status, out = invoke(products[role][1], source, minimum, workspace, seed=seed, unchanged=True)
            if status != WORKSPACE or out != seed + FILL * (minimum - len(seed)):
                raise AssertionError("Short workspace was changed")
            checks += 1
    for capacity in (0, 1, 31):
        seed = struct.pack("<Q", 7)[:capacity]
        status, output = invoke(products["measure"][1], blob, capacity, 0, seed=seed, unchanged=True)
        if status != SHORT or output != seed + FILL * (capacity - len(seed)):
            raise AssertionError("Short measurement output was changed")
        checks += 1
    return {"capacity_checks": checks, **result}


def native_worker():
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (480, 480))
    request = json.load(sys.stdin)
    directory = Path(request["directory"])
    directory.mkdir()
    products = libraries(request)
    kind = request["kind"]
    if kind == "normal":
        result = normalize_observe(request, products, directory / "normal", normal_values(request["prefixes"]))
    elif kind == "lengths":
        values = ["opaque-" + "z" * 8193, "opaque-" + "z" * 65537,
                  "tx_hash=ABCD1234 " + "z" * request["wide_bytes"]]
        result = normalize_observe(request, products, directory / "lengths", values)
    elif kind == "full-value":
        prefix = "tx_hash=ABCD1234 "
        values = [prefix + "z" * ((64 << 20) - len(prefix))]
        result = normalize_observe(request, products, directory / "full-value", values)
    elif kind == "selection":
        observations = []
        for index, (records, queries) in enumerate(selection_cases()):
            observed, _ = select_observe(request, products, directory / f"{index:03d}", records, queries)
            observations.append(observed)
        save(directory / "selection.json", observations)
        result = {"cases": len(observations), "queries": sum(row["queries"] for row in observations),
                  "actual_decoder_calls": sum(row["actual_decoder_calls"] for row in observations), "zero_differences": True}
    elif kind == "record-limit":
        records = [row(7, "ABCDEF12", None), row(9, "ignored-🙂", "0X1234ABCD", "pending"),
                   row(7, None, "0X1234ABCD", "rejected"), row(U64, None, None)] * 25000
        result, _ = select_observe(request, products, directory / "record-limit", records, [7, 9, U64, 0])
    elif kind == "journal-limit":
        record = row(7, "ABCD1234", None, "rejected", "")
        base = len(json.dumps(record, ensure_ascii=False, separators=(",", ":")).encode()) + 1
        record["reason_code"] = "z" * ((64 << 20) - base)
        result, _ = select_observe(request, products, directory / "journal-limit", [record], [7, 0])
        if result["raw_journal_bytes"] != 64 << 20 or result["typed_view_bytes"] <= 64 << 20:
            raise AssertionError("Exact raw boundary and larger encoded view were not exercised")
    elif kind == "admission":
        result = admission_observe(request, products, directory)
    else:
        raise AssertionError("Unknown native observer kind")
    for row_ in request["libraries"].values():
        if identity(row_["path"]) != row_["identity"]:
            raise AssertionError("Native compiler product changed during observation")
    if any(name == "hia" or name.startswith(("hia.", "hepta")) for name in sys.modules):
        raise AssertionError("Hosted compiler modules loaded inside native observation")
    print(json.dumps({"kind": kind, **result}, sort_keys=True), flush=True)


class WorkerPersistedAckValuesV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hia.platform.worker_persisted_ack_values_v2 import build
        from hia.platform.worker_journal_ack_decode import build as decode
        retained = os.environ.get("TRNM_HIA_PERSISTED_VALUES_V2_EVIDENCE")
        if retained:
            cls.directory = Path(retained)
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-persisted-ack-values-v2-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory = Path(cls.temporary.name)
        cls.before = source_inputs()
        save(cls.directory / "source-before.json", cls.before)
        for name in cls.before:
            target = cls.directory / "source" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        cls.original = compile_original(cls.directory)
        library, _ = decode.build(cls.directory / "decode", "selfhost")
        decoder = {"path": str(library), "identity": identity(library)}
        cls.products = {}
        for backend in ("direct", "selfhost"):
            products = build.build(cls.directory / backend, backend)
            products["decode"] = decoder
            cls.products[backend] = products
        original = original_source()[1]["parse_tx_hash"].decode()
        prefix_block = original.split("const PREFIXES: &[&str] = &[", 1)[1].split("];", 1)[0]
        cls.prefixes = [json.loads(value) for value in re.findall(r'"(?:\\.|[^"\\])*"', prefix_block)]
        if len(cls.prefixes) != 144:
            raise AssertionError("Original receipt prefix domain changed")
        cls.observations = []

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "observations"):
            after = source_inputs()
            save(cls.directory / "source-after.json", after)
            save(cls.directory / "observations.json", cls.observations)
            if after != cls.before:
                raise AssertionError("Persisted-Ack source changed during qualification")
            save(cls.directory / "summary.json", {
                "status": "OBSERVATIONS_COMPLETE", "observations": len(cls.observations), "source_unchanged": True,
                "native_runtime_business_logic": "genuine HIA", "original_functions_unchanged": True,
                "panic_equivalence": False, "whole_read_owner_exercised": False,
                "worker_integrated": False, "whole_chain_native": False, "production_activation": False,
            })

    def observe(self, backend, kind, **extra):
        name = self._testMethodName + "-" + backend
        request = {"kind": kind, "directory": str(self.directory / name), "libraries": self.products[backend],
                   "original": self.original, "prefixes": self.prefixes, **extra}
        save(self.directory / (name + ".request.json"), request)
        argv = [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), "--native-worker"]
        started = time.monotonic()
        p = subprocess.run(argv, input=json.dumps(request).encode(), capture_output=True, timeout=540)
        (self.directory / (name + ".stdout.raw")).write_bytes(p.stdout)
        (self.directory / (name + ".stderr.raw")).write_bytes(p.stderr)
        save(self.directory / (name + ".command.json"), {"argv": argv, "exit_code": p.returncode,
             "seconds": time.monotonic() - started, "stdout_sha256": sha(p.stdout), "stderr_sha256": sha(p.stderr)})
        self.assertEqual(p.returncode, 0, p.stderr.decode(errors="replace"))
        self.assertFalse(p.stderr)
        result = {"test": self._testMethodName, "backend": backend, **json.loads(p.stdout)}
        self.observations.append(result)
        return result

    def test_original_receipt_and_unicode_normalization(self):
        for backend in self.products:
            self.observe(backend, "normal")

    def test_original_reverse_task_selection(self):
        for backend in self.products:
            self.observe(backend, "selection")

    def test_dynamic_lengths_beyond_old_byte_and_u16_limits(self):
        self.observe("direct", "lengths", wide_bytes=131072)
        self.observe("selfhost", "lengths", wide_bytes=1 << 20)

    def test_owned_span_capacity_admission(self):
        for backend in self.products:
            self.observe(backend, "admission")

    def test_original_100000_record_domain(self):
        result = self.observe("selfhost", "record-limit")
        self.assertEqual(result["records"], 100000)
        self.assertEqual(result["actual_decoder_calls"], 4)

    def test_full_64_mib_dynamic_value(self):
        result = self.observe("selfhost", "full-value")
        self.assertEqual(result["maximum_input_bytes"], 64 << 20)

    def test_full_64_mib_journal_with_larger_typed_view(self):
        result = self.observe("selfhost", "journal-limit")
        self.assertEqual(result["raw_journal_bytes"], 64 << 20)


if __name__ == "__main__":
    if sys.argv[1:] == ["--native-worker"]:
        native_worker()
    else:
        unittest.main()
