"""Actual original Node open description acquires an inherited HIA flock."""
from hashlib import sha256
import fcntl
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from hia.tests import sqlite_node_init_composition_probe as composition
from hia.tests import sqlite_node_init_dir_sync_probe as dirsync
from hia.tests import sqlite_node_init_marker_encode_probe as encoder
from hia.tests import sqlite_node_init_marker_probe as marker
from hia.tests import sqlite_node_init_marker_write_probe as writer
from hia.tests import sqlite_canonical_scalar_probe as canonical_scalar
from hia.tests import sqlite_canonical_object_probe as canonical_object
from hia.tests import sqlite_historical_after_probe as historical_after
from hia.tests import sqlite_admission_delta_encode_probe as admission_delta_encode
from hia.tests import sqlite_admission_snapshot_encode_probe as admission_snapshot_encode
from hia.tests import sqlite_cold_snapshot_decode_probe as cold_snapshot_decode
from hia.tests import sqlite_legacy_activation_kda_probe as legacy_activation_kda
from hia.tests import sqlite_auth_archive_body_probe as auth_archive_body
from hia.tests import sqlite_auth_terminal_rcl_probe as auth_terminal_rcl
from hia.tests import sqlite_auth_pending_rcl_probe as auth_pending_rcl
from hia.tests import sqlite_auth_cancelled_rcl_probe as auth_cancelled_rcl
from hia.tests import sqlite_auth_rcl_composed_probe as auth_rcl_composed
from hia.tests import sqlite_auth_persistence_smh_probe as auth_persistence_smh
from hia.tests import sqlite_auth_delta_root_probe as auth_delta_root
from hia.tests import sqlite_auth_delta_frontier_probe as auth_delta_frontier
from hia.tests import sqlite_delta_option_bytes_json_probe as delta_option_bytes
from hia.tests import sqlite_delta_tuple_json_probe as delta_tuple
from hia.tests import sqlite_auth_delta_wide_probe as delta_wide
from hia.tests import sqlite_auth_delta_writer_probe as auth_delta_writer
from hia.tests import sqlite_auth_borrowed_rows_probe as auth_borrowed_rows
from hia.tests import sqlite_auth_borrowed_rows_structure_probe as auth_borrowed_structure
from hia.tests import sqlite_authenticated_replay_carry as auth_carry
from hia.tests import sqlite_state_row_checks_probe as row_checks
from hia.tests import node_next_nonce_projection_probe as nonce_projection
from hia.tests import sqlite_node_metadata_equal_probe as metadata_equal
from hia.tests import sqlite_node_postopen_metadata_probe as postopen
from hia.tests import sqlite_node_schema_equal_probe as schema_equal
from hia.tests import test_sqlite_node_lock_acquire as fixed
from hia.tests.test_node_history_persistent_full_owner import retained

ROOT = fixed.ROOT
PLATFORM = ROOT / "hia/platform/sqlite_node_lock_handoff"
SOURCE = PLATFORM / "emit.hepta"
SOURCE_SHA = "d5a7fde9482439643b962c36db4b3b12f6b335fc28a46ebc3dbd5929a880e1ff"
IMAGE_SHA = "2574a00afccf409e5260cc5d3243bcbc1d6bbc6d44b1ac53836e24e14419446b"
DRIVER = Path(__file__).with_name("rust_sqlite_node_lock_handoff.rs")
EXTENT = 439
TAIL = b"OLF1owner.lock\x00"
SELECT = "store::native_ancestry_tests::private_original_node_lock_uses_retained_hia_open_description"
ORIGINAL = b"""            .open(&lock)?;
        owner
            .try_lock_exclusive()"""
HOOK = b"""        #[cfg(test)]
        native_ancestry_tests::compare_inherited_node_lock(&owner, &directory)?;
"""


