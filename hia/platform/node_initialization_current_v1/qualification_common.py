"""Current merged-source contracts for the retained Node initialization scope.

Historical byte projections are explicit provenance checks. Every native source,
Cargo target and qualification input binds the actual merged checkout.
"""
from __future__ import annotations
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import time
import tomllib
from node_init_elf import COMPILER_SHA, identity, require
import source_census as current_source_census
import directory_names29_qualification as directory_qualification
import db_metadata_archive as database
import owner_metadata_archive as ownermetadata
import path_primitives_archive as pathprimitives
import existing_owner_archive as existingowner
import db_metadata_source as database_source
_projection_path = Path(__file__).absolute().parents[3] / "hia/platform/node_initialization_current_v1/combined4fa_projection.py"
_projection_spec = importlib.util.spec_from_file_location("_node_fixed4fa_projection", _projection_path)
merged_projection = importlib.util.module_from_spec(_projection_spec)
_projection_spec.loader.exec_module(merged_projection)

FEATURE = "hia-node-init-io-native"
TCP_FEATURE = "hia-tcp-frame-io-native"
TCP_PROFILE = "TRNM_TCP_FRAME_IO_PROFILE"
PROFILE = "TRNM_NODE_INIT_IO_PROFILE"
NODE = "trillionnium/crates/trnm-pon-node"
BOUNDARY = "trillionnium/crates/trnm-sqlite-io-boundary"
PLATFORM = "hia/platform/node_initialization_current_v1"
MARKER_PLATFORM = "hia/platform/node_init_marker_validation_v1"
PARENT_PLATFORM = "hia/platform/node_init_cleanup_v1"
INITIALIZATION_PLATFORM = "hia/platform/node_init_io_v1"
SOURCE_SCHEMA = "trnm.fixed4fa.node-qualification-source.v1"
HEX = BOUNDARY + "/native/node_init_io_selfhost.hex"
MANIFEST = BOUNDARY + "/native/node_init_io_selfhost.manifest.json"
BINDING = BOUNDARY + "/native/node_init_io_binding.rs"
UNIT_PREFIX = "store::init_marker_tests::"
UNIT_ACTIVE = (
    UNIT_PREFIX + "initialization_marker_read_is_bounded_and_propagates_io_errors",
    UNIT_PREFIX + "initialization_marker_preserves_exact_context_errors",
    UNIT_PREFIX + "initialization_marker_recovery_and_cold_reopen_preserve_state",
    UNIT_PREFIX + "initialization_marker_rejects_special_files_and_post_precheck_substitution",
)
UNIT_CHILD = UNIT_PREFIX + "initialization_marker_special_file_child"
INTEGRATION = "test_initialization_process_cuts_recover_only_the_owned_context"
CUTS = ("init-intent", "init-schema", "init-before-commit", "init-committed")
SUPPORT_TEST = NODE + "/tests/support/current_elf_host.rs"
CALLERS = (
    NODE + "/Cargo.toml", NODE + "/src/lib.rs", NODE + "/src/main.rs", NODE + "/src/store.rs",
    NODE + "/tests/native_node.rs", SUPPORT_TEST,
    BOUNDARY + "/Cargo.toml", BOUNDARY + "/build.rs", BOUNDARY + "/build_node_init_io.rs",
    BOUNDARY + "/unix_layout_witness.c",
    BOUNDARY + "/src/lib.rs", BOUNDARY + "/src/node_init_io.rs",
    "hia/tests/rust_node_init_io_boundary.rs",
)
CALLERS += (BOUNDARY + "/src/node_init_cleanup.rs", "hia/tests/rust_node_init_cleanup_boundary.rs",
            BOUNDARY + "/src/node_init_marker_validation.rs",
            "hia/tests/rust_node_init_marker_validation_boundary.rs",
            "hia/tests/node_init_cleanup_original_v15.py",
            "hia/tests/test_node_init_cleanup_original.py",
            "hia/tests/node_init_cleanup_qualify_original_v15.py")

DIRECTORY_MANIFEST = BOUNDARY + "/native/node_directory_sync_selfhost.manifest.json"
DIRECTORY_HEX = BOUNDARY + "/native/node_directory_sync_selfhost.hex"
DIRECTORY_BINDING = BOUNDARY + "/native/node_directory_sync_binding.rs"
BASE_COMMIT = "4fa93f305488edd3adb7192d3d4683c93f53e6af"  # Actual Git parent; old qualifications keep separate roles.
ORIGINAL_TESTS = {"bytes": 17519, "sha256": "bd964d320f797adab4cc1cf8adbbdf2be13d98053c9bc7013ce57f799c94eb2b"}
CALLERS += (
    BOUNDARY + "/src/node_init_path_validation.rs",
    BOUNDARY + "/src/node_init_guard_validation.rs",
    BOUNDARY + "/src/node_init_schema_validation.rs",
    BOUNDARY + "/src/node_directory_sync.rs",
    BOUNDARY + "/build_node_directory_sync.rs",
    "hia/tests/rust_node_init_path_validation_boundary.rs",
    "hia/tests/rust_node_init_guard_validation_boundary.rs",
    "hia/tests/rust_node_init_schema_validation_boundary.rs",
    "hia/tests/rust_node_directory_sync_boundary.rs",
)
RUNNER_PATHS = tuple(PLATFORM + "/" + name for name in (
    "qualification_common.py", "qualification_controller.py", "qualify.py",
    "node_init_elf.py", "directory_archive.py", "source_census.py",
    "merged_projection.py", "install_publication.py",
    "qualification_test_fixtures.py", "QUALIFICATION.md",
)) + (
    "hia/tests/test_node_initialization_current_qualification.py",
    "hia/tests/test_node_directory_sync_qualification.py",
)

DORMANT_BUILD_SCRIPTS = {
    "trillionnium/crates/trnm-w1-tile-bridge/build.rs": (3193, "4475759c78c992d56ea5addbe59285c0acfd5cd4d495fafa9c7fa0a88e4613cb"),
    "trillionnium/crates/trnm-generation-prepare-boundary/build.rs": (3913, "55537e886c48fdc1faec05d75c5dbc8a204a214276a64f43778f2842a6d44b1b"),
}
ALLOWED_BUILD_SCRIPTS = set(DORMANT_BUILD_SCRIPTS) | {BOUNDARY + "/build.rs"}
RUSTFMT_PATHS = tuple(NODE + "/src/" + name for name in ("store.rs", "lib.rs", "main.rs")) + (
    NODE + "/tests/native_node.rs", SUPPORT_TEST,
    BOUNDARY + "/src/node_init_io.rs", BOUNDARY + "/src/lib.rs",
    BOUNDARY + "/build.rs", BOUNDARY + "/build_node_init_io.rs",
    "hia/tests/rust_node_init_io_boundary.rs",
)

RUSTFMT_PATHS += (BOUNDARY + "/src/node_init_schema_validation.rs",
                  BOUNDARY + "/src/node_init_guard_validation.rs",
                  BOUNDARY + "/src/node_init_path_validation.rs",
                  BOUNDARY + "/src/node_init_cleanup.rs", "hia/tests/rust_node_init_cleanup_boundary.rs",
                  BOUNDARY + "/src/node_init_marker_validation.rs",
                  "hia/tests/rust_node_init_marker_validation_boundary.rs")


RUSTFMT_PATHS += (
    BOUNDARY + "/src/node_directory_sync.rs",
    BOUNDARY + "/build_node_directory_sync.rs",
    DIRECTORY_BINDING, BINDING,
    "hia/tests/rust_node_init_path_validation_boundary.rs",
    "hia/tests/rust_node_init_guard_validation_boundary.rs",
    "hia/tests/rust_node_init_schema_validation_boundary.rs",
    "hia/tests/rust_node_directory_sync_boundary.rs",
)

METADATA_PLATFORM = "hia/platform/node_marker_metadata_statx_v1"
NINE_READER = "hia/platform/node_init_schema_validation_v1/node_init_elf.py"
METADATA_CONSUMER_PINS = {
    NODE + "/src/store.rs": (413657, '16482e95c05c3c3a2b9dda816c0aab847ac57dcad88278a983c8c73ad1e71245'),
    BOUNDARY + "/src/lib.rs": (5555, '5758d3fcf6ceb9298a8c3c4151092d62dedef843331f23fad8c9e00f05c8dc78'),
    BOUNDARY + "/src/node_marker_metadata_statx.rs": (3213, "4183e831dc9001da80af23ad4f8df242d47aceda2a438e777bf0a80dd7db187f"),
}
METADATA_SELECTED_HELPER = "#[cfg(feature = \"hia-node-init-io-native\")]\nfn validate_initialization_marker(path: &Path, expected: &[u8]) -> Result<()> {\n    use trnm_sqlite_io_boundary::node_init_marker_validation::{self, MarkerVerdict};\n\n    // Preserve marker-open ownership and observe the same descriptor through HIA.\n    let mut file = trnm_sqlite_io_boundary::node_marker_open::open(path)?;\n    let metadata = trnm_sqlite_io_boundary::node_marker_metadata_statx::observe(&file)?;\n    let result = node_init_marker_validation::prepare(\n        &mut file,\n        metadata.mode(),\n        metadata.nlink(),\n        expected,\n    );\n    // Preserve close-before-context and the original read error conversion.\n    drop(file);\n    match result?.finish()? {\n        MarkerVerdict::Accepted => Ok(()),\n        MarkerVerdict::Namespace => Err(\"NAMESPACE\".into()),\n        MarkerVerdict::ContextMismatch => Err(\"INITIALIZATION_CONTEXT\".into()),\n    }\n}\n"
METADATA_MODULE_DECLARATION = '#[cfg(all(feature = "hia-node-init-io-native", node_init_io_hia))]\npub mod node_marker_metadata_statx;\n'
CALLERS += (NINE_READER, BOUNDARY + "/src/node_marker_metadata_statx.rs")
CALLERS += tuple(METADATA_PLATFORM + "/" + name for name in
                 ("step.hepta", "linux_x64.S", "CONTRACT.md", "static_build.py"))
CALLERS += tuple("hia/tests/" + name for name in (
    "node_marker_metadata_statx_layout.c", "rust_node_marker_metadata_statx_step.rs",
    "rust_node_marker_metadata_statx_filesystem.rs", "rust_node_marker_metadata_statx_mock.rs"))
RUSTFMT_PATHS += (BOUNDARY + "/src/node_marker_metadata_statx.rs",) + tuple(
    "hia/tests/" + name for name in (
        "rust_node_marker_metadata_statx_step.rs", "rust_node_marker_metadata_statx_filesystem.rs",
        "rust_node_marker_metadata_statx_mock.rs"))

