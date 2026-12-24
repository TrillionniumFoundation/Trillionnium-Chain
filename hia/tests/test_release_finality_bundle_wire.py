"""Original three raw JSON documents enter the complete native verifier unchanged."""
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from hia.tests.native_support import NativeModule, MAX_SELFHOST_PRIVATE_INPUT
from hia.tests.test_release_finality_bundle import (
    COMMITTEE, CONTEXT, MAX_NUMBER, REFERENCE as SIGNED_REFERENCE,
)
from hia.tests.test_release_finality_vote_transcript import (
    ROOT, FIXTURE, ORIGINAL, LOCK, WORKSPACE, build_original, run, sha,
)

SOURCE = ROOT / "hia/src/consensus/release_finality_bundle_wire.hepta"
SUBJECT = ROOT / "hia/src/consensus/release_finality_subject_json.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_bundle_wire_reference.rs"
SCRATCH = 140800
LIMIT = 2_097_152
HEX_ENTRY = '''hia-asm.v1 hepta.hia.program.v8 release_hex_boundary_test
fn f0(r:readbuf,o:mutbuf,w:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(r:readbuf,o:mutbuf,w:mutbuf)
  zero:usize = const() {"value":0}
  eight:usize = const() {"value":8}
  sixteen:usize = const() {"value":16}
  twentyfour:usize = const() {"value":24}
  count64:u64 = call(r,zero) {"function":"rfv_read64"}
  at64:u64 = call(r,eight) {"function":"rfv_read64"}
  n64:u64 = call(r,sixteen) {"function":"rfv_read64"}
  out64:u64 = call(r,twentyfour) {"function":"rfv_read64"}
  count:usize = int.cast(count64) {"mode":"wrap"}
  at:usize = int.cast(at64) {"mode":"wrap"}
  n:usize = int.cast(n64) {"mode":"wrap"}
  out:usize = int.cast(out64) {"mode":"wrap"}
  accepted:bool,after:usize = call(r,o,at,n,out,count) {"function":"rfsj_hex"}
  after64:u64 = int.cast(after) {"mode":"wrap"}
  _saved:usize = call(w,zero,after64,eight) {"function":"rfv_put"}
  yes:u32 = const() {"value":0}
  no:u32 = const() {"value":1}
  status:u32 = select(accepted,yes,no)
  ret(status)
end
'''


