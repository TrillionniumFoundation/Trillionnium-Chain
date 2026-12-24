"""Bind original whole-CAS comparisons to freshly built static caller images."""
from pathlib import Path
import argparse
import json
import subprocess
import unittest

from hia.platform.worker_journal_replace_static_v2 import build as static
from hia.platform.worker_journal_replace_v2 import qualify as native
from hia.platform.worker_journal_replace.original import compile_original


def qualify(output):
    out = Path(output).resolve()
    static.contract.require(not out.is_relative_to(static.ROOT), "Keep qualification outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = static.sources()
    static.save(out / "source-before.json", before)
    result = {"schema": "trnm.worker-journal-replace-static-qualification.v2", "status": "FAIL",
              "whole_worker_native": False, "production_activation": False, "retirement_accepted": False,
              "runtime_memory_mutation_controls_used": False, "historical_held_gates_changed": False}
    try:
        archive, manifest = static.build(out / "static")
        inspected = []

        class ActualStaticCAS(native.WholeReplaceV2):
            @classmethod
            def setUpClass(cls):
                cls.directory = out / "functional"
                cls.directory.mkdir()
                cls.before = static.native.sources()
                static.save(cls.directory / "source-before.json", cls.before)
                cls.original, cls.original_proof = compile_original(cls.directory / "original")
                cls.native = out / "static/native/owner.elf"
                cls.observations, cls.counter = [], 0
                cls.products = {"original": static.identity(cls.original), "native": static.identity(cls.native)}
                static.save(cls.directory / "products.json", cls.products)

            def test_trusted_c11_and_cpp17_public_consumers(self):
                directory = self.directory / "consumers"
                directory.mkdir()
                source = directory / "consumer.c"
                source.write_bytes((static.native.HERE / "owned_consumer.c").read_bytes())
                for compiler, standard, language in (("/usr/bin/cc", "c11", "c"), ("/usr/bin/c++", "c++17", "c++")):
                    for optimization in ("-O0", "-O2"):
                        label = standard + optimization[1:]
                        cwd = directory / label
                        cwd.mkdir()
                        executable = cwd / "consumer"
                        argv = [compiler, "-x", language, "-std=" + standard, optimization, "-fPIE", "-pie",
                                "-Wall", "-Wextra", "-Werror", "-pedantic", "-I", str(static.native.HERE),
                                source, "-x", "none", "-Wl,--whole-archive", archive, "-Wl,--no-whole-archive",
                                "-Wl,--exclude-libs,ALL", "-Wl,-T," + str(out / "static/owner_sections.ld"),
                                "-Wl,-z,relro,-z,now,-z,noexecstack", "-o", executable]
                        static.command(cwd / "build", argv)
                        observation = static.inspect_consumer(executable, out / "static")
                        static.save(cwd / "inspection.json", observation)
                        run = subprocess.run([str(executable)], cwd=cwd, capture_output=True, timeout=15)
                        (cwd / "run.stdout.raw").write_bytes(run.stdout)
                        (cwd / "run.stderr.raw").write_bytes(run.stderr)
                        static.save(cwd / "run.json", {"argv": [str(executable)], "cwd": str(cwd),
                            "exit_code": run.returncode, "artifact": static.identity(executable),
                            "stdout": static.identity(cwd / "run.stdout.raw"),
                            "stderr": static.identity(cwd / "run.stderr.raw")})
                        self.assertEqual(run.returncode, 0, run.stderr)
                        self.assertEqual(run.stdout, b"5 ordinary CAS calls and 2 genuine UTF-8 owners PASS\n")
                        self.assertFalse(run.stderr)
                        inspected.append({"label": label, "inspection": observation, "calls": 7})
                        self.observations.append({"test": self._testMethodName, "label": label,
                                                  "calls": 7, "static_consumer_executed": True})

        suite = unittest.defaultTestLoader.loadTestsFromTestCase(ActualStaticCAS)
        tested = unittest.TextTestRunner(verbosity=2).run(suite)
        result.update(status="PASS" if tested.wasSuccessful() else "FAIL", tests_run=tested.testsRun,
                      failures=[(str(test), trace) for test, trace in tested.failures],
                      errors=[(str(test), trace) for test, trace in tested.errors],
                      static_consumers=inspected, static_manifest=static.identity(out / "static/static-owner.json"),
                      actual_native_object_count=manifest["exact_native_object_count"],
                      actual_native_global_count=manifest["exact_global_count"],
                      original_functional_observations=static.identity(out / "functional/observations.json")
                        if (out / "functional/observations.json").exists() else None)
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = static.sources()
        static.save(out / "source-after.json", after)
        result["source_unchanged"] = before == after
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
        static.save(out / "qualification.json", result)
    static.contract.require(result["status"] == "PASS" and result["source_unchanged"],
                            "Static whole-CAS qualification failed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    proof = qualify(args.output)
    print(json.dumps({"status": proof["status"], "source_unchanged": proof["source_unchanged"]}))