OPEN_PLATFORM = "hia/platform/node_marker_open_v1"
ELEVEN_READER = "hia/platform/node_marker_metadata_statx_v1/node_init_elf.py"
OPEN_CONSUMER_PINS = {
    NODE + "/src/store.rs": METADATA_CONSUMER_PINS[NODE + "/src/store.rs"],
    BOUNDARY + "/src/lib.rs": METADATA_CONSUMER_PINS[BOUNDARY + "/src/lib.rs"],
    BOUNDARY + "/src/node_marker_open.rs": (3744, "38102d55b19234bb65e1c7aded1bbe48462d1578a074eaca79fbe5f23f5c3e59"),
    OPEN_PLATFORM + "/step.hepta": (10771, "67196ef47abbe9ac6b3934bd44ae82a37d99a957c4a480cc91f4eb0a52741352"),
    OPEN_PLATFORM + "/linux_x64.S": (3712, "cd67c3b6c5155087093f5ae689aba09b23455d813955e5e6ddc48c39837ad1bf"),
}
OPEN_SELECTED_HELPER = METADATA_SELECTED_HELPER
OPEN_MODULE_DECLARATION = "#[cfg(all(feature = \"hia-node-init-io-native\", node_init_io_hia))]\npub mod node_marker_open;\n"
CALLERS += (ELEVEN_READER, BOUNDARY + "/src/node_marker_open.rs")
CALLERS += tuple(OPEN_PLATFORM + "/" + name for name in
                 ("step.hepta", "linux_x64.S", "CONTRACT.md", "static_build.py"))
CALLERS += tuple("hia/tests/" + name for name in (
    "node_marker_open_layout.c", "rust_node_marker_open_step.rs",
    "rust_node_marker_open_filesystem.rs", "rust_node_marker_open_mock.rs",
    "rust_node_marker_open_transport_faults.rs"))
RUSTFMT_PATHS += (BOUNDARY + "/src/node_marker_open.rs",) + tuple(
    "hia/tests/" + name for name in (
        "rust_node_marker_open_step.rs", "rust_node_marker_open_filesystem.rs",
        "rust_node_marker_open_mock.rs", "rust_node_marker_open_transport_faults.rs"))


PATH_METADATA_PLATFORM = "hia/platform/node_path_metadata_statx_v1"
THIRTEEN_READER = "hia/platform/node_marker_open_v1/node_init_elf.py"
PATH_METADATA_HELPER = "hia/tests/node_init_path_plain_source.rs"
PATH_METADATA_HARNESS = "hia/tests/rust_node_init_path_validation_boundary.rs"
PATH_METADATA_CONSUMER_PINS = {
    NODE + "/src/store.rs": METADATA_CONSUMER_PINS[NODE + "/src/store.rs"],
    BOUNDARY + "/src/lib.rs": METADATA_CONSUMER_PINS[BOUNDARY + "/src/lib.rs"],
    BOUNDARY + "/src/node_path_metadata_statx.rs": (5806, "2e0c19ef398d8edb36e9578912150263e8d8fa1ceb460bf6b92d7dacf2da48ac"),
    BOUNDARY + "/src/node_init_path_validation.rs": (4260, "6ef69f98cad125f2dc82b207c8763454fbca52221f36df898f12998c936273e1"),
    PATH_METADATA_HELPER: (1633, "4481ca912a44c6797e6b6e47c9f63f940b8914c7eb641f8f1bf4d1e1501c1262"),
    PATH_METADATA_HARNESS: (15935, "d0ee1d4a6a302a9bd647a2379c590476e0e6b5c26c41cfdc01448fdbc87b0d1c"),
    PATH_METADATA_PLATFORM + "/step.hepta": (19474, "121b110b68b3ca4464e5679be9e982307512dfc2fb2890bed5d3909eab187f48"),
    PATH_METADATA_PLATFORM + "/linux_x64.S": (3436, "e283992db45b03963360f2b5f6a1d17f3828de4de56ea811d42794a126534679"),
}
PATH_METADATA_ORIGINAL_PLAIN = "fn plain(path: &Path) -> Result<()> {\n    match fs::symlink_metadata(path) {\n        Ok(m) => ensure(\n            m.is_file() && !m.file_type().is_symlink() && m.nlink() == 1,\n            \"NAMESPACE\",\n        ),\n        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(()),\n        Err(e) => Err(e.into()),\n    }\n}\n"
PATH_METADATA_SELECTED_HELPER = "#[cfg(not(feature = \"hia-node-init-io-native\"))]\nfn initialization_plain(path: &Path, _ordinary: bool) -> Result<()> {\n    plain(path)\n}\n#[cfg(feature = \"hia-node-init-io-native\")]\nfn initialization_plain(path: &Path, ordinary: bool) -> Result<()> {\n    if !ordinary {\n        return plain(path);\n    }\n    use trnm_sqlite_io_boundary::node_init_path_validation::{\n        classify, PathObservation, PathVerdict,\n    };\n    let observed = trnm_sqlite_io_boundary::node_path_metadata_statx::observe(path);\n    let facts = match &observed {\n        Ok(metadata) => PathObservation::Metadata {\n            regular: metadata.is_file(),\n            symlink: metadata.is_symlink(),\n            links: metadata.nlink(),\n        },\n        Err(error) => PathObservation::IoError {\n            not_found: error.kind() == std::io::ErrorKind::NotFound,\n        },\n    };\n    match classify(facts)? {\n        PathVerdict::Accepted => Ok(()),\n        PathVerdict::Namespace => ensure(false, \"NAMESPACE\"),\n        PathVerdict::PropagateIo => match observed {\n            Err(error) => Err(error.into()),\n            Ok(_) => Err(std::io::Error::new(\n                std::io::ErrorKind::InvalidData,\n                \"pathname native requested a nonexistent I/O error\",\n            )\n            .into()),\n        },\n    }\n}\n"
PATH_METADATA_MODULE_DECLARATION = '#[cfg(all(feature = "hia-node-init-io-native", node_init_io_hia))]\npub mod node_path_metadata_statx;\n'
CALLERS += (THIRTEEN_READER, BOUNDARY + "/src/node_path_metadata_statx.rs",
            PATH_METADATA_HELPER, PATH_METADATA_HARNESS)
CALLERS += tuple(PATH_METADATA_PLATFORM + "/" + name for name in
                 ("step.hepta", "linux_x64.S", "CONTRACT.md", "static_build.py"))
CALLERS += tuple("hia/tests/" + name for name in (
    "node_path_metadata_statx_layout.c", "rust_node_path_metadata_statx_step.rs",
    "rust_node_path_metadata_statx_filesystem.rs", "rust_node_path_metadata_statx_mock.rs"))
RUSTFMT_PATHS += (BOUNDARY + "/src/node_path_metadata_statx.rs", PATH_METADATA_HELPER) + tuple(
    "hia/tests/" + name for name in (
        "rust_node_path_metadata_statx_step.rs", "rust_node_path_metadata_statx_filesystem.rs",
        "rust_node_path_metadata_statx_mock.rs"))


OWNER_LOCK_PLATFORM = "hia/platform/node_owner_lock_v1"
FIFTEEN_READER = "hia/platform/node_path_metadata_statx_v1/node_init_elf.py"
OWNER_LOCK_CONSUMER_PINS = {
    NODE + "/src/store.rs": METADATA_CONSUMER_PINS[NODE + "/src/store.rs"],
    BOUNDARY + "/src/lib.rs": METADATA_CONSUMER_PINS[BOUNDARY + "/src/lib.rs"],
    BOUNDARY + "/src/node_owner_lock.rs": (4875, "8dbe4c8eb3667f117de288f5dec93ffdd6ec9e6a84c88afa9a0706f8204ba162"),
    OWNER_LOCK_PLATFORM + "/step.hepta": (14472, "6ad0fd61ea627ca84cb8de8af5f6759c93c580a95817de194de47ea6cc80a107"),
    OWNER_LOCK_PLATFORM + "/linux_x64.S": (6288, "45b45c05f1bbe4b50f1c6accff7b7ee3cb9bad866194cc247623508ae15a37a7"),
}
OWNER_LOCK_SELECTED_HELPER = "fn initialization_owner(lock: &Path, existing_owner_only: bool, ordinary: bool) -> Result<File> {\n    #[cfg(feature = \"hia-node-init-io-native\")]\n    if ordinary || !existing_owner_only {\n        use trnm_sqlite_io_boundary::node_owner_lock::{acquire, OwnerLockError};\n        return acquire(lock).map_err(|error| match error {\n            OwnerLockError::Io(error) => error.into(),\n            OwnerLockError::Busy => Error::from(\"WRITER_BUSY\"),\n        });\n    }\n    #[cfg(feature = \"hia-node-init-io-native\")]\n    {\n        use trnm_sqlite_io_boundary::node_existing_owner_lock::{acquire_existing, OwnerLockError};\n        acquire_existing(lock).map_err(|error| match error {\n            OwnerLockError::Io(error) => error.into(),\n            OwnerLockError::Busy => Error::from(\"WRITER_BUSY\"),\n        })\n    }\n    #[cfg(not(feature = \"hia-node-init-io-native\"))]\n    {\n        let _ = ordinary;\n        let owner = OpenOptions::new()\n            .create(!existing_owner_only)\n            .truncate(false)\n            .read(true)\n            .write(true)\n            .mode(0o600)\n            .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC)\n            .open(lock)?;\n        owner\n            .try_lock_exclusive()\n            .map_err(|_| Error::from(\"WRITER_BUSY\"))?;\n        Ok(owner)\n    }\n}\n"
OWNER_LOCK_SELECTED_CALL = "        let owner =\n            initialization_owner(&lock, existing_owner_only, ordinary_initialization_precheck)?;"
OWNER_LOCK_ORDINARY_SELECTION = "        let ordinary_initialization_precheck = !observation_only\n            && !existing_owner_only\n            && matches!(\n                state_backend,\n                StateBackend::Legacy | StateBackend::AuthenticatedV1\n            );"
OWNER_LOCK_MODULE_DECLARATION = "#[cfg(all(feature = \"hia-node-init-io-native\", node_init_io_hia))]\npub mod node_owner_lock;\n"
CALLERS += (FIFTEEN_READER, BOUNDARY + "/src/node_owner_lock.rs")
CALLERS += tuple(OWNER_LOCK_PLATFORM + "/" + name for name in
                 ("step.hepta", "linux_x64.S", "CONTRACT.md", "static_build.py"))
CALLERS += tuple("hia/tests/" + name for name in (
    "node_owner_lock_layout.c", "rust_node_owner_lock_step.rs",
    "rust_node_owner_lock_filesystem.rs", "rust_node_owner_lock_mock.rs",
    "rust_node_owner_lock_transport_faults.rs"))
RUSTFMT_PATHS += (BOUNDARY + "/src/node_owner_lock.rs",) + tuple(
    "hia/tests/" + name for name in (
        "rust_node_owner_lock_step.rs", "rust_node_owner_lock_filesystem.rs",
        "rust_node_owner_lock_mock.rs", "rust_node_owner_lock_transport_faults.rs"))

