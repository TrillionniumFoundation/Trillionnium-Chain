"""Compare full owned private contexts of genuine old/new UTF-8 HIA helpers.

The retained helper is an exact historical HIA excerpt. These observations do
not replace complete original Rust parser-consumer qualifications. Every input
length names an actual allocated scratch span; trap/unwind behavior of malformed
private contexts is outside this helper's contract.
"""
import base64
import gzip
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unittest

from hia.platform.worker_journal_next_task import state_parser
from hia.platform.worker_journal_next_task.authoring import generate_state_parser
from hia.tests import test_worker_journal_string_decode_runs as fixtures
from hia.tools.toolchain import HIA_ROOT, pinned_toolchain

ROOT = HIA_ROOT.parent
LEGACY = ROOT / "hia/platform/worker_journal_next_task/qualification/legacy_utf8.hepta.txt"
LEGACY_SHA256 = "42888832b27eaecd3bc0f7749d8aa5687fc83a538a0a0cd30d657ad1e1acec20"
UNCHANGED_FUNCTIONS_SHA256 = "43014268ff548ff54a9c1f0f2fc5de1241d51740f8b0bedacd5cce21d08b3ca6"
PRIMITIVES_SHA256 = "026946341275205c749c7b8cd9802edfbb1c9f7de1a73b9469ca64d0d5e3378a"
ENTRY = b'''fn f0(raw:readbuf,ctx:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(raw:readbuf,ctx:mutbuf,scratch:mutbuf)
  status:u64 = call(raw,ctx,scratch) {"function":"sp_utf8"}
  narrow:u32 = int.cast(status) {"mode":"wrap"}
  ret(narrow)
end
'''


def source_interval():
    names = set(fixtures.sources())
    names.update("hia/" + name for name in state_parser.INPUTS)
    names.update((
        "hia/platform/worker_journal_next_task/state_parser.py",
        "hia/platform/worker_journal_next_task/authoring/generate_state_parser.py",
        "hia/platform/worker_journal_next_task/qualification/legacy_utf8.hepta.txt",
        "hia/platform/worker_journal_next_task/qualification/utf8_runs.md",
        "hia/tests/test_worker_journal_utf8_runs.py",
    ))
    return {name: fixtures.identity(ROOT / name) for name in sorted(names)}


def owned_cases(strings, seed):
    randomizer = random.Random(seed)
    rows = []
    for text, length in strings:
        if not 0 <= length <= len(text):
            raise ValueError("UTF-8 fixture length must name a complete owned span")
        context = bytearray(randomizer.randbytes(531))
        struct.pack_into("<Q", context, 352, length)
        rows.append([b"owned-unused-raw\x00", bytes(context), text + b"\xa7" * 19])
    return rows


