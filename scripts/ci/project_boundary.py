#!/usr/bin/env python3
"""Read-only project/branch/source boundary; never changes remote policy."""
import hashlib, json, os, pathlib, re, subprocess, sys, tomllib
ROOT=pathlib.Path(__file__).resolve().parents[2]
# GitHub checkout uses the HTTPS URL without .git. Keep an exact allowlist;
# do not normalize foreign hosts, repository suffixes, credentials or URL extras.
CANONICAL_ORIGINS=frozenset({
    'https://github.com/TrillionniumFoundation/Trillionnium-Chain',
    'https://github.com/TrillionniumFoundation/Trillionnium-Chain.git',
    'git@github.com:TrillionniumFoundation/Trillionnium-Chain.git',
})
PQ_CORPUS = 'config/pon/pq-cross-branch-corpus-v1.json'
PQ_PREDECESSOR = '4e6380685b4a82a23f722425bbb7ee401c2b8093'
PQ_SUCCESSOR = 'config/pon/pq-current-source-successor-v2.json'
PQ_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V2.json'
PQ_V3_SUCCESSOR = 'config/pon/pq-current-source-successor-v3.json'
PQ_V3_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json'
PQ_V3_CHECK = 'scripts/ci/check_pq_current_source_successor_v3.py'
PQ_V3_TEST = 'scripts/ci/test_pq_current_source_successor_v3.py'
PQ_V3_PATHS = (PQ_V3_SUCCESSOR, PQ_V3_REVIEW, PQ_V3_CHECK, PQ_V3_TEST)
PQ_V4_SUCCESSOR = 'config/pon/pq-current-source-successor-v4.json'
PQ_V4_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V4.json'
PQ_V4_CHECK = 'scripts/ci/check_pq_current_source_successor_v4.py'
PQ_V4_TEST = 'scripts/ci/test_pq_current_source_successor_v4.py'
PQ_V4_PATHS = (PQ_V4_SUCCESSOR, PQ_V4_REVIEW, PQ_V4_CHECK, PQ_V4_TEST)
PQ_V4_PREVIOUS = {
    'commit':'91fa7f9b46085e0de5ac86ec05570e65043acc80',
    'tree':'37483d09be1a5fb0226342cddecd39bbbab1e890',
    'manifest_blob':'9de7a58896ec8554eee33c6476857b9e2f6cd162',
    'manifest_sha256':'96f4b6ddd1f2d31d1bb5b942fb2d29523c78b0efc49017386542314f48c5ec7c',
    'review_blob':'baf88a8fddab2c6000846951bf90faf102316c54',
    'review_sha256':'9d0cfe56cdf19dcb99c110ffe4812cc07b5d1ee28f80ae07b5f1a795e2ce3526',
    'current_delta_sha256':'520504246ae2026ff01d2ecc85b01a03ffe581a14a978150410adb26da499bdf',
    'exact_entry_count':539,
}
PQ_V4_ENTRY_COUNT = 603
PQ_V4_DELTA_PATHS_SHA256 = 'd7d4dc809509061d849d3b73cfd4582a4a8f943543bf4fbdbe5e54439a2925ea'
PQ_V4_NEW_ONLY_FORMAL_BLOBS = {
    "qualification/decentralized_learning_20261205/cell_relation_cost/compare_packing.py": "fddfb4b1d40b052de30bfbc754503003698ae70f",
    "qualification/decentralized_learning_20261205/cell_relation_cost/test_packed_comparison.py": "d1e310330c30c5337da435c65c9666e0faa21451"
}

PQ_V5_SUCCESSOR = 'config/pon/pq-current-source-successor-v5.json'
PQ_V5_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V5.json'
PQ_V5_CHECK = 'scripts/ci/check_pq_current_source_successor_v5.py'
PQ_V5_TEST = 'scripts/ci/test_pq_current_source_successor_v5.py'
PQ_V5_PATHS = (PQ_V5_SUCCESSOR, PQ_V5_REVIEW, PQ_V5_CHECK, PQ_V5_TEST)
PQ_V5_PREVIOUS = {
    "commit": "fced39a872dafebc2e3b5f83e6c34d6c11d84f71",
    "current_delta_sha256": "6014112fdbaa83eebb1d65124f99b3ced3fa0a48df46e478ed8cb04fdaee4a9d",
    "exact_entry_count": 603,
    "manifest_blob": "3c44d00ef196d0ee16f9c12140e3c6eb74e7c39b",
    "manifest_sha256": "6a74ad6a384b18987596eaa95502900212a4bccd40c9f47c175628c2dc872b29",
    "review_blob": "4c8a3555a219dfa1b14318b015373f920d41f799",
    "review_sha256": "6d1d802bb77cee359e5b9839403dea980cb1fbcc445ff715def26b93cec858b6",
    "tree": "8c93a09fdb826fa489061635118168dbd336ab68"
}
PQ_V5_ENTRY_COUNT = 606
PQ_V5_DELTA_PATHS_SHA256 = 'd3bc59a955e7e3b353db139d39e32473f6424f2cfd0b08e4b9b9d72727dbfb26'
PQ_V5_EXACT_SOURCE_BLOBS = {
    "scripts/ci/test_w1_qrom_current_ci.py": "56673a7a15bd55121da9fe4cec281276c9c51b4e",
    "scripts/ci/w1_qrom_current_ci.py": "35296741c798a1f7aeff635d6ffa546cf3deb643",
    "trillionnium/crates/trnm-worker-agent/src/tests_submission_dispatch_regressions.rs": "3d9b0f655987797b0762f32b1c7abad23db70a61"
}

PQ_V6_SUCCESSOR = 'config/pon/pq-current-source-successor-v6.json'
PQ_V6_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V6.json'
PQ_V6_CHECK = 'scripts/ci/check_pq_current_source_successor_v6.py'
PQ_V6_TEST = 'scripts/ci/test_pq_current_source_successor_v6.py'
PQ_V6_PATHS = (PQ_V6_SUCCESSOR, PQ_V6_REVIEW, PQ_V6_CHECK, PQ_V6_TEST)
PQ_V6_PREVIOUS = {
    "commit": "953114a9050953d57919ac002bd0c17dc15dfae1",
    "current_delta_sha256": "df072c6582f8c2be8469dc1af4c270bab7252f9391fcae212e8f40de11bc2280",
    "exact_entry_count": 606,
    "manifest_blob": "8f22d6bb1a8212253a05e85b324eb9f812816e68",
    "manifest_sha256": "45dd4997250b9802834fdda1fe1d5ef87b188f125ae987318ccf2c47153b9579",
    "review_blob": "01c7b5f0518e0444a57bb25a131a24e94c1f06df",
    "review_sha256": "30390eb524ad587797b16332ee4f0fc2f8c0fb991bf1f3965f068f8f00e9eccc",
    "tree": "876399e6e40e0abcf05e0a5807d0cc4f1a81678c"
}
PQ_V6_ENTRY_COUNT = 608
PQ_V6_DELTA_PATHS_SHA256 = 'd70c4c712be1c1d5470b20032e5a9b840e6850d695ca1fa19f0a86b5f9587b72'
PQ_V6_EXACT_SOURCE_BLOBS = {
    ".github/workflows/codeql-analysis-export.yml": "4491164c63275d5fcd458a91da3144208bac580e",
    "scripts/ci/test_codeql_retention.py": "835b1c0ebc4f85f52739c78360ecca0b314b4a55"
}

PQ_V7_SUCCESSOR = 'config/pon/pq-current-source-successor-v7.json'
PQ_V7_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V7.json'
PQ_V7_CHECK = 'scripts/ci/check_pq_current_source_successor_v7.py'
PQ_V7_TEST = 'scripts/ci/test_pq_current_source_successor_v7.py'
PQ_V7_PATHS = (PQ_V7_SUCCESSOR, PQ_V7_REVIEW, PQ_V7_CHECK, PQ_V7_TEST)
PQ_V7_PREVIOUS = {
    "commit": "21bae55ba7da08f79ac015caa4fdc52ea333d55c",
    "current_delta_sha256": "8e8b9891665b1be3d91ecab877ca9bcdb4a282d2bd5a939f74295a496109709e",
    "exact_entry_count": 608,
    "manifest_blob": "6dec9360549d0ab54a0a27d6895ac0d820151a3d",
    "manifest_sha256": "07f4ddcb0203168cfe771a1dad41adf8e4e5eb05d66e662e498beaf71d5612e2",
    "review_blob": "5fa98bdd373969b55804dca0a58a447642997807",
    "review_sha256": "d0b45c4bf134f822b674ee07fcdc3142fb57c595a261637f13d975bb8bff26cb",
    "tree": "015ecf5b1bbd34f456684b6cfbdd2535026a8c13"
}
PQ_V7_ENTRY_COUNT = 611
PQ_V7_DELTA_PATHS_SHA256 = 'a7696432c490e90dc102aa7d7ce029e2427c3b2e5ad1fb369d1a65319e192e2b'
PQ_V7_EXACT_SOURCE_BLOBS = {
    ".github/workflows/codeql-analysis-export.yml": "779d6ef10ecdb0e5d77f194fae137e3f154510dc",
    ".github/workflows/codeql-exporter-pr-validation.yml": "7209e643d6cbcafaf6827d4b57557182cb3ecef7",
    "scripts/ci/test_codeql_retention.py": "06d604c2f0484b4594137c20aea364dffd038feb"
}

PQ_V8_SUCCESSOR = 'config/pon/pq-current-source-successor-v8.json'
PQ_V8_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V8.json'
PQ_V8_CHECK = 'scripts/ci/check_pq_current_source_successor_v8.py'
PQ_V8_TEST = 'scripts/ci/test_pq_current_source_successor_v8.py'
PQ_V8_PATHS = (PQ_V8_SUCCESSOR, PQ_V8_REVIEW, PQ_V8_CHECK, PQ_V8_TEST)
PQ_V8_PREVIOUS = {
    "commit": "85e6cfd547bc92c9f7c3d91d0bedadd24a277232",
    "current_delta_sha256": "cb4d537513fcd87aaae4ca712931babc572603dda9cccdb5f4405a1ee4e3b247",
    "exact_entry_count": 611,
    "manifest_blob": "2d424d5ccfc360979862dadbff13f57e67180297",
    "manifest_sha256": "2de5cf385c3e8626d49a334dcf6f282af8bd77ec7dff6a41d84083ee8734bb7c",
    "review_blob": "b129314b10cc2d7b85d5de092f2f13a328830911",
    "review_sha256": "70cdbb20c301611f7927fed067c24b2072cc5a4046eff481f490dc59dca4de44",
    "tree": "301db19dc1b62bb56531bb2e52df1f09596d5d0b"
}
PQ_V8_ENTRY_COUNT = 616
PQ_V8_DELTA_PATHS_SHA256 = '54e41c7b7ca7b4531be719244c3f59a99724b492fcb4c8347c7d6b3c90126249'
PQ_V8_EXACT_SOURCE_BLOBS = {
    "trillionnium/crates/trnm-pon-node/src/grouped_fresh_admission_v0.rs": "8176e5ffe8d35671d62bacf347903bccc879f4ec",
    "trillionnium/crates/trnm-pon-node/src/grouped_verification_authority_v0.rs": "dffc996160172e73923ae0f8a61f0a511917bc1c",
    "trillionnium/crates/trnm-pon-node/src/ingress.rs": "84868c9c31a02d1420597a37b4f7328754e857f7",
    "trillionnium/crates/trnm-pon-node/tests/grouped_verification_authority_v0.rs": "efdb012f036ac5613f2423a2a567ae4873c10b67",
    "trillionnium/crates/trnm-research-protocol/src/command.rs": "e2d285ec474624bdf1e753dc64fa789e55bf932d",
    "trillionnium/crates/trnm-types/src/relay.rs": "46138c76dcf084ad38d54760407c7101972c95ac",
    "trillionnium/crates/trnm-worker-agent/src/main.rs": "a5f53d2756af6ed0f87354f4d74d949901775726",
    "trillionnium/crates/trnm-worker-agent/src/workflow_ops.rs": "b17653d42c821ce63223f53c51d1dc2b47ab2448"
}