CREATE_PLATFORM = "hia/platform/node_marker_create_v1"
SEVENTEEN_READER = "hia/platform/node_owner_lock_v1/node_init_elf.py"
CREATE_CONSUMER_PINS = {
    NODE + "/src/store.rs": METADATA_CONSUMER_PINS[NODE + "/src/store.rs"],
    BOUNDARY + "/src/lib.rs": METADATA_CONSUMER_PINS[BOUNDARY + "/src/lib.rs"],
    BOUNDARY + "/src/node_marker_create.rs": (3793, "b0e9ff01313e726f2d68ae3f57b40a72f7e2ec662008ff34bdc26c41da92a69c"),
    CREATE_PLATFORM + "/step.hepta": (10773, "62c5088cb7cfb9613bb7caad468b306e0939e93325291baba32563a854b90514"),
    CREATE_PLATFORM + "/linux_x64.S": (3838, "9b73d9617b25e15c45440bfc9587d16102a1c33ed7c194b008d328161d8cd4a2"),
}
CREATE_SELECTED_HELPER = "#[cfg(feature = \"hia-node-init-io-native\")]\nfn initialization_create_marker(marker: &Path) -> std::io::Result<File> {\n    trnm_sqlite_io_boundary::node_marker_create::create(marker)\n}\n\n"
CREATE_SELECTED_DISPATCH = "            #[cfg(feature = \"hia-node-init-io-native\")]\n            let mut intent = if ordinary_initialization_precheck {\n                initialization_create_marker(&marker)?\n            } else {\n                OpenOptions::new()\n                    .write(true)\n                    .create_new(true)\n                    .mode(0o600)\n                    .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC)\n                    .open(&marker)?\n            };\n            #[cfg(not(feature = \"hia-node-init-io-native\"))]\n            let mut intent = OpenOptions::new()\n                .write(true)\n                .create_new(true)\n                .mode(0o600)\n                .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC)\n                .open(&marker)?;"
CREATE_ORIGINAL_STATEMENT = "            let mut intent = OpenOptions::new()\n                .write(true)\n                .create_new(true)\n                .mode(0o600)\n                .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC)\n                .open(&marker)?;"
CREATE_FOLLOWUP = "            #[cfg(not(feature = \"hia-node-init-io-native\"))]\n            intent.write_all(&expected)?;\n            #[cfg(not(feature = \"hia-node-init-io-native\"))]\n            intent.sync_all()?;\n            #[cfg(feature = \"hia-node-init-io-native\")]\n            trnm_sqlite_io_boundary::node_init_io::write_all_sync(&mut intent, &expected)?;\n            sync_dir(&directory)?;\n            cut(&mut hook, \"init-intent\")?;"
CREATE_MODULE_DECLARATION = "#[cfg(all(feature = \"hia-node-init-io-native\", node_init_io_hia))]\npub mod node_marker_create;\n"
CALLERS += (SEVENTEEN_READER, BOUNDARY + "/src/node_marker_create.rs")
CALLERS += tuple(CREATE_PLATFORM + "/" + name for name in
                 ("step.hepta", "linux_x64.S", "CONTRACT.md", "static_build.py"))
CALLERS += tuple("hia/tests/" + name for name in (
    "node_marker_create_layout.c", "rust_node_marker_create_step.rs",
    "rust_node_marker_create_filesystem.rs", "rust_node_marker_create_mock.rs",
    "rust_node_marker_create_transport_faults.rs"))
RUSTFMT_PATHS += (BOUNDARY + "/src/node_marker_create.rs",) + tuple(
    "hia/tests/" + name for name in (
        "rust_node_marker_create_step.rs", "rust_node_marker_create_filesystem.rs",
        "rust_node_marker_create_mock.rs", "rust_node_marker_create_transport_faults.rs"))


EXISTS_PLATFORM = "hia/platform/node_path_exists_v1"
NINETEEN_READER = "hia/platform/node_marker_create_v1/node_init_elf.py"
EXISTS_PREVIOUS_CONSUMERS = {
    NODE + "/src/store.rs": {"bytes": 404987, "sha256": "c0afac115e3cfa338386bf0a2bd47442b1fe70899b6e703c4eae936b6e6c736b"},
    BOUNDARY + "/src/lib.rs": {"bytes": 3932, "sha256": "20cedd6046fb79f017b8877b54aa326b3b7d0a9099ce5e1ba0b35f3473dd8cf1"},
}
EXISTS_CONSUMER_PINS = {
    NODE + "/src/store.rs": METADATA_CONSUMER_PINS[NODE + "/src/store.rs"],
    BOUNDARY + "/src/lib.rs": METADATA_CONSUMER_PINS[BOUNDARY + "/src/lib.rs"],
    BOUNDARY + "/src/node_path_exists.rs": (5002, "8cf52c03f50227626947f051a5ba7f8b493b03e21e78cdf9ca22a8077619ea15"),
    EXISTS_PLATFORM + "/step.hepta": (18008, "8b6a1d3b5111d2d8b140b9da9912602797b78816debade4b1f9a384359daf669"),
    EXISTS_PLATFORM + "/linux_x64.S": (3459, "2cde0a655be65a1a3584db854b15ec07fc7e8b3c434809ad97d6385128a0fe5c"),
    EXISTS_PLATFORM + "/CONTRACT.md": (9946, "e07dca4cf90b5815d9bb061dcc7d64288b4780f723924b0d2b3a18c0b432d836"),
    "hia/tests/node_path_exists_layout.c": (1828, "4f4cc34bcf41a01e88ffb2caefdf0904bab02d8112e2d3e8049d152ebee6c4df"),
    "hia/tests/rust_node_path_exists_step.rs": (9423, "826683cfb3f7aace2d81c45c031395267c87f4b78120b2b6ffc05706c24ef447"),
    "hia/tests/rust_node_path_exists_filesystem.rs": (9549, "05728d5cf0ad67f8e432f47de98a87a5a4b90b62f4addb434866a6679df87ad2"),
    "hia/tests/rust_node_path_exists_mock.rs": (5023, "b0563d6e27bc9d3ce04cc0f2237ddcbdb2853eef81faeac423a2877b1a3ae17d"),
}
EXISTS_SELECTED_APPENDIX = "\n// PATH_EXISTS_V1_ORDINARY_INITIALIZATION_BEGIN\nfn initialization_exists(path: &Path, ordinary: bool) -> Result<bool> {\n    #[cfg(feature = \"hia-node-init-io-native\")]\n    if ordinary {\n        return Ok(trnm_sqlite_io_boundary::node_path_exists::exists(path)?);\n    }\n    let _ = ordinary;\n    Ok(path.exists())\n}\n// PATH_EXISTS_V1_ORDINARY_INITIALIZATION_END\n"
EXISTS_SELECTED_EDITS = (
    (bytes.fromhex("202020202020202069662021706174682e6578697374732829207b"), bytes.fromhex("202020202020202069662021696e697469616c697a6174696f6e5f65786973747328706174682c206f7264696e6172795f696e697469616c697a6174696f6e5f707265636865636b293f207b")),
    (bytes.fromhex("2020202020202020696620216578697374696e675f6f776e65725f6f6e6c7920262620216462706174682e657869737473282920262620216d61726b65722e6578697374732829207b"), bytes.fromhex("2020202020202020696620216578697374696e675f6f776e65725f6f6e6c790a20202020202020202020202026262021696e697469616c697a6174696f6e5f65786973747328266462706174682c206f7264696e6172795f696e697469616c697a6174696f6e5f707265636865636b293f0a20202020202020202020202026262021696e697469616c697a6174696f6e5f65786973747328266d61726b65722c206f7264696e6172795f696e697469616c697a6174696f6e5f707265636865636b293f0a20202020202020207b")),
    (bytes.fromhex("20202020202020206c657420696e74656e74203d206d61726b65722e65786973747328293b"), bytes.fromhex("20202020202020206c657420696e74656e74203d20696e697469616c697a6174696f6e5f65786973747328266d61726b65722c206f7264696e6172795f696e697469616c697a6174696f6e5f707265636865636b293f3b")),
    (bytes.fromhex("20202020202020206966206462706174682e6578697374732829207b"), bytes.fromhex("2020202020202020696620696e697469616c697a6174696f6e5f65786973747328266462706174682c206f7264696e6172795f696e697469616c697a6174696f6e5f707265636865636b293f207b")),
)
EXISTS_MODULE_DECLARATION = "#[cfg(all(feature = \"hia-node-init-io-native\", node_init_io_hia))]\npub mod node_path_exists;\n"
CALLERS += (NINETEEN_READER, BOUNDARY + "/src/node_path_exists.rs")
CALLERS += tuple(EXISTS_PLATFORM + "/" + name for name in
                 ("step.hepta", "linux_x64.S", "CONTRACT.md", "static_build.py"))
CALLERS += tuple("hia/tests/" + name for name in (
    "node_path_exists_layout.c", "rust_node_path_exists_step.rs",
    "rust_node_path_exists_filesystem.rs", "rust_node_path_exists_mock.rs"))
RUSTFMT_PATHS += (BOUNDARY + "/src/node_path_exists.rs",) + tuple(
    "hia/tests/" + name for name in (
        "rust_node_path_exists_step.rs", "rust_node_path_exists_filesystem.rs",
        "rust_node_path_exists_mock.rs"))

CALLERS += ('hia/platform/node_directory_create_all_v1/CONTRACT.md', 'hia/platform/node_directory_create_all_v1/INHERITANCE.md', 'hia/platform/node_directory_create_all_v1/consumer_delta_v2.json', 'hia/platform/node_directory_create_all_v1/consumer_delta_v2.py', 'hia/platform/node_directory_create_all_v1/linux_x64.S', 'hia/platform/node_directory_create_all_v1/step.hepta', 'hia/platform/node_directory_joint27_v1/merged_projection.py', 'hia/platform/node_directory_joint27_v1/projection_contract.json', 'hia/platform/node_directory_joint27_v1/static_build.py', 'hia/platform/node_directory_metadata_statx_v1/CONTRACT.md', 'hia/platform/node_directory_metadata_statx_v1/consumer_inverse.json', 'hia/platform/node_directory_metadata_statx_v1/consumer_original.py', 'hia/platform/node_directory_metadata_statx_v1/linux_x64.S', 'hia/platform/node_directory_metadata_statx_v1/step.hepta', 'hia/platform/node_directory_permissions_v1/CONTRACT.md', 'hia/platform/node_directory_permissions_v1/INHERITANCE.md', 'hia/platform/node_directory_permissions_v1/consumer_delta_v2.json', 'hia/platform/node_directory_permissions_v1/consumer_delta_v2.py', 'hia/platform/node_directory_permissions_v1/linux_x64.S', 'hia/platform/node_directory_permissions_v1/step.hepta', 'hia/platform/node_initialization_current_v1/DIRECTORY_JOINT27.md', 'hia/platform/node_initialization_current_v1/directory_joint27_contract.json', 'hia/platform/node_initialization_current_v1/directory_joint27_qualification.py', 'hia/platform/node_initialization_current_v1/directory_joint27_source.py', 'hia/platform/node_path_exists_v1/node_init_elf.py', 'hia/tests/node_directory_create_all_layout.c', 'hia/tests/node_directory_metadata_statx_layout.c', 'hia/tests/node_directory_permissions_constants.c', 'hia/tests/rust_node_directory_create_all_filesystem.rs', 'hia/tests/rust_node_directory_create_all_mock.rs', 'hia/tests/rust_node_directory_create_all_step.rs', 'hia/tests/rust_node_directory_create_all_transport_mock.rs', 'hia/tests/rust_node_directory_metadata_statx_filesystem.rs', 'hia/tests/rust_node_directory_metadata_statx_mock.rs', 'hia/tests/rust_node_directory_metadata_statx_step.rs', 'hia/tests/rust_node_directory_metadata_statx_transport_mock.rs', 'hia/tests/rust_node_directory_permissions_filesystem.rs', 'hia/tests/rust_node_directory_permissions_mock.rs', 'hia/tests/rust_node_directory_permissions_step.rs', 'hia/tests/rust_node_directory_permissions_transport_mock.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_create_all.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_metadata_statx.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_permissions.rs')
RUSTFMT_PATHS += ('hia/tests/rust_node_directory_create_all_filesystem.rs', 'hia/tests/rust_node_directory_create_all_mock.rs', 'hia/tests/rust_node_directory_create_all_step.rs', 'hia/tests/rust_node_directory_create_all_transport_mock.rs', 'hia/tests/rust_node_directory_metadata_statx_filesystem.rs', 'hia/tests/rust_node_directory_metadata_statx_mock.rs', 'hia/tests/rust_node_directory_metadata_statx_step.rs', 'hia/tests/rust_node_directory_metadata_statx_transport_mock.rs', 'hia/tests/rust_node_directory_permissions_filesystem.rs', 'hia/tests/rust_node_directory_permissions_mock.rs', 'hia/tests/rust_node_directory_permissions_step.rs', 'hia/tests/rust_node_directory_permissions_transport_mock.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_create_all.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_metadata_statx.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_permissions.rs')