class WorkerJournalUtf8Runs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("TRNM_JOURNAL_UTF8_RUNS_EVIDENCE")
        cls.directory = ((Path(selected).absolute() if selected else
                          Path(tempfile.mkdtemp(prefix="trnm-journal-utf8-runs-"))) / "qualification")
        cls.directory.mkdir(parents=True, exist_ok=False)
        cls.before = source_interval()
        fixtures.save(cls.directory / "source-before.json", cls.before)
        preflight = subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=ROOT,
                                   capture_output=True, timeout=30, check=False)
        (cls.directory / "preflight.stdout").write_bytes(preflight.stdout)
        (cls.directory / "preflight.stderr").write_bytes(preflight.stderr)
        if preflight.returncode:
            raise ValueError("Project preflight refused actual native qualification")
        pinned_toolchain()
        legacy = LEGACY.read_bytes()
        if fixtures.sha(legacy) != LEGACY_SHA256:
            raise ValueError("Exact historical UTF-8 helper differs")
        functions = fixtures.functions((HIA_ROOT / state_parser.SOURCE).read_bytes())
        primitives = functions["sp_get"] + functions["sp_put"]
        if fixtures.sha(primitives) != PRIMITIVES_SHA256:
            raise ValueError("UTF-8 fixture context access primitives differ")
        cls.modules = {}
        for version, helper in (("old", legacy), ("new", functions["sp_utf8"])):
            raw = (b"hia-asm.v1 hepta.hia.program.v8 trnm_worker_utf8_runs_v1\n"
                   + ENTRY + b"\n" + primitives + b"\n" + helper)
            for backend in ("direct", "selfhost"):
                cls.modules[version, backend] = fixtures.fixture_build(
                    cls.directory / (version + "-" + backend), raw, backend)
        cls.counts = {}

    @classmethod
    def tearDownClass(cls):
        after = source_interval()
        fixtures.save(cls.directory / "source-after.json", after)
        fixtures.save(cls.directory / "comparisons.json", cls.counts)
        if cls.before != after:
            raise AssertionError("UTF-8 source interval changed")

    def compare(self, name, strings, seed):
        cases = owned_cases(strings, seed)
        observed = 0
        with gzip.open(self.directory / (name + ".jsonl.gz"), "xt", encoding="utf-8") as output:
            for backend in ("direct", "selfhost"):
                for begin in range(0, len(cases), 24):
                    part = cases[begin:begin + 24]
                    calls = [("f0", row) for row in part]
                    old = self.modules["old", backend].call_many(calls, timeout=60)
                    new = self.modules["new", backend].call_many(calls, timeout=60)
                    self.assertEqual(len(old), len(part))
                    self.assertEqual(len(new), len(part))
                    for offset, (before, expected, actual) in enumerate(zip(part, old, new, strict=True)):
                        expected.require_returned()
                        actual.require_returned()
                        self.assertEqual((actual.value, actual.arguments),
                                         (expected.value, expected.arguments),
                                         (name, backend, begin + offset))
                        length = struct.unpack_from("<Q", before[1], 352)[0]
                        try:
                            before[2][:length].decode("utf-8")
                            standard_status = 0
                        except UnicodeDecodeError:
                            standard_status = 1
                        self.assertEqual(actual.value, standard_status)
                        self.assertEqual(actual.arguments[0], before[0])
                        self.assertEqual(actual.arguments[2], before[2])
                        self.assertEqual(actual.arguments[1][512:], before[1][512:])
                        output.write(json.dumps({
                            "backend": backend, "case": begin + offset,
                            "status": actual.value,
                            "input": [base64.b64encode(x).decode() for x in before],
                            "output": [base64.b64encode(x).decode() for x in actual.arguments],
                            "legacy_identical": True}, separators=(",", ":")) + "\n")
                        observed += 1
        self.counts[name] = observed

    def test_generator_and_frozen_helpers_have_exact_scope(self):
        raw = (HIA_ROOT / state_parser.SOURCE).read_bytes()
        self.assertEqual(raw, generate_state_parser.generate().encode())
        functions = fixtures.functions(raw)
        unchanged = b"".join(body for name, body in functions.items()
                             if name not in ("sp_utf8", "sp_string"))
        self.assertEqual(fixtures.sha(unchanged), UNCHANGED_FUNCTIONS_SHA256)
        self.assertEqual(fixtures.sha(LEGACY.read_bytes()), LEGACY_SHA256)
        self.assertEqual(set(fixtures.functions(LEGACY.read_bytes())), {"sp_utf8"})
        self.assertEqual(fixtures.sha(functions["sp_get"] + functions["sp_put"]), PRIMITIVES_SHA256)
        self.assertNotEqual(functions["sp_utf8"], LEGACY.read_bytes())
        self.assertNotIn(b"foreign", functions["sp_utf8"])
        self.assertEqual(fixtures.sha(raw), state_parser.SOURCE_SHA256)

    def test_every_byte_and_utf8_boundary_truncation_preserves_complete_context(self):
        strings = []
        for byte in range(256):
            for prefix, suffix in ((b"", b""), (b"abc", b"xyz"), (b"A" * 31, b"z" * 17)):
                data = prefix + bytes((byte,)) + suffix
                strings.append((data, len(data)))
        boundaries = (b"\xc2\x80", b"\xdf\xbf", b"\xe0\xa0\x80", b"\xed\x9f\xbf",
                      b"\xf0\x90\x80\x80", b"\xf4\x8f\xbf\xbf", b"\xc0\x80", b"\xe0\x9f\xbf",
                      b"\xed\xa0\x80", b"\xf0\x8f\xbf\xbf", b"\xf4\x90\x80\x80")
        for text in boundaries:
            for prefix in (b"", b"abc", b"a" * 63):
                data = prefix + text + b"suffix"
                strings.extend((data, length) for length in range(len(prefix), len(data) + 1))
        self.compare("all-bytes-and-boundaries", strings, 0x55544638)

    def test_seeded_arbitrary_bytes_preserve_all_context_and_canary_bytes(self):
        randomizer = random.Random(0x55544638)
        values = [randomizer.randbytes(randomizer.randrange(128)) for _ in range(256)]
        self.compare("seeded-bytes", [(data, len(data)) for data in values], 0x55544639)

    def test_ascii_run_boundaries_and_nonascii_transitions(self):
        strings = []
        for size in (0, 1, 7, 8, 255, 256, 4096, 65536):
            for tail in (b"", b"\xff", b"\xe2\x82\xac", b"\xe2x\xac"):
                data = b"a" * size + tail
                strings.append((data, len(data)))
        self.compare("ascii-transitions", strings, 0x5554463A)


if __name__ == "__main__":
    unittest.main()