PQ_V9_SUCCESSOR = 'config/pon/pq-current-source-successor-v9.json'
PQ_V9_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V9.json'
PQ_V9_CHECK = 'scripts/ci/check_pq_current_source_successor_v9.py'
PQ_V9_TEST = 'scripts/ci/test_pq_current_source_successor_v9.py'
PQ_V9_PATHS = (PQ_V9_SUCCESSOR, PQ_V9_REVIEW, PQ_V9_CHECK, PQ_V9_TEST)
PQ_V9_PREVIOUS = {
    "commit": "56b7bce07de87ad83a063769ed6b27cc92496086",
    "current_delta_sha256": "1d57ff5f255bf8f04e096b953800096eea1ac617e8e999a15c20312610146ec9",
    "exact_entry_count": 616,
    "manifest_blob": "638f038b29dc9e00700c76408b4bec381347f5f9",
    "manifest_sha256": "8ed3d49f3a2f1edcd436b26549a4abfeba512b0468c978d7f55dda8aeb7c3c32",
    "review_blob": "706a2a345908876fd15153bf2a05ecae9e175b63",
    "review_sha256": "3871eaea1fb0512bcf9c0849cf6f7b158335ddd80996fdf0edf6ccb1ff6a16b6",
    "tree": "84099909dbc47dfc4b2ec3307bc28739d447fc69"
}
PQ_V9_ENTRY_COUNT = 626
PQ_V9_DELTA_PATHS_SHA256 = '37bd1c9c0e75b6e9418bed2e9860730115f61dca26c3db0e8cf4e98aabb3d544'
PQ_V9_EXACT_SOURCE_BLOBS = {
    "config/pon/pq-authority-effects-v1.json": "be3787e7d4abc63e21e76c1ccb2724aa4b2cb3e0",
    "docs/security/PQ_AUTHORITY_EFFECT_REGISTER_V1.md": "9c00ac5ff457a9ab6784dbcb40bc42a320860755",
    "scripts/ci/pq_authority_effect_register.py": "31947aa2ac47d0f35d7cdb4a40d5a280804ad48d",
    "scripts/ci/test_pq_authority_effect_register.py": "6b7f90f05072626a3eb96b1fad2b8a738405d7e1",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release.rs": "f66c79aef086eaca9e18fa896155b511d545dba2",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release/consume.rs": "eeb1532f65b77a65db1b9473811b33f15d3aa489",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release/driver.rs": "a3f37006199798950b66bc50807e9cf581ad9cee",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release/prepare.rs": "7fd6ce445359c337d9b551029371afe95a9a8d94",
    "trillionnium/crates/trnm-data-availability/examples/real_model_release/serve.rs": "ae6d507dd82f368ea0c1463a912c7f0b626d9eba",
    "trillionnium/crates/trnm-data-availability/examples/real_model_retention.rs": "4d820c1cd2c717570b3d6d386f5d019d1dc47e6a",
    "trillionnium/crates/trnm-data-availability/examples/real_model_retention/driver.rs": "e11cb0bd4424400f2b7ac49f93904b59d4976839",
    "trillionnium/crates/trnm-data-availability/examples/real_model_retention/observe.rs": "0e4caa8fdb4ab292b696374786106edd7e9ef220"
}