CALLERS += ("hia/platform/node_directory_names_v1/step.hepta", "hia/platform/node_directory_names_v1/linux_x64.S", "hia/platform/node_directory_names_v1/CONTRACT.md", "hia/platform/node_directory_names_v1/INHERITANCE.md", "hia/platform/node_directory_names_v1/consumer_source.py", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs", "hia/tests/node_directory_names_step.c", "hia/tests/node_directory_names_native.rs", "hia/tests/node_directory_names_wrapper.rs", "hia/tests/node_directory_names_transport.c", "hia/tests/rust_node_directory_names_consumer.rs", "hia/platform/node_initialization_current_v1/DIRECTORY_NAMES29.md", "hia/platform/node_initialization_current_v1/directory_names29_source.py", "hia/platform/node_initialization_current_v1/directory_names29_contract.json", "hia/platform/node_directory_joint27_v1/node_init_elf.py", "hia/platform/node_directory_names29_v1/static_build.py", "hia/platform/node_directory_names29_v1/merged_projection.py", "hia/platform/node_directory_names29_v1/projection_contract.json", "hia/platform/node_initialization_current_v1/directory_names29_qualification.py",)
RUSTFMT_PATHS += ("trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs", "hia/tests/node_directory_names_native.rs", "hia/tests/node_directory_names_wrapper.rs", "hia/tests/rust_node_directory_names_consumer.rs",)

CALLERS += tuple(sorted(database.REQUIRED_SOURCES | {
    PLATFORM + "/db_metadata_archive.py", PLATFORM + "/db_metadata_source.py",
    PLATFORM + "/db_metadata_source_contract.json",
}))
RUSTFMT_PATHS += (
    BOUNDARY + "/src/node_db_metadata_statx.rs",
    BOUNDARY + "/build_node_db_metadata_statx.rs", database.DB_BINDING_PATH,
    "hia/tests/rust_node_db_metadata_statx_step.rs",
    "hia/tests/rust_node_db_metadata_statx_filesystem.rs",
)


CALLERS += tuple(sorted(ownermetadata.REQUIRED_SOURCES | {
    PLATFORM + "/owner_metadata_archive.py", PLATFORM + "/owner_metadata_source.py",
    PLATFORM + "/owner_metadata_source_contract.json", PLATFORM + "/owner35_projection.py",
    PLATFORM + "/owner35_parent_contract.json",
}))
RUSTFMT_PATHS += (
    BOUNDARY + "/src/node_owner_metadata_statx.rs",
    BOUNDARY + "/build_node_owner_metadata_statx.rs", ownermetadata.OWNER_BINDING_PATH,
    "hia/tests/rust_node_owner_metadata_statx_step.rs",
    "hia/tests/rust_node_owner_metadata_statx_filesystem.rs",
)



CALLERS += tuple(sorted(pathprimitives.REQUIRED_SOURCES | {
    PLATFORM + "/path_primitives_archive.py", PLATFORM + "/path_primitives_source.py",
    PLATFORM + "/path_primitives_source_contract.json", PLATFORM + "/path47_projection.py",
    PLATFORM + "/path47_parent_contract.json",
}))
RUSTFMT_PATHS += tuple(sorted({name for name in pathprimitives.REQUIRED_SOURCES
                              if name.endswith(".rs") and name not in RUSTFMT_PATHS}
                             | {pathprimitives.PATH_BINDING_PATH}))

CALLERS += tuple(sorted(existingowner.REQUIRED_SOURCES | {
    PLATFORM + "/existing_owner_archive.py", PLATFORM + "/existing_owner_source.py",
    PLATFORM + "/existing_owner_source_contract.json", PLATFORM + "/existing49_projection.py",
    PLATFORM + "/existing49_parent_contract.json",
}))
RUSTFMT_PATHS += tuple(sorted({name for name in existingowner.REQUIRED_SOURCES
                              if name.endswith(".rs") and name not in RUSTFMT_PATHS}
                             | {existingowner.EXISTING_OWNER_BINDING_PATH}))

CALLERS += (
    PLATFORM + "/existing_io_source.py", PLATFORM + "/existing_io_source_contract.json",
    PLATFORM + "/existingio49_projection.py", PLATFORM + "/existingio49_parent_contract.json",
)


RUNNER_PATHS += tuple(PLATFORM + "/" + name for name in (
    "combined4fa_projection.py", "combined4fa_source_history.py",
    "combined4fa_source_history.json", "combined4fa_source_contract.json",
    "combined4fa_parent_roles.json", "retained_joint17_projection.py",
    "combined4fa_qualification_core_inverse.json",
)) + ("hia/platform/final_product_selection_v1/verify.py",)
CALLERS += (
    NODE + "/src/ingress.rs", NODE + "/src/ingress_tcp_frame_original.rs",
    NODE + "/src/ingress_tcp_frame_tests.rs", BOUNDARY + "/src/tcp_frame_io.rs",
    BOUNDARY + "/build_tcp_frame.rs",
)
def regular(path, single_link=True):
    path = Path(path)
    require(path.is_absolute() and ".." not in path.parts, "noncanonical absolute path")
    require(not any(p.is_symlink() for p in (path, *path.parents)), "symlink in evidence or source path")
    item = path.stat()
    require(stat.S_ISREG(item.st_mode) and (not single_link or item.st_nlink == 1),
            "nonregular or linked source/evidence")
    return path

def source_path(root, relative):
    require(isinstance(relative, str) and relative and not Path(relative).is_absolute()
            and ".." not in Path(relative).parts and Path(relative).as_posix() == relative,
            "noncanonical relative source path")
    return regular(root / relative)

def file_identity(path, single_link=True):
    return identity(regular(path, single_link).read_bytes())

def snapshot(root, names):
    return {name: file_identity(source_path(root, name)) for name in sorted(names)}

def save(path, value):
    path = Path(path)
    with path.open("x", encoding="utf-8") as output:
        json.dump(value, output, indent=2, sort_keys=True)
        output.write("\n")

def package_manifests(root):
    workspace = tomllib.loads(source_path(root, "trillionnium/Cargo.toml").read_text())
    shared = workspace.get("workspace", {}).get("dependencies", {})
    pending, found = [root / NODE / "Cargo.toml"], {}
    while pending:
        manifest = pending.pop()
        if manifest in found:
            continue
        raw = regular(manifest).read_bytes()
        data = tomllib.loads(raw.decode("utf-8"))
        found[manifest] = data
        tables = [data.get("dependencies", {}), data.get("build-dependencies", {})]
        if data["package"]["name"] == "trnm-pon-node":
            tables.append(data.get("dev-dependencies", {}))
        for target in data.get("target", {}).values():
            tables.extend((target.get("dependencies", {}), target.get("build-dependencies", {})))
        for table in tables:
            for name, value in table.items():
                if not isinstance(value, dict):
                    continue
                base = manifest.parent
                if value.get("workspace") is True:
                    value, base = shared.get(name, {}), root / "trillionnium"
                if isinstance(value, dict) and "path" in value:
                    dependency = (base / value["path"] / "Cargo.toml").resolve()
                    require(dependency.is_relative_to(root), "local dependency leaves checkout")
                    pending.append(dependency)
    return found

def manifest_source_paths(manifest):
    combined = {}
    for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
        rows = manifest.get(group)
        require(isinstance(rows, dict) and rows, "native source binding group is absent")
        for name, value in rows.items():
            require(isinstance(name, str) and name and not Path(name).is_absolute()
                    and ".." not in Path(name).parts and Path(name).as_posix() == name,
                    "noncanonical native source path")
            require(not name.startswith(BOUNDARY + "/native/"),
                    "generated native publication entered its own source closure")
            require(isinstance(value, dict) and set(value) == {"bytes", "sha256"}
                    and type(value["bytes"]) is int and value["bytes"] >= 0
                    and isinstance(value["sha256"], str)
                    and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None,
                    "malformed native source identity")
            require(name not in combined or combined[name] == value,
                    "native source groups disagree on one source identity")
            combined[name] = value
    return tuple(sorted(combined))

def _rust_include_literal(kind, value):
    if kind == "raw":
        return value
    require(kind == "string", "Rust include argument is not a string literal")
    result, at = [], 0
    escapes = {"n": "\n", "r": "\r", "t": "\t", "0": "\0", "\\": "\\", '"': '"', "'": "'"}
    while at < len(value):
        if value[at] != "\\":
            result.append(value[at])
            at += 1
            continue
        at += 1
        require(at < len(value), "truncated Rust include escape")
        char = value[at]
        at += 1
        if char in escapes:
            result.append(escapes[char])
        elif char == "x":
            digits = value[at:at + 2]
            require(re.fullmatch(r"[0-9a-fA-F]{2}", digits) is not None and int(digits, 16) < 128,
                    "invalid Rust include byte escape")
            result.append(chr(int(digits, 16)))
            at += 2
        elif char == "u":
            require(value[at:at + 1] == "{", "invalid Rust include Unicode escape")
            end = value.find("}", at + 1)
            digits = value[at + 1:end].replace("_", "") if end >= 0 else ""
            require(re.fullmatch(r"[0-9a-fA-F]{1,6}", digits) is not None,
                    "invalid Rust include Unicode escape")
            number = int(digits, 16)
            require(number <= 0x10ffff and not 0xd800 <= number <= 0xdfff,
                    "invalid Rust include Unicode scalar")
            result.append(chr(number))
            at = end + 1
        elif char == "\n":
            while at < len(value) and value[at] in " \t\r\n":
                at += 1
        else:
            raise ValueError("unsupported Rust include string escape")
    return "".join(result)


def _rust_include_tokens(text):
    tokens, at, size = [], 0, len(text)
    raw_start = re.compile(r'(br|cr|r)(#*)"')
    character = re.compile(r"'(?:\\(?:u\{[0-9a-fA-F_]+\}|x[0-9a-fA-F]{2}|[^\n])|[^\\'\n])'")
    while at < size:
        if text[at].isspace():
            at += 1
            continue
        if text.startswith("//", at):
            end = text.find("\n", at + 2)
            at = size if end < 0 else end + 1
            continue
        if text.startswith("/*", at):
            depth, at = 1, at + 2
            while depth and at < size:
                if text.startswith("/*", at):
                    depth, at = depth + 1, at + 2
                elif text.startswith("*/", at):
                    depth, at = depth - 1, at + 2
                else:
                    at += 1
            require(depth == 0, "unterminated Rust source comment")
            continue
        raw = raw_start.match(text, at)
        if raw:
            end = text.find('"' + raw[2], raw.end())
            require(end >= 0, "unterminated raw Rust source string")
            tokens.append(("raw" if raw[1] == "r" else "opaque", text[raw.end():end]))
            at = end + 1 + len(raw[2])
            continue
        byte_prefix = text.startswith(('b"', 'c"'), at)
        if text[at] == '"' or byte_prefix:
            start = at + (2 if byte_prefix else 1)
            at = start
            while at < size and text[at] != '"':
                at += 2 if text[at] == "\\" else 1
            require(at < size, "unterminated Rust source string")
            tokens.append(("opaque" if byte_prefix else "string", text[start:at]))
            at += 1
            continue
        char = character.match(text, at)
        if char:
            tokens.append(("opaque", ""))
            at = char.end()
            continue
        start = at
        if text.startswith("r#", at) and at + 2 < size and text[at + 2].isidentifier():
            at += 2
        if text[at].isidentifier():
            at += 1
            while at < size and ("a" + text[at]).isidentifier():
                at += 1
            value = text[start:at]
            tokens.append(("identifier", value[2:] if value.startswith("r#") else value))
        else:
            tokens.append(("punctuation", text[at]))
            at += 1
    return tokens


def _rust_include_argument(tokens, start, manifest_directory):
    closing = {"(": ")", "[": "]", "{": "}"}

    def arguments(at):
        require(at < len(tokens) and tokens[at][0] == "punctuation" and tokens[at][1] in closing,
                "malformed Rust include delimiter")
        end, values, at = closing[tokens[at][1]], [], at + 1
        while at < len(tokens) and tokens[at] != ("punctuation", end):
            value, at = expression(at)
            values.append(value)
            require(at < len(tokens), "truncated Rust include arguments")
            if tokens[at] == ("punctuation", ","):
                at += 1
            else:
                require(tokens[at] == ("punctuation", end), "nonconstant Rust include argument")
        require(at < len(tokens), "unterminated Rust include arguments")
        return values, at + 1

    def expression(at):
        require(at < len(tokens), "truncated Rust include expression")
        kind, value = tokens[at]
        if kind in ("string", "raw"):
            return _rust_include_literal(kind, value), at + 1
        require(kind == "identifier" and value in ("concat", "env")
                and at + 1 < len(tokens) and tokens[at + 1] == ("punctuation", "!"),
                "unsupported Rust include path expression")
        values, end = arguments(at + 2)
        if value == "concat":
            return "".join(values), end
        require(len(values) in (1, 2) and values[0] == "CARGO_MANIFEST_DIR"
                and manifest_directory is not None, "unsupported Rust include environment")
        return manifest_directory.as_posix(), end

    values, end = arguments(start)
    require(len(values) == 1, "Rust include requires one path argument")
    return values[0], end


def _rust_include_closure(root, names, package_directories, *, trace=None):
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root, "Rust include root is not canonical")
    names = set(names)
    packages = sorted((Path(p) for p in package_directories), key=lambda p: len(p.parts), reverse=True)
    pending = []
    for name in sorted(names):
        if name.endswith(".rs"):
            source = source_path(root, name)
            context = next((p for p in packages if source.is_relative_to(p)), None)
            pending.append((name, context))
    inspected = set()
    while pending:
        name, context = pending.pop()
        key = (name, context)
        if key in inspected:
            continue
        inspected.add(key)
        source = source_path(root, name)
        tokens = _rust_include_tokens(source.read_text())
        at = 0
        while at + 2 < len(tokens):
            if tokens[at][0] != "identifier" or tokens[at][1] not in ("include", "include_bytes", "include_str") \
                    or tokens[at + 1] != ("punctuation", "!"):
                at += 1
                continue
            kind = tokens[at][1]
            literal, at = _rust_include_argument(tokens, at + 2, context)
            require("\0" not in literal, "Rust include path contains NUL")
            unresolved = source.parent / literal
            require(not any(p.is_symlink() for p in (unresolved, *unresolved.parents)),
                    "symlink in Rust include path")
            included = unresolved.resolve()
            require(included != root and included.is_relative_to(root), "Rust include leaves checkout")
            relative = included.relative_to(root).as_posix()
            if included.exists():
                regular(included)
            names.add(relative)
            if trace is not None:
                trace.append({"source": name, "kind": kind, "included": relative,
                              "manifest_directory": context.relative_to(root).as_posix() if context else None})
            if kind == "include":
                pending.append((relative, context))
    return names


