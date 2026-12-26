"""Exact source and input contract for static ARM CAS packaging."""
import hashlib
import os
from pathlib import Path
import stat

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROFILE = "worker-journal-replace-aarch64-static-v1"
ARCHIVE = "libtrnm_worker_journal_replace_aarch64.a"
MEMBER = "worker-journal-replace-owned.o"
PUBLIC = "trnm_worker_journal_replace_v1"
LINK_OPTIONS = ("-Wl,-z,max-page-size=4096,-z,separate-code,-z,noexecstack,-z,relro,-z,now",
                "-Wl,--build-id=none,--no-relax")
NATIVE_SOURCES = {
    "PROJECT_BOUNDARY.json": {
        "bytes": 2002,
        "sha256": "3ba7894e49ab212718bcf4876affc0db931fa33a0d38d8ba0529c6b164a26ae9"
    },
    "PROJECT_ID": {
        "bytes": 19,
        "sha256": "67555b51a147a066d333e4290feac768b851affb9ba970973f1555061b8fc9c9"
    },
    "config/portability-inventory-v1.json": {
        "bytes": 32224,
        "sha256": "c26906589c569bcacb0c1a64c94d2a42bb069e2fc65296bf69c0dcacaf1238bb"
    },
    "hia/components.json": {
        "bytes": 1100655,
        "sha256": "94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b"
    },
    "hia/platform/bench/main_build.py": {
        "bytes": 20825,
        "sha256": "41face7f054b9eeb3b1180b05f50d404cb7a97fe59a41f5eeaa59b997efb78f3"
    },
    "hia/platform/build.py": {
        "bytes": 11808,
        "sha256": "b99abc5b06230d186b45dab86af4124246515de4a294531c69d83747e8a05129"
    },
    "hia/platform/elf_object_storage.md": {
        "bytes": 2506,
        "sha256": "c8ac4cc4de4ed9a344400e53d171748dd9985b056decd9659b2c873959890649"
    },
    "hia/platform/elf_object_storage.py": {
        "bytes": 6237,
        "sha256": "7733dd43eb625a37b2d2f8d690637833f2808daf21a83bd9fcd746ccdf05b82f"
    },
    "hia/platform/qualification_preflight.py": {
        "bytes": 1904,
        "sha256": "5e870ef20c2feb0eeb2408398172e6089b2143a9b5d1163326fea76e70d21c2a"
    },
    "hia/platform/worker_decisions_aarch64_v1/borrowed_extents.py": {
        "bytes": 20094,
        "sha256": "6ba169855e08db6c51dbc893cb87799e9e0965427aa4dd3963076ffc5d2a7e15"
    },
    "hia/platform/worker_journal_file/README.md": {
        "bytes": 10978,
        "sha256": "1bd9041dd005c958fb62c5f9f697b893cdbb0c72d9e33ae40a689996dc6c1dc0"
    },
    "hia/platform/worker_journal_file/abi.json": {
        "bytes": 1572,
        "sha256": "d511d5dc3f742b8678c3843ddcced5960e9e7c8950418eae9fd7cc3e0eaa225e"
    },
    "hia/platform/worker_journal_file/adapter_linux_x64.S": {
        "bytes": 18919,
        "sha256": "7b65ae06fadb65c3653951577fa72d39211c0e791155c751eadb93b79b1c59a3"
    },
    "hia/platform/worker_journal_file/authoring/generate_emitter.py": {
        "bytes": 4212,
        "sha256": "309ab5729de83ec6eb325505d811505748886dd8e606ce20ba76c9030c34369a"
    },
    "hia/platform/worker_journal_file/build.py": {
        "bytes": 14119,
        "sha256": "c5615c0e03854ed078c473cb5dde75c6c5f74a9ba0983d0bfdd2dd2ae38c8645"
    },
    "hia/platform/worker_journal_file/contract.py": {
        "bytes": 3345,
        "sha256": "b3c9a3dd9da8145c1cdd2201a091ff3f39799ec1bdff15a26f7709c9777576bf"
    },
    "hia/platform/worker_journal_file/emitter.hepta": {
        "bytes": 114455,
        "sha256": "4cc9f95cc3967583d204d7fc110c943b268c5fc94a81421d3efbe8fbdae50a81"
    },
    "hia/platform/worker_journal_file/observe.py": {
        "bytes": 27004,
        "sha256": "9096bd096c5cc23f3b8728babd456944755cdfa72a3a1460309c3bb662376406"
    },
    "hia/platform/worker_journal_file/original.py": {
        "bytes": 8583,
        "sha256": "f1fb76999fcd20fa294fd4b5cf12e3efc46e00a4471faade6c00d7c2ba446f5f"
    },
    "hia/platform/worker_journal_file/qualify.py": {
        "bytes": 49040,
        "sha256": "7d2853a1467af65e953ca1562aca4402a0b2b543a69abce82b1556bf40769de5"
    },
    "hia/platform/worker_journal_file/verification.py": {
        "bytes": 23989,
        "sha256": "f96a7a97c6cb3ee2559e4f5c1a4fdb595fb6d50d14f1ef80be09963108f76b2e"
    },
    "hia/platform/worker_journal_file/worker_journal_file.h": {
        "bytes": 3391,
        "sha256": "1e2710c9e1957194ea689964ca2f8d6fa966dc2ba3d9668688692122e2390a94"
    },
    "hia/platform/worker_journal_lock/authoring/generate_emitter.py": {
        "bytes": 6123,
        "sha256": "f0a78f34c8798b80632a7663412a2a93922084fa76e9fc35342fa9cbb1b96d3d"
    },
    "hia/platform/worker_journal_lock/contract.py": {
        "bytes": 3824,
        "sha256": "2de3f3059a56e5ba9302c597809f727f4790a01a27425112a795d67ac4de5b9b"
    },
    "hia/platform/worker_journal_next_task/authoring/generate_emitter.py": {
        "bytes": 5127,
        "sha256": "def7782238b7298332dbf10623aaefddc96253fa9fd5501bf3ddc6ec2ea8df7e"
    },
    "hia/platform/worker_journal_next_task/authoring/generate_state_parser.py": {
        "bytes": 40366,
        "sha256": "d4780a833f96708a99431be9aca6b7cd4271160d254350aa44021223f377f280"
    },
    "hia/platform/worker_journal_next_task/contract.py": {
        "bytes": 12834,
        "sha256": "b0d4d0c9de7697b2c99b6d3d1e406193880458e22e8177ab2edd3aa1aeb458a4"
    },
    "hia/platform/worker_journal_next_task/state_parser.py": {
        "bytes": 11982,
        "sha256": "15b7bbff92f01cd2b09682db72622d0728c0d89f985403971456731123f24eb2"
    },
    "hia/platform/worker_journal_replace/build.py": {
        "bytes": 13112,
        "sha256": "0fab60a1f2053f12e8d43136e76d789b81429c0b194a993ed09ab25d3ec09328"
    },
    "hia/platform/worker_journal_replace/contract.py": {
        "bytes": 7399,
        "sha256": "d5e33055f6e2e39ac7a18b5548ae1ca55b09a838d785e46a04c143b5b4aba74b"
    },
    "hia/platform/worker_journal_replace/original.py": {
        "bytes": 8511,
        "sha256": "b76ee07d74948c8aadd3f4c43006e05853a15a074ee1fecaca2ff08a37388c06"
    },
    "hia/platform/worker_journal_replace/rust_reference.rs": {
        "bytes": 7521,
        "sha256": "f98db8d317299cb9d567ffa89a74d421fe294ac54c7f6cca41ec9febee1ad7a9"
    },
    "hia/platform/worker_journal_replace_aarch64_v1/CONTRACT.md": {
        "bytes": 2030,
        "sha256": "7f039d5a82f7e260886349b739f861ff2d7d38c336fba299b5ab1fb696a6a4f6"
    },
    "hia/platform/worker_journal_replace_aarch64_v1/adapter_linux_aarch64.S": {
        "bytes": 7364,
        "sha256": "a90bc4d02ec95be76f387bd542c174375556d7787842385c4f3cba85d6ccb5e4"
    },
    "hia/platform/worker_journal_replace_aarch64_v1/authoring/generate.py": {
        "bytes": 2191,
        "sha256": "e1be066f01a5368d8f38f8fc592ad2faa83f9f6b20d1ca18d20466f57798cc73"
    },
    "hia/platform/worker_journal_replace_aarch64_v1/emitter.hepta": {
        "bytes": 86803,
        "sha256": "cae4f509586e747e2891889a72ceae2151583fadc91e51f3e9af1331df57218d"
    },
    "hia/platform/worker_journal_replace_aarch64_v1/layout-required.ld": {
        "bytes": 2464,
        "sha256": "9d66a15dc25ea9a17862c4044473d8efa7ddfc373fce9a5cc45664b708e68fec"
    },
    "hia/platform/worker_journal_replace_aarch64_v1/normal_linux_aarch64.inc": {
        "bytes": 3820,
        "sha256": "d6032784841c0dca7b126e18a38bf0aeec2e9f01ef0bd90c543932cb4af9192f"
    },
    "hia/platform/worker_journal_write/README.md": {
        "bytes": 11960,
        "sha256": "1d9c00ed3175615702bd2d1ba0b62b3dafe422ce0e0d07a8749b3e4fe09659d9"
    },
    "hia/platform/worker_journal_write/abi.json": {
        "bytes": 1684,
        "sha256": "35823f92619d6f28547b5c5093e789e1a28b13e25a10c28df5c856b0c972aeae"
    },
    "hia/platform/worker_journal_write/adapter_linux_x64.S": {
        "bytes": 17776,
        "sha256": "233cdfbb207b50f1c9084a1456795e5dd8b25a6c38006f737634d7f177885eb7"
    },
    "hia/platform/worker_journal_write/authoring/generate_emitter.py": {
        "bytes": 4563,
        "sha256": "e1dee4afdbce109cb3fc8b366bfd7befedd965ba1bbb3abcebc5677eef6aeb93"
    },
    "hia/platform/worker_journal_write/build.py": {
        "bytes": 15196,
        "sha256": "d0c7b9aa1527ad902adc807fbf16ddecaf5cca1e1c77385013cde536d5dc7a94"
    },
    "hia/platform/worker_journal_write/contract.py": {
        "bytes": 10053,
        "sha256": "bfbd49c1213bb2042da3f0c4aa8f78f4f64265e7ae1063fb868d4e85bbe83d0e"
    },
    "hia/platform/worker_journal_write/emitter.hepta": {
        "bytes": 265196,
        "sha256": "f51e894d0f9e576433ff64de475e55b96d7c2c85304c76b726a062b29733d776"
    },
    "hia/platform/worker_journal_write/observe.py": {
        "bytes": 23379,
        "sha256": "72123998a4063bad8a10b90c6b1fae88c1498fb27033738554abf7034ae32450"
    },
    "hia/platform/worker_journal_write/original.py": {
        "bytes": 11830,
        "sha256": "bc2a716a37c6d66da1d0195bb5cb78e4d885a731f5c72bf8bb95dde82f20238c"
    },
    "hia/platform/worker_journal_write/owned.map": {
        "bytes": 64,
        "sha256": "d7bd3e8cc9cdd73c6ef34916307ba3c66453658a84a49b52f5e9d4844ddf5360"
    },
    "hia/platform/worker_journal_write/owner_sections.ld": {
        "bytes": 534,
        "sha256": "3f76b567c79fb9a12f34e5274a710622de98ece9873464348043a21eee949f1c"
    },
    "hia/platform/worker_journal_write/qualification/build_provider.py": {
        "bytes": 4074,
        "sha256": "b36eb0581f059f94a12b2ff74f304be42d8c565202636377a46ca010fc302698"
    },
    "hia/platform/worker_journal_write/qualification/caller.c": {
        "bytes": 4709,
        "sha256": "0fb547a1eb19227b3cf9e012f22479eb13084cceaed9933175ac05519f1dc60d"
    },
    "hia/platform/worker_journal_write/qualification/entropy_provider.c": {
        "bytes": 561,
        "sha256": "8b90364bc2be75ec57cedb486df541542dc52b095612e3c9481967fe8ada3e88"
    },
    "hia/platform/worker_journal_write/qualify.py": {
        "bytes": 42780,
        "sha256": "fea7bbb131baecd8780f7d49a47281774ba5708da63eb8cf9f9a7adb621c8f94"
    },
    "hia/platform/worker_journal_write/rust_reference.rs": {
        "bytes": 3915,
        "sha256": "1ed80cf75c22f97cca162903be4236156b67022c1f8c8c94723d593685342790"
    },
    "hia/platform/worker_journal_write/verification.py": {
        "bytes": 49256,
        "sha256": "a69c7fafcc6a85c54e82c507d0dc19cb8a2a7374f959e5613f20a27840c7e3c7"
    },
    "hia/platform/worker_journal_write/worker_journal_write.h": {
        "bytes": 1628,
        "sha256": "26a3c68225bb5597b8abc1d649be5e4c89de1c993e54c546f9cd40d2ef27493d"
    },
    "hia/platform/worker_journal_write_aarch64_v1/CONTRACT.md": {
        "bytes": 1050,
        "sha256": "58f6ed891999e5cee7e830893320f1691a770b925d1d44d55f36f40ed66275d0"
    },
    "hia/platform/worker_journal_write_aarch64_v1/adapter_linux_aarch64.S": {
        "bytes": 17358,
        "sha256": "56ab59a875087b576098c753d655ce61bcd91035d54b96b8455afa09d8086e9f"
    },
    "hia/platform/worker_journal_write_aarch64_v1/authoring/generate.py": {
        "bytes": 2052,
        "sha256": "34c330068edffcf18e39d0cc1a985ab563960e812038c2e0e3107644f982d917"
    },
    "hia/platform/worker_journal_write_aarch64_v1/emitter.hepta": {
        "bytes": 154257,
        "sha256": "1c679c6edab070abc2e04c9a0e518535d37e3cc7ca96d80ddc6f908be0c26262"
    },
    "hia/platform/worker_pipe_drain/contract.py": {
        "bytes": 1932,
        "sha256": "6fe3f149e21ce9cbdedad38449bcc262b978933b4b961bbce900aa80f6800508"
    },
    "hia/platform/worker_pipe_drain/original.py": {
        "bytes": 10116,
        "sha256": "63453085070c43689f91fc07c0a0a670aad619705ccda5c8c6b1db3c5b5ebc42"
    },
    "hia/platform/worker_proc_identity/authoring/generate_emitter.py": {
        "bytes": 9375,
        "sha256": "1fb765c4b0e21493ae0df891f5d7c51535a61518435fb21a125a1a2abc410cc8"
    },
    "hia/platform/worker_proc_identity/build.py": {
        "bytes": 12291,
        "sha256": "8d065ac837542237563b2054bdc6aa6eb20338466c41c44fef7198d3c065f1d9"
    },
    "hia/platform/worker_subreaper_install/libc_profile.py": {
        "bytes": 3233,
        "sha256": "3ef486222d15d0611d0f7d68adb7cd0434c93c61cb71d27c71cbc2eea4784854"
    },
    "hia/platform/worker_subreaper_install/original.py": {
        "bytes": 11579,
        "sha256": "a4fcd045f8287851b0fd4cfe1ce5ab98f93bf3e2e353c202109d33baa382b449"
    },
    "hia/platform/worker_subreaper_shared/authoring/generate_emitter.py": {
        "bytes": 6221,
        "sha256": "56c4e42642b11121bf390e85f26b6a325f02f9729230d343c04f12e2536832e0"
    },
    "hia/platform/worker_subreaper_shared/contract.py": {
        "bytes": 4395,
        "sha256": "4a81c7b38aa8cb7d92c1f2fd8e7492514f943096d7890431110a33fc5de1d3a7"
    },
    "hia/platform/worker_subreaper_shared/controls.py": {
        "bytes": 16895,
        "sha256": "fe20ea7e6c63920df67b0c53b6feb5126444967d3173bd0dea79d064743e6231"
    },
    "hia/qualification/compiler-binding.json": {
        "bytes": 878,
        "sha256": "06d76a266bfe06b9cbef4bc4d58cc956e1e9fb94d1ae992e2338834572a67636"
    },
    "hia/src/worker_agent/journal_ingress_encode.hepta": {
        "bytes": 45077,
        "sha256": "fe0f00f2b4897a12961b550246a35a3fb9207e074484f59dfd908b7242ed374e"
    },
    "hia/src/worker_agent/journal_snapshot_digest.hepta": {
        "bytes": 2717,
        "sha256": "8dcb64fbb26a3a8bb3ee052b5fd830718608fa795f5eb706cde5840f9505a9ad"
    },
    "hia/tests/native_support.py": {
        "bytes": 11826,
        "sha256": "dd811b4b314d5e7420fba1e1e33a789345c4de92e28ba3c38f8e92418be3345b"
    },
    "hia/tests/original_locked_graph.py": {
        "bytes": 6238,
        "sha256": "a5562e8fc8f9f7fdb430f45d4849cc40f664c5020eb72892721cf8edd9361c0e"
    },
    "hia/tests/test_elf_object_storage.py": {
        "bytes": 6014,
        "sha256": "c54777071154c0ade586aaee1253c713b1df6c18023ca82423f279f1b7fcc64f"
    },
    "hia/tests/test_worker_journal_ingress_encode.py": {
        "bytes": 28996,
        "sha256": "f26c9906b40921ef7bd0f7f6da44644707d2a2941a7fbf0f0e13dedd5afc865d"
    },
    "hia/tests/test_worker_journal_replace.py": {
        "bytes": 16693,
        "sha256": "b2b438f6475da29c4dd75f200e46251bfcb62f5ae535c02f188084ef55e2cd3b"
    },
    "hia/tests/test_worker_journal_write.py": {
        "bytes": 3192,
        "sha256": "d7b819f477d9d6dffa5fa086bda04767b514922fb300c6094c1dc5b7107ac1ac"
    },
    "hia/tests/test_worker_proc_identity.py": {
        "bytes": 12015,
        "sha256": "5456f24e78e10c5ad2cb7de2d7ea5073fd0ac77bff52d70c165cb71683c1a9a0"
    },
    "hia/toolchain.lock.json": {
        "bytes": 221,
        "sha256": "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71"
    },
    "hia/tools/direct_target.py": {
        "bytes": 12500,
        "sha256": "944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8"
    },
    "hia/tools/ml_dsa_original.py": {
        "bytes": 16262,
        "sha256": "431f2db8c40a43e9fc66f2910438aba1e013d87f5ba0662ef680838f0571b992"
    },
    "hia/tools/toolchain.py": {
        "bytes": 14370,
        "sha256": "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63"
    },
    "rust-toolchain.toml": {
        "bytes": 86,
        "sha256": "24ef3b9d3edbd850aa386cb0a98e10450b0030991a4537cb359f54d49dbbb33a"
    },
    "scripts/ci/project_boundary.py": {
        "bytes": 12796,
        "sha256": "e16f2f7de5f774417ab8832c867e340e7def58a4e4b04421eed6de713e03b85c"
    },
    "scripts/project-preflight.sh": {
        "bytes": 242,
        "sha256": "08645a9c6c8ab5cd9a92aa24e1c19fb71e7330d28e379b805d8e3f81ce8ede1f"
    },
    "trillionnium/Cargo.lock": {
        "bytes": 42774,
        "sha256": "1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2"
    },
    "trillionnium/Cargo.toml": {
        "bytes": 2366,
        "sha256": "8a28574f2a6050e1286fe455fc7795d9edb699adb3f1cc7fa370db7bb88aab7d"
    },
    "trillionnium/crates/trnm-audit-events/Cargo.toml": {
        "bytes": 273,
        "sha256": "3b3ea395d825949d15125b2de9ebb3f3a1f737ea2fba1f6655123bfe0bc94b81"
    },
    "trillionnium/crates/trnm-bench/Cargo.toml": {
        "bytes": 341,
        "sha256": "cf2a27c3fd866bb156da9798f2a261d3b53e765c53522d9876e8b468f104d9a3"
    },
    "trillionnium/crates/trnm-checkpoint-store/Cargo.toml": {
        "bytes": 1076,
        "sha256": "be08a5d633f6f5be655738a4e1579fe31a135b50633ad15a4f02fa272aba936c"
    },
    "trillionnium/crates/trnm-checkpoint-types/Cargo.toml": {
        "bytes": 331,
        "sha256": "fb881e814d9837952b0e291edbbb3bcfa498b8281e139321c556420cf313df15"
    },
    "trillionnium/crates/trnm-control-plane/Cargo.toml": {
        "bytes": 333,
        "sha256": "680461e37dc91dfac8c9eff9a3e713922fc117f88e0291f0e7fdf4cc735a9adf"
    },
    "trillionnium/crates/trnm-crypto-primitives/Cargo.toml": {
        "bytes": 1475,
        "sha256": "4fca192b152328f744bb7292ec53d5e6f37b9298d291e0d56b3c9d5c96fa5c8b"
    },
    "trillionnium/crates/trnm-data-availability/Cargo.toml": {
        "bytes": 1623,
        "sha256": "3827a0f22f91d12c7c1b4143a1a4258e5a09c69f504c17108095685f65968c96"
    },
    "trillionnium/crates/trnm-escrow-vault/Cargo.toml": {
        "bytes": 347,
        "sha256": "d7d15fe56bffccf5035e99702fbff36f19cde68adb978cddcb99cc81c909283e"
    },
    "trillionnium/crates/trnm-executor/Cargo.toml": {
        "bytes": 184,
        "sha256": "56b26002797bad62e4c078e10357a4cb529a209e80192490394161128a9824a3"
    },
    "trillionnium/crates/trnm-generation-prepare-boundary/Cargo.toml": {
        "bytes": 827,
        "sha256": "980f113631642951d7ab0dfa0028ea7e8fbedd75de33179db382f881bc843e3b"
    },
    "trillionnium/crates/trnm-governance-guard/Cargo.toml": {
        "bytes": 351,
        "sha256": "0beb309f98afc7188026936d9c670be343acc969371cfa552eeb6f3444f1a7bf"
    },
    "trillionnium/crates/trnm-mempool/Cargo.toml": {
        "bytes": 290,
        "sha256": "bb428dc88e25ec394b366b7adc2d9decd5238ab85890358d4ec31315111655d0"
    },
    "trillionnium/crates/trnm-mvcc-fee/Cargo.toml": {
        "bytes": 998,
        "sha256": "7ff196fc05c1b008998108d4504b359b9ef7e5a43e537e8004eb7053adc8f27b"
    },
    "trillionnium/crates/trnm-oracle/Cargo.toml": {
        "bytes": 251,
        "sha256": "550c843e163be4790c8e237a80a8d09f70e846206874e42c81dc7d75f4ca8004"
    },
    "trillionnium/crates/trnm-peer-lease/Cargo.toml": {
        "bytes": 2011,
        "sha256": "b7e5569c90986694983fcbdcd7ceb36b792f2111bdf277a07dacacd8ef85344f"
    },
    "trillionnium/crates/trnm-pon-node/Cargo.toml": {
        "bytes": 5038,
        "sha256": "33a3241bc927e096a1437a5ef56e9d5d3ceadb24706861e10e53292f7fa49328"
    },
    "trillionnium/crates/trnm-pq-public-verify-bridge/Cargo.toml": {
        "bytes": 376,
        "sha256": "3f84b7394847cc0d92b62371575b7602d921f43893413a0972c4e11f2f60babd"
    },
    "trillionnium/crates/trnm-protocol/Cargo.toml": {
        "bytes": 684,
        "sha256": "8572aedaaa984786b22725108c5b376cc52664ccff24f0c493042c64acad3ccc"
    },
    "trillionnium/crates/trnm-release-bundle/Cargo.toml": {
        "bytes": 673,
        "sha256": "5fde65e85f21d1325b1868004e63f115ec8f48e966495dab6e3fbf9f79205e5e"
    },
    "trillionnium/crates/trnm-research-protocol/Cargo.toml": {
        "bytes": 442,
        "sha256": "141e0e26e82b4f655698de913d7f5fbaddff49a1dfeca76f108e38f7b4b91f4b"
    },
    "trillionnium/crates/trnm-service-settlement/Cargo.toml": {
        "bytes": 1692,
        "sha256": "d64fb69c78524143aef819b770755027c41b3bf0d63e4eefb80f7a15e46b6589"
    },
    "trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml": {
        "bytes": 686,
        "sha256": "04db258a376c4aaafc80e06489ec767f42a1535126ce0245922e1be7b64a67b8"
    },
    "trillionnium/crates/trnm-state-import/Cargo.toml": {
        "bytes": 408,
        "sha256": "202625d6c27e15d30eacdf73590ff84af2d3cbdb21ab387948e0bc649aff3c04"
    },
    "trillionnium/crates/trnm-task-kernel/Cargo.toml": {
        "bytes": 563,
        "sha256": "91c4bbe354e2edb578951bdd4aab473fd777d4b88e46dade4e8ae9547e176738"
    },
    "trillionnium/crates/trnm-transport/Cargo.toml": {
        "bytes": 696,
        "sha256": "405c72add7e079e07ee09f563d6176bf76bde6407e609459858534d043d24b00"
    },
    "trillionnium/crates/trnm-types/Cargo.toml": {
        "bytes": 393,
        "sha256": "75a64540ee64f0ae956ab04beccdcb8fea1f4380af6bfe53eee6eadffef8a392"
    },
    "trillionnium/crates/trnm-verification-profiles/Cargo.toml": {
        "bytes": 336,
        "sha256": "a834c59008c5f2ff6c131cba6ed73d7c7ef61ead7ad9eeb154eedae31dc21155"
    },
    "trillionnium/crates/trnm-w1-tile-bridge/Cargo.toml": {
        "bytes": 298,
        "sha256": "a3942387f7cb4271a23fb96861cde1502c653143026c43221c7bdc64b8ab85e2"
    },
    "trillionnium/crates/trnm-worker-agent/Cargo.toml": {
        "bytes": 2121,
        "sha256": "6cce2c72d451bc810113e218e66e684c641847dd4db23bd2a8b23a4a4f8dac37"
    },
    "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs": {
        "bytes": 55846,
        "sha256": "70d4d00f92f3fed579a5a98a0d1ca9042eae0649088a98415c07c75f77366cc1"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml": {
        "bytes": 513,
        "sha256": "7cdba1ca33306f72e7361dc85f15746f619277e50c98e7ce4c07028cc1f42edc"
    }
}
PRODUCT_SOURCES = [
    "hia/platform/worker_journal_replace_aarch64_static_v1/original_binding.py",
    "hia/platform/worker_journal_replace_aarch64_static_v1/namespace.py",
    "hia/platform/worker_journal_replace_aarch64_static_v1/elf_binding.py",
    "hia/platform/worker_journal_replace_aarch64_static_v1/contract.py",
    "hia/platform/worker_journal_replace_aarch64_static_v1/build.py",
    "hia/platform/worker_journal_replace_aarch64_static_v1/owner_sections.ld",
    "hia/platform/worker_journal_replace_aarch64_static_v1/worker_journal_replace.h",
    "hia/platform/worker_journal_replace_aarch64_static_v1/caller.c",
    "hia/platform/worker_journal_replace_aarch64_static_v1/CONTRACT.md"
]
QUALIFIED_INPUTS = {
    "cas-owner.o": {
        "bytes": 74256,
        "sha256": "8bfb4708c6f059463c709f021e6c8c31ff9723be9bff30afaaa5afcdef74608d"
    },
    "writer-owner.o": {
        "bytes": 32544,
        "sha256": "12e6871709df7ad5e867143479ec286f6e6297ab871695a156dd242b1b04e88c"
    },
    "reader-image.bin": {
        "bytes": 61440,
        "sha256": "3e295e2881988f1ca8dab60afca139adb7a9406cb5dab523c30b3ca2f0e36e83"
    },
    "lock-image.bin": {
        "bytes": 20480,
        "sha256": "a6067e5a2165f8cc3ec4540861a7338b1ff631fef9ec7ab097e3b4faa6fa9d28"
    },
    "constructor-result.json": {
        "bytes": 112156,
        "sha256": "0f49d56db86dff311ea5ea67219d0a14a9038bbac362e5031903b59ba41975d6"
    },
    "emission-result.json": {
        "bytes": 12782,
        "sha256": "635de29a12426f067af25887ab0136e8fec3f181d89f29544728bf0bf3381820"
    },
    "dependency-result.json": {
        "bytes": 7988,
        "sha256": "f56315fbb7ea7f302effddff023a99a087f81ce99497490e356ba0920b577121"
    },
    "encode-program.o": {
        "bytes": 84960,
        "sha256": "9fb0e39488baa364bef7410dc80b15f372d15b4274323bbd130f4b9996c285d7"
    },
    "encode-receipt.json": {
        "bytes": 104127,
        "sha256": "505a54534daedc74e61e4efa5bfd66ecdc5ca3494fd55705efeb6c68c2d1532b"
    },
    "encode-core.json": {
        "bytes": 448883,
        "sha256": "377a77c9e65679ae54022160ad813962c9ccde0c94025420435e178e079e39e8"
    },
    "encode-bounded-reference.o": {
        "bytes": 84936,
        "sha256": "cd930fdcf875ade47aaaa365af281f9119d3322b712707f1c243be364b3ae19d"
    },
    "encode-bounded-receipt.json": {
        "bytes": 12803,
        "sha256": "385fe93c30e2e6584e6010397c99bacea207cbcaa9f8cb0b405cefbb7c190b78"
    },
    "digest-program.o": {
        "bytes": 106752,
        "sha256": "57290f62a2af75b612b9aa50a018e4e0e84c350e3845de7dc941aaf7f4ca5770"
    },
    "digest-receipt.json": {
        "bytes": 73903,
        "sha256": "65a2e413833beae634daf0fba483ce4f20bcb1d7e3dbd3950c962c608c051213"
    },
    "digest-core.json": {
        "bytes": 726156,
        "sha256": "79f034b52f7cfc1f317f517a97c261fa89e5af148071f693d81171a2678989e1"
    },
    "digest-bounded-reference.o": {
        "bytes": 106728,
        "sha256": "d64c98d490b2f1e4d7a03ddc110aa8990ed5bae84998b167bbf9406814ecc400"
    },
    "digest-bounded-receipt.json": {
        "bytes": 11683,
        "sha256": "4118738032673dd1fb29e523660e00986b95cca576b2917507ea479f985a3a75"
    },
    "owner.o": {
        "bytes": 74256,
        "sha256": "8bfb4708c6f059463c709f021e6c8c31ff9723be9bff30afaaa5afcdef74608d"
    },
    "writer-owned.o": {
        "bytes": 32560,
        "sha256": "34183a3951d46e9e3551d4e9fa6efe6f0d0dc9fdec95883703f5afbc58326336"
    },
    "encode-owned.o": {
        "bytes": 84960,
        "sha256": "f074c308d2df0de0d42a8aa27c96e8164223bd3d3964b624f2ec3a5f5cf1aad0"
    },
    "digest-owned.o": {
        "bytes": 106752,
        "sha256": "e5538e7e923372cb945ef6b922c139dc8899b457084a00b3c52aacd94f7548a1"
    },
    "owner.so": {
        "bytes": 299528,
        "sha256": "4411ea8613410f058dfdfbfe9b77e768af39f4286f7c5bc7720a9ed548a8e111"
    },
    "owner.elf": {
        "bytes": 299856,
        "sha256": "fcb4396fec4e56f82506b7fcc3196fe6db30d4ff4c43b0bed907ef416b0e0f5c"
    },
    "composition-result.json": {
        "bytes": 319213,
        "sha256": "419eaffea9e4ffef1c5a7907b3b2b1580a6053118be33432814ee0d51982a00b"
    }
}

