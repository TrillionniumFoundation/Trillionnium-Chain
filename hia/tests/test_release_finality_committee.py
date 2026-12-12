"""Typed committee admission and identity against the unchanged original reader."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_ed25519 import (
    B, P, add, compress, little, multiply, torsion_generator,
)
from hia.tests.test_release_finality_vote_transcript import (
    ROOT, FIXTURE, LOCK, ORIGINAL, WORKSPACE, build_original, run, sha,
)

SOURCE = ROOT / "hia/src/consensus/release_finality_committee.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_committee_reference.rs"
COMMITTEE = FIXTURE.with_name("committee.json")
MAGIC = b"RLFM0001"
SCHEMA = "trnm-release-committee-v2"
SCRATCH = 140800
MAX_NUMBER = (1 << 63) - 1


def frame(committee):
    return (
        MAGIC + struct.pack("<Q", committee["schema"] == SCHEMA)
        + bytes.fromhex(committee["genesis"])
        + struct.pack("<QQQ", committee["epoch"], committee["fault_bound"], committee["quorum"])
        + b"".join(bytes.fromhex(key) for key in committee["members"])
    )


def corpus(committee, original_keys):
    yield "retained committee", frame(committee)
    for field, values in (
        ("schema", ["incorrect-release-committee-v2"]),
        ("epoch", [0, 1, 9, 10, 99, 100, MAX_NUMBER, MAX_NUMBER + 1, (1 << 64)-1]),
        ("fault_bound", [0, 1, 2, 3, 4, 5, MAX_NUMBER, MAX_NUMBER + 1, (1 << 64)-1]),
        ("quorum", [0, 1, 2, 3, 4, 5, MAX_NUMBER, MAX_NUMBER + 1, (1 << 64)-1]),
    ):
        for value in values:
            yield (field, value), frame({**committee, field: value})
    for count in range(34):
        yield ("member count", count), frame({
            **committee, "members": original_keys[:count], "fault_bound": 0,
            "quorum": max(1, count),
        })
    for count in (4, 7, 16, 32):
        for fault, quorum in ((0, count//2), (0, count//2+1), ((count-1)//3, count),
                              ((count-1)//3, count-(count-1)//3), (count, count)):
            yield ("quorum relation", count, fault, quorum), frame({
                **committee, "members": original_keys[:count],
                "fault_bound": fault, "quorum": quorum,
            })
    for members in (
        committee["members"][::-1],
        committee["members"][:1] * len(committee["members"]),
        [committee["members"][1], committee["members"][0], *committee["members"][2:]],
    ):
        yield ("order/duplicate", members), frame({**committee, "members": members})
    # Wrong profile and invalid numbers preserve the original early refusal order.
    for update in (
        {"schema": "wrong", "epoch": MAX_NUMBER+1, "members": []},
        {"epoch": MAX_NUMBER+1, "members": []},
        {"fault_bound": MAX_NUMBER+1, "members": original_keys},
        {"quorum": 0, "members": []},
        {"quorum": MAX_NUMBER+1, "members": [bytes(32).hex()]},
    ):
        yield ("early order", update), frame({**committee, **update})
    # Every noncanonical y tail and both sign bits, both negative-zero encodings,
    # and all eight torsion points exercise original canonical/small-order rules.
    bad_keys = [little(y | sign) for y in range(P, (1 << 255))
                for sign in (0, 1 << 255)]
    bad_keys += [little(y | (1 << 255)) for y in (1, P-1)]
    torsion = torsion_generator()
    bad_keys += [compress(multiply(i, torsion)) for i in range(8)]
    for index, key in enumerate(bad_keys):
        yield ("noncanonical or weak", index), frame({
            **committee, "members": [key.hex()], "fault_bound": 0, "quorum": 1,
        })
    # Original strict keys allow nonweak mixed-order points. A rewrite must not
    # silently strengthen the retained contract to require torsion-free points.
    for i in range(1, 8):
        mixed = compress(add(B, multiply(i, torsion)))
        yield ("valid mixed order", i), frame({
            **committee, "members": [mixed.hex()], "fault_bound": 0, "quorum": 1,
        })
    rng = random.Random(0x524C464D)
    for i in range(48):
        yield ("arbitrary point", i), frame({
            **committee, "members": [rng.randbytes(32).hex()],
            "genesis": rng.randbytes(32).hex(), "epoch": rng.randrange(MAX_NUMBER+1),
            "fault_bound": 0, "quorum": 1,
        })
    for width in range(1, 19):
        for epoch in (10**width-1, 10**width, 10**width+1):
            yield ("canonical decimal", epoch), frame({
                **committee, "epoch": epoch, "genesis": rng.randbytes(32).hex(),
                "members": original_keys[:1], "fault_bound": 0, "quorum": 1,
            })
    # Corrupt a member at each position in a genuine committee. There is no
    # externally supplied key-admission bit or precomputed committee digest.
    for index in range(len(committee["members"])):
        changed = list(committee["members"])
        changed[index] = bytes(32).hex()
        yield ("weak member at position", index), frame({**committee, "members": changed})


class ReleaseFinalityCommitteeTests(unittest.TestCase):
    def test_original_committee_admission_and_identity_on_both_native_emitters(self):
        sources = (SOURCE, REFERENCE, ORIGINAL, LOCK, WORKSPACE, COMMITTEE)
        frozen = tuple(map(sha, sources))
        committee = json.loads(COMMITTEE.read_bytes())
        with tempfile.TemporaryDirectory(prefix="trnm-release-finality-committee-") as tmp:
            root = Path(tmp)
            oracle, env, combined, libraries = build_original(root, reference=REFERENCE)
            keys_result = run([str(oracle), "--keys"], env=env, timeout=20)
            self.assertFalse(keys_result.stderr)
            keys = sorted(keys_result.stdout.splitlines())
            self.assertEqual(len(keys), 33)
            self.assertEqual(len(set(keys)), 33)
            samples = list(corpus(committee, keys))
            original = run([str(oracle)], env=env, timeout=40,
                           stdin="".join(data.hex()+"\n" for _, data in samples))
            self.assertFalse(original.stderr)
            expected = []
            for row in original.stdout.splitlines():
                fields = row.split()
                code = int(fields[0])
                self.assertEqual(len(fields), 2 if code == 0 else 1)
                result = bytes.fromhex(fields[1]) if code == 0 else b""
                self.assertEqual(len(result), 88 if code == 0 else 0)
                expected.append((code, result))
            self.assertEqual(len(samples), len(expected))
            self.assertEqual({code for code, _ in expected}, {0, 16, 17})
            for (label, _), (code, _) in zip(samples, expected, strict=True):
                if isinstance(label, tuple) and label[0] == "valid mixed order":
                    self.assertEqual(code, 0, label)
            print(json.dumps({
                "original_source_sha256": frozen[2], "adapter_source_sha256": frozen[1],
                "cargo_lock_sha256": frozen[3], "committee_fixture_sha256": frozen[5],
                "combined_source_sha256": combined, "dependency_artifact_sha256": libraries,
                "oracle_binary_sha256": sha(oracle),
                "oracle_stdout_sha256": hashlib.sha256(original.stdout.encode()).hexdigest(),
            }, sort_keys=True), flush=True)
        self.assertEqual(frozen, tuple(map(sha, sources)))
        baseline = samples[0][1]
        output, work = b"O"*101, b"S"*SCRATCH+b"\x7f"*17
        invalid = [b"", baseline[:71], baseline[:-1], baseline+b"x", b"X"+baseline[1:],
                   baseline[:8]+struct.pack("<Q", 2)+baseline[16:],
                   baseline[:8]+struct.pack("<Q", 1 << 63)+baseline[16:]]
        local = [("bad frame", raw, output, work, 1, b"", True) for raw in invalid]
        local += [
            ("short workspace", baseline, output, work[:SCRATCH-1], 3, b"", True),
            ("short output", baseline, output[:87], work, 2, b"", False),
            ("exact buffers", baseline, output[:88], work[:SCRATCH], *expected[0], False),
        ]
        for raw, code in (
            (frame({**committee, "schema": "wrong", "epoch": MAX_NUMBER+1}), 17),
            (frame({**committee, "epoch": MAX_NUMBER+1}), 16),
            (frame({**committee, "members": []}), 17),
        ):
            local.append(("semantic error before capacity", raw, b"", b"", code, b"", True))
        vectors = [
            (label, data, output, work, code, wanted,
             code == 16 or struct.unpack("<Q", data[8:16])[0] == 0
             or len(data) <= 72 or len(data) > 72+32*32)
            for (label, data), (code, wanted) in zip(samples, expected, strict=True)
        ] + local
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), NativeModule(
                SOURCE, byte_exports=("f0",), backend=backend
            ) as native:
                for offset in range(0, len(vectors), 12):
                    batch = vectors[offset:offset+12]
                    observations = native.call_many([
                        ("f0", [data, out, arena]) for _, data, out, arena, _, _, _ in batch
                    ], timeout=60)
                    for actual, (label, data, out, arena, code, wanted, untouched) in zip(
                        observations, batch, strict=True
                    ):
                        with self.subTest(backend=backend, case=label):
                            self.assertEqual(actual.require_returned().value, code)
                            self.assertEqual(actual.arguments[:2], [data, wanted+out[len(wanted):]])
                            self.assertEqual(actual.arguments[2][SCRATCH:], arena[SCRATCH:])
                            if untouched:
                                self.assertEqual(actual.arguments[2], arena)
                print(json.dumps({
                    "backend": backend, "artifact_sha256": native.artifact_sha256,
                    "actual_original_comparisons": len(samples), "local_abi_controls": len(local),
                    "status_counts": dict(Counter(code for code, _ in expected)),
                }, sort_keys=True), flush=True)