def directory_source_bindings(manifest):
    rows = manifest.get("sources")
    require(isinstance(rows, dict) and rows, "directory native source binding is absent")
    for name, value in rows.items():
        require(isinstance(name, str) and name and not Path(name).is_absolute()
                and ".." not in Path(name).parts and Path(name).as_posix() == name,
                "noncanonical directory native source path")
        require(name not in current_source_census.GENERATED,
                "generated native publication entered a directory source closure")
        require(isinstance(value, dict) and set(value) == {"bytes", "sha256"}
                and type(value["bytes"]) is int and value["bytes"] >= 0
                and isinstance(value["sha256"], str)
                and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None,
                "malformed directory native source identity")
    return rows

def source_census(root):
    initialization = json.loads(source_path(root, MANIFEST).read_bytes())
    directory = json.loads(source_path(root, DIRECTORY_MANIFEST).read_bytes())
    db_manifest = json.loads(source_path(root, database.DB_MANIFEST_PATH).read_bytes())
    owner_manifest = json.loads(source_path(root, ownermetadata.OWNER_MANIFEST_PATH).read_bytes())
    path_manifest = json.loads(source_path(root, pathprimitives.PATH_MANIFEST_PATH).read_bytes())
    existing_manifest = json.loads(source_path(root, existingowner.EXISTING_OWNER_MANIFEST_PATH).read_bytes())
    inputs = (set(manifest_source_paths(initialization))
              | set(directory_source_bindings(directory)) | set(database.source_bindings(db_manifest))
              | set(ownermetadata.source_bindings(owner_manifest))
              | set(pathprimitives.source_bindings(path_manifest))
              | set(existingowner.source_bindings(existing_manifest)))
    requested = set(CALLERS) | set(RUNNER_PATHS)
    scope, _ = current_source_census.retained_functions(Path(root))
    packages = scope["package_manifests"](Path(root))
    package_roots = tuple(manifest.parent for manifest in packages)
    # External harnesses stay byte-bound originals, not extra Cargo code roots.
    required = {name for name in requested if not name.endswith(".rs")
                or any((Path(root) / name).is_relative_to(package)
                       for package in package_roots)}
    require({NODE + "/tests/native_node.rs", SUPPORT_TEST} <= required,
            "actual Node qualification code root is outside its Cargo package")
    names = set(current_source_census.caller_sources(
        root, required, bound_inputs=inputs | requested))
    names.update(current_source_census.GENERATED)
    return tuple(sorted(names))

def mode_snapshot(root, names):
    return {name: stat.S_IMODE(source_path(root, name).stat().st_mode) for name in sorted(names)}

def metadata_consumer_binding(root):
    before = snapshot(root, METADATA_CONSUMER_PINS)
    for name, expected in METADATA_CONSUMER_PINS.items():
        require(before[name] == {"bytes": expected[0], "sha256": expected[1]},
                "metadata consumer source identity differs: " + name)
    store = source_path(root, NODE + "/src/store.rs").read_text()
    library = source_path(root, BOUNDARY + "/src/lib.rs").read_text()
    require(store.count(METADATA_SELECTED_HELPER) == 1,
            "selected metadata consumer path differs")
    require(library.count(METADATA_MODULE_DECLARATION) == 1,
            "metadata module selection differs")
    require(snapshot(root, before) == before, "metadata consumer source interval changed")
    return {
        "schema": "trnm.node-marker-metadata-statx.consumer-binding.v1",
        "sources": before,
        "selected_function": "validate_initialization_marker",
        "borrowed_file_observation": True,
        "original_open_flags_and_prepare_drop_finish_order_preserved": True,
        "default_and_original_test_helpers_preserved": True,
        "availability_cache_owner": "node_marker_metadata_statx::AVAILABILITY",
        "std_private_cache_shared": False,
        "whole_process_std_error_history_equivalent": False,
        "source_interval_unchanged": True,
    }

def open_consumer_binding(root):
    before = snapshot(root, OPEN_CONSUMER_PINS)
    for name, expected in OPEN_CONSUMER_PINS.items():
        require(before[name] == {"bytes": expected[0], "sha256": expected[1]},
                "open consumer source identity differs: " + name)
    store = source_path(root, NODE + "/src/store.rs").read_text()
    library = source_path(root, BOUNDARY + "/src/lib.rs").read_text()
    require(store.count(OPEN_SELECTED_HELPER) == 1,
            "selected open consumer path differs")
    require(library.count(OPEN_MODULE_DECLARATION) == 1,
            "open module selection differs")
    require(snapshot(root, before) == before, "open consumer source interval changed")
    return {
        "schema": "trnm.node-marker-open.consumer-binding.v1",
        "sources": before,
        "selected_function": "validate_initialization_marker",
        "original_open_flags_preserved": True,
        "single_owned_file_and_error_mapping_preserved": True,
        "metadata_prepare_drop_finish_order_preserved": True,
        "default_and_original_test_helpers_preserved": True,
        "libc_interposition_equivalence_claimed": False,
        "pthread_cancellation_equivalence_claimed": False,
        "source_interval_unchanged": True,
    }

def path_metadata_consumer_binding(root):
    before = snapshot(root, PATH_METADATA_CONSUMER_PINS)
    for name, expected in PATH_METADATA_CONSUMER_PINS.items():
        require(before[name] == {"bytes": expected[0], "sha256": expected[1]},
                "pathname-metadata consumer source identity differs: " + name)
    store = source_path(root, NODE + "/src/store.rs").read_text()
    library = source_path(root, BOUNDARY + "/src/lib.rs").read_text()
    helper = source_path(root, PATH_METADATA_HELPER).read_text()
    harness = source_path(root, PATH_METADATA_HARNESS).read_text()
    require(store.count(PATH_METADATA_SELECTED_HELPER) == 1
            and store.count(PATH_METADATA_ORIGINAL_PLAIN) == 1,
            "selected pathname-metadata consumer or original plain route differs")
    require(library.count(PATH_METADATA_MODULE_DECLARATION) == 1,
            "pathname-metadata module selection differs")
    require(helper == PATH_METADATA_ORIGINAL_PLAIN + "\n" + PATH_METADATA_SELECTED_HELPER,
            "pathname-metadata test helper is not the exact current store regions")
    require(harness.count("mod native_path_metadata_statx;") == 1
            and harness.count("super::native_path_metadata_statx::observe(path)") == 1
            and harness.count("super::observed_fs::pathname_metadata(path)") == 1
            and harness.count('include!("node_init_path_plain_source.rs");') == 1,
            "pathname-metadata test adapter does not reach the actual bridge")
    require(snapshot(root, before) == before, "pathname-metadata consumer source interval changed")
    return {
        "schema": "trnm.node-path-metadata-statx.consumer-binding.v1",
        "sources": before,
        "selected_function": "initialization_plain",
        "original_plain_and_nonordinary_routes_preserved": True,
        "single_no_follow_observation": True,
        "original_not_found_and_namespace_verdicts_preserved": True,
        "original_error_move_after_classifier_preserved": True,
        "standalone_error_injection_retained": True,
        "standalone_success_uses_actual_path_bridge": True,
        "availability_cache_owner": "node_path_metadata_statx::AVAILABILITY",
        "std_private_cache_shared": False,
        "whole_process_std_error_history_equivalent": False,
        "libc_interposition_equivalence_claimed": False,
        "pthread_cancellation_equivalence_claimed": False,
        "source_interval_unchanged": True,
    }

