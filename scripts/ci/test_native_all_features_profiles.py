#!/usr/bin/env python3
"""Scope guards for explicit x64 all-features commands; not native qualification."""
from pathlib import Path
import os
import subprocess
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / "scripts/ci/native_all_features_profiles.sh"
NODE = "TRNM_NODE_INIT_IO_PROFILE"
TCP = "TRNM_TCP_FRAME_PROFILE"


class NativeAllFeaturesProfiles(unittest.TestCase):
    def select(self, args, architecture="x86_64"):
        # A fake uname is only a branch-selection unit test. Native build
        # scripts still perform their independent HOST/TARGET assertions.
        with tempfile.TemporaryDirectory() as directory:
            stub = Path(directory) / "uname"
            stub.write_text('#!/bin/sh\ncase "$1" in -s) echo Linux;; -m) echo "$PROFILE_TEST_ARCH";; *) exit 1;; esac\n')
            stub.chmod(0o755)
            env = dict(os.environ, PATH=directory + ":" + os.environ["PATH"],
                       PROFILE_TEST_ARCH=architecture, **{NODE: "stale", TCP: "stale"})
            proc = subprocess.run(
                ["bash", "-euo", "pipefail", "-c",
                 'source "$1"; shift; trnm_ci_select_native_profiles "$@"; '
                 'printf "%s|%s|%s\n" "${TRNM_NODE_INIT_IO_PROFILE:-unset}" '
                 '"${TRNM_TCP_FRAME_PROFILE:-unset}" "$TRNM_CI_NATIVE_PROFILE_SELECTION"', "_", str(HELPER), *args],
                env=env, check=True, capture_output=True, text=True)
            return proc.stdout.strip()

    def test_selected_profiles_are_exact(self):
        for args, expected in [
            (["cargo", "+1.95.0", "test", "-p", "trnm-pon-node", "--all-features"], "selfhost|selfhost"),
            (["cargo", "clippy", "--workspace", "--all-targets", "--all-features"], "selfhost|selfhost"),
            (["cargo", "test", "-p", "trnm-transport", "--all-features"], "unset|selfhost"),
            (["cargo", "test", "-p", "trnm-sqlite-io-boundary", "--all-features"], "selfhost|unset"),
            (["cargo", "test", "-p", "trnm-protocol", "-p", "trnm-pon-node", "--all-features"], "selfhost|selfhost"),
        ]:
            with self.subTest(args=args):
                self.assertEqual(self.select(args), expected + "|requested_not_qualified")
                self.assertEqual(self.select(args, "aarch64"), "unset|unset|unsupported_not_selected")

    def test_default_metadata_unrelated_and_libtest_args_remain_unselected(self):
        for args in (
            ["cargo", "test", "-p", "trnm-pon-node"],
            ["cargo", "metadata", "--workspace", "--all-features"],
            ["cargo", "test", "-p", "trnm-data-availability", "--all-features"],
            ["cargo", "test", "-p", "trnm-pon-node", "--features", "pq-native-openssl"],
            ["cargo", "test", "-p", "trnm-pon-node", "--", "--all-features"],
            ["cargo", "test", "-p", "trnm-worker-agent", "--all-features"],
            ["python3", "--workspace", "--all-features"],
        ):
            with self.subTest(args=args):
                self.assertEqual(self.select(args), "unset|unset|not_selected")

    def test_actual_default_and_forwarding_manifest_declarations(self):
        def features(name):
            return tomllib.loads((ROOT / "trillionnium/crates" / name / "Cargo.toml").read_text())["features"]
        node = features("trnm-pon-node")
        self.assertEqual(node["default"], [])
        self.assertEqual(node["hia-tcp-frame-native"], ["trnm-transport/hia-tcp-frame-native"])
        self.assertEqual(features("trnm-transport"), {"default": [], "hia-tcp-frame-native": ["dep:sha2"]})
        self.assertEqual(features("trnm-data-availability"), {"default": [], "hia-manifest-hash32-native": []})
        worker = features("trnm-worker-agent")
        self.assertEqual(sorted(worker), ["worker-decisions-candidate", "worker-shell-program-candidate",
                                         "worker-task-lock-candidate", "worker-task-state-candidate"])
        self.assertEqual(worker["worker-shell-program-candidate"],
                         ["dep:trnm-worker-task-state-boundary", "trnm-worker-task-state-boundary/shell-program-candidate"])
        self.assertEqual(features("trnm-worker-task-state-boundary"),
                         {"shell-program-candidate": [], "decisions-candidate": [], "task-lock-candidate": []})


if __name__ == "__main__":
    unittest.main()