class SqliteNodeLockHandoff(unittest.TestCase):
    def test_original_open_description_holds_native_acquired_lock(self):
        with tempfile.TemporaryDirectory(prefix="trnm-original-hia-lock-handoff-") as tmp:
            t = Path(tmp)
            reference = fixed.reconstruct(t, PLATFORM)
            self.assertEqual(sha256(reference).hexdigest(), IMAGE_SHA)
            images = fixed.metadata.SqliteNodeMetadata().emit(t, SOURCE, SOURCE_SHA, IMAGE_SHA, TAIL, EXTENT)
            first, second = (t / tag for tag in ("first", "second"))
            for directory in (first, second):
                directory.mkdir(mode=0o700)
                (directory / "owner.lock").touch(mode=0o600)
            for image in images.values():
                self.assertEqual(reference, image.read_bytes())
                # A real plain descriptor for the wrong directory, even
                # under the same literal leaf, cannot acquire its lock.
                with (first / "owner.lock").open("rb") as file:
                    result = subprocess.run([image], stdin=file, cwd=second,
                                            env={}, timeout=3, capture_output=True)
                    self.assertEqual((result.returncode, result.stdout, result.stderr), (70, b"", b""))
                    duplicate_independent = (first / "owner.lock").open("rb")
                    with duplicate_independent:
                        fcntl.flock(duplicate_independent, fcntl.LOCK_EX | fcntl.LOCK_NB)
                unbound = subprocess.run([image], input=b"", cwd=first, env={}, timeout=3,
                                         capture_output=True)
                self.assertEqual((unbound.returncode, unbound.stdout, unbound.stderr), (70, b"", b""))

            marker_image, marker_images = marker.prepare(self, t)
            postopen_images = postopen.prepare(t)
            writer_image, writer_images = writer.prepare(self, t)
            dirsync_image, dirsync_images = dirsync.prepare(self, t)
            workspace, pinned = fixed.metadata.make_overlay(t)
            [(store, stable), (helper, old_probe)] = pinned
            include = b"\n".join([b"", DRIVER.read_bytes(), marker.DRIVER.read_bytes(), encoder.DRIVER.read_bytes(), writer.DRIVER.read_bytes(), dirsync.DRIVER.read_bytes(), composition.DRIVER.read_bytes(), schema_equal.DRIVER.read_bytes(), metadata_equal.DRIVER.read_bytes(), nonce_projection.DRIVER.read_bytes(), row_checks.DRIVER.read_bytes(), canonical_scalar.DRIVER.read_bytes(), canonical_object.DRIVER.read_bytes(), historical_after.DRIVER.read_bytes(), Path(__file__).with_name("rust_sqlite_authenticated_replay_carry.rs").read_bytes(), admission_delta_encode.DRIVER.read_bytes(), admission_snapshot_encode.DRIVER.read_bytes(), cold_snapshot_decode.DRIVER.read_bytes(), legacy_activation_kda.DRIVER.read_bytes(), auth_archive_body.DRIVER.read_bytes(), auth_persistence_smh.DRIVER.read_bytes(), auth_delta_writer.TEST.read_bytes(), postopen.DRIVER.read_bytes(), auth_borrowed_rows.TEST.read_bytes()])
            observed = postopen.instrument(stable)
            changed = observed.replace(ORIGINAL, ORIGINAL.replace(b"        owner\n", HOOK+b"        owner\n"), 1)
            if observed.count(ORIGINAL) != 1 or changed.replace(HOOK, b"", 1) != observed:
                raise ValueError("Original exact owner open/lock boundary changed")
            changed = schema_equal.instrument(dirsync.instrument(writer.instrument(encoder.instrument(marker.instrument(changed)))))
            changed = metadata_equal.instrument(changed)
            changed = nonce_projection.instrument(changed)
            changed = row_checks.instrument(changed)
            changed = canonical_scalar.instrument(changed)
            changed = canonical_object.instrument(changed)
            changed = historical_after.instrument(changed)
            changed = auth_carry.instrument_store(changed)
            changed = admission_delta_encode.instrument(changed)
            changed = admission_snapshot_encode.instrument(changed)
            changed = cold_snapshot_decode.instrument(changed)
            changed = legacy_activation_kda.instrument(changed)
            changed = auth_persistence_smh.instrument(auth_archive_body.instrument_store(changed))
            auth_source = workspace / auth_carry.AUTH
            original_auth = auth_source.read_bytes()
            self.assertEqual(original_auth, (fixed.ROOT / auth_carry.AUTH).read_bytes())
            changed_auth = auth_carry.instrument_auth(original_auth)
            changed_auth = auth_archive_body.instrument_auth(changed_auth)
            changed_auth = auth_delta_writer.instrument_auth(changed_auth)
            auth_borrowed_rows.instrument_boundary(workspace)
            changed_auth = auth_borrowed_rows.instrument_auth(changed_auth)
            changed_auth = changed_auth + b"\n#[cfg(test)]\n" + auth_delta_root.DRIVER.read_bytes()
            changed_auth = changed_auth + b"\n#[cfg(test)]\n" + auth_delta_frontier.DRIVER.read_bytes()
            changed_auth = changed_auth + b"\n#[cfg(test)]\n" + delta_option_bytes.DRIVER.read_bytes()
            changed_auth = changed_auth + b"\n#[cfg(test)]\n" + delta_tuple.DRIVER.read_bytes()
            changed_auth = changed_auth + b"\n#[cfg(test)]\n" + delta_wide.DRIVER.read_bytes()
            auth_source.write_bytes(changed_auth)
            archive_source = workspace / auth_archive_body.ARCHIVE
            original_archive = archive_source.read_bytes()
            self.assertEqual(original_archive, (fixed.ROOT / auth_archive_body.ARCHIVE).read_bytes())
            changed_archive = auth_archive_body.instrument_archive(original_archive)
            archive_source.write_bytes(changed_archive)
            original_rcl = workspace / auth_terminal_rcl.ORIGINAL_RCL
            original_rcl_tests = workspace / auth_terminal_rcl.ORIGINAL_TESTS
            raw_rcl, raw_tests = original_rcl.read_bytes(), original_rcl_tests.read_bytes()
            self.assertEqual(raw_rcl, (fixed.ROOT / auth_terminal_rcl.ORIGINAL_RCL).read_bytes())
            self.assertEqual(raw_tests, (fixed.ROOT / auth_terminal_rcl.ORIGINAL_TESTS).read_bytes())
            changed_rcl = auth_cancelled_rcl.instrument(auth_pending_rcl.instrument(
                auth_terminal_rcl.instrument(raw_rcl)))
            changed_rcl_tests = (raw_tests + b"\n" + auth_terminal_rcl.DRIVER.read_bytes()
                                 + b"\n" + auth_pending_rcl.DRIVER.read_bytes()
                                 + b"\n" + auth_cancelled_rcl.DRIVER.read_bytes()
                                 + b"\n" + auth_rcl_composed.DRIVER.read_bytes())
            original_rcl.write_bytes(changed_rcl)
            original_rcl_tests.write_bytes(changed_rcl_tests)
            store.write_bytes(changed)
            helper.write_bytes(old_probe + include)
            binary = fixed.metadata.compile_owner(t, workspace)
            base_env = {k: v for k, v in os.environ.items() if k not in {"TRNM_TEST_NODE_INHERITED_LOCK_IMAGE", marker.KEY, writer.KEY, dirsync.KEY}
                        and not k.startswith("TRNM_TEST_INIT_ENCODE_")}
            legacy_activation_kda.verify(self, workspace, binary, base_env)
            auth_archive_body.verify(self, workspace, binary, base_env)
            auth_persistence_smh.verify(self, workspace, binary, base_env)
            auth_delta_root.verify(self, workspace, binary, base_env)
            auth_delta_frontier.verify(self, workspace, binary, base_env)
            delta_option_bytes.verify(self, workspace, binary, base_env)
            delta_tuple.verify(self, workspace, binary, base_env)
            delta_wide.verify(self, workspace, binary, base_env)
            auth_delta_writer.verify(self, workspace, binary, base_env)
            auth_borrowed_rows.verify(self, workspace, binary, base_env)
            auth_borrowed_structure.verify(self)
            postopen.verify(self, workspace, binary, postopen_images, base_env)
            auth_terminal_rcl.verify(self, workspace, binary, base_env)
            auth_pending_rcl.verify(self, workspace, binary, base_env)
            auth_cancelled_rcl.verify(self, workspace, binary, base_env)
            auth_rcl_composed.verify(self, workspace, binary, base_env)
            cold_snapshot_decode.verify(self, workspace, binary, base_env)
            admission_snapshot_encode.verify(self, workspace, binary, base_env)
            admission_delta_encode.verify(self, workspace, binary, base_env)
            for backend, image in images.items():
                env = {**base_env, "TRNM_TEST_NODE_INHERITED_LOCK_IMAGE": str(image)}
                result = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                        cwd=workspace, env=env, capture_output=True, timeout=30)
                self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
                self.assertIn(b"1 passed; 0 failed", result.stdout)
                self.assertEqual(result.stderr, b"")
                self.assertEqual(result.stdout.count(b"HIA_INHERITED_OWNER held-before-original-flock"), 6)
                self.assertEqual(result.stdout.count(b"HIA_INHERITED_OWNER native-busy"), 1)
                self.assertEqual(result.stdout.count(
                    b"HIA_INHERITED_OWNER refused-receipt-with-real-held-lock"), 2)
                self.assertEqual(result.stdout.count(
                    b"HIA_INHERITED_OWNER refused-open-released-last-description"), 2)
                self.assertEqual(
                    [line for line in result.stdout.splitlines()
                     if line.startswith(b"HIA_INHERITED_OWNER init-lock-cut ")],
                    [b"HIA_INHERITED_OWNER init-lock-cut init-before-commit release-and-recover",
                     b"HIA_INHERITED_OWNER init-lock-cut init-committed release-and-recover"])
                self.assertEqual(image.read_bytes(), reference)
                print(f"Original Node inherited flock {backend}: warm/cold real hold, "
                      "both original SQLite init cuts refused distinct descriptions and recovered",
                      flush=True)
            marker.verify(self, workspace, binary, marker_images, marker_image, base_env)
            composed = composition.plan(workspace, binary, marker_images, writer_images, dirsync_images, self)
            encoder.verify(self, workspace, binary, base_env, composed)
            writer.verify(self, workspace, binary, writer_images, writer_image, base_env)
            dirsync.verify(self, workspace, binary, dirsync_images, dirsync_image, base_env)
            schema_equal.verify(self, workspace, binary, base_env)
            metadata_equal.verify(self, workspace, binary, base_env)
            nonce_projection.verify(self, workspace, binary, base_env)
            row_checks.verify(self, workspace, binary, base_env)
            canonical_scalar.verify(self, workspace, binary, base_env)
            canonical_object.verify(self, workspace, binary, base_env)
            historical_after.verify(self, workspace, binary, base_env)
            self.assertEqual(store.read_bytes(), changed)
            self.assertEqual(auth_source.read_bytes(), changed_auth)
            self.assertEqual(archive_source.read_bytes(), changed_archive)
            self.assertEqual(original_rcl.read_bytes(), changed_rcl)
            self.assertEqual(original_rcl_tests.read_bytes(), changed_rcl_tests)
            self.assertEqual(helper.read_bytes(), old_probe + include)
            retained.exact_sources()