def owner_lock_consumer_binding(root):
    before = snapshot(root, OWNER_LOCK_CONSUMER_PINS)
    for name, expected in OWNER_LOCK_CONSUMER_PINS.items():
        require(before[name] == {"bytes": expected[0], "sha256": expected[1]},
                "owner-lock consumer source identity differs: " + name)
    store = source_path(root, NODE + "/src/store.rs").read_text()
    library = source_path(root, BOUNDARY + "/src/lib.rs").read_text()
    require(store.count(OWNER_LOCK_SELECTED_HELPER) == 1
            and store.count(OWNER_LOCK_SELECTED_CALL) == 1
            and store.count(OWNER_LOCK_ORDINARY_SELECTION) == 1,
            "selected owner-lock consumer or original ordinary selection differs")
    require(library.count(OWNER_LOCK_MODULE_DECLARATION) == 1,
            "owner-lock module selection differs")
    require(snapshot(root, before) == before, "owner-lock consumer source interval changed")
    return {
        "schema": "trnm.node-owner-lock.consumer-binding.v2",
        "sources": before,
        "selected_function": "initialization_owner",
        "selected_creating_condition": "ordinary || !existing_owner_only",
        "selected_existing_only_condition": "!ordinary && existing_owner_only",
        "selected_original_priority_preserved": True,
        "original_default_open_flock_body_preserved": True,
        "original_open_error_and_writer_busy_mapping_preserved": True,
        "original_db_owner_declaration_order_preserved": True,
        "one_nonblocking_exclusive_flock": True,
        "only_interrupted_open_retries": True,
        "unique_owned_file_transfer": True,
        "failed_flock_closes_only_its_owned_descriptor_once": True,
        "libc_interposition_equivalence_claimed": False,
        "pthread_cancellation_equivalence_claimed": False,
        "source_interval_unchanged": True,
    }

def create_consumer_binding(root):
    before = snapshot(root, CREATE_CONSUMER_PINS)
    for name, expected in CREATE_CONSUMER_PINS.items():
        require(before[name] == {"bytes": expected[0], "sha256": expected[1]},
                "marker-create consumer source identity differs: " + name)
    store = source_path(root, NODE + "/src/store.rs").read_text()
    library = source_path(root, BOUNDARY + "/src/lib.rs").read_text()
    require(store.count(CREATE_SELECTED_HELPER) == 1
            and store.count(CREATE_SELECTED_DISPATCH + "\n" + CREATE_FOLLOWUP) == 1
            and store.count(CREATE_ORIGINAL_STATEMENT) == 1
            and store.count(OWNER_LOCK_ORDINARY_SELECTION) == 1,
            "selected marker-create consumer or original creation order differs")
    require(library.count(CREATE_MODULE_DECLARATION) == 1,
            "marker-create module selection differs")
    require(snapshot(root, before) == before, "marker-create consumer source interval changed")
    return {
        "schema": "trnm.node-marker-create.consumer-binding.v1",
        "sources": before,
        "selected_function": "initialization_create_marker",
        "ordinary_initialization_only": True,
        "original_default_and_nonordinary_create_body_preserved": True,
        "exclusive_write_no_follow_cloexec_mode_0600": True,
        "original_error_conversion_preserved": True,
        "original_write_sync_directory_sync_and_cut_order_preserved": True,
        "unique_owned_file_transfer": True,
        "only_interrupted_open_retries": True,
        "partial_transport_failure_does_not_unlink_created_path": True,
        "libc_interposition_equivalence_claimed": False,
        "pthread_cancellation_equivalence_claimed": False,
        "source_interval_unchanged": True,
    }

def exists_consumer_binding(root):
    before = snapshot(root, EXISTS_CONSUMER_PINS)
    for name, expected in EXISTS_CONSUMER_PINS.items():
        require(before[name] == {"bytes": expected[0], "sha256": expected[1]},
                "path-exists consumer source identity differs: " + name)
    store_path, library_path = NODE + "/src/store.rs", BOUNDARY + "/src/lib.rs"
    store = source_path(root, store_path).read_bytes()
    library = source_path(root, library_path).read_bytes()
    recovered = merged_projection.recover_twentyone_consumers(
        {store_path: store, library_path: library}, root=root)
    store, library = recovered[store_path], recovered[library_path]
    appendix = EXISTS_SELECTED_APPENDIX.encode("utf-8")
    declaration = EXISTS_MODULE_DECLARATION.encode("utf-8")
    require(store.count(appendix) == 1 and store.endswith(appendix),
            "selected path-exists helper or placement differs")
    restored = store[:-len(appendix)]
    for old, new in reversed(EXISTS_SELECTED_EDITS):
        require(restored.count(new) == 1,
                "selected path-exists caller expression differs")
        restored = restored.replace(new, old, 1)
    require(identity(restored) == EXISTS_PREVIOUS_CONSUMERS[store_path],
            "complete path-exists store inverse differs from prepared nineteen-member source")
    require(library.count(declaration) == 1,
            "path-exists module selection differs")
    restored_library = library.replace(declaration, b"", 1)
    require(identity(restored_library) == EXISTS_PREVIOUS_CONSUMERS[library_path],
            "complete path-exists library inverse differs from prepared nineteen-member source")
    require(store.count(OWNER_LOCK_ORDINARY_SELECTION.encode("utf-8")) == 1,
            "path-exists ordinary feature selection differs")
    require(snapshot(root, before) == before, "path-exists consumer source interval changed")
    return {
        "schema": "trnm.node-path-exists.consumer-binding.v1",
        "sources": before,
        "previous_prepared_consumer_sources": EXISTS_PREVIOUS_CONSUMERS,
        "complete_store_and_library_inverse": True,
        "selected_function": "initialization_exists",
        "ordinary_initialization_only": True,
        "production_expressions_changed": 5,
        "original_boolean_short_circuit_order_preserved": True,
        "original_default_and_nonordinary_exists_calls_preserved": True,
        "observation_marker_exists_call_unchanged": True,
        "follow_symlinks": True,
        "ordinary_metadata_errors_return_false": True,
        "embedded_nul_returns_false": True,
        "non_utf8_path_bytes_preserved": True,
        "no_eintr_retry": True,
        "statx_probe_fallback_and_private_cache_protocol_bound": True,
        "internal_abi_error_propagated": True,
        "ffi_output_slot_ownership_checked": True,
        "shared_std_statx_cache_claimed": False,
        "libc_interposition_equivalence_claimed": False,
        "source_interval_unchanged": True,
    }



def directory_consumer_binding(root, leaf_name):
    proof = merged_projection.directory_consumer_binding(root, leaf_name)
    require(isinstance(BASE_COMMIT, str) and proof["actual_parent"]["commit"] == BASE_COMMIT,
            "directory consumer binding differs from the admitted actual parent")
    return proof

def directory_permissions_consumer_binding(root):
    return directory_consumer_binding(root, "permissions")

def directory_create_all_consumer_binding(root):
    return directory_consumer_binding(root, "mkdir")

def directory_metadata_consumer_binding(root):
    return directory_consumer_binding(root, "metadata")

def directory_names_consumer_binding(root):
    proof = merged_projection.names_consumer_binding(root)
    require(isinstance(BASE_COMMIT, str) and proof["actual_parent"]["commit"] == BASE_COMMIT,
            "Names consumer binding differs from the admitted actual parent")
    return proof

def db_metadata_consumer_binding(root):
    return merged_projection.database_consumer_binding(root)


def owner_metadata_consumer_binding(root):
    return merged_projection.owner_metadata_consumer_binding(root)



def path_primitives_consumer_binding(root):
    return merged_projection.path_primitives_consumer_binding(root)

def existing_owner_consumer_binding(root):
    return merged_projection.existing_owner_consumer_binding(root)

def existing_io_consumer_binding(root):
    return merged_projection.existing_io_consumer_binding(root)


def current_binding(root):
    proof = merged_projection.current_binding(root)
    require(isinstance(proof, dict) and proof.get("source_interval_unchanged") is True,
            "merged source projection did not close its interval")
    require(proof.get("original_tests") == ORIGINAL_TESTS,
            "merged projection changes the original initialization tests")
    require(isinstance(proof.get("store_chain"), dict) and proof["store_chain"]
            and isinstance(proof.get("library_chain"), dict) and proof["library_chain"],
            "merged projection omits its complete historical byte chains")
    sources, modes = proof.get("sources"), proof.get("source_modes")
    require(isinstance(sources, dict) and sources
            and isinstance(modes, dict) and set(modes) == set(sources),
            "merged projection actual source map is incomplete")
    require(snapshot(root, sources) == sources and mode_snapshot(root, sources) == modes,
            "merged projection source map is not the actual checkout")
    parent = proof.get("actual_parent")
    require(isinstance(BASE_COMMIT, str) and re.fullmatch(r"[0-9a-f]{40}", BASE_COMMIT) is not None,
            "combined qualification requires its fixed actual Git parent")
    require(isinstance(parent, dict) and parent.get("commit") == BASE_COMMIT,
            "combined source binding lacks the admitted actual Git parent")
    metadata_consumer_binding(root)
    open_consumer_binding(root)
    path_metadata_consumer_binding(root)
    owner_lock_consumer_binding(root)
    create_consumer_binding(root)
    exists_consumer_binding(root)
    directory_permissions_consumer_binding(root)
    directory_create_all_consumer_binding(root)
    directory_metadata_consumer_binding(root)
    directory_names_consumer_binding(root)
    require(proof.get("db_metadata_source_transition") == db_metadata_consumer_binding(root),
            "merged projection database/namespace source transition differs")
    require(proof.get("owner_metadata_source_transition") == owner_metadata_consumer_binding(root),
            "merged projection owner metadata/entry source transition differs")
    require(proof.get("path_primitives_source_transition") == path_primitives_consumer_binding(root),
            "merged projection path primitives/canonicalize source transition differs")
    require(proof.get("existing_owner_source_transition") == existing_owner_consumer_binding(root),
            "merged projection existing-only owner source transition differs")
    require(proof.get("existing_io_source_transition") == existing_io_consumer_binding(root),
            "merged projection six-layer existing I/O source transition differs")
    return proof

def actual_parent_binding(root):
    return current_binding(root)["actual_parent"]