PQ_V10_SUCCESSOR = 'config/pon/pq-current-source-successor-v10.json'
PQ_V10_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V10.json'
PQ_V10_CHECK = 'scripts/ci/check_pq_current_source_successor_v10.py'
PQ_V10_TEST = 'scripts/ci/test_pq_current_source_successor_v10.py'
PQ_V10_PATHS = (PQ_V10_SUCCESSOR, PQ_V10_REVIEW, PQ_V10_CHECK, PQ_V10_TEST)
PQ_V10_PREVIOUS = {'commit': '800125f7ef772c33ad41270e190828332d40fea5', 'current_delta_sha256': '61cff23afc9ac3bf312f3190b7ff75655547137dae47fae118d4aeab06e1edee', 'exact_entry_count': 626, 'manifest_blob': 'bc805a41fdfa5d01da79f21c6f6264e24f18878a', 'manifest_sha256': '1f1b4b9072f3059d9eab72833f5ad1d46de30bce3d6903394432b63f817d64d2', 'review_blob': '8806de73c592b661c6e3fc172d014e5eedcb9b80', 'review_sha256': '38c3ea774aadb45f51db658a26ee691ab8843ddad47960a5bc61bf785315fdfc', 'tree': '1368ae1b38f6a74c4d0f0ac309a2d8f00d3f8dda'}
PQ_V10_ENTRY_COUNT = 642
PQ_V10_DELTA_PATHS = frozenset(['scripts/ci/check_pq_current_source_successor_v10.py', 'scripts/ci/test_pq_current_source_successor_v10.py', 'trillionnium/crates/trnm-checkpoint-store/examples/checkpoint_fault_domain_probe.rs', 'trillionnium/crates/trnm-checkpoint-store/src/frame_read_v2.rs', 'trillionnium/crates/trnm-checkpoint-store/src/main.rs', 'trillionnium/crates/trnm-checkpoint-store/tests/cold_recovery.rs', 'trillionnium/crates/trnm-checkpoint-store/tests/cross_process.rs', 'trillionnium/crates/trnm-checkpoint-store/tests/socket_ownership.rs', 'trillionnium/crates/trnm-peer-lease/src/bin/trnm-peer-lease-daemon.rs', 'trillionnium/crates/trnm-peer-lease/src/lib.rs', 'trillionnium/crates/trnm-peer-lease/src/payload.rs', 'trillionnium/crates/trnm-peer-lease/src/payload_body.rs', 'trillionnium/crates/trnm-peer-lease/src/payload_recovery/part_02_owner.rs', 'trillionnium/crates/trnm-peer-lease/src/payload_recovery/part_04_io_ack.rs', 'trillionnium/crates/trnm-peer-lease/src/store.rs', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/transaction_scope.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/vfs.rs'])
PQ_V10_EXACT_SOURCE_BLOBS = {'trillionnium/crates/trnm-checkpoint-store/examples/checkpoint_fault_domain_probe.rs': 'a69d67e4621eb2d1dcabff5353761565d81644cd', 'trillionnium/crates/trnm-checkpoint-store/src/frame_read_v2.rs': '185fe5c9dad2f4b098f2332d47303b2955aa7fe1', 'trillionnium/crates/trnm-checkpoint-store/src/main.rs': '1c7eb1fd391674b2c87bef8a812d5a3548271874', 'trillionnium/crates/trnm-checkpoint-store/tests/cold_recovery.rs': '542b4e83e812f75ca84c9e0b3835d5f0e20683a9', 'trillionnium/crates/trnm-checkpoint-store/tests/cross_process.rs': '6c318deb41619e25fbd4450989b4173024d00d21', 'trillionnium/crates/trnm-checkpoint-store/tests/socket_ownership.rs': 'cf12543fb8acdd33bba8c599953850aaf6994e02', 'trillionnium/crates/trnm-peer-lease/src/bin/trnm-peer-lease-daemon.rs': '96ba6c749f76935a58be856985f8582c603593c7', 'trillionnium/crates/trnm-peer-lease/src/lib.rs': 'f4ce4e10287b814f73b1eea00ff0e6dfe3c634d0', 'trillionnium/crates/trnm-peer-lease/src/payload.rs': '382dd7d1f900cf528b1fcc824d4cd7d07833cde8', 'trillionnium/crates/trnm-peer-lease/src/payload_body.rs': 'c8dbf4c8ab8445b49ab1523ce8757d497f009822', 'trillionnium/crates/trnm-peer-lease/src/payload_recovery/part_02_owner.rs': '17258b20575cd0445a9f2fe92f20ab84b3ce2c4a', 'trillionnium/crates/trnm-peer-lease/src/payload_recovery/part_04_io_ack.rs': 'c8a92a577de376d8d77cd8f38a068b069372fc8b', 'trillionnium/crates/trnm-peer-lease/src/store.rs': '99ea88243562b0be275855c6905fd1fedba2dfe7', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': '5a60c78a2cb736a2f6e8d25ef98d2b5fd603e8cc', 'trillionnium/crates/trnm-sqlite-io-boundary/src/transaction_scope.rs': '9d26a90e27dcc7392eb64cf7d8668a3ec20baa63', 'trillionnium/crates/trnm-sqlite-io-boundary/src/vfs.rs': 'e525f284cc854327a91188f540f2fba9cfb498ea'}

PQ_V11_SUCCESSOR = 'config/pon/pq-current-source-successor-v11.json'
PQ_V11_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V11.json'
PQ_V11_CHECK = 'scripts/ci/check_pq_current_source_successor_v11.py'
PQ_V11_TEST = 'scripts/ci/test_pq_current_source_successor_v11.py'
PQ_V11_PATHS = (PQ_V11_SUCCESSOR, PQ_V11_REVIEW, PQ_V11_CHECK, PQ_V11_TEST)
PQ_V11_PREVIOUS = {'commit': '7f00287d4b0a1a6af9bc55d33b002afc1de5556c', 'tree': '61d589a3f3803d3a5d2cf4dde7c6987d912e8c51', 'manifest_blob': 'e71397bb3487a084afc6648fe64de4dc7f1d612c', 'manifest_sha256': 'd79b7ce224c46a9e9a2b0c8618dc4afba99fbfcca56dade24c957518f1748329', 'review_blob': '3b2de9648d86b9ce966d2bd73735c4e525093a36', 'review_sha256': '6d5d9c1be315b2c1cf901dd2a2a87649553c1d1306f628d4ce0fd6775578a2b9', 'current_delta_sha256': '27241d7473147b9e4ec1f7a290d702d5c973221961b9fae2762b15b4807285ca', 'exact_entry_count': 642}
PQ_V11_ENTRY_COUNT = 645
PQ_V11_DELTA_PATHS = frozenset(['README.md', 'scripts/ci/check_pq_current_source_successor_v11.py', 'scripts/ci/project_boundary.py', 'scripts/ci/test_pq_current_source_successor_v11.py', 'scripts/ci/test_project_boundary.py', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs', 'trillionnium/crates/trnm-pon-node/src/ingress/public_v3/request_observation.rs', 'trillionnium/crates/trnm-pon-node/src/ingress/public_v3/request_observation_snapshot_tests.rs'])
PQ_V11_EXACT_SOURCE_BLOBS = {'trillionnium/crates/trnm-pon-node/src/ingress/public_v3/request_observation.rs': '267409774539a2daf48ae264b4e47eaed2af9880', 'trillionnium/crates/trnm-pon-node/src/ingress/public_v3/request_observation_snapshot_tests.rs': '3266d46ead48ce7d7b185308dc1e9542cb9aca24', 'README.md': 'bc88ace802b1c68fadfad43553c573962b07e822', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': '3853717623e8d1e2546b93d6c620c712bcbbd88e'}

PQ_V12_SUCCESSOR = 'config/pon/pq-current-source-successor-v12.json'
PQ_V12_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V12.json'
PQ_V12_CHECK = 'scripts/ci/check_pq_current_source_successor_v12.py'
PQ_V12_TEST = 'scripts/ci/test_pq_current_source_successor_v12.py'
PQ_V12_PATHS = (PQ_V12_SUCCESSOR, PQ_V12_REVIEW, PQ_V12_CHECK, PQ_V12_TEST)
PQ_V12_PREVIOUS = {'commit': '66585be5b018df47fcc005ea9cb9ef544dd3e88d', 'tree': 'd21ed868cdca076817ba0cdb8f004fd1bcda58ed', 'manifest_blob': '1e6ff12f74714d4da5a999fc2b11ca89bcc62284', 'review_blob': 'f13048c5a49139311edf26c2b5653578eac30d06', 'manifest_sha256': 'a1311ff2aef59121b3c835bd85e587a9f7e07f697276489b95d02c72ae140e46', 'review_sha256': 'f13a11f03a11f7c6b34092a6fa1340d18afaa57cd675044f9d0a9eee3b9b7d17', 'current_delta_sha256': 'c330312744cb4ab05664f98c9b091e9968d6192dbb14fbf78921b2218cd449b0', 'exact_entry_count': 645}
PQ_V12_ENTRY_COUNT = 650
PQ_V12_DELTA_PATHS = frozenset(['docs/audit/CELL_TRAJECTORY_CIRCUIT_AUDIT_20261227.md', 'scripts/ci/check_pq_current_source_successor_v12.py', 'scripts/ci/project_boundary.py', 'scripts/ci/test_pq_current_source_successor_v12.py', 'scripts/ci/test_project_boundary.py', 'scripts/dev_circuit_usefulness_readback.py', 'scripts/test_dev_circuit_usefulness_readback.py', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'])
PQ_V12_EXACT_SOURCE_BLOBS = {'docs/audit/CELL_TRAJECTORY_CIRCUIT_AUDIT_20261227.md': '27ec71abbd84af688cf10fbccc652beaffdd845a', 'scripts/dev_circuit_usefulness_readback.py': 'cf45578f3f56897945d76fd939413fc04f15fd31', 'scripts/test_dev_circuit_usefulness_readback.py': '7f84dcaf003138b196f1de3050ae80e0026f19a1', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': '03e0b15cbfcb31d4c0666d523890a18f94588c47'}


# V14 directly continues public V12. The unrelated unpublished V13 is not admitted.
PQ_V14_SUCCESSOR = 'config/pon/pq-current-source-successor-v14.json'
PQ_V14_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V14.json'
PQ_V14_CHECK = 'scripts/ci/check_pq_current_source_successor_v14.py'
PQ_V14_TEST = 'scripts/ci/test_pq_current_source_successor_v14.py'
PQ_V14_PATHS = (PQ_V14_SUCCESSOR, PQ_V14_REVIEW, PQ_V14_CHECK, PQ_V14_TEST)
PQ_V14_PREVIOUS = {'commit': '7036395693dc3d8512d6fe15b41281c0254c8afe', 'tree': '75cb3be97c47080e2cadd2ce17acdd3b22778ce5', 'manifest_blob': '5efce7a9a563cbf090579b537a9909ff0105e2d4', 'manifest_sha256': 'e2abfa5455c6b9a956b8096ff3aeabe516d42a9ab8751045c42e5f4593029051', 'review_blob': '1ea818be8aedfa750586e539ca0a8e888159cb8d', 'review_sha256': 'bd2adff1119004e63aecfb251ef15f3f5b3fa9ec6f402473558609270721595c', 'current_delta_sha256': '715319a7c2afa1e85397969544a748e392e9af913e3d968b6ed75a2824645b61', 'exact_entry_count': 650}
PQ_V14_ENTRY_COUNT = 721
PQ_V14_DELTA_PATHS = frozenset(['docs/audit/20261227-consensus.md',
 'docs/audit/20261227-remote-refs.json',
 'docs/audit/20261227-repairs/deviation_bps_differential.py',
 'docs/audit/20261227-repairs/native-logs/control-plane-clippy.json',
 'docs/audit/20261227-repairs/native-logs/control-plane-clippy.log',
 'docs/audit/20261227-repairs/native-logs/control-plane-format.json',
 'docs/audit/20261227-repairs/native-logs/control-plane-format.log',
 'docs/audit/20261227-repairs/native-logs/control-plane-tests.json',
 'docs/audit/20261227-repairs/native-logs/control-plane-tests.log',
 'docs/audit/20261227-repairs/native-logs/oracle-clippy-after-metrics-fix.json',
 'docs/audit/20261227-repairs/native-logs/oracle-clippy-after-metrics-fix.log',
 'docs/audit/20261227-repairs/native-logs/oracle-complete-after-metrics-fix.json',
 'docs/audit/20261227-repairs/native-logs/oracle-complete-after-metrics-fix.log',
 'docs/audit/20261227-repairs/native-logs/oracle-format-after-metrics-fix.json',
 'docs/audit/20261227-repairs/native-logs/oracle-format-after-metrics-fix.log',
 'docs/audit/20261227-repairs/native-logs/oracle-large-baseline-pre-fix.json',
 'docs/audit/20261227-repairs/native-logs/oracle-large-baseline-pre-fix.log',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-after-fix-debug.json',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-after-fix-debug.log',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-after-fix-release.json',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-after-fix-release.log',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-pre-fix-debug.json',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-pre-fix-debug.log',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-pre-fix-release.json',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-pre-fix-release.log',
 'docs/audit/20261227-repairs/parameters.json',
 'docs/audit/20261227-repairs/repair-identity.json',
 'docs/audit/20261227-repairs/repair.patch',
 'docs/audit/20261227-repairs/result.json',
 'docs/audit/20261227-repairs/review.md',
 'docs/audit/20261227-storage-hepta.md',
 'docs/audit/20261227-system-audit.md',
 'docs/audit/20261227-throughput-cloud/README.md',
 'docs/audit/20261227-throughput-cloud/cloud_85_result.json',
 'docs/audit/20261227-throughput-cloud/cloud_85_source_manifest.json',
 'docs/audit/20261227-throughput-cloud/cloud_85_stderr.log',
 'docs/audit/20261227-throughput-cloud/cloud_85_stdout.log',
 'docs/audit/20261227-throughput-cloud/cloud_receipt.json',
 'docs/audit/20261227-throughput-cloud/colab_v12_throughput_readers.py',
 'docs/audit/20261227-throughput-cloud/local_reverification.json',
 'docs/audit/20261227-throughput-cloud/provider_stderr.log',
 'docs/audit/20261227-throughput-cloud/provider_stdout.log',
 'docs/audit/20261227-throughput.md',
 'docs/audit/20261227-validation/README.md',
 'docs/audit/20261227-validation/audit-source-integrity-controls.json',
 'docs/audit/20261227-validation/audit-source-integrity-controls.log',
 'docs/audit/20261227-validation/audit-workspace-cargo-metadata-observation.json',
 'docs/audit/20261227-validation/file-digests.json',
 'docs/audit/20261227-validation/pq-auth-functional-attempt01-observation.json',
 'docs/audit/20261227-validation/pq-auth-functional-attempt01.log',
 'docs/audit/20261227-validation/pq-auth-functional-attempt02-observation.json',
 'docs/audit/20261227-validation/pq-auth-functional-attempt02.log',
 'docs/audit/20261227-validation/source_inventory.json',
 'docs/audit/20261227-validation/storage-ci-contract.log',
 'docs/audit/20261227-validation/storage-current-bridge-native-observation.json',
 'docs/audit/20261227-validation/storage-current-bridge-native.log',
 'docs/audit/20261227-validation/storage-current-bridge-supported-native-observation.json',
 'docs/audit/20261227-validation/storage-current-bridge-supported-native.log',
 'docs/audit/20261227-validation/storage-model.log',
 'docs/audit/20261227-validation/storage-native-bep52-observation.json',
 'docs/audit/20261227-validation/storage-native-bep52.log',
 'docs/audit/20261227-validation/storage-python-observations.json',
 'docs/audit/20261227-validation/storage-reader-replay-v12-observation.json',
 'docs/audit/20261227-validation/storage-v12-replay-adoption-reader.log',
 'docs/audit/20261227-validation/storage-v12-replay-completion-reader.log',
 'scripts/ci/check_pq_current_source_successor_v14.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v14.py',
 'scripts/ci/test_project_boundary.py',
 'trillionnium/crates/trnm-control-plane/README.md',
 'trillionnium/crates/trnm-control-plane/src/lib.rs',
 'trillionnium/crates/trnm-oracle/README.md',
 'trillionnium/crates/trnm-oracle/src/lib.rs',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'])
PQ_V14_EXACT_SOURCE_BLOBS = {'docs/audit/20261227-consensus.md': '74cf44a939f450204affaa717644f3ae552e01e1',
 'docs/audit/20261227-remote-refs.json': '9af7557605a465e102720fa94a78db1bbd7aa754',
 'docs/audit/20261227-repairs/deviation_bps_differential.py': '8eab2cc858e053104122dafbe5e288bdc8ab19b1',
 'docs/audit/20261227-repairs/native-logs/control-plane-clippy.json': '7a2309e846962c893ffb0426d3f9f5812e1e5cbe',
 'docs/audit/20261227-repairs/native-logs/control-plane-clippy.log': 'dc72024f9ef822448f5a087f7c269c1253b68133',
 'docs/audit/20261227-repairs/native-logs/control-plane-format.json': '1c79ec18ec65017a22484b7ef1c11feabd9867ff',
 'docs/audit/20261227-repairs/native-logs/control-plane-format.log': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
 'docs/audit/20261227-repairs/native-logs/control-plane-tests.json': '21d201f422e60a6a48cfdad0df0a4ca2232f4458',
 'docs/audit/20261227-repairs/native-logs/control-plane-tests.log': '0681103b78295d056bb1f78a3c353d8c7ef4552b',
 'docs/audit/20261227-repairs/native-logs/oracle-clippy-after-metrics-fix.json': 'afd108e79f44fa276a680b5035cd80b61ca0b0dd',
 'docs/audit/20261227-repairs/native-logs/oracle-clippy-after-metrics-fix.log': 'cc22bc8e6490719a7391bc04fa5b83702ff4e6f5',
 'docs/audit/20261227-repairs/native-logs/oracle-complete-after-metrics-fix.json': '548820b19ba421cbf834b7c334c8b7d4a0467e1b',
 'docs/audit/20261227-repairs/native-logs/oracle-complete-after-metrics-fix.log': '2f4106a712f1e7aa253b8d1286295a700b72c92e',
 'docs/audit/20261227-repairs/native-logs/oracle-format-after-metrics-fix.json': 'ce98a30e8062b1ee8f4399cdbf486ae05607d220',
 'docs/audit/20261227-repairs/native-logs/oracle-format-after-metrics-fix.log': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
 'docs/audit/20261227-repairs/native-logs/oracle-large-baseline-pre-fix.json': '9ccfb6d2c1c450ae71da0a08bd406ade9b8a4111',
 'docs/audit/20261227-repairs/native-logs/oracle-large-baseline-pre-fix.log': '07373cddb0885aaa01ecd7beeb1b3bedfc02206f',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-after-fix-debug.json': '738684d4506ff7ac4771f0df8162cdb4482c0c5e',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-after-fix-debug.log': 'cb1f076e0903367ec9615a5c7c7af5477af42fd7',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-after-fix-release.json': 'ad0299efbcd2369045a93b28cb6b26f472d27082',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-after-fix-release.log': 'ef88d4fff00cc18b4ce9052a97d7170a353d43bb',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-pre-fix-debug.json': 'fd8d423b42dd771f005b55e20863f6df6c219c31',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-pre-fix-debug.log': 'd005ccb1bdff4210d7fb33e9227d662c44ee2ddd',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-pre-fix-release.json': '7c4470502bda46a9f1dfafef072b328b41fb90d3',
 'docs/audit/20261227-repairs/native-logs/oracle-metrics-pre-fix-release.log': 'd848a29d0fbc15827e54a4b2e4a377789cddac61',
 'docs/audit/20261227-repairs/parameters.json': 'e16319ca6c749599d71889f4a8d077580a2ccf19',
 'docs/audit/20261227-repairs/repair-identity.json': '454cdcee43c4ea480d852d179991946bbd4490be',
 'docs/audit/20261227-repairs/repair.patch': '58a09b21c82bbbd26403d75e57d397c64664eebe',
 'docs/audit/20261227-repairs/result.json': 'f0dc0616be6cd1599248f8004ede8b89ff898b7d',
 'docs/audit/20261227-repairs/review.md': '4dd86191ea2e1adde004d722b2764f33277c10c3',
 'docs/audit/20261227-storage-hepta.md': 'd24004ecbe97a46b892e23ec482c7716ce445410',
 'docs/audit/20261227-system-audit.md': '557b5cd4655e8509271208ae75f189317529585f',
 'docs/audit/20261227-throughput-cloud/README.md': 'a1a53b740e98e12cf4d33127c88563764ef501d7',
 'docs/audit/20261227-throughput-cloud/cloud_85_result.json': 'a962f9b5e7eeec7937eaf4b62d1de680974345d2',
 'docs/audit/20261227-throughput-cloud/cloud_85_source_manifest.json': '31706d582b630badcfd2cb94a53c5a3308cc925b',
 'docs/audit/20261227-throughput-cloud/cloud_85_stderr.log': '267ae9d7618cc61701b482bcb4b47194c55de9d7',
 'docs/audit/20261227-throughput-cloud/cloud_85_stdout.log': '8fc85cf22c43051c37b48ea4d72ef74c161806df',
 'docs/audit/20261227-throughput-cloud/cloud_receipt.json': 'bbf05f55911557d0307f1476f7b170a223d0d8f7',
 'docs/audit/20261227-throughput-cloud/colab_v12_throughput_readers.py': '2a9c71e35448cc925ba8c89c4cf0476a5931bb51',
 'docs/audit/20261227-throughput-cloud/local_reverification.json': 'eeaf723c0763aeb5f276bd068772917ec1dd0723',
 'docs/audit/20261227-throughput-cloud/provider_stderr.log': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
 'docs/audit/20261227-throughput-cloud/provider_stdout.log': '07e71ef04b84b4278091434ae0dbc6b75a0d4b87',
 'docs/audit/20261227-throughput.md': '8be8673a50a75725eff7f00e328590514f5fd950',
 'docs/audit/20261227-validation/README.md': 'a3ce991399ef0d01a723c80e12b2cb709e5b2bf3',
 'docs/audit/20261227-validation/audit-source-integrity-controls.json': '4b13eadd454407e4e109e09c05055cf3d463f560',
 'docs/audit/20261227-validation/audit-source-integrity-controls.log': '00b181ff4db9d6f3869d5bad02b99f2d97572309',
 'docs/audit/20261227-validation/audit-workspace-cargo-metadata-observation.json': 'bfc491d721b6c3d622c731d747f8eb9ef5dd1e48',
 'docs/audit/20261227-validation/file-digests.json': '34453f81586468516f143010fbc7de0126aa39bb',
 'docs/audit/20261227-validation/pq-auth-functional-attempt01-observation.json': '83dc031a3252889321ea6e06a4b6781389916773',
 'docs/audit/20261227-validation/pq-auth-functional-attempt01.log': '4a992d01c76fcb5b3dbdf6553514adddc4b5ca86',
 'docs/audit/20261227-validation/pq-auth-functional-attempt02-observation.json': '04720bbd5d36d7493393e3e6b47e9115db12b6db',
 'docs/audit/20261227-validation/pq-auth-functional-attempt02.log': 'e2b37cc6236254569b1357197c5c94a81a448c59',
 'docs/audit/20261227-validation/source_inventory.json': '126888e3092805d84f078c9f2841dfebe56bdaf0',
 'docs/audit/20261227-validation/storage-ci-contract.log': '5ece5b7bbcae28610e68b9c6588cfe51a25f99f3',
 'docs/audit/20261227-validation/storage-current-bridge-native-observation.json': 'f7237236d3da1e0374d41a2dbae6830a16302463',
 'docs/audit/20261227-validation/storage-current-bridge-native.log': 'e387cfef185dc419e7bd24d07841bbe1719f26a3',
 'docs/audit/20261227-validation/storage-current-bridge-supported-native-observation.json': '248ee2f19ab60db3fc76b9e98c51df466af0aba8',
 'docs/audit/20261227-validation/storage-current-bridge-supported-native.log': '96935d97ead72744efec62604a535fa57697ebbd',
 'docs/audit/20261227-validation/storage-model.log': 'e70f8d16a89cae0206bb4b416a33f7938cdda57b',
 'docs/audit/20261227-validation/storage-native-bep52-observation.json': '85c53450d5b38e42fb6716a1305cb2c3c2061208',
 'docs/audit/20261227-validation/storage-native-bep52.log': 'd702edb62223410f45fc2752d3083e3f744214d0',
 'docs/audit/20261227-validation/storage-python-observations.json': '58db4d3fde563cc6b4160d82b270cd6e1a59e980',
 'docs/audit/20261227-validation/storage-reader-replay-v12-observation.json': 'd175d9805e18a131af108569194ba873fce3e370',
 'docs/audit/20261227-validation/storage-v12-replay-adoption-reader.log': '3dc05d6b264a3c096a6027c12f23865011efbe03',
 'docs/audit/20261227-validation/storage-v12-replay-completion-reader.log': '2f7a750c6899eef4c2f341601a623852acd27aac',
 'trillionnium/crates/trnm-control-plane/README.md': 'dee421fb64ffbe224b44315ce77e8278e31b1df4',
 'trillionnium/crates/trnm-control-plane/src/lib.rs': '4760ad93a357b05f10afd2e82d0efc1cd0b3d461',
 'trillionnium/crates/trnm-oracle/README.md': 'b69bf61b064f193ccfd5cbd6b6cd326d1270bc47',
 'trillionnium/crates/trnm-oracle/src/lib.rs': 'c2c44ebd875deafb49e18b3b147c8769c1742faa',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': '936b362ee113ae924057ada9e682f4929f4446b5'}
PQ_V14_SELF_SOURCE_PATHS = frozenset((PQ_V14_CHECK, PQ_V14_TEST,
    'scripts/ci/project_boundary.py', 'scripts/ci/test_project_boundary.py'))

PQ_V3_PREVIOUS = {
    'commit': 'f75653064f39ad954fff69477589c82ded9c86db',
    'tree': '0480ff44b29cea352cc5c528435a3a62d224a89b',
    'manifest_blob': 'ea10109f75841d421ef4ba1983f9998b9318a1ef',
    'manifest_sha256': '5e70a418edd9e969fd8bd9f6dad2d1d0a6394fb6e91f47e9e9862f99401956ae',
    'review_blob': 'ce6accddbe111d43accd85ace3027b35bfdfe284',
    'review_sha256': '2e3eb4e31784cc6c2ab3e8188b889bffb2d6cd27efd02e9dac8d7ed0cec4f848',
    'maximum_advancements': 512,
    'entry_count': 462,
}
# Independently frozen exact finite v3 path roster. The full private v3 gate
# additionally requires externally supplied manifest, review and path/blob
# digest identities; this early public guard does not qualify private raw.
PQ_V3_ENTRY_COUNT = 539
PQ_V3_DELTA_PATHS_SHA256 = '9fd37f31d623e5bb966ea34ef55c94dfed21c2c378f241abbe2a10206d6959ec'
PQ_V3_REVOCATION_BLOBS = {
    "formal/source-revocation-dag-v1/DESIGN_AND_PROOF.md": "2f7040a8f29de1118576cba675caf09153c2e00d",
    "formal/source-revocation-dag-v1/README.md": "135a92d5f474f9c0d989e938697673388e72ff0f",
    "formal/source-revocation-dag-v1/benchmark_model.py": "730630273d22c97e68b3d66dfde02ee3187308d4",
    "formal/source-revocation-dag-v1/build_cloud_task.py": "40700cff1bc1ff031e103b47c69c7992a1261cd7",
    "formal/source-revocation-dag-v1/capsule_manifest.json": "69095ad7d49ba53a854eaccbd0397b42afb6e17f",
    "formal/source-revocation-dag-v1/check_finite_record.py": "55322af161b8a448a95bc6935a180d49af55a88e",
    "formal/source-revocation-dag-v1/cloud_task.py": "849d81f169d45dbc2f01515d021027f7de95f36c",
    "formal/source-revocation-dag-v1/oracle.py": "064620cee0bd753faca891ebf3885a443aa64e16",
    "formal/source-revocation-dag-v1/reference-model.schema.json": "68db9dfae180aaf7c13cb41fce822231df43f2b9",
    "formal/source-revocation-dag-v1/revocation_model.py": "81a1e8eef51d3892a3e7f0fbfdbbbfe799b23947",
    "formal/source-revocation-dag-v1/run_validation.py": "aadedbac2ad8cd8689a983455a16fee3549f5525",
    "formal/source-revocation-dag-v1/test_finite_record_metadata.py": "7678644a3067a6dd33c2a158f1f7ca605d71d9da",
    "formal/source-revocation-dag-v1/test_revocation_model.py": "43e1934dc057ab89bee711c531b9955fb68425e5",
    "formal/source-revocation-dag-v1/verify_retained_colab_v1.py": "6820d10e44a90399c9a1e063326b85938a1d2a22"
}
PQ_V3_MM3_BLOBS = {
    "qualification/decentralized_learning_20261205/cell_relation_cost/packed_dense.py": "d6825ee0f41ed5bcc6125b1cfa7d8e20c0ea34da",
    "qualification/decentralized_learning_20261205/cell_relation_cost/test_packed_dense.py": "befa534ea179726153ba71300cdacdc822b18950"
}

PQ_PROJECTION = 'docs/security/public-evidence-redaction-20261224-r004.json'
PQ_PROJECTION_BLOB = '39a96ca509420cb2c7dd1ed040d38b2d566ba441'
PQ_PROJECTION_SOURCE = '821b87f24c26478a6a29614a90dbbebe47647d22'
def require(ok,msg):
    if not ok: raise ValueError(msg)
def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()
def source(path,mode):
    if mode=='--staged': return git('show',':'+path)
    if mode=='--push': return git('show','HEAD:'+path)
    return (ROOT/path).read_text()
def require_review_receipts(ledger, prior_review, delta, fail_unless):
    """Check evidence identity without executing or qualifying any research."""
    canonical=lambda value:json.dumps(value,sort_keys=True,separators=(',',':'),
                                     ensure_ascii=False,allow_nan=False).encode('utf-8')
    digest=lambda value,n:type(value) is str and re.fullmatch('[0-9a-f]{'+str(n)+'}',value) is not None
    rows,receipts=ledger['rows'],ledger.get('receipt_index')
    fail_unless(type(receipts) is dict and 0<len(receipts)<=len(rows)*8,
                'missing/excessive independent receipt index')
    used=set()
    for identity,record in receipts.items():
        fail_unless(digest(identity,64) and type(record) is dict and set(record)=={
                    'kind','scope','tested_source_commit','log_sha256','observation','limitations'},
                    'invalid receipt contents')
        fail_unless(hashlib.sha256(canonical(record)).hexdigest()==identity,
                    'receipt contents differ from bound identity')
        fail_unless(record['kind'] in ('actual-test-log-digest','test-observation-without-raw-log',
                                      'manual-static-delta-review'), 'unknown validation evidence kind')
        fail_unless(type(record['scope']) is str and 10<=len(record['scope'])<=300,
                    'invalid receipt scope')
        fail_unless(record['tested_source_commit'] is None or digest(record['tested_source_commit'],40),
                    'invalid tested receipt source commit')
        fail_unless(digest(record['log_sha256'],64) if record['kind']=='actual-test-log-digest'
                    else record['log_sha256'] is None,'invalid receipt log identity')
        fail_unless(all(type(record[key]) is str and 10<=len(record[key])<=4000
                        for key in ('observation','limitations')),'missing receipt limitations or observation')
    for path,row in rows.items():
        fail_unless(type(row) is dict and set(row)=={'path','old_blob','new_blob','origin_commit',
                    'source_diff_sha256','review_scope','review_notes','validation_receipts'},
                    'invalid review row fields '+path)
        fail_unless(digest(row['origin_commit'],40) and digest(row['source_diff_sha256'],64) and
                    row['review_scope']=='current-source-identity-and-bounded-review' and
                    type(row['review_notes']) is str and 20<=len(row['review_notes'])<=4000,
                    'invalid bounded review row '+path)
        refs=row['validation_receipts']
        fail_unless(type(refs) is list and 0<len(refs)<=32,'missing validation receipts '+path)
        for ref in refs:
            fail_unless(type(ref) is dict and set(ref)=={'scope','sha256'} and
                        ref['sha256'] in receipts and ref['scope']==receipts[ref['sha256']]['scope'],
                        'unbound or mismatched validation receipt '+path)
            used.add(ref['sha256'])
            if path not in delta:
                fail_unless(receipts[ref['sha256']]==prior_review['receipt_index'][ref['sha256']],
                            'unchanged prior review receipt substituted')
    fail_unless(used==set(receipts),'unused review receipt')


def require_source_checkpoint(mode,head,successor,ledger,git_bytes,regular_oid,fail_unless,
                              previous,delta_paths,metadata_paths):
    """Accept only the reviewed source checkpoint plus its exact metadata child.

    During the real pre-commit, HEAD is the non-publishable source checkpoint
    and the index is the complete metadata child. A clean committed child is
    also accepted. A source-only HEAD is never accepted for push.
    """
    checkpoint=successor.get('reviewed_source_commit')
    source_tree=successor.get('reviewed_source_tree')
    fail_unless(all(type(value) is str and re.fullmatch('[0-9a-f]{40}',value)
                    for value in (head,checkpoint,source_tree)), 'invalid source checkpoint identity')
    def parents(commit):
        header=git_bytes('cat-file','commit',commit).split(b'\n\n',1)[0]
        return [line[7:].decode('ascii') for line in header.splitlines() if line.startswith(b'parent ')]
    def changed(left,right):
        return {p.decode('utf-8') for p in git_bytes('diff-tree','-r','--no-commit-id',
                '--no-renames','--name-only','-z',left,right).split(b'\0') if p}
    fail_unless(git_bytes('rev-parse','HEAD').decode().strip()==head,'HEAD changed during publication check')
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'frozen previous source tree differs')
    fail_unless(parents(checkpoint)==[previous['commit']], 'reviewed source checkpoint is not direct previous child')
    fail_unless(git_bytes('rev-parse',checkpoint+'^{tree}').decode().strip()==source_tree,
                'reviewed source checkpoint tree mismatch')
    fail_unless(changed(previous['commit'],checkpoint)==set(delta_paths),
                'reviewed source checkpoint path set differs')
    if mode=='--staged' and head==checkpoint:
        staged={p.decode('utf-8') for p in git_bytes('diff','--cached','--no-ext-diff',
                '--no-textconv','--no-renames','--name-only','-z',checkpoint).split(b'\0') if p}
        fail_unless(staged==set(metadata_paths),'source checkpoint requires the exact complete metadata index')
    else:
        fail_unless(head!=checkpoint and parents(head)==[checkpoint],
                    'current metadata commit is not direct reviewed source child')
        fail_unless(changed(checkpoint,head)==set(metadata_paths),'unexpected metadata-child source change')
        if mode=='--staged':
            fail_unless(not git_bytes('diff','--cached','--no-ext-diff','--no-textconv',
                                      '--no-renames','--name-only','-z',head),
                        'committed metadata child requires a clean index')
    roster={p:r['new_blob'] for p,r in
            {**successor['source_advancements'],**successor['new_coverage_paths']}.items()}
    for path in sorted(delta_paths):
        row=ledger['rows'][path]
        fail_unless(row['origin_commit']==checkpoint,'current delta origin checkpoint differs: '+path)
        raw=git_bytes('diff','--binary','--full-index','--no-color','--no-ext-diff',
                      '--no-textconv','--no-renames',previous['commit'],checkpoint,'--',path)
        fail_unless(hashlib.sha256(raw).hexdigest()==row['source_diff_sha256'],
                    'reviewed source delta bytes differ: '+path)
        fail_unless(git_bytes('rev-parse',checkpoint+':'+path).decode().strip()==roster[path]
                    and regular_oid(path)==roster[path], 'current delta published source differs: '+path)
    # Check the inventory's existing exact renderer on the publication inputs.
    raw=(git_bytes('ls-files','-z') if mode=='--staged'
         else git_bytes('ls-tree','-r','--name-only','-z',head))
    names={p.decode('utf-8') for p in raw.split(b'\0') if p}
    inventory='trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'
    paths={p for p in names if p.startswith(('trillionnium/crates/','config/'))
           and (pathlib.PurePosixPath(p).suffix in {'.rs','.json','.der'}
                or pathlib.PurePosixPath(p).name=='Cargo.toml')}
    paths.update(('trillionnium/Cargo.toml','trillionnium/Cargo.lock',inventory))
    rendered=['// Embedded exact bytes. Regenerate inventory when adding native source files.',
              'pub const FILES: &[(&str, &[u8])] = &[']
    for path in sorted(paths):
        regular_oid(path)
        rendered.extend(('    (',f'        "{path}",','        include_bytes!(concat!(',
                         '            env!("CARGO_MANIFEST_DIR"),',f'            "/../../../{path}"',
                         '        )),','    ),'))
    rendered.append('];')
    fail_unless(git_bytes('cat-file','blob',regular_oid(inventory))==('\n'.join(rendered)+'\n').encode(),
                'native source inventory path roster differs from publication')


def require_pq_source_pins(mode, head):
    """Check the declared current-source pins against the exact Git publication.

    This early byte-identity check complements the full corpus gate, whose
    required-source roster and semantic refusal controls remain authoritative.
    Mutable worktree repairs cannot bless a stale index or a stale push commit.
    """
    if mode not in ('--staged', '--push'):
        return

    def fail_unless(ok, message):
        require(ok, 'PQ source preflight: ' + message)

    def git_bytes(*args):
        return subprocess.check_output(['git', '--no-replace-objects', '-c', 'protocol.allow=never', *args],
                                       cwd=ROOT, env={**os.environ, 'GIT_NO_LAZY_FETCH': '1'})

    raw = (git_bytes('ls-files', '--stage', '-z') if mode == '--staged'
           else git_bytes('ls-tree', '-r', '-z', head))
    entries = {}
    pattern = (rb'100(?:644|755) ([0-9a-f]{40}|[0-9a-f]{64}) 0' if mode == '--staged'
               else rb'100(?:644|755) blob ([0-9a-f]{40}|[0-9a-f]{64})')
    for record in raw.split(b'\0'):
        if record:
            header, path = record.split(b'\t', 1)
            entries.setdefault(path, []).append(header)

    def regular_oid(path):
        rows = entries.get(path.encode('utf-8'), [])
        match = re.fullmatch(pattern, rows[0]) if len(rows) == 1 else None
        fail_unless(match is not None, 'missing, linked or unmerged source ' + path)
        return match[1].decode('ascii')

    def unique(pairs):
        result = dict(pairs)
        fail_unless(len(result) == len(pairs), 'duplicate corpus field')
        return result

    def read_json(path):
        return json.loads(git_bytes('cat-file', 'blob', regular_oid(path)),
                          object_pairs_hook=unique)

    manifest = read_json(PQ_CORPUS)
    fail_unless(isinstance(manifest, dict) and
                manifest.get('schema') == 'trnm-pq-cross-branch-corpus-v1',
                'unexpected corpus schema')
    pins = manifest.get('pinned_blobs')
    fail_unless(isinstance(pins, dict) and bool(pins), 'empty or malformed pinned source roster')
    # The ordinary successor keeps the immutable predecessor and its raw
    # evidence. Check *publication* identity here, not private qualification.
    # Never use public redactions as original evidence.
    pins = dict(pins)
    projected = {}
    # Any v3 publication marker selects the strict v3 route; no old-v2
    # fallback can excuse a partial or missing v3 manifest/review.
    marker_pattern=rb'(?:config/pon/pq-current-source-successor-v|docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V|scripts/ci/(?:check|test)_pq_current_source_successor_v)([0-9]+)\.(?:json|py)'
    for path in entries:
        marker=re.fullmatch(marker_pattern,path)
        fail_unless(marker is None or int(marker[1])<=12 or int(marker[1])==14,
                    'unsupported future publication marker')
    current_v14 = any(path.encode() in entries for path in PQ_V14_PATHS)
    if current_v14:
        fail_unless(all(path.encode() in entries for path in PQ_V14_PATHS),
                    'incomplete explicit v14 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V12_PATHS),
                    'v14 previous v12 publication paths absent')
    current_v12 = any(path.encode() in entries for path in PQ_V12_PATHS)
    if current_v12:
        fail_unless(all(path.encode() in entries for path in PQ_V12_PATHS),
                    'incomplete explicit v12 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V11_PATHS),
                    'v12 previous v11 publication paths absent')
    current_v11 = any(path.encode() in entries for path in PQ_V11_PATHS)
    if current_v11:
        fail_unless(all(path.encode() in entries for path in PQ_V11_PATHS),
                    'incomplete explicit v11 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V10_PATHS),
                    'v11 previous v10 publication paths absent')
    current_v10 = any(path.encode() in entries for path in PQ_V10_PATHS)
    if current_v10:
        fail_unless(all(path.encode() in entries for path in PQ_V10_PATHS),
                    'incomplete explicit v10 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V9_PATHS),
                    'v10 previous v9 publication paths absent')
    current_v9 = any(path.encode() in entries for path in PQ_V9_PATHS)
    if current_v9:
        fail_unless(all(path.encode() in entries for path in PQ_V9_PATHS),
                    'incomplete explicit v9 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V8_PATHS),
                    'v9 previous v8 publication paths absent')
    current_v8 = any(path.encode() in entries for path in PQ_V8_PATHS)
    if current_v8:
        fail_unless(all(path.encode() in entries for path in PQ_V8_PATHS),
                    'incomplete explicit v8 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V7_PATHS),
                    'v8 previous v7 publication paths absent')
    current_v7 = any(path.encode() in entries for path in PQ_V7_PATHS)
    if current_v7:
        fail_unless(all(path.encode() in entries for path in PQ_V7_PATHS),
                    'incomplete explicit v7 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V6_PATHS),
                    'v7 previous v6 publication paths absent')
    current_v6 = any(path.encode() in entries for path in PQ_V6_PATHS)
    if current_v6:
        fail_unless(all(path.encode() in entries for path in PQ_V6_PATHS),
                    'incomplete explicit v6 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V5_PATHS),
                    'v6 previous v5 publication paths absent')
    current_v5 = any(path.encode() in entries for path in PQ_V5_PATHS)
    if current_v5:
        fail_unless(all(path.encode() in entries for path in PQ_V5_PATHS),
                    'incomplete explicit v5 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V4_PATHS),
                    'v5 previous v4 publication paths absent')
    current_v4 = any(path.encode() in entries for path in PQ_V4_PATHS)
    if current_v4:
        fail_unless(all(path.encode() in entries for path in PQ_V4_PATHS),
                    'incomplete explicit v4 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V3_PATHS),
                    'v4 previous v3 publication paths absent')
    current_v3 = any(path.encode() in entries for path in PQ_V3_PATHS)
    version, successor_path, review_path = 'v2', PQ_SUCCESSOR, PQ_REVIEW
    prior = None
    if current_v3:
        fail_unless(all(path.encode() in entries for path in PQ_V3_PATHS),
                    'incomplete explicit v3 publication paths')
        fail_unless(regular_oid(PQ_SUCCESSOR)==PQ_V3_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_REVIEW)==PQ_V3_PREVIOUS['review_blob'],
                    'v3 frozen previous v2 manifest/review differs')
        old_manifest_raw = git_bytes('cat-file', 'blob', regular_oid(PQ_SUCCESSOR))
        old_review_raw = git_bytes('cat-file', 'blob', regular_oid(PQ_REVIEW))
        fail_unless(hashlib.sha256(old_manifest_raw).hexdigest()==PQ_V3_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_review_raw).hexdigest()==PQ_V3_PREVIOUS['review_sha256'],
                    'v3 frozen previous v2 raw identity differs')
        prior = json.loads(old_manifest_raw, object_pairs_hook=unique)
        version, successor_path, review_path = 'v3', PQ_V3_SUCCESSOR, PQ_V3_REVIEW
    if current_v4:
        fail_unless(regular_oid(PQ_V3_SUCCESSOR)==PQ_V4_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V3_REVIEW)==PQ_V4_PREVIOUS['review_blob'],
                    'v4 frozen previous v3 manifest/review differs')
        old_v3_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V3_SUCCESSOR))
        old_v3_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V3_REVIEW))
        fail_unless(hashlib.sha256(old_v3_manifest_raw).hexdigest()==PQ_V4_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v3_review_raw).hexdigest()==PQ_V4_PREVIOUS['review_sha256'],
                    'v4 frozen previous v3 raw identity differs')
        prior=json.loads(old_v3_manifest_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v4',PQ_V4_SUCCESSOR,PQ_V4_REVIEW
    if current_v5:
        fail_unless(regular_oid(PQ_V4_SUCCESSOR)==PQ_V5_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V4_REVIEW)==PQ_V5_PREVIOUS['review_blob'],
                    'v5 frozen previous v4 manifest/review differs')
        old_v4_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V4_SUCCESSOR))
        old_v4_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V4_REVIEW))
        fail_unless(hashlib.sha256(old_v4_manifest_raw).hexdigest()==PQ_V5_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v4_review_raw).hexdigest()==PQ_V5_PREVIOUS['review_sha256'],
                    'v5 frozen previous v4 raw identity differs')
        prior=json.loads(old_v4_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v4_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v5',PQ_V5_SUCCESSOR,PQ_V5_REVIEW
    if current_v6:
        fail_unless(regular_oid(PQ_V5_SUCCESSOR)==PQ_V6_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V5_REVIEW)==PQ_V6_PREVIOUS['review_blob'],
                    'v6 frozen previous v5 manifest/review differs')
        old_v5_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V5_SUCCESSOR))
        old_v5_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V5_REVIEW))
        fail_unless(hashlib.sha256(old_v5_manifest_raw).hexdigest()==PQ_V6_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v5_review_raw).hexdigest()==PQ_V6_PREVIOUS['review_sha256'],
                    'v6 frozen previous v5 raw identity differs')
        prior=json.loads(old_v5_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v5_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v6',PQ_V6_SUCCESSOR,PQ_V6_REVIEW
    if current_v7:
        fail_unless(regular_oid(PQ_V6_SUCCESSOR)==PQ_V7_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V6_REVIEW)==PQ_V7_PREVIOUS['review_blob'],
                    'v7 frozen previous v6 manifest/review differs')
        old_v6_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V6_SUCCESSOR))
        old_v6_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V6_REVIEW))
        fail_unless(hashlib.sha256(old_v6_manifest_raw).hexdigest()==PQ_V7_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v6_review_raw).hexdigest()==PQ_V7_PREVIOUS['review_sha256'],
                    'v7 frozen previous v6 raw identity differs')
        prior=json.loads(old_v6_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v6_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v7',PQ_V7_SUCCESSOR,PQ_V7_REVIEW
    if current_v8:
        fail_unless(regular_oid(PQ_V7_SUCCESSOR)==PQ_V8_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V7_REVIEW)==PQ_V8_PREVIOUS['review_blob'],
                    'v8 frozen previous v7 manifest/review differs')
        old_v7_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V7_SUCCESSOR))
        old_v7_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V7_REVIEW))
        fail_unless(hashlib.sha256(old_v7_manifest_raw).hexdigest()==PQ_V8_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v7_review_raw).hexdigest()==PQ_V8_PREVIOUS['review_sha256'],
                    'v8 frozen previous v7 raw identity differs')
        prior=json.loads(old_v7_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v7_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v8',PQ_V8_SUCCESSOR,PQ_V8_REVIEW
    if current_v9:
        fail_unless(regular_oid(PQ_V8_SUCCESSOR)==PQ_V9_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V8_REVIEW)==PQ_V9_PREVIOUS['review_blob'],
                    'v9 frozen previous v8 manifest/review differs')
        old_v8_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V8_SUCCESSOR))
        old_v8_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V8_REVIEW))
        fail_unless(hashlib.sha256(old_v8_manifest_raw).hexdigest()==PQ_V9_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v8_review_raw).hexdigest()==PQ_V9_PREVIOUS['review_sha256'],
                    'v9 frozen previous v8 raw identity differs')
        prior=json.loads(old_v8_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v8_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v9',PQ_V9_SUCCESSOR,PQ_V9_REVIEW
    if current_v10:
        fail_unless(regular_oid(PQ_V9_SUCCESSOR)==PQ_V10_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V9_REVIEW)==PQ_V10_PREVIOUS['review_blob'],
                    'v10 frozen previous v9 manifest/review differs')
        old_v9_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V9_SUCCESSOR))
        old_v9_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V9_REVIEW))
        fail_unless(hashlib.sha256(old_v9_manifest_raw).hexdigest()==PQ_V10_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v9_review_raw).hexdigest()==PQ_V10_PREVIOUS['review_sha256'],
                    'v10 frozen previous v9 raw identity differs')
        prior=json.loads(old_v9_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v9_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v10',PQ_V10_SUCCESSOR,PQ_V10_REVIEW
    if current_v11:
        fail_unless(regular_oid(PQ_V10_SUCCESSOR)==PQ_V11_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V10_REVIEW)==PQ_V11_PREVIOUS['review_blob'],
                    'v11 frozen previous v10 manifest/review differs')
        old_v10_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V10_SUCCESSOR))
        old_v10_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V10_REVIEW))
        fail_unless(hashlib.sha256(old_v10_manifest_raw).hexdigest()==PQ_V11_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v10_review_raw).hexdigest()==PQ_V11_PREVIOUS['review_sha256'],
                    'v11 frozen previous v10 raw identity differs')
        prior=json.loads(old_v10_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v10_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v11',PQ_V11_SUCCESSOR,PQ_V11_REVIEW
    if current_v12:
        fail_unless(regular_oid(PQ_V11_SUCCESSOR)==PQ_V12_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V11_REVIEW)==PQ_V12_PREVIOUS['review_blob'],
                    'v12 frozen previous v11 manifest/review differs')
        old_v11_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V11_SUCCESSOR))
        old_v11_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V11_REVIEW))
        fail_unless(hashlib.sha256(old_v11_manifest_raw).hexdigest()==PQ_V12_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v11_review_raw).hexdigest()==PQ_V12_PREVIOUS['review_sha256'],
                    'v12 frozen previous v11 raw identity differs')
        prior=json.loads(old_v11_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v11_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v12',PQ_V12_SUCCESSOR,PQ_V12_REVIEW
    if current_v14:
        fail_unless(regular_oid(PQ_V12_SUCCESSOR)==PQ_V14_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V12_REVIEW)==PQ_V14_PREVIOUS['review_blob'],
                    'v14 frozen previous v12 manifest/review differs')
        old_v12_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V12_SUCCESSOR))
        old_v12_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V12_REVIEW))
        fail_unless(hashlib.sha256(old_v12_manifest_raw).hexdigest()==PQ_V14_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v12_review_raw).hexdigest()==PQ_V14_PREVIOUS['review_sha256'],
                    'v14 frozen previous v12 raw identity differs')
        fail_unless(type(PQ_V14_ENTRY_COUNT) is int and
                    PQ_V14_ENTRY_COUNT>PQ_V14_PREVIOUS['exact_entry_count'] and
                    type(PQ_V14_DELTA_PATHS) is frozenset and bool(PQ_V14_DELTA_PATHS) and
                    type(PQ_V14_EXACT_SOURCE_BLOBS) is dict and bool(PQ_V14_EXACT_SOURCE_BLOBS),
                    'v14 source binding is not frozen')
        fail_unless(PQ_V14_SELF_SOURCE_PATHS<=PQ_V14_DELTA_PATHS and
                    set(PQ_V14_EXACT_SOURCE_BLOBS)==PQ_V14_DELTA_PATHS-PQ_V14_SELF_SOURCE_PATHS and
                    not {PQ_V14_SUCCESSOR,PQ_V14_REVIEW}&PQ_V14_DELTA_PATHS and
                    all(type(blob) is str and re.fullmatch('[0-9a-f]{40}',blob)
                        for blob in PQ_V14_EXACT_SOURCE_BLOBS.values()),
                    'v14 frozen source scope is inconsistent')
        prior=json.loads(old_v12_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v12_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v14',PQ_V14_SUCCESSOR,PQ_V14_REVIEW
    if current_v3 or regular_oid(PQ_CORPUS) == PQ_PREDECESSOR or PQ_SUCCESSOR.encode() in entries:
        successor = read_json(successor_path)
        fail_unless(successor.get('schema') == 'trnm-pq-current-source-successor-'+version and
                    successor.get('status') == 'research-only-hold-no-go' and
                    successor.get('predecessor_corpus_blob') == regular_oid(PQ_CORPUS),
                    'wrong successor predecessor or status')
        ledger_raw = git_bytes('cat-file', 'blob', regular_oid(review_path))
        fail_unless(hashlib.sha256(ledger_raw).hexdigest() == successor.get('review_ledger_sha256'),
                    'successor review ledger differs')
        ledger = json.loads(ledger_raw, object_pairs_hook=unique)
        fail_unless(ledger.get('schema') == 'trnm-pq-current-source-successor-review-'+version and
                    all(ledger.get(k) == successor.get(k) for k in
                        ('reviewed_source_commit', 'reviewed_source_tree')),
                    'successor review scope differs')
        changes = successor.get('source_advancements')
        new = successor.get('new_coverage_paths')
        rows = ledger.get('rows')
        fail_unless(type(changes) is dict and type(new) is dict and type(rows) is dict and
                    set(changes) <= set(pins) and not set(new) & set(pins) and
                    set(rows) == set(changes) | set(new), 'invalid successor coverage')
        if current_v14 or current_v12 or current_v11 or current_v10:
            current = 14 if current_v14 else (12 if current_v12 else (11 if current_v11 else 10))
            previous_version = 12 if current_v14 else current-1
            prior_identity,exact_count,exact_paths,exact_donors = {
                10:(PQ_V10_PREVIOUS,PQ_V10_ENTRY_COUNT,PQ_V10_DELTA_PATHS,PQ_V10_EXACT_SOURCE_BLOBS),
                11:(PQ_V11_PREVIOUS,PQ_V11_ENTRY_COUNT,PQ_V11_DELTA_PATHS,PQ_V11_EXACT_SOURCE_BLOBS),
                12:(PQ_V12_PREVIOUS,PQ_V12_ENTRY_COUNT,PQ_V12_DELTA_PATHS,PQ_V12_EXACT_SOURCE_BLOBS),
                14:(PQ_V14_PREVIOUS,PQ_V14_ENTRY_COUNT,PQ_V14_DELTA_PATHS,PQ_V14_EXACT_SOURCE_BLOBS),
            }[current]
            fail_unless(set(successor)==set(prior)|{'previous_v'+str(previous_version)} and
                        set(ledger)==set(prior_review), version+' unknown or missing metadata fields')
            fail_unless(all(successor.get(key)==prior.get(key) for key in
                            ('historical_corpus_commit','historical_corpus_blob',
                             'predecessor_corpus_blob','provider_contract')),
                        version+' frozen historical/provider contract differs')
            fail_unless(all(type(successor.get(key)) is str and
                            re.fullmatch('[0-9a-f]{40}',successor[key]) is not None
                            for key in ('reviewed_source_commit','reviewed_source_tree')),
                        version+' invalid reviewed source identity')
            envelopes = {2:PQ_V3_PREVIOUS,3:PQ_V4_PREVIOUS,4:PQ_V5_PREVIOUS,
                         5:PQ_V6_PREVIOUS,6:PQ_V7_PREVIOUS,7:PQ_V8_PREVIOUS,
                         8:PQ_V9_PREVIOUS,9:PQ_V10_PREVIOUS,10:PQ_V11_PREVIOUS,
                         11:PQ_V12_PREVIOUS,12:PQ_V14_PREVIOUS}
            fail_unless(all(successor.get('previous_v'+str(v))==envelopes[v]
                            for v in range(2,previous_version+1)),
                        version+' previous frozen envelope identity differs')
            fail_unless(len(changes)+len(new)==exact_count and not set(changes)&set(new),
                        version+' exact current entry count differs')
            old_map={p:r['new_blob'] for p,r in
                     {**prior['source_advancements'],**prior['new_coverage_paths']}.items()}
            new_map={p:r['new_blob'] for p,r in {**changes,**new}.items()}
            fail_unless(len(old_map)==prior_identity['exact_entry_count'] and set(old_map)<=set(new_map),
                        version+' previous reviewed path omitted')
            delta={p:{'previous_blob':old_map.get(p),'current_blob':blob}
                   for p,blob in new_map.items() if old_map.get(p)!=blob}
            canonical_json=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),
                                               ensure_ascii=False,allow_nan=False).encode('utf-8')
            fail_unless(set(delta)==exact_paths,version+' exact current delta path roster differs')
            fail_unless(hashlib.sha256(canonical_json(delta)).hexdigest()==successor.get('current_delta_sha256'),
                        version+' exact current delta identities differ')
            fail_unless(not any(p.startswith(('formal/','qualification/','evidence/')) for p in delta),
                        version+' no historical/formal/qualification advancement allowed')
            fail_unless(all(delta.get(p,{}).get('current_blob')==blob
                            for p,blob in exact_donors.items()),
                        version+' exact reviewed ordinary source blob differs')
            fail_unless(all(rows[p]==row for p,row in prior_review['rows'].items() if p not in delta),
                        version+' unchanged previous review row differs')
            required_qualification={'historical_corpus_qualified':False,'whole_chain_pq_qualified':False,
                                    'cryptographic_acceptance':False,'production_activation':False,
                                    'public_projection_substitutes_original':False}
            fail_unless(successor.get('qualification')==required_qualification and
                        all(v is False for v in successor['qualification'].values()),
                        version+' qualification promotion refused')
            require_review_receipts(ledger,prior_review,delta,fail_unless)
            if current_v14 or current_v12 or current_v11:
                executed='scripts/ci/project_boundary.py'
                raw_executed=(ROOT/executed).read_bytes()
                executed_oid=hashlib.sha1(b'blob '+str(len(raw_executed)).encode()+b'\0'+raw_executed).hexdigest()
                fail_unless(not (ROOT/executed).is_symlink() and executed_oid==regular_oid(executed),
                            'executed publication guard differs from selected source')
                fail_unless(new.get('README.md',{}).get('old_blob') is None and
                            new.get('README.md',{}).get('new_blob')==PQ_V11_EXACT_SOURCE_BLOBS['README.md'],
                            'v11 exact new-only README coverage differs')
                require_source_checkpoint(mode,head,successor,ledger,git_bytes,regular_oid,fail_unless,
                                          prior_identity,exact_paths,{successor_path,review_path})
        elif current_v9:
            fail_unless(successor.get('previous_v2')==PQ_V3_PREVIOUS and
                        successor.get('previous_v3')==PQ_V4_PREVIOUS and
                        successor.get('previous_v4')==PQ_V5_PREVIOUS and
                        successor.get('previous_v5')==PQ_V6_PREVIOUS and
                        successor.get('previous_v6')==PQ_V7_PREVIOUS and
                        successor.get('previous_v7')==PQ_V8_PREVIOUS and
                        successor.get('previous_v8')==PQ_V9_PREVIOUS,
                        'v9 previous frozen envelope identity differs')
            fail_unless(len(changes)+len(new)==PQ_V9_ENTRY_COUNT and not set(changes)&set(new),
                        'v9 exact current entry count differs')
            old_map={p:r['new_blob'] for p,r in
                     {**prior['source_advancements'],**prior['new_coverage_paths']}.items()}
            new_map={p:r['new_blob'] for p,r in {**changes,**new}.items()}
            fail_unless(len(old_map)==PQ_V9_PREVIOUS['exact_entry_count'] and set(old_map)<=set(new_map),
                        'v9 previous reviewed path omitted')
            delta={p:{'previous_blob':old_map.get(p),'current_blob':blob}
                   for p,blob in new_map.items() if old_map.get(p)!=blob}
            canonical_json=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),
                                               ensure_ascii=False,allow_nan=False).encode('utf-8')
            fail_unless(hashlib.sha256(canonical_json(sorted(delta))).hexdigest()==PQ_V9_DELTA_PATHS_SHA256,
                        'v9 exact current delta path roster differs')
            fail_unless(hashlib.sha256(canonical_json(delta)).hexdigest()==successor.get('current_delta_sha256'),
                        'v9 exact current delta identities differ')
            fail_unless(not any(p.startswith(('formal/','qualification/','evidence/')) for p in delta),
                        'v9 no historical/formal/qualification advancement allowed')
            fail_unless(all(delta.get(p,{}).get('current_blob')==blob
                            for p,blob in PQ_V9_EXACT_SOURCE_BLOBS.items()),
                        'v9 exact reviewed ordinary source blob differs')
            fail_unless(all(rows[p]==row for p,row in prior_review['rows'].items() if p not in delta),
                        'v9 unchanged previous review row differs')
        elif current_v8:
            fail_unless(successor.get('previous_v2')==PQ_V3_PREVIOUS and
                        successor.get('previous_v3')==PQ_V4_PREVIOUS and
                        successor.get('previous_v4')==PQ_V5_PREVIOUS and
                        successor.get('previous_v5')==PQ_V6_PREVIOUS and
                        successor.get('previous_v6')==PQ_V7_PREVIOUS and
                        successor.get('previous_v7')==PQ_V8_PREVIOUS,
                        'v8 previous frozen envelope identity differs')
            fail_unless(len(changes)+len(new)==PQ_V8_ENTRY_COUNT and not set(changes)&set(new),
                        'v8 exact current entry count differs')
            old_map={p:r['new_blob'] for p,r in
                     {**prior['source_advancements'],**prior['new_coverage_paths']}.items()}
            new_map={p:r['new_blob'] for p,r in {**changes,**new}.items()}
            fail_unless(len(old_map)==PQ_V8_PREVIOUS['exact_entry_count'] and set(old_map)<=set(new_map),
                        'v8 previous reviewed path omitted')
            delta={p:{'previous_blob':old_map.get(p),'current_blob':blob}
                   for p,blob in new_map.items() if old_map.get(p)!=blob}
            canonical_json=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),
                                               ensure_ascii=False,allow_nan=False).encode('utf-8')
            fail_unless(hashlib.sha256(canonical_json(sorted(delta))).hexdigest()==PQ_V8_DELTA_PATHS_SHA256,
                        'v8 exact current delta path roster differs')
            fail_unless(hashlib.sha256(canonical_json(delta)).hexdigest()==successor.get('current_delta_sha256'),
                        'v8 exact current delta identities differ')
            fail_unless(not any(p.startswith(('formal/','qualification/','evidence/')) for p in delta),
                        'v8 no historical/formal/qualification advancement allowed')
            fail_unless(all(delta.get(p,{}).get('current_blob')==blob
                            for p,blob in PQ_V8_EXACT_SOURCE_BLOBS.items()),
                        'v8 exact reviewed ordinary source blob differs')
            fail_unless(all(rows[p]==row for p,row in prior_review['rows'].items() if p not in delta),
                        'v8 unchanged previous review row differs')
        elif current_v7:
            fail_unless(successor.get('previous_v2')==PQ_V3_PREVIOUS and
                        successor.get('previous_v3')==PQ_V4_PREVIOUS and
                        successor.get('previous_v4')==PQ_V5_PREVIOUS and
                        successor.get('previous_v5')==PQ_V6_PREVIOUS and
                        successor.get('previous_v6')==PQ_V7_PREVIOUS,
                        'v7 previous frozen envelope identity differs')
            fail_unless(len(changes)+len(new)==PQ_V7_ENTRY_COUNT and not set(changes)&set(new),
                        'v7 exact current entry count differs')
            old_map={p:r['new_blob'] for p,r in
                     {**prior['source_advancements'],**prior['new_coverage_paths']}.items()}
            new_map={p:r['new_blob'] for p,r in {**changes,**new}.items()}
            fail_unless(len(old_map)==PQ_V7_PREVIOUS['exact_entry_count'] and set(old_map)<=set(new_map),
                        'v7 previous reviewed path omitted')
            delta={p:{'previous_blob':old_map.get(p),'current_blob':blob}
                   for p,blob in new_map.items() if old_map.get(p)!=blob}
            canonical_json=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),
                                               ensure_ascii=False,allow_nan=False).encode('utf-8')
            fail_unless(hashlib.sha256(canonical_json(sorted(delta))).hexdigest()==PQ_V7_DELTA_PATHS_SHA256,
                        'v7 exact current delta path roster differs')
            fail_unless(hashlib.sha256(canonical_json(delta)).hexdigest()==successor.get('current_delta_sha256'),
                        'v7 exact current delta identities differ')
            fail_unless(not any(p.startswith(('formal/','qualification/','evidence/')) for p in delta),
                        'v7 no historical/formal/qualification advancement allowed')
            fail_unless(all(delta.get(p,{}).get('current_blob')==blob
                            for p,blob in PQ_V7_EXACT_SOURCE_BLOBS.items()),
                        'v7 exact reviewed ordinary source blob differs')
            fail_unless(all(rows[p]==row for p,row in prior_review['rows'].items() if p not in delta),
                        'v7 unchanged previous review row differs')
        elif current_v6:
            fail_unless(successor.get('previous_v2')==PQ_V3_PREVIOUS and
                        successor.get('previous_v3')==PQ_V4_PREVIOUS and
                        successor.get('previous_v4')==PQ_V5_PREVIOUS and
                        successor.get('previous_v5')==PQ_V6_PREVIOUS,
                        'v6 previous frozen envelope identity differs')
            fail_unless(len(changes)+len(new)==PQ_V6_ENTRY_COUNT and not set(changes)&set(new),
                        'v6 exact current entry count differs')
            old_map={p:r['new_blob'] for p,r in
                     {**prior['source_advancements'],**prior['new_coverage_paths']}.items()}
            new_map={p:r['new_blob'] for p,r in {**changes,**new}.items()}
            fail_unless(len(old_map)==PQ_V6_PREVIOUS['exact_entry_count'] and set(old_map)<=set(new_map),
                        'v6 previous reviewed path omitted')
            delta={p:{'previous_blob':old_map.get(p),'current_blob':blob}
                   for p,blob in new_map.items() if old_map.get(p)!=blob}
            canonical_json=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),
                                               ensure_ascii=False,allow_nan=False).encode('utf-8')
            fail_unless(hashlib.sha256(canonical_json(sorted(delta))).hexdigest()==PQ_V6_DELTA_PATHS_SHA256,
                        'v6 exact current delta path roster differs')
            fail_unless(hashlib.sha256(canonical_json(delta)).hexdigest()==successor.get('current_delta_sha256'),
                        'v6 exact current delta identities differ')
            fail_unless(not any(p.startswith(('formal/','qualification/','evidence/')) for p in delta),
                        'v6 no historical/formal/qualification advancement allowed')
            fail_unless(all(delta.get(p,{}).get('current_blob')==blob
                            for p,blob in PQ_V6_EXACT_SOURCE_BLOBS.items()),
                        'v6 exact reviewed ordinary source blob differs')
            fail_unless(all(rows[p]==row for p,row in prior_review['rows'].items() if p not in delta),
                        'v6 unchanged previous review row differs')
        elif current_v5:
            fail_unless(successor.get('previous_v2')==PQ_V3_PREVIOUS and
                        successor.get('previous_v3')==PQ_V4_PREVIOUS and
                        successor.get('previous_v4')==PQ_V5_PREVIOUS,
                        'v5 previous frozen envelope identity differs')
            fail_unless(len(changes)+len(new)==PQ_V5_ENTRY_COUNT and not set(changes)&set(new),
                        'v5 exact current entry count differs')
            old_map={p:r['new_blob'] for p,r in
                     {**prior['source_advancements'],**prior['new_coverage_paths']}.items()}
            new_map={p:r['new_blob'] for p,r in {**changes,**new}.items()}
            fail_unless(len(old_map)==PQ_V5_PREVIOUS['exact_entry_count'] and set(old_map)<=set(new_map),
                        'v5 previous reviewed path omitted')
            delta={p:{'previous_blob':old_map.get(p),'current_blob':blob}
                   for p,blob in new_map.items() if old_map.get(p)!=blob}
            canonical_json=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),
                                               ensure_ascii=False,allow_nan=False).encode('utf-8')
            fail_unless(hashlib.sha256(canonical_json(sorted(delta))).hexdigest()==PQ_V5_DELTA_PATHS_SHA256,
                        'v5 exact current delta path roster differs')
            fail_unless(hashlib.sha256(canonical_json(delta)).hexdigest()==successor.get('current_delta_sha256'),
                        'v5 exact current delta identities differ')
            fail_unless(not any(p.startswith(('formal/','qualification/','evidence/')) for p in delta),
                        'v5 no historical/formal/qualification advancement allowed')
            fail_unless(all(delta.get(p,{}).get('current_blob')==blob
                            for p,blob in PQ_V5_EXACT_SOURCE_BLOBS.items()),
                        'v5 exact reviewed ordinary source blob differs')
            fail_unless(all(rows[p]==row for p,row in prior_review['rows'].items() if p not in delta),
                        'v5 unchanged previous review row differs')
        elif current_v4:
            fail_unless(successor.get('previous_v2')==PQ_V3_PREVIOUS and successor.get('previous_v3')==PQ_V4_PREVIOUS,
                        'v4 previous frozen envelope identity differs')
            fail_unless(len(changes)+len(new)==PQ_V4_ENTRY_COUNT and not set(changes)&set(new),
                        'v4 exact current entry count differs')
            old_map={p:r['new_blob'] for p,r in
                     {**prior['source_advancements'],**prior['new_coverage_paths']}.items()}
            new_map={p:r['new_blob'] for p,r in {**changes,**new}.items()}
            fail_unless(len(old_map)==PQ_V4_PREVIOUS['exact_entry_count'] and set(old_map)<=set(new_map),
                        'v4 previous reviewed path omitted')
            delta={p:{'previous_blob':old_map.get(p),'current_blob':blob}
                   for p,blob in new_map.items() if old_map.get(p)!=blob}
            canonical_json=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),
                                               ensure_ascii=False,allow_nan=False).encode('utf-8')
            fail_unless(hashlib.sha256(canonical_json(sorted(delta))).hexdigest()==PQ_V4_DELTA_PATHS_SHA256,
                        'v4 exact current delta path roster differs')
            fail_unless(hashlib.sha256(canonical_json(delta)).hexdigest()==successor.get('current_delta_sha256'),
                        'v4 exact current delta identities differ')
            selected={p:row['current_blob'] for p,row in delta.items()
                      if p not in old_map and p.startswith(('formal/','qualification/'))}
            fail_unless(selected==PQ_V4_NEW_ONLY_FORMAL_BLOBS,'v4 exact new formal/qualification group differs')
        elif current_v3:
            fail_unless(successor.get('previous_v2')==PQ_V3_PREVIOUS,
                        'v3 previous v2 scope identity differs')
            fail_unless(len(changes)+len(new)==PQ_V3_ENTRY_COUNT and not set(changes)&set(new),
                        'v3 exact current entry count differs')
            old_map = {p:r['new_blob'] for p,r in
                       {**prior['source_advancements'],**prior['new_coverage_paths']}.items()}
            new_map = {p:r['new_blob'] for p,r in {**changes,**new}.items()}
            fail_unless(len(old_map)==PQ_V3_PREVIOUS['entry_count'] and set(old_map)<=set(new_map),
                        'v3 previous reviewed path omitted')
            delta = {p:{'previous_blob':old_map.get(p),'current_blob':blob}
                     for p,blob in new_map.items() if old_map.get(p)!=blob}
            canonical_json = lambda v: json.dumps(v,sort_keys=True,separators=(',',':'),
                                                  ensure_ascii=False,allow_nan=False).encode('utf-8')
            fail_unless(hashlib.sha256(canonical_json(sorted(delta))).hexdigest()==PQ_V3_DELTA_PATHS_SHA256,
                        'v3 exact current delta path roster differs')
            fail_unless(hashlib.sha256(canonical_json(delta)).hexdigest()==successor.get('current_delta_sha256'),
                        'v3 exact current delta identities differ')
            # Newly admitted formal/qualification files are finite exact
            # donor groups. No previously frozen formal pin may advance.
            exact_new = {**PQ_V3_REVOCATION_BLOBS, **PQ_V3_MM3_BLOBS}
            selected = {p:row['current_blob'] for p,row in delta.items()
                        if p not in old_map and p.startswith(('formal/','qualification/'))}
            fail_unless(selected==exact_new,'v3 exact new formal/qualification group differs')
        else:
            fail_unless(len(changes)+len(new)<=512,'v2 original source entry bound differs')
        for path, binding in {**changes, **new}.items():
            fail_unless(type(binding) is dict and type(rows[path]) is dict and
                        set(binding) == {'old_blob', 'new_blob', 'review_row_sha256'} and
                        binding['old_blob'] == pins.get(path) and
                        binding['new_blob'] != binding['old_blob'] and
                        not path.startswith('evidence/') and
                        not (path in changes and path.startswith(('formal/', 'qualification/'))),
                        'invalid successor binding ' + path)
            row = rows[path]
            canonical = json.dumps(row, sort_keys=True, separators=(',', ':'),
                                   ensure_ascii=False, allow_nan=False).encode('utf-8')
            fail_unless(row.get('path') == path and row.get('old_blob') == binding['old_blob'] and
                        row.get('new_blob') == binding['new_blob'] and
                        hashlib.sha256(canonical).hexdigest() == binding['review_row_sha256'],
                        'invalid successor review row ' + path)
            pins[path] = binding['new_blob']
        if regular_oid(PQ_CORPUS) == PQ_PREDECESSOR:
            fail_unless(regular_oid(PQ_PROJECTION) == PQ_PROJECTION_BLOB,
                        'historic public projection summary differs')
            summary = read_json(PQ_PROJECTION)
            fail_unless(len(summary['batches']) == 34 and summary['source_ref'] == PQ_PROJECTION_SOURCE,
                        'public projection roster differs')
            for batch in summary['batches']:
                fail_unless(regular_oid(batch['path']) == batch['blob'], 'public projection batch differs')
                data = read_json(batch['path'])
                fail_unless(data['source_ref'] == PQ_PROJECTION_SOURCE and
                            len(data['paths']) == batch['paths'], 'invalid public projection batch')
                for row in data['paths']:
                    fail_unless(row['path'] not in projected, 'duplicate public projection path')
                    projected[row['path']] = row['redacted_sha256']
            fail_unless(len(projected) == 5000 and len(set(pins) & set(projected)) == 208,
                        'historic public projection intersection differs')
    for path, expected in pins.items():
        pure = pathlib.PurePosixPath(path)
        fail_unless(not pure.is_absolute() and pure.as_posix() == path and
                    path not in ('', '.', PQ_CORPUS) and '..' not in pure.parts and
                    not any(c in path for c in '\r\n\0\\'),
                    'noncanonical pinned source path')
        fail_unless(type(expected) is str and
                    re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', expected) is not None,
                    'malformed source identity ' + path)
        actual = regular_oid(path)
        if path in projected:
            fail_unless(path.startswith('evidence/') and actual != expected and
                        hashlib.sha256(git_bytes('cat-file', 'blob', actual)).hexdigest() == projected[path],
                        'stale public projection ' + path)
        else:
            fail_unless(actual == expected,
                        'stale source ' + path + '; rebind the reviewed current-source corpus')

