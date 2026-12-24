"""Source, scope and process contracts for ordinary initialization schema intake.

The original Node process scope remains fixed. Complete schema/guard/pathname/marker
source inverses and the current canonical-path provenance remain explicit.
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
import store_chain as schema_source_chain
import source_census as schema_source_census

FEATURE = "hia-node-init-io-native"
PROFILE = "TRNM_NODE_INIT_IO_PROFILE"
NODE = "trillionnium/crates/trnm-pon-node"
BOUNDARY = "trillionnium/crates/trnm-sqlite-io-boundary"
PLATFORM = "hia/platform/node_init_schema_validation_v1"
MARKER_PLATFORM = "hia/platform/node_init_marker_validation_v1"
PARENT_PLATFORM = "hia/platform/node_init_cleanup_v1"
INITIALIZATION_PLATFORM = "hia/platform/node_init_io_v1"
SOURCE_SCHEMA = "trnm.node-init-schema.qualification-source.v1"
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
RUNNER_PATHS = tuple(PLATFORM + "/" + name for name in
                    ("qualify.py", "qualification_common.py", "node_init_elf.py",
                     "qualification_controller.py", "store_inverse.json", "QUALIFICATION.md")) + (
                         "hia/tests/test_node_init_schema_validation_qualification.py",
                         PLATFORM + "/store_original.py", PLATFORM + "/store_chain.py",
                         "hia/tests/test_node_init_marker_validation_original.py")
REVIEWED = {
    NODE + "/src/store.rs": (398188, "dcbd53adc84317b256136d0781efce4985363a01b9af2d947d0b9b122527f50b"),
    NODE + "/src/main.rs": (130563, "7d0d131c9487f2e4eb6fe6edf9b0afa8cf69c2faad9e922bdc739aa4c51e37d3"),
    NODE + "/src/lib.rs": (37947, "baafb16f125fda88b09d2342a0b6badb253497742c9a106921e8416e930f108d"),
    NODE + "/tests/native_node.rs": (62584, "733aa817d0aa25a915576ab85acd50acc21166afbff526e54895c3ca0ec6b05c"),
    BOUNDARY + "/src/node_init_io.rs": (9630, "1fbfa6eb3aa8d0f65b554b2f575a07ed237cd5bee099671c83404c65a378c0fa"),
    "hia/tests/rust_node_init_io_boundary.rs": (14256, "2b08dbcbbf12a5c60a03e047bdbdd23b32ca98e7f57ba0b0271d29cf8116cafd"),
}
PARENT_RUNNER_PINS = {
    "hia/platform/node_init_io_v1/qualify.py": [
        25271,
        "ccfa50494f29d13c9ca23220ef55aa411e46fc23f65d1962fe93a5393f6f5ef8"
    ],
    "hia/platform/node_init_io_v1/qualification_common.py": [
        34597,
        "54d83811fb73108211f1b104ddb099ae808365c2eed740d683ceca2eaf0b79a1"
    ],
    "hia/platform/node_init_io_v1/node_init_elf.py": [
        14970,
        "b551551834632e4097ebb69222d2439bd0b7b978a0c6be9fb39fbac0a554a32e"
    ],
    "hia/platform/node_init_io_v1/qualification_controller.py": [
        8579,
        "fdb7295c14579a95ea73645aa49f699917d9de0c9173e5d2b40a6f358f15e134"
    ],
    "hia/platform/node_init_io_v1/store_inverse.json": [
        12442,
        "a71ba3908021509f8eb5ea616d96917c5add03949366b2540125712a3ccf058f"
    ],
    "hia/platform/node_init_io_v1/QUALIFICATION.md": [
        10597,
        "6a2c28be8011d61a09e34858a9d0114fc19bac74cc1efc552bc888ce57c87a1e"
    ],
    "hia/tests/node_init_io_qualification_original.py": [
        23283,
        "15c7e8aee9a7062a0f5de6df5b61c99306deea405b744333b51a8c216ebbcf84"
    ]
}
CLEANUP_RUNNER_PINS = {
    "hia/platform/node_init_cleanup_v1/qualify.py": [
        26126,
        "929723cc5c7d0a20ae24b166ad118d210212c988a982e788237adf46452e17b3"
    ],
    "hia/platform/node_init_cleanup_v1/qualification_common.py": [
        39024,
        "b32327fbcdad324453fdbaea73dd2b3a27c1582b7402ba2f0386dbbf0e0c060f"
    ],
    "hia/platform/node_init_cleanup_v1/node_init_elf.py": [
        18950,
        "7c4b12c8e2d69a1f858767df996d0629db0799503d53278f7e22628474516bb9"
    ],
    "hia/platform/node_init_cleanup_v1/qualification_controller.py": [
        8633,
        "790885be93195703c40dc03f0bc140f4bb8893ca37d00bfb057fbe1455d637d1"
    ],
    "hia/platform/node_init_cleanup_v1/store_inverse.json": [
        3708,
        "acef5f83dbaf2600b7441d26725d14b69c14a46ede5d6d90003af37e74eb3425"
    ],
    "hia/platform/node_init_cleanup_v1/store_original.py": [
        3154,
        "69170f9dbe334a1f92856ba808476e917ce2306df7a9303ed76a2bc1a2b5e962"
    ],
    "hia/platform/node_init_cleanup_v1/QUALIFICATION.md": [
        12131,
        "d125af0306b24330dae1a0f59602885df75c85df0d74f9b35274ff78a693d45d"
    ],
    "hia/tests/node_init_cleanup_qualification_original.py": [
        27496,
        "a4ba7efa1e1f57c71f902655d44829ed3d987e85bd4cd0e78e7f3051d4e04b2b"
    ],
    "hia/tests/test_node_init_cleanup_qualification.py": [
        905,
        "e86b18d7cda00703ce68de39ce16ab611118e2aa067f917ff13368219b6b5ef9"
    ]
}
PARENT_RUNNER_PINS.update(CLEANUP_RUNNER_PINS)
MARKER_RUNNER_PINS = {
    "hia/platform/node_init_marker_validation_v1/qualify.py": [
        26332,
        "d5288320b632e8c09a164066747870bb9f3b96a11f11d1f0f84e9e6f4d646a87"
    ],
    "hia/platform/node_init_marker_validation_v1/qualification_controller.py": [
        8643,
        "b17fc6870fbc3dabd8bee355d91364d924312b02c8646ae1c7b044b2d8d73778"
    ],
    "hia/platform/node_init_marker_validation_v1/QUALIFICATION.md": [
        18781,
        "a1d908cb3578b620a55ec7e81f42b65634b28ef19a75eaa0fee3cc7ffd5a1785"
    ],
    "hia/platform/node_init_marker_validation_v1/node_init_elf.py": [
        24728,
        "ccdd2b4a4fbb9d251eec61dac57939ddcd4bddd1fbef0f10a767cd368b8c7f90"
    ],
    "hia/tests/test_node_init_marker_validation_qualification.py": [
        28847,
        "81acef6749dabef30b161c0bfe350fa06b7954bdcc564e3248a70fc48010b878"
    ],
    "hia/platform/node_init_marker_validation_v1/qualification_common.py": [
        41857,
        "efdbb5c0f5a774d6b8be5b0507ad6fb91437a9fa8625d7e1e9b61421b7027a27"
    ],
    "hia/platform/node_init_marker_validation_v1/store_original.py": [
        3358,
        "c428e743e85deba67c37b004f58ed0bd40079372c6541b9d27734d7febcb927b"
    ],
    "hia/platform/node_init_marker_validation_v1/store_inverse.json": [
        17256,
        "18ffa1fdaccaeff3aad50debee4d0daa9450b6727debe914aa790b3302ee14aa"
    ],
    "hia/platform/node_init_marker_validation_v1/store_chain.py": [
        11589,
        "5ce20be05f9005aaabfefe29aca5fc2fa06bec15a539f48a36f55b06af36b96b"
    ]
}
PARENT_RUNNER_PINS.update(MARKER_RUNNER_PINS)
PATH_RUNNER_PINS = {
    "hia/platform/node_init_path_validation_v1/qualify.py": [
        26702,
        "04bea70bd3eef7d7a3d0ce5ebebe6990bcdd05271713724b70337ffea6d04be8"
    ],
    "hia/platform/node_init_path_validation_v1/qualification_controller.py": [
        8880,
        "f387c7adb87a88987686b077afe5fa1052eaf277310a6f8ed60a88b410cb3f91"
    ],
    "hia/platform/node_init_path_validation_v1/QUALIFICATION.md": [
        12526,
        "ec0714edeb34896edce589aeaadfbd2cd7ecae78ca04697f694edab8227f600e"
    ],
    "hia/platform/node_init_path_validation_v1/node_init_elf.py": [
        30362,
        "509ea84f226f162062d0e18549244c36ebaaf1d54abe6336822bbc8d2e6ab091"
    ],
    "hia/tests/test_node_init_path_validation_qualification.py": [
        30238,
        "d5b2baae9b405aaf313bde70254195eae8a0c3ab4df3788ad51e480b9c137baf"
    ],
    "hia/platform/node_init_path_validation_v1/qualification_common.py": [
        45513,
        "154a3d97aeda403d889161e2e9cbe1f7827f6cd96d1c1e1824a2aaff8749f358"
    ],
    "hia/platform/node_init_path_validation_v1/store_original.py": [
        3357,
        "757797c54101eb478ff91604ca0fa2ac142f7b9e5ceddc910993135676fda86d"
    ],
    "hia/platform/node_init_path_validation_v1/store_inverse.json": [
        10877,
        "59dc133bd3d770d4652302fe099bbda1e6007ab55ffba63ac42dd74cc94360ef"
    ],
    "hia/platform/node_init_path_validation_v1/store_chain.py": [
        7970,
        "0e96ba201c481e8293f9672d5a79030dcddcfb74b8c76be2a0186d2a7d1adddd"
    ],
    "hia/platform/node_init_path_validation_v1/source_census.py": [
        6678,
        "899c5a67352b9afa4c409ef8dadc4a507e467549362edeb0756d1a9e6a0c026f"
    ],
    "hia/platform/node_init_path_validation_v1/install_publication.py": [
        31334,
        "c11f037e48187d4d8c1cc7eb61f8bf593352330494bb272f599bd85a900158df"
    ]
}
PARENT_RUNNER_PINS.update(PATH_RUNNER_PINS)
GUARD_RUNNER_PINS = {
    "hia/platform/node_init_guard_validation_v1/qualify.py": [
        26912,
        "f325041dd458dd2254d39b2803f6c8975a763278f97fe6cd362c10322ee0d7f0"
    ],
    "hia/platform/node_init_guard_validation_v1/qualification_controller.py": [
        8893,
        "453eb53bd9a2d023e8f257a75b17f59d7d23da30c5fcc568e9d2d614dfece822"
    ],
    "hia/platform/node_init_guard_validation_v1/QUALIFICATION.md": [
        14656,
        "8a5b0907ce3c60617d9ba46159fb725bd1707427462ac3b0a065117f1aafebc7"
    ],
    "hia/platform/node_init_guard_validation_v1/node_init_elf.py": [
        36035,
        "8c0cadbc95f95b37879e0ae1b0de1b7baa37100030960733b25e9389a6980efb"
    ],
    "hia/platform/node_init_guard_validation_v1/qualification_common.py": [
        49656,
        "dde0c35978823d0c630cc873101c69987b302b7ed786c5e320b1f72eb3a4be2e"
    ],
    "hia/platform/node_init_guard_validation_v1/store_original.py": [
        1616,
        "f9a77efe6af07dd04d849ed828ec17d0ebfbbbb2fc875fa02c4fdb0d6e199828"
    ],
    "hia/platform/node_init_guard_validation_v1/store_inverse.json": [
        25931,
        "036e5580baf26036d4ebc994f67e79edd30f356e46cf66507a07eabb6feeed9e"
    ],
    "hia/platform/node_init_guard_validation_v1/store_chain.py": [
        8097,
        "265ad2681504510ce3a434c2fbc8985ba7ac23d27c3c16e7fe361111a226bb92"
    ],
    "hia/platform/node_init_guard_validation_v1/source_census.py": [
        6727,
        "ab56449d31e4cd5b4ac5795440a995b153bb72baac88c8e001ba10690ab52ca0"
    ],
    "hia/platform/node_init_guard_validation_v1/install_publication.py": [
        31639,
        "895c48b06bdbaa28186bca7f3c27fddea18b1c385e2d1ea10dff016b80496c20"
    ],
    "hia/platform/node_init_guard_validation_v1/qualification_test_fixtures.py": [
        17235,
        "22a11ab63dd195f03f37f05ce3a3bdea92ec8b1c94cd74efdc472f1a42a5f184"
    ],
    "hia/tests/test_node_init_guard_validation_qualification.py": [
        30964,
        "c555b4a14acfc2e231deb2e0d7c0bc308abc7a2649e859af0c7c5be90d580f44"
    ]
}
PARENT_RUNNER_PINS.update(GUARD_RUNNER_PINS)
PARENT_RUNNER_PATHS = tuple(PARENT_RUNNER_PINS)
REVIEWED.update(PARENT_RUNNER_PINS)
REVIEWED["hia/tests/test_node_init_io_qualification.py"] = [900, "43683f5cb5d7c28c0f3df8d5a994857a66befd0038283e76f531da14631cce3a"]
REVIEWED.update({
    "hia/tests/node_init_cleanup_qualify_original_v15.py": [
        26036,
        "2a67df0d19c7c2ae396a85b9dd26bbd783b390c0971115f2db83478f896acb3c"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs": [
        3043,
        "ce741a3ec4865390b0a8aad7221c3fb019f133b4eb421de09588fe59a25bca0a"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_cleanup.rs": [
        7775,
        "edca47f7156716703a56202ef3fa44b09fd09e3c4bb34ee20eb7238338c72bb2"
    ],
    "hia/tests/rust_node_init_cleanup_boundary.rs": [
        8451,
        "f3fccefe8a28ea14e5cd0d755b521dba718eb965f6d28caadba517be761b1518"
    ],
    "hia/platform/node_init_cleanup_v1/store_original.py": [
        3154,
        "69170f9dbe334a1f92856ba808476e917ce2306df7a9303ed76a2bc1a2b5e962"
    ],
    "hia/platform/node_init_cleanup_v1/store_inverse.json": [
        3708,
        "acef5f83dbaf2600b7441d26725d14b69c14a46ede5d6d90003af37e74eb3425"
    ],
    "hia/tests/node_init_cleanup_original_v15.py": [
        4231,
        "6999838e01cd47cdcb1ed066989204a5b94f4220f05a2f8ad767f28120665060"
    ],
    "hia/tests/test_node_init_cleanup_original.py": [
        207,
        "d085154de03d581bb91d4eff86a901ebf2ab205747b6baaf81ac7597594e7efe"
    ],
    "trillionnium/crates/trnm-pon-node/Cargo.toml": [
        3924,
        "1ca2fdc7b4fa0f0655bef61c062ecdb62ecd6543f09abc4b160ef6069fcfb2d4"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml": [
        648,
        "ff1bdb718b40269fc13eff69dba98087c64166fb736f62bf9cae7baed7c2ddbd"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/build.rs": [
        21239,
        "66b43780a04ec90c28dbc12ba280dabff5c923d90f444ba0b8cc7ac6e649912d"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/unix_layout_witness.c": [
        3256,
        "c2951d602d504cb319be5367a8245b6e44a91f0a4f2ebf57f86599b289d1a2e1"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs": [
        9068,
        "ffd81047e1a67e854e1685bf2c92f631495ee7c4ddbc16e962130c24fbcec599"
    ]
})
MARKER_REVIEWED = {
    "hia/platform/node_init_marker_validation_v1/CONTRACT.md": [
        8982,
        "f756770267280414adfe1bbf1671bc9b0f33cfe945740432558112862f57c948"
    ],
    "hia/platform/node_init_marker_validation_v1/validate.hepta": [
        8576,
        "0be835e1bb09fe38a017813238634c29284ec95f34991fbee2a3449ebff2c8ed"
    ],
    "hia/platform/node_init_marker_validation_v1/store_original.py": [
        3358,
        "c428e743e85deba67c37b004f58ed0bd40079372c6541b9d27734d7febcb927b"
    ],
    "hia/platform/node_init_marker_validation_v1/store_inverse.json": [
        17256,
        "18ffa1fdaccaeff3aad50debee4d0daa9450b6727debe914aa790b3302ee14aa"
    ],
    "hia/tests/test_node_init_marker_validation_original.py": [
        7976,
        "88a770f8f71943713fca7bf97f439633c6537807b4979554deb0841d784fe557"
    ],
    "hia/tests/rust_node_init_marker_validation_boundary.rs": [
        18602,
        "a0a30dfdd9c8ba4c216f496ed3f408d2f31e7e529fc0b01ad5329e500bc6864b"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_marker_validation.rs": [
        10401,
        "e0efce8bdd9eb9bb33a3c26762e0f9c5e14a10f01545f052c9f5249bb57b04ba"
    ],
    "hia/platform/node_init_marker_validation_v1/node_init_elf.py": [
        24728,
        "ccdd2b4a4fbb9d251eec61dac57939ddcd4bddd1fbef0f10a767cd368b8c7f90"
    ],
    "hia/platform/node_init_marker_validation_v1/store_chain.py": [
        11589,
        "5ce20be05f9005aaabfefe29aca5fc2fa06bec15a539f48a36f55b06af36b96b"
    ]
}
REVIEWED.update(MARKER_REVIEWED)
PATH_REVIEWED = {
    "trillionnium/crates/trnm-pon-node/src/store.rs": [
        399811,
        "ceabc41c0eb64c5ba9b8cf69d438aeae07233c1b3442fc6ca17d711618cadc83"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs": [
        3145,
        "db412ca3656a2f57a9143d69194621a631aa091f674764b1dc3fe4cba191d18e"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_path_validation.rs": [
        4165,
        "3f09bc19b54552ffbf40b8f08060e1e5a8357f8631134b3f649b49dacff6ebf5"
    ],
    "hia/platform/node_init_path_validation_v1/store_inverse.json": [
        10877,
        "59dc133bd3d770d4652302fe099bbda1e6007ab55ffba63ac42dd74cc94360ef"
    ],
    "hia/platform/node_init_path_validation_v1/store_original.py": [
        3357,
        "757797c54101eb478ff91604ca0fa2ac142f7b9e5ceddc910993135676fda86d"
    ],
    "hia/platform/node_init_path_validation_v1/store_chain.py": [
        7970,
        "0e96ba201c481e8293f9672d5a79030dcddcfb74b8c76be2a0186d2a7d1adddd"
    ],
    "hia/platform/node_init_path_validation_v1/source_census.py": [
        6678,
        "899c5a67352b9afa4c409ef8dadc4a507e467549362edeb0756d1a9e6a0c026f"
    ],
    "hia/platform/node_init_path_validation_v1/validate.hepta": [
        6150,
        "9baf097213c01986e7ed29377f9355c15c71d682fd72505a0f7a4cbf36064fdc"
    ],
    "hia/platform/node_init_path_validation_v1/CONTRACT.md": [
        8584,
        "ff478f3efa94eb92d6c06b966e27026f15d715a621ce1a5cd89eb2bfef7bcccf"
    ],
    "hia/tests/rust_node_init_path_validation_boundary.rs": [
        13465,
        "f451951b9233a5774241c1348e1832a0ef42aeecddac32cf953f7ab497cf2c1b"
    ],
    "hia/tests/node_init_path_plain_source.rs": [
        1607,
        "c149efb67c638013f7f09f30b8b210b26b91da14e801fbb9982320da91619146"
    ]
}
REVIEWED.update(PATH_REVIEWED)
GUARD_REVIEWED = {
    "trillionnium/crates/trnm-pon-node/src/store.rs": [
        402591,
        "9d565bd551efd70dcf3356050c7b7d4d78a3a1a988bcd08c177ca26f15b7ca22"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs": [
        3248,
        "fd8060301b03c1b4a2ae0a6395b1801abb6dfea497adcd13ca6819201b1bd8d0"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_guard_validation.rs": [
        4953,
        "8abf6271fd54e2f1238ef3c3a1cfeed0f8eaf6322f9a565952a57130dfeb9b70"
    ],
    "hia/platform/node_init_guard_validation_v1/validate.hepta": [
        11662,
        "a91e53855978a6aa45919ff65e7274a40718e963eabdd33ca39bd40abe3375e6"
    ],
    "hia/platform/node_init_guard_validation_v1/CONTRACT.md": [
        4424,
        "be8c14824e41aa19a70faedc3d327e5d676a28e3126213056ce8a4b79ca8b8de"
    ],
    "hia/platform/node_init_guard_validation_v1/store_inverse.json": [
        25931,
        "036e5580baf26036d4ebc994f67e79edd30f356e46cf66507a07eabb6feeed9e"
    ],
    "hia/platform/node_init_guard_validation_v1/store_original.py": [
        1616,
        "f9a77efe6af07dd04d849ed828ec17d0ebfbbbb2fc875fa02c4fdb0d6e199828"
    ],
    "hia/platform/node_init_guard_validation_v1/store_chain.py": [
        8097,
        "265ad2681504510ce3a434c2fbc8985ba7ac23d27c3c16e7fe361111a226bb92"
    ],
    "hia/platform/node_init_guard_validation_v1/source_census.py": [
        6727,
        "ab56449d31e4cd5b4ac5795440a995b153bb72baac88c8e001ba10690ab52ca0"
    ],
    "hia/platform/node_init_guard_validation_v1/node_init_elf.py": [
        36035,
        "8c0cadbc95f95b37879e0ae1b0de1b7baa37100030960733b25e9389a6980efb"
    ],
    "hia/tests/rust_node_init_guard_validation_boundary.rs": [
        14955,
        "8815294a6416ba9648984e4aff7b2e3ea03cd992e1adf40c612ec88700749aaf"
    ],
    "hia/tests/node_init_guard_source.rs": [
        2694,
        "8845b33b0dceefac4301f0acd53db86113f58b008cde082e722faeac1770386a"
    ]
}
REVIEWED.update(GUARD_REVIEWED)
SCHEMA_REVIEWED = {
    "hia/platform/node_init_schema_validation_v1/CONTRACT.md": [
        7499,
        "14947d8508e48992d7efcf0f531d6227b35869e7bea681b11a8fe3b4005cffee"
    ],
    "hia/platform/node_init_schema_validation_v1/store_inverse.json": [
        20477,
        "1f62361545c50fe6c30d2b653e2f9633d9f79b2152cfb3ff305be2e11290f207"
    ],
    "hia/platform/node_init_schema_validation_v1/store_original.py": [
        1622,
        "12c912a53f3c05f303a4fb9924a0b73c1c649b6255a86b4e7d93512ed7d26a87"
    ],
    "hia/platform/node_init_schema_validation_v1/validate.hepta": [
        19439,
        "8438a5ea02a725371b0a91ae40ee69b7a5a3156492d4e046c4daf9665fecd529"
    ],
    "trillionnium/crates/trnm-pon-node/src/store.rs": [
        403682,
        "e8f26f3ac9727437d5ff2d6b5c4b90e60f171d12d2f4488d40f28f307838ec56"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs": [
        3352,
        "3fea78862f01465ed176e829cfff6115e6592251b3603b08f29a594fa80e9cd2"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_schema_validation.rs": [
        10902,
        "9633f5769a37bdb3f57077fe7eedf3937bad02db841c1d3a3db1b13d77ddfd5c"
    ],
    "hia/platform/node_init_schema_validation_v1/source_census.py": [
        6779,
        "a718903fbb9fd5f9b6989c1065ac9179004bfd9a4aa7d09b2776f58a647379da"
    ],
    "hia/tests/rust_node_init_schema_validation_boundary.rs": [
        17697,
        "669dfcbd778854af99af964253c5cb352e0e4ebb7faf349d56b67ecfdb661411"
    ],
    "hia/tests/node_init_schema_source.rs": [
        1119,
        "e35f4410eb9322fa1b9385c3b92e84ecbad1611678dfd8fb6c2f83c45e4ba565"
    ],
    "hia/platform/node_init_schema_validation_v1/node_init_elf.py": [
        41799,
        "2daa9f63cfc0b3f075cc5d3f6ed7148837118c6dd187b57659a92f498be4fa80"
    ],
    "hia/platform/node_init_schema_validation_v1/store_chain.py": [
        8338,
        "e07a4a818a8b6d150c598bee767bd7ab1a2b14724c24c8aba4c723ac9bcbf0d4"
    ]
}
REVIEWED.update(SCHEMA_REVIEWED)
CALLERS += (BOUNDARY + "/src/node_init_schema_validation.rs",
            "hia/tests/rust_node_init_schema_validation_boundary.rs",
            "hia/tests/node_init_schema_source.rs")
CALLERS += (BOUNDARY + "/src/node_init_guard_validation.rs",
            "hia/tests/rust_node_init_guard_validation_boundary.rs",
            "hia/tests/node_init_guard_source.rs")
CALLERS += (BOUNDARY + "/src/node_init_path_validation.rs",
            "hia/tests/rust_node_init_path_validation_boundary.rs",
            "hia/tests/node_init_path_plain_source.rs")
RUNNER_PATHS += (PLATFORM + "/source_census.py", PLATFORM + "/qualification_test_fixtures.py")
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


def source_census(root):
    names = set(CALLERS) | set(RUNNER_PATHS) | set(PARENT_RUNNER_PATHS) | set(DORMANT_BUILD_SCRIPTS) | set(REVIEWED)
    native_manifest = json.loads(source_path(root, MANIFEST).read_bytes())
    bound_inputs = manifest_source_paths(native_manifest)
    # Generated publication files are recorded by the qualifier, but cannot
    # enter their own publisher source map.
    names = set(schema_source_census.caller_sources(root, names, bound_inputs=bound_inputs))
    names.update((HEX, MANIFEST, BINDING))
    return tuple(sorted(names))

def recover_original_store(raw, inverse):
    """Require the current schema store, then all six exact retained inverses."""
    return schema_source_chain.recover_original_store(raw, inverse)

def validate_schema_library(root):
    proof = schema_source_chain.validate_library(root)
    require(proof["initialization"] == {
        "bytes": 2845,
        "sha256": "411ee8ce672f2fb6b8139be89339a6d76d0c06c7bb654a42a2391157fbe326df"},
        "schema library does not restore the exact Node14 parent")
    return schema_source_chain.recover_initialization_library(
        source_path(root, BOUNDARY + "/src/lib.rs").read_bytes())

def validate_cleanup_library(root):
    """Retain the earlier public return contract through the complete schema chain."""
    return validate_schema_library(root)

def actual_parent_binding(root):
    """Read the exact source-pinned actual19 receipt without launching Git."""
    path = source_path(root, PLATFORM + "/install_publication.py")
    raw = path.read_bytes()
    spec = importlib.util.spec_from_file_location("_schema_qualification_publication", path)
    pub = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pub)
    require(path.read_bytes() == raw, "schema publisher changed during parent binding")
    commit, expected = pub.ACTUAL_NODE19_COMMIT, pub.ACTUAL_NODE19_RECEIPT
    require(isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{40}", commit) is not None
            and isinstance(expected, dict) and set(expected) == {"path", "bytes", "sha256"},
            "actual19 commit and installed eight-member receipt are unbound")
    receipt = regular(Path(expected["path"]))
    payload = receipt.read_bytes()
    require(identity(payload) == {key: expected[key] for key in ("bytes", "sha256")},
            "actual19 receipt identity differs")
    pub.previous_installation(json.loads(payload))
    require(receipt.read_bytes() == payload and path.read_bytes() == raw,
            "actual19 receipt or publisher interval changed")
    return {"commit": commit, "receipt": expected}

def validate_source_contract(root, source_contract, native_manifest):
    require(source_contract.get("schema") == SOURCE_SCHEMA, "source contract schema differs")
    require(source_contract.get("actual19_parent") == actual_parent_binding(root),
            "source contract actual19 parent differs")
    pins = source_contract.get("files")
    require(isinstance(pins, dict) and set(source_census(root)) <= set(pins), "source closure is incomplete")
    observed = snapshot(root, pins)
    require(observed == pins, "source snapshot differs from reviewed contract")
    for relative, expected in {**REVIEWED, **DORMANT_BUILD_SCRIPTS}.items():
        require(observed.get(relative) == {"bytes": expected[0], "sha256": expected[1]},
                "reviewed original or selected source differs: " + relative)
    inverse = json.loads(source_path(root, PLATFORM + "/store_inverse.json").read_bytes())
    recover_original_store(source_path(root, NODE + "/src/store.rs").read_bytes(), inverse)
    validate_schema_library(root)
    schema_source_chain.current_binding(root)
    callers = native_manifest.get("caller_sources", {})
    require(set(CALLERS) | set(RUNNER_PATHS) | set(PARENT_RUNNER_PATHS) <= set(callers), "native publication lacks complete caller/build/qualifier binding")
    require(native_manifest.get("minimum_caller_binding_present") is True, "native caller binding is not asserted")
    for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
        rows = native_manifest.get(group)
        require(isinstance(rows, dict) and rows, "native source binding group is absent")
        for name, value in rows.items():
            require(observed.get(name) == value, "native publication source binding differs: " + name)
    return observed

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
    require("TRNM_W1_LINK_PROFILE" not in env and "TRNM_HIA_PREPARE_BACKEND" not in env,
            "unrelated native profile escaped environment isolation")
    return env

def cargo_argv(root, rust_bin, mode, action):
    require(mode in ("default", "selected"), "unknown qualification mode")
    base = [str(Path(rust_bin) / "cargo")]
    manifest = ["--manifest-path", str(root / "trillionnium/Cargo.toml"), "--locked", "--offline"]
    feature = ["--features", FEATURE] if mode == "selected" else []
    if action == "metadata":
        return base + ["metadata"] + manifest + ["--format-version", "1", "--filter-platform", "x86_64-unknown-linux-gnu"] + (
            ["--features", "trnm-pon-node/" + FEATURE] if mode == "selected" else [])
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
    require(node_features <= {"default", FEATURE} and (FEATURE in node_features) == (mode == "selected"),
            "Node feature/profile selection differs")
    boundary_features = set(resolve[boundary["id"]]["features"])
    require(boundary_features <= {"default", FEATURE} and (FEATURE in boundary_features) == (mode == "selected"),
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