def canonical(value):
    """Test fixture construction only; no native acceptance or derived ID here."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def frame(committee, context, bundle):
    """The only native transport marshaling is lengths plus the original bytes."""
    return b"RLFW0001" + struct.pack("<QQQ", len(committee), len(context), len(bundle)) + committee + context + bundle


def raw_corpus(documents):
    yield "retained raw blobs", documents
    for index, raw in enumerate(documents):
        edits = [
            b" " + raw, raw + b"\n", raw+b"\0", raw[:1]+b" "+raw[1:],
            raw.replace(b":", b": ", 1), raw.replace(b",", b", ", 1),
            raw.replace(b"\"", b"\\\"", 1), b"\xff"+raw[1:], b"[]", b"null", b"{}",
            b'{"extra":0,'+raw[1:], raw.replace(b'"', b'"\\u0061', 1),
        ]
        # Cross-owner framing tests independently preserve the neighboring blobs.
        boundary = sorted({0, 1, 2, len(raw)-1, len(raw)-2, len(raw)//2,
                           *[i for i, byte in enumerate(raw) if byte in b"{}[],:" and i % 3 == 0]})
        edits += [raw[:at] for at in boundary]
        for serial, changed in enumerate(edits):
            candidate = list(documents)
            candidate[index] = changed
            yield ("raw syntax", index, serial), tuple(candidate)
    m, c, b = map(json.loads, documents)
    for target, field, value in (
        (0, "schema", "wrong"), (0, "quorum", 0), (0, "quorum", 1),
        (0, "epoch", 1 << 63), (0, "genesis", "84"*32),
        (1, "profile", "wrong"), (1, "height", 0), (1, "height", 1 << 63),
        (1, "parent", "85"*32), (1, "committee", "86"*32),
    ):
        values = copy.deepcopy((m, c, b))
        values[target][field] = value
        yield ("semantic field", target, field, value), tuple(map(canonical, values))
    for field, value in (
        ("context", "87"*32), ("model", "88"*32), ("evaluation", "89"*32),
        ("state_root", "90"*32), ("retention_height", 0), ("retention_height", 1 << 63),
        ("next_committee", "91"*32),
    ):
        changed = copy.deepcopy(b)
        changed["statement"][field] = value
        yield ("statement", field), (documents[0], documents[1], canonical(changed))
    for phase in ("availability", "commit"):
        opposite = "commit" if phase == "availability" else "availability"
        for field, value in (
            ("phase", opposite), ("phase", "unknown"), ("view", 1 << 63),
            ("view", 1 if phase == "availability" else 0),
            ("context", "92"*32), ("value", "93"*32),
        ):
            for nested in (False, True):
                changed = copy.deepcopy(b)
                body = changed[phase]["votes"][-1]["body"] if nested else changed[phase]["body"]
                body[field] = value
                yield ("phase body", phase, field, nested), (documents[0], documents[1], canonical(changed))
        for votes in ([], b[phase]["votes"][:1], b[phase]["votes"][::-1],
                      [b[phase]["votes"][0]]*33):
            changed = copy.deepcopy(b)
            changed[phase]["votes"] = copy.deepcopy(votes)
            yield ("vote array", phase, len(votes)), (documents[0], documents[1], canonical(changed))
        for field in ("signature", "signer"):
            for value in ("", "00", b[phase]["votes"][0][field].upper(), "gg"*64):
                changed = copy.deepcopy(b)
                changed[phase]["votes"][0][field] = value
                yield ("hex grammar", phase, field, value[:8]), (documents[0], documents[1], canonical(changed))
    for offset in range(64):
        changed = copy.deepcopy(b)
        raw = bytearray.fromhex(changed["availability"]["votes"][0]["signature"])
        raw[offset] ^= 1
        changed["availability"]["votes"][0]["signature"] = raw.hex()
        yield ("actual signature byte", offset), (documents[0], documents[1], canonical(changed))
    # Canonical input identities cannot be changed by numeric normalization,
    # escaped ASCII, duplicate keys, or object member reordering.
    for token in (b'"view":0', b'"view":1'):
        if token in documents[2]:
            for replacement in (token[:-1]+b"00", token[:-1]+b"0.0", token[:-1]+b"0e0", token[:-1]+b"-0"):
                yield ("numeric spelling", replacement), (documents[0], documents[1], documents[2].replace(token, replacement, 1))
    yield "duplicate bundle key", (documents[0], documents[1], b'{"commit":null,'+documents[2][1:])
    yield "escaped canonical key", (documents[0], documents[1], documents[2].replace(b'"availability"', b'"\\u0061vailability"', 1))
    yield "raw reordered top fields", (documents[0], documents[1], json.dumps(b, sort_keys=False).encode())


def original_rows(oracle, env, cases):
    wire = "".join(frame(*docs).hex()+"\n" for _, docs in cases)
    reference = run([str(oracle)], env=env, timeout=55, stdin=wire)
    if reference.stderr:
        raise ValueError(reference.stderr)
    expected = []
    for row in reference.stdout.splitlines():
        words = row.split()
        code = int(words[0])
        if len(words) != (2 if code == 0 else 1):
            raise ValueError("Incomplete original raw result")
        payload = bytes.fromhex(words[1]) if code == 0 else b""
        if len(payload) != (120 if code == 0 else 0):
            raise ValueError("Original raw result width differs")
        expected.append((code, payload))
    if len(expected) != len(cases):
        raise ValueError("Missing original raw cases")
    return expected, hashlib.sha256(reference.stdout.encode()).hexdigest()


class ReleaseFinalityBundleWireTests(unittest.TestCase):
    def test_reused_hex_helper_count_and_owner_bounds(self):
        from hia.tools import toolchain

        original_manifest = json.loads((ROOT / "hia/components.json").read_bytes())
        vote = json.loads(FIXTURE.read_bytes())["availability"]["votes"][0]
        rows = []

        def row(label, value, *, count=None, at=32, n=None, destination=7,
                capacity=80, okay=False, untouched=True):
            count = len(value) if count is None else count
            encoded = b'"' + value.hex().encode() + b'"'
            n = 32+len(encoded) if n is None else n
            data = struct.pack("<QQQQ", count, at, n, destination) + encoded
            expected = bytearray(b"H"*capacity)
            if okay:
                expected[destination:destination+len(value)] = value
            rows.append((label, data, bytes(expected), okay, untouched,
                         at+len(encoded) if okay else 0))

        for name in ("signer", "signature"):
            value = bytes.fromhex(vote[name])
            row((name, "actual bytes"), value, okay=True)
            row((name, "exact output"), value, destination=0, capacity=len(value), okay=True)
            row((name, "short output"), value, destination=0, capacity=len(value)-1)
            row((name, "short read extent"), value, n=32+2*len(value)+1)
            row((name, "read extent past loan"), value, n=33+2*len(value)+2)
            row((name, "position past end"), value, at=(1 << 64)-1)
            row((name, "output position past end"), value, destination=(1 << 64)-1)
        signature = bytes.fromhex(vote["signature"])
        for count in (0, 1, 31, 33, 63, 65, (1 << 64)-1):
            row(("invalid count", count), signature, count=count)
        for label, data, expected, okay, untouched, after in list(rows[:2]):
            for offset, replacement in ((32, ord("x")), (len(data)-1, ord("x"))):
                changed = bytearray(data)
                changed[offset] = replacement
                rows.append((("quote", label, offset), bytes(changed), b"H"*len(expected),
                             False, True, 0))
        base = struct.pack("<QQQQ", 64, 32, 162, 7) + b'"' + signature.hex().encode() + b'"'
        for offset in (33, 34, 158, 159, 160):
            for replacement in (ord("G"), ord("A"), ord("/"), 0xff):
                changed = bytearray(base)
                changed[offset] = replacement
                rows.append((("hex symbol", offset, replacement), bytes(changed), b"H"*80,
                             False, False, 0))
        for backend in ("selfhost", "direct"):
            with tempfile.TemporaryDirectory(prefix="trnm-finality-hex-") as raw:
                root = Path(raw)
                sources, entries = {}, {}

                def capture(name):
                    if name in sources:
                        return
                    sources[name] = (ROOT / "hia" / name).read_bytes()
                    destination = root / name
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(sources[name])
                    dependencies = original_manifest["includes"].get(name, [])
                    if dependencies:
                        entries[name] = dependencies
                    for dependency in dependencies:
                        capture(dependency["source"])

                capture("src/consensus/release_finality_subject_json.hepta")
                capture("src/consensus/release_finality_vote_transcript.hepta")
                entry = root / "src/hex_boundary.hepta"
                entry.write_text(HEX_ENTRY)
                entries["src/hex_boundary.hepta"] = [
                    {"source": "src/consensus/release_finality_subject_json.hepta",
                     "functions": ["rfsj_hex", "rfsj_nibble"]},
                    {"source": "src/consensus/release_finality_vote_transcript.hepta",
                     "functions": ["rfv_read64", "rfv_put"]},
                ]
                (root / "components.json").write_text(json.dumps({
                    "schema": original_manifest["schema"], "includes": entries}))
                with patch.object(toolchain, "HIA_ROOT", root):
                    module = NativeModule(entry, byte_exports=("f0",), backend=backend,
                                          fixture_owner=Path(__file__))
                with module as native:
                    for label, data, expected, okay, untouched, after in rows:
                        before, scratch = b"H"*len(expected), b"S"*17
                        got = native.call("f0", [data, before, scratch]).require_returned()
                        with self.subTest(backend=backend, case=label):
                            self.assertEqual(got.value, 0 if okay else 1)
                            self.assertEqual(got.arguments[0], data)
                            self.assertEqual(got.arguments[2], struct.pack("<Q", after)+scratch[8:])
                            if okay or untouched:
                                self.assertEqual(got.arguments[1], expected)
                    print(json.dumps({"backend": backend,
                        "hex_helper_artifact_sha256": native.artifact_sha256,
                        "hex_count_and_owner_controls": len(rows)}, sort_keys=True), flush=True)

    def test_actual_raw_documents_match_original_acceptance_and_complete_value(self):
        pins = (ORIGINAL, REFERENCE, LOCK, WORKSPACE, FIXTURE, COMMITTEE, CONTEXT, SIGNED_REFERENCE)
        frozen = tuple(map(sha, pins))
        documents = tuple(path.read_bytes() for path in (COMMITTEE, CONTEXT, FIXTURE))
        cases = list(raw_corpus(documents))
        with tempfile.TemporaryDirectory(prefix="trnm-finality-raw-") as raw:
            root = Path(raw)
            signed_dir = root / "signed"
            signed_dir.mkdir()
            signer, env, _, _ = build_original(signed_dir, reference=SIGNED_REFERENCE)
            commands = [
                f"32 22 10 {MAX_NUMBER} {MAX_NUMBER} {MAX_NUMBER} 32 32 1",
                "32 22 10 0 1 1 22 22 0", "1 1 0 0 1 1 1 1 0", "4 3 1 4 20 99 3 4 1",
            ]
            signed = run([str(signer), "--signed-bundle"], env=env, timeout=30,
                         stdin="\n".join(commands)+"\n")
            self.assertFalse(signed.stderr)
            generated = [json.loads(line) for line in signed.stdout.splitlines()]
            self.assertEqual(len(generated), len(commands))
            for item, command in zip(generated, commands, strict=True):
                cases.append((("fresh complete signatures", command),
                              tuple(canonical(item[name]) for name in ("committee", "context", "bundle"))))
            changed = json.loads(documents[2])
            changed["commit"] = generated[-1]["bundle"]["commit"]
            cases.append(("cross-bundle commit splice", (documents[0], documents[1], canonical(changed))))
            oracle, env, combined, dependencies = build_original(root, reference=REFERENCE)
            expected, reference_hash = original_rows(oracle, env, cases)
            self.assertEqual(expected[0][0], 0)
            self.assertEqual([code for code, _ in expected[-5:-1]], [0]*4)
            self.assertEqual(expected[-1][0], 20)
            print(json.dumps({
                "original_source_sha256": frozen[0], "adapter_source_sha256": frozen[1],
                "cargo_lock_sha256": frozen[2], "original_raw_document_sha256": list(map(sha, (COMMITTEE, CONTEXT, FIXTURE))),
                "combined_source_sha256": combined, "dependency_artifact_sha256": dependencies,
                "oracle_sha256": sha(oracle), "oracle_stdout_sha256": reference_hash,
                "original_raw_status_counts": dict(Counter(code for code, _ in expected)),
                "host_native_input_construction": "lengths_then_unchanged_original_bytes",
            }, sort_keys=True), flush=True)
        self.assertEqual(frozen, tuple(map(sha, pins)))
        baseline = frame(*documents)
        output, scratch = b"O"*137, b"S"*SCRATCH+b"\x7f"*19
        m, c, b = map(len, documents)
        # Exact total size cannot hide a wrong owner boundary by borrowing a
        # missing committee byte from the following trusted-context document.
        boundary = [
            b"RLFW0001"+struct.pack("<QQQ", m-1, c+1, b)+baseline[32:],
            b"RLFW0001"+struct.pack("<QQQ", m+1, c-1, b)+baseline[32:],
            b"RLFW0001"+struct.pack("<QQQ", m, c-1, b+1)+baseline[32:],
            b"RLFW0001"+struct.pack("<QQQ", m, c+1, b-1)+baseline[32:],
        ]
        malformed = [b"", baseline[:31], baseline[:-1], baseline+b"x", b"X"+baseline[1:],
                     b"RLFW0001"+struct.pack("<QQQ", 0, c, b)+baseline[32:],
                     b"RLFW0001"+struct.pack("<QQQ", (1 << 64)-1, c, b)+baseline[32:]]
        local = [("malformed envelope", data, output, scratch, 1, b"") for data in malformed+boundary]
        local += [("short output", baseline, output[:119], scratch, 2, b""),
                  ("short scratch", baseline, output, scratch[:SCRATCH-1], 3, b""),
                  ("exact capacities", baseline, output[:120], scratch[:SCRATCH], *expected[0])]
        vectors = [(label, frame(*docs), output, scratch, code, payload)
                   for (label, docs), (code, payload) in zip(cases, expected, strict=True)]
        for backend in ("selfhost", "direct"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native:
                observed_counts = Counter()
                for start in range(0, len(vectors), 6):
                    batch = vectors[start:start+6]
                    actual = native.call_many([("f0", [data, out, work]) for _, data, out, work, _, _ in batch], timeout=55)
                    for got, (label, data, out, work, code, value) in zip(actual, batch, strict=True):
                        with self.subTest(backend=backend, case=label):
                            got.require_returned()
                            self.assertEqual(got.value == 0, code == 0)
                            self.assertIn(got.value, (code,) if code == 0 else (1, code))
                            self.assertEqual(got.arguments[:2], [data, value+out[len(value):]])
                            self.assertEqual(got.arguments[2][SCRATCH:], work[SCRATCH:])
                            observed_counts[got.value] += 1
                for label, data, out, work, code, value in local:
                    got = native.call("f0", [data, out, work], timeout=55).require_returned()
                    with self.subTest(backend=backend, case=label):
                        self.assertEqual(got.value, code)
                        self.assertEqual(got.arguments[:2], [data, value+out[len(value):]])
                        self.assertEqual(got.arguments[2][SCRATCH:], work[SCRATCH:])
                print(json.dumps({
                    "backend": backend, "artifact_sha256": native.artifact_sha256,
                    "raw_original_comparisons": len(cases), "local_controls": len(local),
                    "actual_native_status_counts": dict(observed_counts),
                    "parse_refusal_is_local_code_1": True,
                }, sort_keys=True), flush=True)

    def test_each_original_two_mebibyte_document_limit_on_native_input(self):
        documents = tuple(path.read_bytes() for path in (COMMITTEE, CONTEXT, FIXTURE))
        cases = []
        for index, raw in enumerate(documents):
            for length in (LIMIT, LIMIT+1):
                values = list(documents)
                values[index] = raw + b" "*(length-len(raw))
                cases.append(((index, length), tuple(values)))
        cases.append(("three exact maximum documents", (b"x"*LIMIT, b"y"*LIMIT, b"z"*LIMIT)))
        with tempfile.TemporaryDirectory(prefix="trnm-finality-raw-limit-") as raw:
            oracle, env, _, _ = build_original(Path(raw), reference=REFERENCE)
            expected, original_hash = original_rows(oracle, env, cases)
        self.assertTrue(all(code in (23, 24) for code, _ in expected))
        output, scratch = b"L"*137, b"S"*SCRATCH+b"\x7f"*17
        with NativeModule(SOURCE, byte_exports=("f0",), backend="selfhost",
                          max_input_extent=MAX_SELFHOST_PRIVATE_INPUT) as native:
            for label, docs in cases:
                data = frame(*docs)
                got = native.call("f0", [data, output, scratch], timeout=55).require_returned()
                with self.subTest(case=label):
                    self.assertEqual(got.value, 1)
                    self.assertEqual(got.arguments[:2], [data, output])
                    self.assertEqual(got.arguments[2][SCRATCH:], scratch[SCRATCH:])
            print(json.dumps({
                "backend": "selfhost", "artifact_sha256": native.artifact_sha256,
                "large_raw_controls": len(cases), "original_raw_stdout_sha256": original_hash,
                "maximum_actual_input_bytes": max(len(frame(*docs)) for _, docs in cases),
                "per_document_original_limit": LIMIT,
            }, sort_keys=True), flush=True)
