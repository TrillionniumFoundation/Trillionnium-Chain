#!/usr/bin/env python3
"""Ordinary path-mapping regression for the standalone V33 observer.

The Git tree and dep-info below are unit fixtures, not native compiler output or
the historical a78 reference. No Cargo invocation or executable is produced.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import hia_local_mutation_original_v33 as original


class OriginalObserverDepInfoTests(unittest.TestCase):
    def test_relative_main_uses_observer_cwd_and_managed_source_bytes(self):
        git = shutil.which("git")
        self.assertIsNotNone(git, "The source-mapping unit needs the existing Git executable")
        managed = original.ROOT / original.PROFILE / "local_original_observer.rs"
        managed_raw = managed.read_bytes()
        expected_main = {
            "bytes": len(managed_raw),
            "sha256": hashlib.sha256(managed_raw).hexdigest(),
            "category": "exact-generated-observer",
        }
        required = (
            "trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs",
            "trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2/recovery_checkpoint_v3.rs",
            "trillionnium/crates/trnm-service-settlement/src/native_budget.rs",
        )
        with tempfile.TemporaryDirectory(prefix="trnm-v33-observer-dep-info-") as temporary:
            root = Path(temporary).resolve()
            reference = root / "fixture-reference"
            reference.mkdir()
            env = {
                **os.environ,
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_OPTIONAL_LOCKS": "0",
                "GIT_NO_REPLACE_OBJECTS": "1",
                "GIT_TERMINAL_PROMPT": "0",
            }

            def run_git(*args, data=None):
                return subprocess.run(
                    [git, "-C", str(reference), *args], env=env, input=data,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=30
                ).stdout

            run_git("init", "--quiet")
            for name in required:
                path = reference / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(("// Ordinary Git-source unit fixture: " + name + "\n").encode())
            run_git("add", "--", *required)
            fixture_tree = run_git("write-tree").decode().strip()
            # dep_info's tracked() reader accepts the explicit Git tree object.
            # This unit does not claim that it is the genuine a78 commit.
            observed = root / "original-observer"
            harness = observed / "observer"
            main = harness / "src/main.rs"
            main.parent.mkdir(parents=True)
            shutil.copyfile(managed, main)
            target = observed / "target/debug"
            target.mkdir(parents=True)
            executable = target / original.OBSERVER_PACKAGE

            def escaped(path):
                return str(path).replace("\\", "\\\\").replace(" ", "\\ ")

            prerequisites = " ".join(["src/main.rs", *(escaped(reference / name) for name in required)])
            dep = target / (original.OBSERVER_PACKAGE + ".d")
            dep.write_text(escaped(executable) + ": " + prerequisites + "\n\nsrc/main.rs:\n")
            result = original.dep_info(observed, reference, {"registry_roots": {}}, fixture_tree, env)

            self.assertEqual(result["compiled_inputs"][str(main)], expected_main)
            self.assertEqual(main.read_bytes(), managed_raw)
            self.assertEqual(set(result["original_git_inputs"]), set(required))
            self.assertEqual(
                set(result["compiled_inputs"]),
                {str(main), *(str(reference / name) for name in required)},
            )
            self.assertNotIn(str(reference / "trillionnium/src/main.rs"), result["compiled_inputs"])
            self.assertFalse((reference / "trillionnium/src/main.rs").exists())
            self.assertEqual(result["dep_infos"][0]["source_inputs"], sorted(result["compiled_inputs"]))
            self.assertEqual(
                result["original_registry_source_interval_admission"], "required from caller"
            )


if __name__ == "__main__":
    unittest.main()