def require(value, message):
    if not value:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read(path):
    path = Path(path)
    before = path.lstat()
    require(path.resolve() == path and stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "canonical single-link regular input")
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_nlink", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, field) == getattr(after, field) for field in fields),
            "complete regular input read interval")
    return raw, stat.S_IMODE(before.st_mode)

def fixed(reference):
    raw, mode = read(reference["path"])
    require(identity(raw) == reference["identity"] and
            ("mode" not in reference or mode == reference["mode"]),
            "whole supplied original input identity")
    return raw

def source_map():
    require(len(NATIVE_SOURCES) == 119 and len(PRODUCT_SOURCES) == 9 and
            not set(NATIVE_SOURCES) & set(PRODUCT_SOURCES), "closed declared source roster")
    result = {}
    for name in sorted(set(NATIVE_SOURCES) | set(PRODUCT_SOURCES)):
        path = ROOT / name
        raw, mode = read(path)
        if name in NATIVE_SOURCES:
            require(identity(raw) == NATIVE_SOURCES[name], "complete qualified native source: " + name)
        result[name] = {**identity(raw), "mode": mode}
    original_files = {
        "original_binding.py": {"bytes": 25761, "sha256": "3c03ff01cbfa79ae02fa617cec0ad69b1b77221c196063c77a5153398c0a484f"},
        "worker_journal_replace.h": {"bytes": 1311, "sha256": "d2cb024c02652648c53120444488ce2040536c0c08e9c8580624d8a8b374ffcd"},
        "caller.c": {"bytes": 1344, "sha256": "c622f9ba447b6ad8f31cff6e33b27f091c9c55728831f3869b8b98063fb0c7c7"},
    }
    for name, pin in original_files.items():
        require(result["hia/platform/worker_journal_replace_aarch64_static_v1/" + name] ==
                {**pin, "mode": 0o644}, "whole unchanged original inspector/header/caller")
    return result

def qualified_inputs(references):
    require(set(references) == set(QUALIFIED_INPUTS), "complete original qualification input roster")
    result = {}
    for name in sorted(references):
        raw = fixed(references[name])
        require(identity(raw) == QUALIFIED_INPUTS[name], "exact qualified native input: " + name)
        result[name] = raw
    return result

def write_new(path, raw, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(mode)
    require(read(path) == (raw, mode), "complete new artifact readback")
    return {"path": str(path), "identity": identity(raw), "mode": mode}