def check(mode):
    require(mode in {'--dev','--audit','--staged','--push'},'unsupported mode')
    p=json.loads(source('PROJECT_BOUNDARY.json',mode))
    require(source('PROJECT_ID',mode).strip()=='trillionnium-chain','project id mismatch')
    require(p['canonical_repository']=='TrillionniumFoundation/Trillionnium-Chain','repository mismatch')
    origin=git('remote','get-url','origin')
    require(origin in CANONICAL_ORIGINS,'origin mismatch')
    require(p['lane']=='chain-consensus','lane mismatch')
    require(p['consensus']['production_consensus_activation'] is False,'activation changed')
    require(p['consensus']['development_target']=='pon-nakamoto-v1','target mismatch')
    review=p['repository']
    require(review['required_pull_request_reviews']==0 and review['require_code_owner_review'] is False and review['require_last_push_approval'] is False,'review contract changed')
    require(review['block_force_push'] is True and review['block_branch_deletion'] is True,'remote preservation contract changed')
    branch=git('branch','--show-current')
    if mode!='--audit':
        require(branch not in p['branch']['protected'] and re.fullmatch(p['branch']['development_regex'],branch) is not None,'not an allowed development branch')
    members=tomllib.loads(source('trillionnium/Cargo.toml',mode))['workspace']['members']
    inventory=json.loads(source('config/portability-inventory-v1.json',mode))
    require(set(members)=={'crates/'+r['package'] for r in inventory['packages']},'workspace/source inventory mismatch')
    for member in members:
        manifest='trillionnium/'+member+'/Cargo.toml'
        data=tomllib.loads(source(manifest,mode))
        tables=[data.get(k,{}) for k in ['dependencies','dev-dependencies','build-dependencies']]
        for target in data.get('target',{}).values():
            tables.extend(target.get(k,{}) for k in ['dependencies','dev-dependencies','build-dependencies'])
        for table in tables:
            for dep in table.values():
                if isinstance(dep,dict) and 'path' in dep:
                    resolved=(ROOT/manifest).parent.joinpath(dep['path']).resolve()
                    require(resolved.is_relative_to(ROOT/'trillionnium/crates'),'external path dependency')
                    require(resolved.is_dir(),'missing path dependency')
    require_pq_source_pins(mode, git('rev-parse','HEAD'))
    if mode=='--push':
        require(sys.argv[2]=='origin' and sys.argv[3] in CANONICAL_ORIGINS,'push target mismatch')
        updates=sys.stdin.read().splitlines()
        require(bool(updates),'no exact push updates supplied')
        for line in updates:
            local,sha,remote,old=line.split()
            require(sha==git('rev-parse','HEAD'),'only checked-out HEAD can be pushed')
            require(remote.startswith('refs/heads/') and re.fullmatch(p['branch']['development_regex'],remote.removeprefix('refs/heads/')) is not None,'protected/invalid remote branch')
            if old!='0'*40:
                require(subprocess.run(['git','merge-base','--is-ancestor',old,sha],cwd=ROOT).returncode==0,'non-fast-forward push rejected')
            else:
                require(remote == 'refs/heads/'+branch, 'new continuation must be the checked-out branch')
    print(json.dumps({'result':'PASS','mode':mode,'project':'trillionnium-chain','packages':len(members),'branch':branch,'remote_policy_mutated':False}))
if __name__=='__main__':
    try: check(sys.argv[1])
    except (ValueError,KeyError,OSError,subprocess.CalledProcessError) as e:
        print('project boundary failed: '+str(e),file=sys.stderr);sys.exit(2)
