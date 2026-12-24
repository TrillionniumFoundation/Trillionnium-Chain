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
NODELAY = "TRNM_SOCKET_NODELAY_PROFILE"
PEER = "TRNM_SOCKET_PEER_ADDR_PROFILE"
TIMEOUT = "TRNM_SOCKET_TIMEOUT_PROFILE"
RESERVE = "TRNM_SQLITE_RESERVE_GROWTH_PROFILE"
MEMPOOL = "TRNM_MEMPOOL_QOS_PROFILE"
MARKET = "TRNM_MARKET_REPUTATION_PROFILE"
REQUEST = "TRNM_REQUEST_STATUS_PROFILE"
FRAMING = "TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE"


class NativeAllFeaturesProfiles(unittest.TestCase):
    def select(self, args, architecture="x86_64"):
        # A fake uname is only a branch-selection unit test. Native build
        # scripts still perform their independent HOST/TARGET assertions.
        with tempfile.TemporaryDirectory() as directory:
            stub = Path(directory) / "uname"
            stub.write_text('#!/bin/sh\ncase "$1" in -s) echo Linux;; -m) echo "$PROFILE_TEST_ARCH";; *) exit 1;; esac\n')
            stub.chmod(0o755)
            env = dict(os.environ, PATH=directory + ":" + os.environ["PATH"],
                       PROFILE_TEST_ARCH=architecture, **{NODE: "stale", TCP: "stale", NONBLOCK: "stale", NODELAY: "stale", PEER: "stale", TIMEOUT: "stale", RESERVE: "stale", MEMPOOL: "stale", MARKET: "stale", REQUEST: "stale", FRAMING: "stale"})
            proc = subprocess.run(
                ["bash", "-euo", "pipefail", "-c",
                 'source "$1"; shift; trnm_ci_select_native_profiles "$@"; '
                 'printf "%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s\n" "${TRNM_NODE_INIT_IO_PROFILE:-unset}" '
                 '"${TRNM_TCP_FRAME_PROFILE:-unset}" "${TRNM_SOCKET_NONBLOCKING_PROFILE:-unset}" "${TRNM_SOCKET_NODELAY_PROFILE:-unset}" "${TRNM_SOCKET_PEER_ADDR_PROFILE:-unset}" "${TRNM_SOCKET_TIMEOUT_PROFILE:-unset}" "${TRNM_SQLITE_RESERVE_GROWTH_PROFILE:-unset}" "${TRNM_MEMPOOL_QOS_PROFILE:-unset}" "${TRNM_MARKET_REPUTATION_PROFILE:-unset}" "${TRNM_REQUEST_STATUS_PROFILE:-unset}" "${TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE:-unset}" "$TRNM_CI_NATIVE_PROFILE_SELECTION"', "_", str(HELPER), *args],
                env=env, check=True, capture_output=True, text=True)
            return proc.stdout.strip()

    def test_selected_profiles_are_exact(self):
        for args, expected in [
            (["cargo", "+1.95.0", "test", "-p", "trnm-pon-node", "--all-features"], "selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|unset|unset|unset"),
            (["cargo", "clippy", "--workspace", "--all-targets", "--all-features"], "selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost"),
            (["cargo", "test", "-p", "trnm-transport", "--all-features"], "unset|selfhost|selfhost|selfhost|selfhost|selfhost|unset|unset|unset|unset|unset"),
            (["cargo", "test", "-p", "trnm-sqlite-io-boundary", "--all-features"], "selfhost|unset|unset|unset|unset|unset|selfhost|unset|unset|unset|unset"),
            (["cargo", "test", "--package=trnm-sqlite-io-boundary", "--all-features"], "selfhost|unset|unset|unset|unset|unset|selfhost|unset|unset|unset|unset"),
            (["cargo", "test", "-p", "trnm-protocol", "-p", "trnm-pon-node", "--all-features"], "selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|unset|unset|unset"),
            (["cargo", "test", "-p", "trnm-mempool", "--all-features"], "unset|unset|unset|unset|unset|unset|unset|selfhost|unset|unset|unset"),
            (["cargo", "check", "--package=trnm-types", "--all-features"], "unset|unset|unset|unset|unset|unset|unset|unset|selfhost|selfhost|unset"),
            (["cargo", "test", "-ptrnm-mempool", "-ptrnm-types", "--all-features"], "unset|unset|unset|unset|unset|unset|unset|selfhost|selfhost|selfhost|unset"),
            (["cargo", "test", "-p", "trnm-worker-agent", "--all-features"], "unset|unset|unset|unset|unset|unset|unset|unset|unset|unset|selfhost"),
            (["cargo", "check", "--package=trnm-worker-task-state-boundary", "--all-features"], "unset|unset|unset|unset|unset|unset|unset|unset|unset|unset|selfhost"),
            (["cargo", "test", "-ptrnm-worker-agent", "-ptrnm-types", "--all-features"], "unset|unset|unset|unset|unset|unset|unset|unset|selfhost|selfhost|selfhost"),
        ]:
            with self.subTest(args=args):
                self.assertEqual(self.select(args), expected + "|requested_not_qualified")
                self.assertEqual(self.select(args, "aarch64"), "unset|unset|unset|unset|unset|unset|unset|unset|unset|unset|unset|unsupported_not_selected")

    def test_default_metadata_unrelated_and_libtest_args_remain_unselected(self):
        for args in (
            ["cargo", "test", "-p", "trnm-pon-node"],
            ["cargo", "metadata", "--workspace", "--all-features"],
            ["cargo", "test", "-p", "trnm-data-availability", "--all-features"],
            ["cargo", "test", "-p", "trnm-pon-node", "--features", "pq-native-openssl"],
            ["cargo", "test", "-p", "trnm-pon-node", "--", "--all-features"],
            ["cargo", "test", "-p", "trnm-worker-agent", "--features", "worker-journal-byte-extent-candidate"],
            ["cargo", "test", "-p", "trnm-worker-agent", "--features", "worker-journal-append-line-break-candidate"],
            ["cargo", "test", "-p", "trnm-worker-agent", "--features", "worker-journal-blank-record-candidate"],
            ["cargo", "test", "-p", "trnm-worker-agent", "--features", "worker-journal-read-framing-candidate"],
            ["cargo", "test", "-p", "trnm-transport", "--features", "hia-socket-nonblocking-native"],
            ["cargo", "test", "-p", "trnm-transport", "--features", "hia-socket-nodelay-native"],
            ["cargo", "test", "-p", "trnm-transport", "--features", "hia-socket-peer-addr-native"],
            ["cargo", "test", "-p", "trnm-transport", "--features", "hia-socket-timeout-native"],
            ["cargo", "test", "-p", "trnm-pon-node", "--features", "hia-research-schedule-precheck-native"],
            ["cargo", "test", "-p", "trnm-sqlite-io-boundary", "--features", "hia-sqlite-reserve-growth-native"],
            ["cargo", "test", "-p", "trnm-mempool"],
            ["cargo", "test", "-p", "trnm-types", "--features", "hia-market-reputation-native"],
            ["cargo", "test", "-p", "trnm-types", "--features", "hia-request-status-native"],
            ["cargo", "test", "-p", "trnm-mempool", "--features", "hia-mempool-qos-native"],
            ["python3", "--workspace", "--all-features"],
        ):
            with self.subTest(args=args):
                self.assertEqual(self.select(args), "unset|unset|unset|unset|unset|unset|unset|unset|unset|unset|unset|not_selected")

    def test_feature_only_da_crypto_bridge_require_no_custom_env_profile(self):
        # These are profile-helper controls, not cross-target build approval.
        # Their Cargo features select the native link independently; on an
        # unsupported target the actual build scripts still reject selection.
        for package in ("trnm-data-availability", "trnm-crypto-primitives", "trnm-pq-public-verify-bridge"):
            for architecture in ("x86_64", "aarch64"):
                with self.subTest(package=package, architecture=architecture):
                    for command in (["cargo", "test", "-p", package],
                                    ["cargo", "test", "-p", package, "--all-features"]):
                        self.assertEqual(self.select(command, architecture),
                                         "unset|unset|unset|unset|unset|unset|unset|unset|unset|unset|unset|not_selected")
        mixed = ["cargo", "clippy", "-p", "trnm-data-availability",
                 "-p", "trnm-crypto-primitives", "-p", "trnm-pon-node", "--all-features"]
        self.assertEqual(self.select(mixed), "selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|unset|unset|unset|requested_not_qualified")
        self.assertEqual(self.select(mixed, "aarch64"), "unset|unset|unset|unset|unset|unset|unset|unset|unset|unset|unset|unsupported_not_selected")

    def test_subprocess_selection_does_not_leak_and_optional_worker_is_not_selected(self):
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            cargo = d / "cargo"
            cargo.write_text('#!/bin/sh\nprintf "%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s\\n" "$TRNM_NODE_INIT_IO_PROFILE" "$TRNM_TCP_FRAME_PROFILE" "$TRNM_SOCKET_NONBLOCKING_PROFILE" "$TRNM_SOCKET_NODELAY_PROFILE" "$TRNM_SOCKET_PEER_ADDR_PROFILE" "$TRNM_SOCKET_TIMEOUT_PROFILE" "$TRNM_SQLITE_RESERVE_GROWTH_PROFILE" "$TRNM_MEMPOOL_QOS_PROFILE" "$TRNM_MARKET_REPUTATION_PROFILE" "$TRNM_REQUEST_STATUS_PROFILE" "$TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE" "${TRNM_WORKER_JOURNAL_RECORD_CAPACITY_PROFILE:-unset}" "${TRNM_WORKER_SHELL_PROFILE:-unset}" "${TRNM_WORKER_JOURNAL_BYTE_EXTENT_PROFILE:-unset}"\n')
            cargo.chmod(0o755)
            uname = d / "uname"
            uname.write_text('#!/bin/sh\ncase "$1" in -s) echo Linux;; -m) echo x86_64;; *) exit 1;; esac\n')
            uname.chmod(0o755)
            env = dict(os.environ, PATH=directory + ":" + os.environ["PATH"],
                       **{NODE:"stale", TCP:"stale", NONBLOCK:"stale", NODELAY:"stale", PEER:"stale", TIMEOUT:"stale", RESERVE:"stale", MEMPOOL:"stale", MARKET:"stale", REQUEST:"stale", FRAMING:"stale"})
            for key in ("TRNM_WORKER_JOURNAL_RECORD_CAPACITY_PROFILE", "TRNM_WORKER_SHELL_PROFILE", "TRNM_WORKER_JOURNAL_BYTE_EXTENT_PROFILE"):
                env.pop(key, None)
            result = subprocess.run(["bash", "-euo", "pipefail", "-c",
                'source "$1"; trnm_ci_native_cargo "$2" test --workspace --all-features; '
                'printf "%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s\n" "$TRNM_NODE_INIT_IO_PROFILE" "$TRNM_TCP_FRAME_PROFILE" "$TRNM_SOCKET_NONBLOCKING_PROFILE" "$TRNM_SOCKET_NODELAY_PROFILE" "$TRNM_SOCKET_PEER_ADDR_PROFILE" "$TRNM_SOCKET_TIMEOUT_PROFILE" "$TRNM_SQLITE_RESERVE_GROWTH_PROFILE" "$TRNM_MEMPOOL_QOS_PROFILE" "$TRNM_MARKET_REPUTATION_PROFILE" "$TRNM_REQUEST_STATUS_PROFILE" "$TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE"',
                "_", str(HELPER), str(cargo)], env=env, check=True, capture_output=True, text=True)
            self.assertEqual(result.stdout.splitlines(), ["selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|unset|unset|unset",
                                                         "stale|stale|stale|stale|stale|stale|stale|stale|stale|stale|stale"])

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
            "trillionnium/crates/trnm-sqlite-io-boundary/native/reserve_growth_selfhost.manifest",
            "trillionnium/crates/trnm-sqlite-io-boundary/native/reserve_growth_selfhost.hex",
            "trillionnium/crates/trnm-transport/native/tcp_frame_selfhost.manifest",
            "trillionnium/crates/trnm-transport/native/tcp_frame_selfhost.hex",
            "trillionnium/crates/trnm-transport/native/socket_nonblocking_selfhost.manifest",
            "trillionnium/crates/trnm-transport/native/socket_nonblocking_selfhost.hex",
            "trillionnium/crates/trnm-transport/native/socket_nodelay_selfhost.manifest",
            "trillionnium/crates/trnm-transport/native/socket_nodelay_selfhost.hex",
            "trillionnium/crates/trnm-transport/native/socket_peer_addr_selfhost.manifest",
            "trillionnium/crates/trnm-transport/native/socket_peer_addr_selfhost.hex",
            "trillionnium/crates/trnm-transport/native/socket_timeout_selfhost.manifest",
            "trillionnium/crates/trnm-transport/native/socket_timeout_selfhost.hex",
            "trillionnium/crates/trnm-mempool/native/mempool_qos_selfhost.manifest",
            "trillionnium/crates/trnm-mempool/native/mempool_qos_selfhost.hex",
            "trillionnium/crates/trnm-types/native/market_reputation_selfhost.manifest",
            "trillionnium/crates/trnm-types/native/market_reputation_selfhost.hex",
            "trillionnium/crates/trnm-types/native/request_status_selfhost.manifest",
            "trillionnium/crates/trnm-types/native/request_status_selfhost.hex",
            "trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_archive.hex",
            "trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_binding.rs",
            "trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_manifest.json",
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
                       **{NODE:"stale", TCP:"stale", NONBLOCK:"stale", NODELAY:"stale", PEER:"stale", TIMEOUT:"stale", RESERVE:"stale", MEMPOOL:"stale", MARKET:"stale", REQUEST:"stale", FRAMING:"stale"})
            for name, count in workflows.items():
                text = (ROOT/".github/workflows"/name).read_text()
                blocks=[m.group(0) for m in re.finditer(pattern,text) if "TRNM_NODE_INIT_IO_PROFILE" in m.group(0)]
                self.assertEqual(len(blocks),count,name)
                for index, block in enumerate(blocks):
                    workspace = name in ("pon-original-workspace-large-state-cpu.yml", "pon-legacy-reorg-cost-20261104.yml") and index == 0
                    scoped_paths = paths if workspace else paths[:-7]
                    # The unchanged output redirection must use one named original receipt.
                    locations=re.findall(r'} > "\$([A-Z_]+)/([^"]+)"',block)
                    self.assertEqual(len(locations),2)
                    self.assertEqual(locations[0],locations[1])
                    var,file=locations[0]
                    for arch in ("x86_64","aarch64"):
                        with self.subTest(workflow=name,arch=arch):
                            command=block+'\nprintf "%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s\\n" "${TRNM_NODE_INIT_IO_PROFILE:-unset}" "${TRNM_TCP_FRAME_PROFILE:-unset}" "${TRNM_SOCKET_NONBLOCKING_PROFILE:-unset}" "${TRNM_SOCKET_NODELAY_PROFILE:-unset}" "${TRNM_SOCKET_PEER_ADDR_PROFILE:-unset}" "${TRNM_SOCKET_TIMEOUT_PROFILE:-unset}" "${TRNM_SQLITE_RESERVE_GROWTH_PROFILE:-unset}" "${TRNM_MEMPOOL_QOS_PROFILE:-unset}" "${TRNM_MARKET_REPUTATION_PROFILE:-unset}" "${TRNM_REQUEST_STATUS_PROFILE:-unset}" "${TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE:-unset}"'
                            proc=subprocess.run(["bash","-euo","pipefail","-c",command],cwd=d,
                                env=env|{var:directory,"PROFILE_TEST_ARCH":arch},capture_output=True,text=True,check=True)
                            receipt=(d/file).read_text()
                            self.assertEqual(proc.stdout.strip(), ("selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|selfhost|" + ("|".join(["selfhost" if workspace else "unset"] * 3))) if arch=="x86_64" else "unset|unset|unset|unset|unset|unset|unset|unset|unset|unset|unset")
                            if arch=="x86_64":
                                self.assertIn("selection=requested_not_qualified",receipt)
                                self.assertIn("nonblock_profile=selfhost",receipt)
                                self.assertIn("nodelay_profile=selfhost",receipt)
                                self.assertIn("peer_addr_profile=selfhost",receipt)
                                self.assertIn("timeout_profile=selfhost",receipt)
                                self.assertIn("reserve_growth_profile=selfhost",receipt)
                                self.assertIn("mempool_qos_profile=selfhost",receipt)
                                self.assertIn("market_reputation_profile=" + ("selfhost" if workspace else "unset"),receipt)
                                self.assertIn("request_status_profile=" + ("selfhost" if workspace else "unset"),receipt)
                                self.assertIn("worker_journal_read_framing_profile=" + ("selfhost" if workspace else "unset"),receipt)
                                for path in scoped_paths:
                                    self.assertIn(hashlib.sha256((d/path).read_bytes()).hexdigest()+"  "+path,receipt)
                                if not workspace:
                                    for path in paths[-7:]: self.assertNotIn(path, receipt)
                            else:
                                self.assertIn("selection=unsupported_not_selected",receipt)
                                self.assertIn("nonblock_profile=unset",receipt)
                                self.assertIn("nodelay_profile=unset",receipt)
                                self.assertIn("peer_addr_profile=unset",receipt)
                                self.assertIn("timeout_profile=unset",receipt)
                                self.assertIn("reserve_growth_profile=unset",receipt)
                                self.assertIn("mempool_qos_profile=unset",receipt)
                                self.assertIn("market_reputation_profile=unset",receipt)
                                self.assertIn("request_status_profile=unset",receipt)
                                self.assertIn("worker_journal_read_framing_profile=unset",receipt)
                                for path in paths[4:6]+paths[-16:]:
                                    self.assertNotIn(path,receipt)
                            (d/file).unlink()
                    # Preserve the original nonblocking missing-hex control
                    # and independently refuse new profile artifacts.
                    for missing in scoped_paths[4:6]+scoped_paths[9:]:
                        f=d/missing;original=f.read_bytes();f.unlink()
                        failed=subprocess.run(["bash","-euo","pipefail","-c",block],cwd=d,
                            env=env|{var:directory,"PROFILE_TEST_ARCH":"x86_64"},capture_output=True,text=True)
                        self.assertNotEqual(failed.returncode,0)
                        self.assertIn(missing,failed.stderr)
                        (d/file).unlink();f.write_bytes(original)
            # The common wrapper independently emits only this command's eleven
            # profiles. Its receipt must refuse missing new/retained artifacts
            # and a reused output (no global environment or qualification).
            receipt_path=d/"helper-receipt.txt"
            command='source "$1"; trnm_ci_select_native_profiles cargo test --workspace --all-features; trnm_ci_native_profile_receipt "$2"'
            args=["bash","-euo","pipefail","-c",command,"_",str(HELPER),str(receipt_path)]
            actual_env=env|{"PROFILE_TEST_ARCH":"x86_64"}
            subprocess.run(args,cwd=d,env=actual_env,capture_output=True,text=True,check=True)
            common=receipt_path.read_text()
            for path in paths:
                self.assertIn(hashlib.sha256((d/path).read_bytes()).hexdigest()+"  "+path,common)
            for profile in ("nonblock_profile","nodelay_profile","peer_addr_profile","timeout_profile","reserve_growth_profile","mempool_qos_profile","market_reputation_profile","request_status_profile","worker_journal_read_framing_profile"):
                self.assertIn(profile+"=selfhost",common)
            repeat=subprocess.run(args,cwd=d,env=actual_env,capture_output=True,text=True)
            self.assertNotEqual(repeat.returncode,0)
            receipt_path.unlink()
            for missing in paths[4:6]+paths[-16:]:
                f=d/missing;original=f.read_bytes();f.unlink()
                failed=subprocess.run(args,cwd=d,env=actual_env,capture_output=True,text=True)
                self.assertNotEqual(failed.returncode,0)
                self.assertIn(missing,failed.stderr)
                receipt_path.unlink();f.write_bytes(original)
            # Transport-only selection has no reserve-growth dependency: the
            # actual helper must leave its profile unset and never read its artifacts.
            reserve_paths = paths[4:6] + paths[-9:]
            for path in reserve_paths:
                (d/path).unlink()
            transport_args = ["bash","-euo","pipefail","-c",
                'source "$1"; trnm_ci_select_native_profiles cargo test -p trnm-transport --all-features; trnm_ci_native_profile_receipt "$2"',
                "_",str(HELPER),str(receipt_path)]
            subprocess.run(transport_args,cwd=d,env=actual_env,capture_output=True,text=True,check=True)
            transport_receipt = receipt_path.read_text()
            self.assertIn("reserve_growth_profile=unset",transport_receipt)
            self.assertIn("mempool_qos_profile=unset",transport_receipt)
            self.assertIn("market_reputation_profile=unset",transport_receipt)
            self.assertIn("request_status_profile=unset",transport_receipt)
            self.assertIn("worker_journal_read_framing_profile=unset",transport_receipt)
            for path in reserve_paths:
                self.assertNotIn(path,transport_receipt)

    def test_new_direct_profiles_read_only_their_own_artifact_pairs(self):
        scopes = (
            ("trnm-mempool", "mempool_qos_profile", "market_reputation_profile",
             "trnm-mempool/native/mempool_qos_selfhost"),
            ("trnm-types", "market_reputation_profile", "mempool_qos_profile",
             "trnm-types/native/market_reputation_selfhost"),
            ("trnm-worker-agent", "worker_journal_read_framing_profile", "mempool_qos_profile", None),
            ("trnm-worker-task-state-boundary", "worker_journal_read_framing_profile", "market_reputation_profile", None),
        )
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            subprocess.run(["git", "init", "-q", str(d)], check=True)
            subprocess.run(["git", "-C", str(d), "-c", "user.name=Fixture",
                            "-c", "user.email=fixture@example.invalid", "commit",
                            "--allow-empty", "-qm", "direct scope fixture"], check=True)
            stub = d / "uname"
            stub.write_text('#!/bin/sh\ncase "$1" in -s) echo Linux;; -m) echo x86_64;; -sm) echo "Linux x86_64";; *) exit 1;; esac\n')
            stub.chmod(0o755)
            env = dict(os.environ, PATH=directory + ":" + os.environ["PATH"],
                       **{MEMPOOL: "stale", MARKET: "stale", REQUEST: "stale", FRAMING: "stale"})
            for package, chosen, other, root in scopes:
                with self.subTest(package=package):
                    files = ([d / ("trillionnium/crates/" + root + ext) for ext in (".manifest", ".hex")] if root else [d / name for name in ('trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_manifest.json')])
                    if package == "trnm-types":
                        files += [d / name for name in ('trillionnium/crates/trnm-types/native/request_status_selfhost.manifest', 'trillionnium/crates/trnm-types/native/request_status_selfhost.hex')]
                    for path in files:
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_text("fixture " + path.name)
                    output = d / "direct-profile-receipt.txt"
                    args = ["bash", "-euo", "pipefail", "-c",
                            'source "$1"; trnm_ci_select_native_profiles cargo test -p "$2" --all-features; trnm_ci_native_profile_receipt "$3"',
                            "_", str(HELPER), package, str(output)]
                    subprocess.run(args, env=env, cwd=d, check=True, capture_output=True)
                    receipt = output.read_text()
                    self.assertIn(chosen + "=selfhost", receipt)
                    self.assertIn(other + "=unset", receipt)
                    self.assertIn("request_status_profile=" + ("selfhost" if package == "trnm-types" else "unset"), receipt)
                    self.assertIn("worker_journal_read_framing_profile=" + ("selfhost" if package.startswith("trnm-worker-") else "unset"), receipt)
                    self.assertIn("node_profile=unset", receipt)
                    self.assertIn("tcp_profile=unset", receipt)
                    for path in files:
                        self.assertIn(hashlib.sha256(path.read_bytes()).hexdigest() + "  " + str(path.relative_to(d)), receipt)
                    output.unlink()
                    for missing in files:
                        original = missing.read_bytes(); missing.unlink()
                        failed = subprocess.run(args, env=env, cwd=d, capture_output=True, text=True)
                        self.assertNotEqual(failed.returncode, 0)
                        self.assertIn(str(missing.relative_to(d)), failed.stderr)
                        output.unlink(); missing.write_bytes(original)
                    for path in files:
                        path.unlink()

    def test_actual_default_and_forwarding_manifest_declarations(self):
        def features(name):
            return tomllib.loads((ROOT / "trillionnium/crates" / name / "Cargo.toml").read_text())["features"]
        node = features("trnm-pon-node")
        self.assertEqual(node["default"], [])
        self.assertEqual(node["hia-mempool-qos-native"], ["trnm-mempool/hia-mempool-qos-native"])
        self.assertNotIn("hia-market-reputation-native", node)
        self.assertNotIn("hia-request-status-native", node)
        self.assertEqual(features("trnm-mempool"), {"default": [], "hia-mempool-qos-native": ["dep:sha2"]})
        self.assertEqual(features("trnm-types"), {"default": [], "hia-market-reputation-native": ["dep:sha2"], "hia-request-status-native": ["dep:sha2"]})
        self.assertEqual(node["hia-tcp-frame-native"], ["trnm-transport/hia-tcp-frame-native"])
        self.assertEqual(node["hia-socket-nonblocking-native"], ["trnm-transport/hia-socket-nonblocking-native"])
        self.assertEqual(node["hia-socket-nodelay-native"], ["trnm-transport/hia-socket-nodelay-native"])
        self.assertEqual(node["hia-socket-peer-addr-native"], ["trnm-transport/hia-socket-peer-addr-native"])
        self.assertEqual(node["hia-socket-timeout-native"], ["trnm-transport/hia-socket-timeout-native"])
        self.assertEqual(node["hia-research-schedule-precheck-native"], [])
        self.assertEqual(node["hia-sqlite-reserve-growth-native"], ["trnm-sqlite-io-boundary/hia-sqlite-reserve-growth-native"])
        self.assertEqual(features("trnm-sqlite-io-boundary"), {"default": [], "hia-node-init-io-native": [], "hia-sqlite-reserve-growth-native": []})
        self.assertEqual(features("trnm-transport"), {"default": [], "hia-tcp-frame-native": ["dep:sha2"],
                         "hia-socket-nonblocking-native": ["dep:sha2"], "hia-socket-nodelay-native": ["dep:sha2"],
                         "hia-socket-peer-addr-native": ["dep:sha2"], "hia-socket-timeout-native": ["dep:sha2"]})
        self.assertEqual(features("trnm-data-availability"), {"default": [], "hia-manifest-hash32-native": [],
                         "hia-pq-public-key-id-native": [],
                         "hia-pq-public-verify-native": ["trnm-crypto-primitives/hia-pq-public-verify-native"]})
        self.assertEqual(features("trnm-crypto-primitives"), {"default": [],
                         "w1-selfhost-transcript": ["dep:trnm-w1-tile-bridge"],
                         "pq-native-openssl": ["dep:openssl"],
                         "hia-pq-public-verify-native": ["dep:trnm-pq-public-verify-bridge",
                                                        "trnm-pq-public-verify-bridge/selfhost-linux-x64-v1"]})
        self.assertEqual(features("trnm-pq-public-verify-bridge"), {"default": [], "selfhost-linux-x64-v1": []})
        self.assertNotIn("hia-pq-public-key-id-native", node)
        self.assertNotIn("hia-pq-public-verify-native", node)
        workspace = tomllib.loads((ROOT / "trillionnium/Cargo.toml").read_text())["workspace"]
        self.assertEqual(workspace["members"].count("crates/trnm-pq-public-verify-bridge"), 1)
        worker = features("trnm-worker-agent")
        self.assertEqual(sorted(worker), ["worker-decisions-candidate", "worker-journal-append-line-break-candidate", "worker-journal-blank-record-candidate",
                                         "worker-journal-byte-extent-candidate", "worker-journal-read-framing-candidate", "worker-journal-record-capacity-candidate",
                                         "worker-shell-program-candidate", "worker-task-lock-candidate",
                                         "worker-task-state-candidate"])
        self.assertEqual(worker["worker-journal-append-line-break-candidate"],
                         ["dep:trnm-worker-task-state-boundary", "trnm-worker-task-state-boundary/journal-append-line-break-candidate"])
        self.assertEqual(worker["worker-journal-blank-record-candidate"],
                         ["dep:trnm-worker-task-state-boundary", "trnm-worker-task-state-boundary/journal-blank-record-candidate"])
        self.assertEqual(worker["worker-journal-read-framing-candidate"],
                         ["dep:trnm-worker-task-state-boundary", "trnm-worker-task-state-boundary/journal-read-framing-candidate"])
        self.assertNotIn("hia-request-status-native", worker)
        self.assertEqual(worker["worker-journal-byte-extent-candidate"],
                         ["dep:trnm-worker-task-state-boundary", "trnm-worker-task-state-boundary/journal-byte-extent-candidate"])
        self.assertEqual(worker["worker-journal-record-capacity-candidate"],
                         ["dep:trnm-worker-task-state-boundary", "trnm-worker-task-state-boundary/journal-record-capacity-candidate"])
        self.assertEqual(worker["worker-shell-program-candidate"],
                         ["dep:trnm-worker-task-state-boundary", "trnm-worker-task-state-boundary/shell-program-candidate"])
        self.assertEqual(features("trnm-worker-task-state-boundary"),
                         {"shell-program-candidate": [], "decisions-candidate": [], "task-lock-candidate": [],
                          "journal-record-capacity-candidate": [], "journal-byte-extent-candidate": [],
                          "journal-append-line-break-candidate": [], "journal-blank-record-candidate": [], "journal-read-framing-candidate": []})


if __name__ == "__main__":
    unittest.main()
