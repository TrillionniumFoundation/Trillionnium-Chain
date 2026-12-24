"""Fresh unchanged Rust CAS comparisons and ordinary live UTF-8 owner calls."""
from pathlib import Path
import argparse
import json
import os
import struct
import subprocess
import tempfile
import unittest

from hia.platform.worker_journal_replace_v2 import build as native
from hia.platform.worker_journal_replace_v2 import contract
from hia.platform.worker_journal_replace.original import compile_original
from hia.tests import test_worker_journal_replace as retained

ROOT = Path(__file__).resolve().parents[3]


class WholeReplaceV2(retained.WorkerJournalReplace):
    @classmethod
    def setUpClass(cls):
        supplied = os.environ.get("HIA_WORKER_JOURNAL_REPLACE_V2_EVIDENCE")
        if supplied:
            cls.directory = Path(supplied)
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-journal-replace-v2-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory = Path(cls.temporary.name)
        cls.before = native.sources()
        native.save(cls.directory / "source-before.json", cls.before)
        cls.original, cls.original_proof = compile_original(cls.directory / "original")
        cls.native, cls.build_proof = native.build(cls.directory / "native")
        cls.observations, cls.counter = [], 0
        cls.products = {"original": native.identity(cls.original), "native": native.identity(cls.native)}
        native.save(cls.directory / "products.json", cls.products)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "observations"):
            native.save(cls.directory / "observations.json", cls.observations)
            after = native.sources()
            native.save(cls.directory / "source-after.json", after)
            if after != cls.before:
                raise AssertionError("Source changed during whole CAS v2 qualification")

    def run_program(self, kind, cwd, request, output_prefix, arguments=()):
        observed = super().run_program(kind, cwd, request, output_prefix, arguments)
        if kind != "native" or observed.returncode != 0 or not observed.stdout:
            return observed
        self.assertEqual(len(observed.stdout) % 96, 0)
        normalized = bytearray(observed.stdout)
        for offset in range(0, len(normalized), 96):
            self.assertEqual(struct.unpack_from("<Q", normalized, offset)[0], contract.NORMAL_MAGIC)
            self.assertEqual(struct.unpack_from("<Q", normalized, offset + 16)[0], contract.MAGIC)
            struct.pack_into("<Q", normalized, offset, retained.contract.NORMAL_MAGIC)
            struct.pack_into("<Q", normalized, offset + 16, retained.contract.MAGIC)
        # Actual bytes are retained by the inherited runner. Only the two
        # published version identifiers adapt to the unchanged v1 assertions.
        output_prefix.with_suffix(".version-normalized.raw").write_bytes(normalized)
        native.save(output_prefix.with_suffix(".version-normalization.json"), {
            "changed_offsets_per_frame": [0, 16], "frame_bytes": 96,
            "actual": native.identity(output_prefix.with_suffix(".stdout.raw")),
            "normalized": native.identity(output_prefix.with_suffix(".version-normalized.raw")),
            "status_diagnostics_or_side_effects_normalized": False,
        })
        return subprocess.CompletedProcess(observed.args, observed.returncode, bytes(normalized), observed.stderr)

    def test_trusted_c11_and_cpp17_public_consumers(self):
        directory = self.directory / "consumers"
        directory.mkdir()
        source = directory / "consumer.c"
        source.write_bytes((native.HERE / "owned_consumer.c").read_bytes())
        library = self.native.with_name("owner.so")
        before = native.identity(library)
        for compiler, standard, language in (("cc", "c11", "c"), ("c++", "c++17", "c++")):
            for optimization in ("-O0", "-O2"):
                label = standard + optimization[1:]
                cwd = directory / label
                cwd.mkdir()
                executable = cwd / "consumer"
                argv = [compiler, "-x", language, "-std=" + standard, optimization, "-Wall", "-Wextra",
                        "-Werror", "-pedantic", "-I", str(native.HERE), str(source), "-x", "none", str(library),
                        "-Wl,-z,relro,-z,now,-z,noexecstack", "-o", str(executable)]
                done = subprocess.run(argv, capture_output=True, timeout=30)
                (cwd / "build.stdout.raw").write_bytes(done.stdout)
                (cwd / "build.stderr.raw").write_bytes(done.stderr)
                native.save(cwd / "build.json", {"argv": argv, "exit_code": done.returncode})
                self.assertEqual(done.returncode, 0, done.stderr.decode(errors="replace"))
                self.assertEqual(native.identity(library), before)
                run = subprocess.run([str(executable)], cwd=cwd, capture_output=True, timeout=15)
                (cwd / "run.stdout.raw").write_bytes(run.stdout)
                (cwd / "run.stderr.raw").write_bytes(run.stderr)
                native.save(cwd / "run.json", {"exit_code": run.returncode, "product": native.identity(executable),
                    "library": before, "ordinary_valid_owned_allocations_only": True})
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(run.stdout, b"5 ordinary CAS calls and 2 genuine UTF-8 owners PASS\n")
                self.observations.append({"test": self._testMethodName, "label": label, "calls": 7,
                    "genuine_failed_read_owners": 2, "process_executed": True,
                    "historical_held_gates_changed": False})


def qualify(output):
    output = Path(output).resolve()
    contract.require(not output.exists() and not output.is_relative_to(ROOT), "Use fresh external evidence")
    previous = os.environ.get("HIA_WORKER_JOURNAL_REPLACE_V2_EVIDENCE")
    os.environ["HIA_WORKER_JOURNAL_REPLACE_V2_EVIDENCE"] = str(output)
    try:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(WholeReplaceV2)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        proof = {"schema": "trnm.worker-journal-replace-qualification.v2",
                 "status": "PASS" if result.wasSuccessful() else "FAIL", "tests_run": result.testsRun,
                 "failures": [(str(test), trace) for test, trace in result.failures],
                 "errors": [(str(test), trace) for test, trace in result.errors],
                 "source_unchanged": (output / "source-before.json").read_bytes()
                                     == (output / "source-after.json").read_bytes()
                                     if (output / "source-after.json").exists() else False,
                 "whole_worker_native": False, "retirement_accepted": False, "production_activation": False,
                 "runtime_memory_mutation_controls_used": False, "failed_byte_reopening_used": False}
        native.save(output / "qualification.json", proof)
        contract.require(proof["status"] == "PASS" and proof["source_unchanged"], "Whole CAS v2 qualification failed")
        return proof
    finally:
        if previous is None:
            os.environ.pop("HIA_WORKER_JOURNAL_REPLACE_V2_EVIDENCE", None)
        else:
            os.environ["HIA_WORKER_JOURNAL_REPLACE_V2_EVIDENCE"] = previous


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(json.dumps(qualify(args.output), sort_keys=True))
