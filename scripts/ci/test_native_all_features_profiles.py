#!/usr/bin/env python3
"""Scope guards for explicit x64 all-features commands; not native qualification."""
from pathlib import Path
import hashlib
import os
import re
import subprocess
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / "scripts/ci/native_all_features_profiles.sh"
NODE = "TRNM_NODE_INIT_IO_PROFILE"
TCP = "TRNM_TCP_FRAME_PROFILE"
NONBLOCK = "TRNM_SOCKET_NONBLOCKING_PROFILE"


class NativeAllFeaturesProfiles(unittest.TestCase):
    def select(self, args, architecture="x86_64"):
        # A fake uname is only a branch-selection unit test. Native build
        # scripts still perform their independent HOST/TARGET assertions.
        with tempfile.TemporaryDirectory() as directory:
            stub = Path(directory) / "uname"
            stub.write_text('#!/bin/sh\ncase "$1" in -s) echo Linux;; -m) echo "$PROFILE_TEST_ARCH";; *) exit 1;; esac\n')
            stub.chmod(0o755)
            env = dict(os.environ, PATH=directory + ":" + os.environ["PATH"],
                       PROFILE_TEST_ARCH=architecture, **{NODE: "stale", TCP: "stale", NONBLOCK: "stale"})
            proc = subprocess.run(
                ["bash", "-euo", "pipefail", "-c",
                 'source "$1"; shift; trnm_ci_select_native_profiles "$@"; '
                 'printf "%s|%s|%s|%s\n" "${TRNM_NODE_INIT_IO_PROFILE:-unset}" '
                 '"${TRNM_TCP_FRAME_PROFILE:-unset}" "${TRNM_SOCKET_NONBLOCKING_PROFILE:-unset}" "$TRNM_CI_NATIVE_PROFILE_SELECTION"', "_", str(HELPER), *args],
                env=env, check=True, capture_output=True, text=True)
            return proc.stdout.strip()

    def test_selected_profiles_are_exact(self):
        for args, expected in [
            (["cargo", "+1.95.0", "test", "-p", "trnm-pon-node", "--all-features"], "selfhost|selfhost|selfhost"),
            (["cargo", "clippy", "--workspace", "--all-targets", "--all-features"], "selfhost|selfhost|selfhost"),
            (["cargo", "test", "-p", "trnm-transport", "--all-features"], "unset|selfhost|selfhost"),
            (["cargo", "test", "-p", "trnm-sqlite-io-boundary", "--all-features"], "selfhost|unset|unset"),
            (["cargo", "test", "-p", "trnm-protocol", "-p", "trnm-pon-node", "--all-features"], "selfhost|selfhost|selfhost"),
        ]:
            with self.subTest(args=args):
                self.assertEqual(self.select(args), expected + "|requested_not_qualified")
                self.assertEqual(self.select(args, "aarch64"), "unset|unset|unset|unsupported_not_selected")

    def test_default_metadata_unrelated_and_libtest_args_remain_unselected(self):
        for args in (
            ["cargo", "test", "-p", "trnm-pon-node"],
            ["cargo", "metadata", "--workspace", "--all-features"],
            ["cargo", "test", "-p", "trnm-data-availability", "--all-features"],
            ["cargo", "test", "-p", "trnm-pon-node", "--features", "pq-native-openssl"],
            ["cargo", "test", "-p", "trnm-pon-node", "--", "--all-features"],
            ["cargo", "test", "-p", "trnm-worker-agent", "--all-features"],
            ["cargo", "test", "-p", "trnm-worker-task-state-boundary", "--all-features"],
            ["cargo", "test", "-p", "trnm-transport", "--features", "hia-socket-nonblocking-native"],
            ["cargo", "test", "-p", "trnm-pon-node", "--features", "hia-research-schedule-precheck-native"],
            ["python3", "--workspace", "--all-features"],
        ):
            with self.subTest(args=args):
                self.assertEqual(self.select(args), "unset|unset|unset|not_selected")

    def test_subprocess_selection_does_not_leak_and_optional_worker_is_not_selected(self):
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            cargo = d / "cargo"
            cargo.write_text('#!/bin/sh\nprintf "%s|%s|%s|%s|%s\\n" "$TRNM_NODE_INIT_IO_PROFILE" "$TRNM_TCP_FRAME_PROFILE" "$TRNM_SOCKET_NONBLOCKING_PROFILE" "${TRNM_WORKER_JOURNAL_RECORD_CAPACITY_PROFILE:-unset}" "${TRNM_WORKER_SHELL_PROFILE:-unset}"\n')
            cargo.chmod(0o755)
            uname = d / "uname"
            uname.write_text('#!/bin/sh\ncase "$1" in -s) echo Linux;; -m) echo x86_64;; *) exit 1;; esac\n')
            uname.chmod(0o755)
            env = dict(os.environ, PATH=directory + ":" + os.environ["PATH"],
                       **{NODE:"stale", TCP:"stale", NONBLOCK:"stale"})
            for key in ("TRNM_WORKER_JOURNAL_RECORD_CAPACITY_PROFILE", "TRNM_WORKER_SHELL_PROFILE"):
                env.pop(key, None)
            result = subprocess.run(["bash", "-euo", "pipefail", "-c",
                'source "$1"; trnm_ci_native_cargo "$2" test --workspace --all-features; '
                'printf "%s|%s|%s\n" "$TRNM_NODE_INIT_IO_PROFILE" "$TRNM_TCP_FRAME_PROFILE" "$TRNM_SOCKET_NONBLOCKING_PROFILE"',
                "_", str(HELPER), str(cargo)], env=env, check=True, capture_output=True, text=True)
            self.assertEqual(result.stdout.splitlines(), ["selfhost|selfhost|selfhost|unset|unset",
                                                         "stale|stale|stale"])

    def test_all_eight_inline_scopes_run_exact_shell_and_fail_closed(self):
        workflows = {
            "pon-baseline-diagnostic-readback.yml": 1,
            "pon-branch-encoding-acceptance.yml": 1,
            "pon-legacy-reorg-cost-20261104.yml": 3,
            "pon-original-workspace-large-state-cpu.yml": 1,
            "pon-throughput-evidence.yml": 1,
            "pon-w1-work-security.yml": 1,
        }
        paths = (
            "trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json",
            "trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex",
            "trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json",
            "trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex",
            "trillionnium/crates/trnm-transport/native/tcp_frame_selfhost.manifest",
            "trillionnium/crates/trnm-transport/native/tcp_frame_selfhost.hex",
            "trillionnium/crates/trnm-transport/native/socket_nonblocking_selfhost.manifest",
            "trillionnium/crates/trnm-transport/native/socket_nonblocking_selfhost.hex",
        )
        # Execute the original inline selection shell blocks, not an alternate
        # profile implementation. Files are explicit unit fixtures only;
        # actual native producers and build scripts independently verify bytes.
        pattern = r'(?ms)^([ ]*)if \[ "\$\(uname -s\)" = Linux \] && \[ "\$\(uname -m\)" = x86_64 \]; then\n(?:(?!^\1fi$).)*^\1fi$'
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            subprocess.run(["git", "init", "-q", str(d)], check=True)
            subprocess.run(["git", "-C", str(d), "-c", "user.name=Fixture",
                            "-c", "user.email=fixture@example.invalid", "commit",
                            "--allow-empty", "-qm", "profile selection fixture"], check=True)
            stub = d / "uname"
            stub.write_text('#!/bin/sh\ncase "$1" in -s) echo Linux;; -m) echo "$PROFILE_TEST_ARCH";; -sm) echo "Linux $PROFILE_TEST_ARCH";; *) exit 1;; esac\n')
            stub.chmod(0o755)
            for path in paths:
                f=d/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_text("fixture " + path)
            env = dict(os.environ, PATH=directory + ":" + os.environ["PATH"],
                       **{NODE:"stale", TCP:"stale", NONBLOCK:"stale"})
            for name, count in workflows.items():
                text = (ROOT/".github/workflows"/name).read_text()
                blocks=[m.group(0) for m in re.finditer(pattern,text) if "TRNM_NODE_INIT_IO_PROFILE" in m.group(0)]
                self.assertEqual(len(blocks),count,name)
                for block in blocks:
                    # The unchanged output redirection must use one named original receipt.
                    locations=re.findall(r'} > "\$([A-Z_]+)/([^"]+)"',block)
                    self.assertEqual(len(locations),2)
                    self.assertEqual(locations[0],locations[1])
                    var,file=locations[0]
                    for arch in ("x86_64","aarch64"):
                        with self.subTest(workflow=name,arch=arch):
                            command=block+'\nprintf "%s|%s|%s\\n" "${TRNM_NODE_INIT_IO_PROFILE:-unset}" "${TRNM_TCP_FRAME_PROFILE:-unset}" "${TRNM_SOCKET_NONBLOCKING_PROFILE:-unset}"'
                            proc=subprocess.run(["bash","-euo","pipefail","-c",command],cwd=d,
                                env=env|{var:directory,"PROFILE_TEST_ARCH":arch},capture_output=True,text=True,check=True)
                            receipt=(d/file).read_text()
                            self.assertEqual(proc.stdout.strip(),"selfhost|selfhost|selfhost" if arch=="x86_64" else "unset|unset|unset")
                            if arch=="x86_64":
                                self.assertIn("selection=requested_not_qualified",receipt)
                                self.assertIn("nonblock_profile=selfhost",receipt)
                                for path in paths:
                                    self.assertIn(hashlib.sha256((d/path).read_bytes()).hexdigest()+"  "+path,receipt)
                            else:
                                self.assertIn("selection=unsupported_not_selected",receipt)
                                self.assertIn("nonblock_profile=unset",receipt)
                                self.assertNotIn(paths[-1],receipt)
                            (d/file).unlink()
                    f=d/paths[-1];original=f.read_bytes();f.unlink()
                    failed=subprocess.run(["bash","-euo","pipefail","-c",block],cwd=d,
                        env=env|{var:directory,"PROFILE_TEST_ARCH":"x86_64"},capture_output=True,text=True)
                    self.assertNotEqual(failed.returncode,0)
                    self.assertIn(paths[-1],failed.stderr)
                    (d/file).unlink();f.write_bytes(original)

    def test_actual_default_and_forwarding_manifest_declarations(self):
        def features(name):
            return tomllib.loads((ROOT / "trillionnium/crates" / name / "Cargo.toml").read_text())["features"]
        node = features("trnm-pon-node")
        self.assertEqual(node["default"], [])
        self.assertEqual(node["hia-tcp-frame-native"], ["trnm-transport/hia-tcp-frame-native"])
        self.assertEqual(node["hia-socket-nonblocking-native"], ["trnm-transport/hia-socket-nonblocking-native"])
        self.assertEqual(node["hia-research-schedule-precheck-native"], [])
        self.assertEqual(features("trnm-transport"), {"default": [], "hia-tcp-frame-native": ["dep:sha2"],
                         "hia-socket-nonblocking-native": ["dep:sha2"]})
        self.assertEqual(features("trnm-data-availability"), {"default": [], "hia-manifest-hash32-native": []})
        worker = features("trnm-worker-agent")
        self.assertEqual(sorted(worker), ["worker-decisions-candidate", "worker-journal-record-capacity-candidate",
                                         "worker-shell-program-candidate", "worker-task-lock-candidate",
                                         "worker-task-state-candidate"])
        self.assertEqual(worker["worker-journal-record-capacity-candidate"],
                         ["dep:trnm-worker-task-state-boundary", "trnm-worker-task-state-boundary/journal-record-capacity-candidate"])
        self.assertEqual(worker["worker-shell-program-candidate"],
                         ["dep:trnm-worker-task-state-boundary", "trnm-worker-task-state-boundary/shell-program-candidate"])
        self.assertEqual(features("trnm-worker-task-state-boundary"),
                         {"shell-program-candidate": [], "decisions-candidate": [], "task-lock-candidate": [],
                          "journal-record-capacity-candidate": []})


if __name__ == "__main__":
    unittest.main()