def validate_source_contract(root, source_contract, native_manifest, directory_manifest=None,
                             db_manifest=None, owner_manifest=None, path_manifest=None,
                             existing_manifest=None):
    require(source_contract.get("schema") == SOURCE_SCHEMA, "source contract schema differs")
    validate_fresh_tcp_inputs(root, source_contract.get("fresh_native_refs"))
    require(native_manifest == json.loads(source_path(root, MANIFEST).read_bytes()),
            "initialization manifest argument is not the actual publication")
    actual_directory = json.loads(source_path(root, DIRECTORY_MANIFEST).read_bytes())
    if directory_manifest is not None:
        require(directory_manifest == actual_directory,
                "directory manifest argument is not the actual publication")
    directory_manifest = actual_directory
    actual_db_raw = source_path(root, database.DB_MANIFEST_PATH).read_bytes()
    actual_db = json.loads(actual_db_raw)
    if db_manifest is not None:
        require(db_manifest == actual_db, "database manifest argument is not the actual publication")
    db_manifest = actual_db
    require(source_path(root, database.DB_BINDING_PATH).read_bytes()
            == database.render_binding(actual_db_raw),
            "database metadata generated Rust binding differs")
    actual_owner_raw = source_path(root, ownermetadata.OWNER_MANIFEST_PATH).read_bytes()
    actual_owner = json.loads(actual_owner_raw)
    if owner_manifest is not None:
        require(owner_manifest == actual_owner, "owner metadata manifest argument differs")
    owner_manifest = actual_owner
    require(source_path(root, ownermetadata.OWNER_BINDING_PATH).read_bytes()
            == ownermetadata.render_binding(actual_owner_raw),
            "owner metadata generated Rust binding differs")
    actual_path_raw = source_path(root, pathprimitives.PATH_MANIFEST_PATH).read_bytes()
    actual_path = json.loads(actual_path_raw)
    if path_manifest is not None:
        require(path_manifest == actual_path, "path primitives manifest argument differs")
    path_manifest = actual_path
    require(source_path(root, pathprimitives.PATH_BINDING_PATH).read_bytes()
            == pathprimitives.render_binding(actual_path_raw),
            "path primitives generated Rust binding differs")
    actual_existing_raw = source_path(root, existingowner.EXISTING_OWNER_MANIFEST_PATH).read_bytes()
    actual_existing = json.loads(actual_existing_raw)
    if existing_manifest is not None:
        require(existing_manifest == actual_existing, "existing owner manifest argument differs")
    existing_manifest = actual_existing
    require(source_path(root, existingowner.EXISTING_OWNER_BINDING_PATH).read_bytes()
            == existingowner.render_binding(actual_existing_raw),
            "existing owner generated Rust binding differs")
    proof = current_binding(root)
    require(source_contract.get("actual_parent") == proof["actual_parent"],
            "source contract actual parent differs")
    require(source_contract.get("merged_source_binding") == proof,
            "source contract merged projection differs")
    require(source_contract.get("metadata_consumer_binding") == metadata_consumer_binding(root),
            "source contract metadata consumer binding differs")
    require(source_contract.get("open_consumer_binding") == open_consumer_binding(root),
            "source contract open consumer binding differs")
    require(source_contract.get("path_metadata_consumer_binding") == path_metadata_consumer_binding(root),
            "source contract pathname-metadata consumer binding differs")
    require(source_contract.get("owner_lock_consumer_binding") == owner_lock_consumer_binding(root),
            "source contract owner-lock consumer binding differs")
    require(source_contract.get("create_consumer_binding") == create_consumer_binding(root),
            "source contract marker-create consumer binding differs")
    require(source_contract.get("exists_consumer_binding") == exists_consumer_binding(root),
            "source contract path-exists consumer binding differs")
    require(source_contract.get("directory_permissions_consumer_binding") == directory_permissions_consumer_binding(root),
            "source contract directory_permissions_consumer_binding differs")
    require(source_contract.get("directory_create_all_consumer_binding") == directory_create_all_consumer_binding(root),
            "source contract directory_create_all_consumer_binding differs")
    require(source_contract.get("directory_metadata_consumer_binding") == directory_metadata_consumer_binding(root),
            "source contract directory_metadata_consumer_binding differs")
    require(source_contract.get("directory_names_consumer_binding") == directory_names_consumer_binding(root),
            "source contract directory_names_consumer_binding differs")
    require(source_contract.get("db_metadata_consumer_binding") == db_metadata_consumer_binding(root),
            "source contract database/namespace consumer binding differs")
    require(source_contract.get("owner_metadata_consumer_binding") == owner_metadata_consumer_binding(root),
            "source contract owner metadata/entry consumer binding differs")
    require(source_contract.get("path_primitives_consumer_binding") == path_primitives_consumer_binding(root),
            "source contract path primitives/canonicalize consumer binding differs")
    require(source_contract.get("existing_owner_consumer_binding") == existing_owner_consumer_binding(root),
            "source contract existing-only owner consumer binding differs")
    require(source_contract.get("existing_io_consumer_binding") == existing_io_consumer_binding(root),
            "source contract six-layer existing I/O consumer binding differs")
    pins = source_contract.get("files")
    require(isinstance(pins, dict) and set(source_census(root)) <= set(pins),
            "source closure is incomplete")
    observed = snapshot(root, pins)
    require(observed == pins, "source snapshot differs from reviewed contract")
    require(mode_snapshot(root, pins) == source_contract.get("source_modes"),
            "source modes differ from reviewed contract")
    for name, expected in DORMANT_BUILD_SCRIPTS.items():
        require(observed.get(name) == {"bytes": expected[0], "sha256": expected[1]},
                "reviewed dormant build source differs: " + name)
    manifest_source_paths(native_manifest)
    initialization_sources = {}
    for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
        initialization_sources.update(native_manifest[group])
    directory_sources = directory_source_bindings(directory_manifest)
    require(initialization_sources == directory_sources,
            "the two native publications do not bind the same actual merged input map")
    database.validate_db_archive(source_path(root, database.DB_HEX_PATH).read_bytes(),
                                 db_manifest, initialization_sources)
    require(database.source_bindings(db_manifest) == directory_sources,
            "all three native publications must bind the same actual merged input map")
    ownermetadata.validate_owner_archive(source_path(root, ownermetadata.OWNER_HEX_PATH).read_bytes(),
                                         owner_manifest, initialization_sources)
    require(ownermetadata.source_bindings(owner_manifest) == directory_sources,
            "all four native publications must bind the same actual merged input map")
    pathprimitives.validate_path_archive(source_path(root, pathprimitives.PATH_HEX_PATH).read_bytes(),
                                          path_manifest, initialization_sources)
    require(pathprimitives.source_bindings(path_manifest) == directory_sources,
            "all five native publications must bind the same actual merged input map")
    existingowner.validate_existing_owner_archive(
        source_path(root, existingowner.EXISTING_OWNER_HEX_PATH).read_bytes(),
        existing_manifest, initialization_sources)
    require(existingowner.source_bindings(existing_manifest) == directory_sources,
            "all six native publications must bind the same actual merged input map")
    required = set(CALLERS) | set(RUNNER_PATHS) | set(proof["sources"])
    require(required <= set(initialization_sources),
            "dual native publication lacks a current caller or qualification input")
    require(native_manifest.get("minimum_caller_binding_present") is True
            and directory_manifest.get("minimum_caller_binding_present") is True
            and db_manifest.get("minimum_caller_binding_present") is True
            and owner_manifest.get("minimum_caller_binding_present") is True
            and path_manifest.get("minimum_caller_binding_present") is True
            and existing_manifest.get("minimum_caller_binding_present") is True,
            "dual native caller binding is not asserted")
    for name, expected in initialization_sources.items():
        require(observed.get(name) == expected,
                "dual native publication source binding differs: " + name)
    return observed

def validate_fresh_tcp_inputs(root, value):
    require(isinstance(value, dict)
            and set(value) == {"schema", "component", "static_result", "source_admission"}
            and value["schema"] == "trnm.final-product-selection.native-inputs.v1"
            and value["component"] == "tcp_frame",
            "current TCP native input contract differs")
    documents = {}
    for role in ("source_admission", "static_result"):
        ref = value[role]
        require(isinstance(ref, dict) and set(ref) == {"path", "identity"}
                and set(ref["identity"]) == {"bytes", "sha256"},
                "current TCP exact original reference differs")
        path = regular(Path(ref["path"]))
        require(not path.is_relative_to(root), "native/admission original is inside its own source tree")
        raw = path.read_bytes()
        require(file_identity(path) == ref["identity"] and identity(raw) == ref["identity"],
                "current TCP original bytes differ: " + role)
        documents[role] = json.loads(raw)
    admission = documents["source_admission"]
    require(admission["schema"] == "trnm.fixed4fa.combined-source-admission.v1"
            and admission["status"] == "SOURCE_ADMITTED_NOT_QUALIFIED"
            and admission["worktree"] == str(root)
            and admission["actual_git_parent"] == {
                "commit": BASE_COMMIT, "tree": "f7a3b2991627c06a563a83196b565ddb9feec0c3"},
            "TCP source admission does not describe the actual fixed4fa tree")
    native = documents["static_result"]
    require(native["schema"] == "trnm.tcp-frame-composition.static-artifacts.v1"
            and native["status"] == "PASS",
            "TCP producer must be an actual successful static build")
    return value

def environment(settings, output, mode):
    require(mode in ("default", "selected"), "unknown qualification mode")
    required = {"home", "rust_bin", "cargo_home", "hia_toolchain_root", "hia_compiler"}
    require(set(settings) == required, "environment contract keys differ")
    rust = Path(settings["rust_bin"])
    for path in settings.values():
        require(Path(path).is_absolute() and ".." not in Path(path).parts, "environment path is not absolute")
    env = dict(
        HOME=settings["home"], PATH=str(rust) + ":/usr/bin:/bin",
        CARGO_HOME=settings["cargo_home"], CARGO_BUILD_JOBS="2", CARGO_INCREMENTAL="0",
        CARGO_NET_OFFLINE="true", CARGO_PROFILE_DEV_DEBUG="0", CARGO_TERM_COLOR="never",
        CARGO_TARGET_DIR=str(output / "targets" / mode), TMPDIR=str(output / "tmp" / mode),
        RUSTC=str(rust / "rustc"), RUSTDOC=str(rust / "rustdoc"),
        TRNM_HIA_RUSTC=str(rust / "rustc"), LD_LIBRARY_PATH=str(rust.parent / "lib"),
        HIA_TOOLCHAIN_ROOT=settings["hia_toolchain_root"], HIA_NATIVE_COMPILER=settings["hia_compiler"],
        HIA_NATIVE_COMPILER_SHA256=COMPILER_SHA, PYTHONDONTWRITEBYTECODE="1",
        GIT_OPTIONAL_LOCKS="0", LC_ALL="C.UTF-8", LANG="C.UTF-8",
    )
    if mode == "selected":
        env[PROFILE] = "selfhost"
        env[TCP_PROFILE] = "selfhost"
    require("TRNM_W1_LINK_PROFILE" not in env and "TRNM_HIA_PREPARE_BACKEND" not in env,
            "unrelated native profile escaped environment isolation")
    return env

def cargo_argv(root, rust_bin, mode, action):
    require(mode in ("default", "selected"), "unknown qualification mode")
    base = [str(Path(rust_bin) / "cargo")]
    manifest = ["--manifest-path", str(root / "trillionnium/Cargo.toml"), "--locked", "--offline"]
    feature = ["--features", FEATURE + "," + TCP_FEATURE] if mode == "selected" else []
    if action == "metadata":
        return base + ["metadata"] + manifest + ["--format-version", "1", "--filter-platform", "x86_64-unknown-linux-gnu"] + (
            ["--features", "trnm-pon-node/" + FEATURE + ",trnm-pon-node/" + TCP_FEATURE] if mode == "selected" else [])
    targets = {"ordinary-build": ["build", "--bin", "trnm-pon-node"],
               "unit-build": ["test", "--lib", "--no-run"],
               "integration-build": ["test", "--test", "native_node", "--no-run"],
               "clippy": ["clippy", "--lib", "--bin", "trnm-pon-node", "--test", "native_node"]}
    require(action in targets, "unapproved Cargo action")
    command, *flags = targets[action]
    argv = base + [command] + manifest + ["-p", "trnm-pon-node"] + flags + feature + ["--message-format=json-render-diagnostics"]
    if action == "clippy":
        argv += ["--", "-D", "warnings"]
    return argv

def metadata_contract(root, data, mode):
    packages = {row["id"]: row for row in data["packages"]}
    named = {row["name"]: row for row in data["packages"] if row.get("source") is None}
    require("trnm-pon-node" in named and "trnm-sqlite-io-boundary" in named, "Cargo metadata lacks owned packages")
    node, boundary = named["trnm-pon-node"], named["trnm-sqlite-io-boundary"]
    require(Path(node["manifest_path"]) == root / NODE / "Cargo.toml"
            and Path(boundary["manifest_path"]) == root / BOUNDARY / "Cargo.toml",
            "Cargo package source paths differ")
    resolve = {row["id"]: row for row in data["resolve"]["nodes"]}
    node_features = set(resolve[node["id"]]["features"])
    require(node_features <= {"default", FEATURE, TCP_FEATURE}
            and (FEATURE in node_features) == (TCP_FEATURE in node_features) == (mode == "selected"),
            "Node feature/profile selection differs")
    boundary_features = set(resolve[boundary["id"]]["features"])
    require(boundary_features <= {"default", FEATURE, TCP_FEATURE}
            and (FEATURE in boundary_features) == (TCP_FEATURE in boundary_features) == (mode == "selected"),
            "boundary feature/profile selection differs")
    reached, pending = set(), [node["id"]]
    while pending:
        package_id = pending.pop()
        if package_id in reached:
            continue
        reached.add(package_id)
        package = packages[package_id]
        if package.get("source") is None:
            manifest = Path(package["manifest_path"])
            require(manifest.is_relative_to(root), "local Cargo package leaves checkout")
            for target in package["targets"]:
                if target["kind"] == ["custom-build"]:
                    relative = Path(target["src_path"]).relative_to(root).as_posix()
                    require(relative in ALLOWED_BUILD_SCRIPTS, "unreviewed Cargo build helper: " + relative)
            if package["name"] == "trnm-generation-prepare-boundary":
                require(set(resolve[package_id]["features"]) <= {"default"},
                        "unrelated generation native build feature became active")
        for dependency in resolve[package_id].get("deps", []):
            kinds = dependency.get("dep_kinds", [])
            if package_id == node["id"] or any(kind.get("kind") != "dev" for kind in kinds):
                pending.append(dependency["pkg"])
    return {"node": node["id"], "boundary": boundary["id"], "features": sorted(node_features),
            "boundary_features": sorted(boundary_features), "packages": packages,
            "reachable_package_ids": sorted(reached)}

def events(raw):
    rows = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except (ValueError, UnicodeDecodeError) as error:
            raise ValueError("Cargo stdout is not complete JSON events") from error
        require(isinstance(row, dict), "Cargo event is not an object")
        rows.append(row)
    require(any(row.get("reason") == "build-finished" and row.get("success") is True for row in rows),
            "Cargo lacks successful build-finished event")
    return rows

def artifact_event(root, rows, metadata, mode, role, target_root):
    shapes = {
        "ordinary": ("trnm-pon-node", ["bin"], NODE + "/src/main.rs", False),
        "unit": ("trnm_pon_node", ["lib"], NODE + "/src/lib.rs", True),
        "integration": ("native_node", ["test"], NODE + "/tests/native_node.rs", True),
    }
    require(role in shapes, "unknown Cargo artifact role")
    name, kind, relative, tests = shapes[role]
    found = [row for row in rows if row.get("reason") == "compiler-artifact"
             and row.get("package_id") == metadata["node"] and row.get("executable")
             and row["target"]["name"] == name and row["target"]["kind"] == kind
             and row.get("profile", {}).get("test") is tests]
    require(len(found) == 1, "exact Node executable artifact is missing or duplicated")
    row = found[0]
    require(Path(row["target"]["src_path"]) == root / relative, "Node artifact source path differs")
    require(set(row.get("features", [])) == set(metadata["features"])
            and (FEATURE in row.get("features", [])) == (mode == "selected"),
            "Node artifact feature list differs")
    path = regular(Path(row["executable"]), single_link=False)
    require(path.is_relative_to(target_root), "Node artifact leaves its dedicated target directory")
    for event in rows:
        if event.get("reason") == "compiler-artifact" and event.get("package_id") == metadata["node"]:
            target = event["target"]
            require((target["kind"] == ["lib"] and target["name"] == "trnm_pon_node"
                     and Path(target["src_path"]) == root / NODE / "src/lib.rs")
                    or (target["kind"] == ["bin"] and target["name"] == "trnm-pon-node"
                        and Path(target["src_path"]) == root / NODE / "src/main.rs")
                    or (target["kind"] == ["test"] and target["name"] == "native_node"
                        and Path(target["src_path"]) == root / NODE / "tests/native_node.rs"),
                    "unapproved Node target was compiled")
    return path, row

def listed_tests(raw):
    try:
        lines = raw.decode("utf-8").splitlines()
    except UnicodeDecodeError as error:
        raise ValueError("test roster is not UTF-8") from error
    result = [line[:-6] for line in lines if line.endswith(": test")]
    require(len(result) == len(set(result)), "test roster contains duplicate names")
    return result

def require_roster(raw, wanted):
    actual = listed_tests(raw)
    require(set(actual) == set(wanted), "scoped original test roster differs")
    return actual

def require_test_pass(raw, name):
    text = raw.decode("utf-8")
    prefix = "test " + name + " ..."
    final = text.rstrip().splitlines()[-1] if text.strip() else ""
    require(len(re.findall(r"^" + re.escape(prefix), text, re.MULTILINE)) == 1
            and final.startswith("test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured;")
            and re.fullmatch(r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; [0-9]+ filtered out; finished in [0-9.]+s", final),
            "exact original test did not execute successfully")
    if name == INTEGRATION:
        require(re.findall(r"actual child exit86 at ([^\s]+)", text) == list(CUTS),
                "original process-cut witness roster differs")

class Commands:
    def __init__(self, root, output):
        self.root, self.output, self.records = root, output, []
        (output / "commands").mkdir()

    def run(self, label, argv, env, cwd=None, timeout=1800):
        require(label and "/" not in label and label not in [r["label"] for r in self.records],
                "duplicate or invalid command label")
        directory = self.output / "commands" / (f"{len(self.records):03d}-" + label)
        directory.mkdir()
        stdout, stderr = directory / "stdout.raw", directory / "stderr.raw"
        cwd = Path(cwd) if cwd is not None else self.root
        started = time.monotonic()
        expired, launch_error, returncode, cleanup = False, None, None, []
        with stdout.open("xb") as out, stderr.open("xb") as err:
            try:
                process = subprocess.Popen([str(x) for x in argv], cwd=cwd, env=env,
                                           stdout=out, stderr=err, start_new_session=True)
                try:
                    returncode = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    expired = True
                    for sig, bound in ((signal.SIGTERM, 5), (signal.SIGKILL, 15)):
                        try:
                            os.killpg(process.pid, sig)
                            cleanup.append({"signal": int(sig), "sent": True})
                        except ProcessLookupError:
                            cleanup.append({"signal": int(sig), "sent": False})
                        try:
                            returncode = process.wait(timeout=bound)
                            break
                        except subprocess.TimeoutExpired:
                            continue
                    if returncode is None:
                        cleanup.append({"unreaped_after_sigkill": True})
            except (OSError, ValueError) as error:
                launch_error = type(error).__name__ + ": " + str(error)
        record = dict(label=label, argv=[str(x) for x in argv], cwd=str(cwd), env=env,
                      returncode=returncode, timed_out=expired, launch_error=launch_error,
                      cleanup=cleanup, seconds=time.monotonic() - started,
                      stdout={"path": str(stdout), **file_identity(stdout)},
                      stderr={"path": str(stderr), **file_identity(stderr)})
        save(directory / "command.json", record)
        self.records.append(record)
        require(launch_error is None, "command launch failed: " + label)
        require(not expired, "command timed out: " + label)
        require(returncode is not None, "command completion is unknown: " + label)
        require(returncode == 0, "command returned nonzero: " + label)
        return stdout.read_bytes()

    def reread(self):
        for position, record in enumerate(self.records):
            receipt = self.output / "commands" / (f"{position:03d}-" + record["label"]) / "command.json"
            require(json.loads(regular(receipt).read_bytes()) == record, "original command receipt changed")
            require(record["launch_error"] is None and not record["timed_out"] and record["returncode"] == 0,
                    "command completion contract changed")
            for stream in ("stdout", "stderr"):
                value = record[stream]
                require(file_identity(Path(value["path"])) == {k: value[k] for k in ("bytes", "sha256")},
                        "original command stream changed")

def validate_status(raw):
    require(raw.endswith(b"\n") and raw.count(b"\n") == 1, "status CLI stdout framing differs")
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as error:
        raise ValueError("status CLI stdout is not JSON") from error
    require(set(data) == {"result", "clock_scope", "production_activation"}
            and data["clock_scope"] == "logical-test" and data["production_activation"] is False,
            "status CLI wrapper differs")
    value = data["result"]
    require(isinstance(value, dict) and set(value) == {
                "network", "parameters", "genesis", "tip", "height", "chainwork_hex", "state_root",
                "generation", "state_keys", "stored_blocks", "events", "authenticated_sessions",
                "authenticated_pending", "authenticated_audit_rows", "authenticated_outbox_sessions",
                "authenticated_outbox_pending", "production_activation"},
            "status CLI original result field roster differs")
    require(value.get("height") == 0 and value.get("generation") == 0
            and value.get("stored_blocks") == 1 and value.get("events") == 0
            and value.get("tip") == value.get("genesis") and value.get("production_activation") is False,
            "status CLI is not the original initialized development state")
    for field in ("authenticated_sessions", "authenticated_pending", "authenticated_audit_rows",
                  "authenticated_outbox_sessions", "authenticated_outbox_pending"):
        require(value.get(field) == 0, "fresh status contains unexpected authenticated state")
    return data
