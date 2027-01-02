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

PQ_V13_SUCCESSOR = 'config/pon/pq-current-source-successor-v13.json'
PQ_V13_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V13.json'
PQ_V13_CHECK = 'scripts/ci/check_pq_current_source_successor_v13.py'
PQ_V13_TEST = 'scripts/ci/test_pq_current_source_successor_v13.py'
PQ_V13_PATHS = (PQ_V13_SUCCESSOR, PQ_V13_REVIEW, PQ_V13_CHECK, PQ_V13_TEST)
PQ_V13_PREVIOUS = {'commit': '7036395693dc3d8512d6fe15b41281c0254c8afe', 'tree': '75cb3be97c47080e2cadd2ce17acdd3b22778ce5', 'manifest_blob': '5efce7a9a563cbf090579b537a9909ff0105e2d4', 'review_blob': '1ea818be8aedfa750586e539ca0a8e888159cb8d', 'manifest_sha256': 'e2abfa5455c6b9a956b8096ff3aeabe516d42a9ab8751045c42e5f4593029051', 'review_sha256': 'bd2adff1119004e63aecfb251ef15f3f5b3fa9ec6f402473558609270721595c', 'current_delta_sha256': '715319a7c2afa1e85397969544a748e392e9af913e3d968b6ed75a2824645b61', 'exact_entry_count': 650}
PQ_V13_ENTRY_COUNT = 657
PQ_V13_DELTA_PATHS = frozenset(['docs/development/specs/pon/NATIVE_HEAD_EVALUATION_V1.md', 'docs/development/specs/pon/examples/native_head_admission_v1.json', 'docs/development/specs/pon/examples/native_head_request_v1.json', 'scripts/ci/check_pq_current_source_successor_v13.py', 'scripts/ci/project_boundary.py', 'scripts/ci/test_pq_current_source_successor_v13.py', 'scripts/ci/test_project_boundary.py', 'scripts/dev_native_head_evaluation.py', 'scripts/test_dev_native_head_evaluation.py', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'])
PQ_V13_EXACT_SOURCE_BLOBS = {'docs/development/specs/pon/NATIVE_HEAD_EVALUATION_V1.md': '63f87c408cb1ccffc51453d9ab302a8e058d8fdb', 'docs/development/specs/pon/examples/native_head_admission_v1.json': '24a360144977b3f482947f8dac41e49eed25e7f7', 'docs/development/specs/pon/examples/native_head_request_v1.json': 'f7d7afd6bfefebf82fc7a0c7cf97410da4255d0d', 'scripts/dev_native_head_evaluation.py': '7613ab09b11332170fd32dfcb164d21c5e42d9b1', 'scripts/test_dev_native_head_evaluation.py': '4d12bf60229e48c31ee6bb0f15f2cbdfeb357c28', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': '073257900ee25728f770d973f28b76897fb0af33'}

PQ_V14_SUCCESSOR = 'config/pon/pq-current-source-successor-v14.json'
PQ_V14_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V14.json'
PQ_V14_CHECK = 'scripts/ci/check_pq_current_source_successor_v14.py'
PQ_V14_TEST = 'scripts/ci/test_pq_current_source_successor_v14.py'
PQ_V14_PATHS = (PQ_V14_SUCCESSOR, PQ_V14_REVIEW, PQ_V14_CHECK, PQ_V14_TEST)
PQ_V14_PREVIOUS = {'commit': '6e783177b8915b060792d0016b2c1d700b6d6bdc', 'tree': 'e1b8d008d7ee48919a3a1d49f98d07fee5893111', 'manifest_blob': 'ae905ae3c9e32fe0e4ed7f53f2d5393a288f985d', 'manifest_sha256': 'ade210d9ac54f1733ac1bc31ad65123c2aabc33807bf12b302b7d78161210b21', 'review_blob': '83c899400710ffc9df8f8f557ca3491602ee3989', 'review_sha256': '9eb3db4551b119817b07b13e65ecb7e23df8fc14bdac05df7f2eb72494af397f', 'current_delta_sha256': '240ba8d91dc91e38d92c622e2ac632d0cef7890a5d93faf5b30c080cc3cc4a52', 'exact_entry_count': 657}
PQ_V14_ENTRY_COUNT = 662
PQ_V14_DELTA_PATHS = frozenset(['docs/development/specs/pon/NATIVE_HEAD_PROVENANCE_CLUSTER_REVIEW_V1.md', 'scripts/ci/check_pq_current_source_successor_v14.py', 'scripts/ci/project_boundary.py', 'scripts/ci/test_pq_current_source_successor_v14.py', 'scripts/ci/test_project_boundary.py', 'scripts/dev_native_head_cluster_review.py', 'scripts/test_dev_native_head_cluster_review.py', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'])
PQ_V14_EXACT_SOURCE_BLOBS = {'docs/development/specs/pon/NATIVE_HEAD_PROVENANCE_CLUSTER_REVIEW_V1.md': 'fdcc2766dcc40bfa667f4be92d7f975d95041551', 'scripts/dev_native_head_cluster_review.py': 'de62db9ffe59e808cee7ea7ca7dda4f01416d0b5', 'scripts/test_dev_native_head_cluster_review.py': 'efa3025a17a5d71317ec9f64e1e1e9d57f626809', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': '4f0e8ff5ccacf502556e2c41601086ff3db8d141'}
PQ_V15_SUCCESSOR = 'config/pon/pq-current-source-successor-v15.json'
PQ_V15_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V15.json'
PQ_V15_CHECK = 'scripts/ci/check_pq_current_source_successor_v15.py'
PQ_V15_TEST = 'scripts/ci/test_pq_current_source_successor_v15.py'
PQ_V15_PATHS = (PQ_V15_SUCCESSOR, PQ_V15_REVIEW, PQ_V15_CHECK, PQ_V15_TEST)
PQ_V15_PREVIOUS = {"commit":"3a0fdcfcd6db255b7673aa4eede3fbf05effde34","tree":"efd5f38d6fe64ee35c46b06ecc08eeccd586ce37","manifest_blob":"42d29ecf67d9761211ff5bef6768ae10abb3d3ae","manifest_sha256":"6f9844512e1df8ed5cb46be6fd0428e5333c34d2f25c9621bcfb5afab162b0f2","review_blob":"9954ba5f44cf5dfc4c67efa7faf473d970f099f9","review_sha256":"e36f57605e154c053c7e999222d87ba80945f2b61337b909cb21727127b43a61","current_delta_sha256":"2992e20497b6475463a9f859a39bdf3e69d973ad1ca2d8c93f2fed080b3efdd2","exact_entry_count":662}
PQ_V15_ENTRY_COUNT = 669
PQ_V15_DELTA_PATHS = frozenset([".github/workflows/cell-learning-business-readback.yml","README.md","docs/development/specs/pon/CELL_LEARNING_COMPLETION_REDACTED_VIEW_V1.md","scripts/cell_learning_completion_redacted_view.py","scripts/ci/check_pq_current_source_successor_v15.py","scripts/ci/project_boundary.py","scripts/ci/run_cell_learning_business_readback.py","scripts/ci/test_pq_current_source_successor_v15.py","scripts/ci/test_project_boundary.py","scripts/test_cell_learning_completion_join.py","scripts/test_cell_learning_completion_redacted_view.py","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"])
PQ_V15_EXACT_SOURCE_BLOBS = {"README.md":"e69de29bb2d1d6434b8b29ae775ad8c2e48c5391","docs/development/specs/pon/CELL_LEARNING_COMPLETION_REDACTED_VIEW_V1.md":"cc4824da08f5ce17afdea98eabf1a5302f5309bb","scripts/cell_learning_completion_redacted_view.py":"0963c9b903154b690dc54166eb4db89308859e7a","scripts/test_cell_learning_completion_redacted_view.py":"b9992da4caf030e1462822597ed20f299dffe31a","scripts/test_cell_learning_completion_join.py":"50c74b5a73fe15957e6a92f69c117c0bca1bbcf6","scripts/ci/run_cell_learning_business_readback.py":"22b7a8ece056441529331e80eef45b7031793a6d",".github/workflows/cell-learning-business-readback.yml":"a0f099a09e8465d4b553933a24a9ae9a4d947449","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs":"be3b5f3901bf97f71a46f0656f71628f875d291d"}


PQ_V16_SUCCESSOR = 'config/pon/pq-current-source-successor-v16.json'
PQ_V16_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V16.json'
PQ_V16_CHECK = 'scripts/ci/check_pq_current_source_successor_v16.py'
PQ_V16_TEST = 'scripts/ci/test_pq_current_source_successor_v16.py'
PQ_V16_PATHS = (PQ_V16_SUCCESSOR, PQ_V16_REVIEW, PQ_V16_CHECK, PQ_V16_TEST)
PQ_V16_PREVIOUS = {'commit': '1abac952215f75b797f7310232481ec464a22efd', 'tree': 'e5bac255d18d84ad606664ec903ff6673ceb455b', 'manifest_blob': '6800cea87f840c61c5f055c9ff756adb4029dc6b', 'manifest_sha256': '94cad8b2201ade57c96bb28bdbdc84221568b2636de35fadec22e7dddeaf1cb8', 'review_blob': '796dfd5cc1e1ce2cc6803f25e295b8be22458217', 'review_sha256': '0214271d318a33a6b7a0cbef4623d9cc77becc67f2fa31b3a57c3fdd96a5c3ce', 'current_delta_sha256': 'fea6fa2742d8735208f8b0a61cc1ce854198164b33523806566dc64feb6baadc', 'exact_entry_count': 669}
PQ_V16_ENTRY_COUNT = 675
PQ_V16_DELTA_PATHS = frozenset(['docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'docs/development/specs/pon/NATIVE_HEAD_NEXT_USE_PAIR_V1.md', 'scripts/ci/check_pq_current_source_successor_v16.py', 'scripts/ci/project_boundary.py', 'scripts/ci/run_cell_learning_business_readback.py', 'scripts/ci/test_cell_learning_business_collector_roster.py', 'scripts/ci/test_pq_current_source_successor_v16.py', 'scripts/ci/test_project_boundary.py', 'scripts/dev_native_head_next_use_pair.py', 'scripts/test_dev_native_head_next_use_pair.py', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'])
PQ_V16_EXACT_SOURCE_BLOBS = {'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md': '7292ee082b09470ff666829fab316efe6796c813', 'docs/development/specs/pon/NATIVE_HEAD_NEXT_USE_PAIR_V1.md': 'fdca7805139a4e965262bb3c538dcec32dbb6721', 'scripts/ci/run_cell_learning_business_readback.py': '6a602e62b3e6542555b4e1d6b2d7c1c3818312f3', 'scripts/ci/test_cell_learning_business_collector_roster.py': '70cf1a24bc8eb2b5a158cf92a6348841d6a0a72f', 'scripts/dev_native_head_next_use_pair.py': '6306ee432bbf56d1bb4f25b42c9893c93260b372', 'scripts/test_dev_native_head_next_use_pair.py': '70839353738093e4dd8d4f0274b6a601a164041d', 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': '70ae05df3ff7613752f502b876cd87bfe1ef59df'}

PQ_V17_SUCCESSOR = 'config/pon/pq-current-source-successor-v17.json'
PQ_V17_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V17.json'
PQ_V17_CHECK = 'scripts/ci/check_pq_current_source_successor_v17.py'
PQ_V17_TEST = 'scripts/ci/test_pq_current_source_successor_v17.py'
PQ_V17_PATHS = (PQ_V17_SUCCESSOR, PQ_V17_REVIEW, PQ_V17_CHECK, PQ_V17_TEST)
PQ_V17_PREVIOUS = {"commit":"9453465cff62b0c150a0738eb2ecef1d688e94ef","tree":"e2b9c44177fe74b939743024221a9ec8add56006","manifest_blob":"e5514d477378a05f54d900ee81149359f7d644dc","manifest_sha256":"31a16396ede2617a548e0a1213174425ca1262c623f65db0079d5ae264434b5c","review_blob":"cc4efd310ecfeb188dee326a385f8e8f5d4a5db7","review_sha256":"f091965920b0621819965841bb7a0ab8b1afc35cdbf756edb3a4055e7d2301de","current_delta_sha256":"9970c1bb7756f58638a3a3e76ecb9837a10c31abdb98304caeba1c14c50b3c43","exact_entry_count":675}
PQ_V17_ENTRY_COUNT = 677
PQ_V17_DELTA_PATHS = frozenset(["docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md","scripts/ci/check_pq_current_source_successor_v17.py","scripts/ci/project_boundary.py","scripts/ci/test_pq_current_source_successor_v17.py","scripts/ci/test_project_boundary.py","scripts/ci/test_w1_factorial_native_gate.py","scripts/ci/w1_native_controls.py","scripts/ci/w1_native_rosters_v1.json","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"])
PQ_V17_EXACT_SOURCE_BLOBS = {"scripts/ci/test_w1_factorial_native_gate.py":"2979753bb105c9fc5be7b5fbc371caea1a61a4ca","scripts/ci/w1_native_controls.py":"92e80824d4eb8c75f10f54ab7b4fe8000cdf24c6","scripts/ci/w1_native_rosters_v1.json":"082a9e844303f151effacb5223283123326799d4","docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md":"b2965aaa5677ecddd517c1dda159b25e416c659c","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs":"4c9743816268812dfbb628d3d13aef5492c08567"}

PQ_V18_SUCCESSOR = 'config/pon/pq-current-source-successor-v18.json'
PQ_V18_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V18.json'
PQ_V18_CHECK = 'scripts/ci/check_pq_current_source_successor_v18.py'
PQ_V18_TEST = 'scripts/ci/test_pq_current_source_successor_v18.py'
PQ_V18_PATHS = (PQ_V18_SUCCESSOR, PQ_V18_REVIEW, PQ_V18_CHECK, PQ_V18_TEST)
PQ_V18_PREVIOUS = {"commit":"dff42661ea5b12c2e3dc17c5418c1f2bec6e9e3e","tree":"63a4fdcb27692142e78d9191adc506c23bcecdf8","manifest_blob":"da97a394a33ad79452fa47e41bfb0488753b4b2f","manifest_sha256":"fe57a56c418cf79a5fd3f2b89751204410a58a25716deda0a561ebe46ce55436","review_blob":"b96fc99efe02f2ef76e350432ee59d2b7c123032","review_sha256":"eb45471ecc15980cc4c162412bb8573bb56f04b5c5d7913d1800eef8b9105929","current_delta_sha256":"4099580c23979d3ea6f3749ab8e672da59cc9ae8a2ef9fd040494d90069ab204","exact_entry_count":677}
PQ_V18_ENTRY_COUNT = 683
PQ_V18_DELTA_PATHS = frozenset([".github/workflows/pon-confirmation-process-cost-diagnostic.yml","docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md","docs/development/specs/pon/CONFIRMATION_PROCESS_COST_DIAGNOSTIC_V1.md","scripts/ci/check_pq_current_source_successor_v18.py","scripts/ci/project_boundary.py","scripts/ci/run_from_zero_host.py","scripts/ci/test_from_zero_host_ci.py","scripts/ci/test_pq_current_source_successor_v18.py","scripts/ci/test_project_boundary.py","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"])
PQ_V18_EXACT_SOURCE_BLOBS = {"scripts/ci/run_from_zero_host.py":"ffc5b047889f4e425bc6422ed7a665b6f27538b3","scripts/ci/test_from_zero_host_ci.py":"b65dc8d135a97f5b7ff16cd63ba2f9e69a7f5c6d",".github/workflows/pon-confirmation-process-cost-diagnostic.yml":"58a43434cbd743bba9d4ff52555619508ccc1f88","docs/development/specs/pon/CONFIRMATION_PROCESS_COST_DIAGNOSTIC_V1.md":"78bab3c54046e8d0249ac3eda161876d341c7eef","docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md":"185345079602332d112ef707822be467e1a9b595","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs":"209020b442d22d1b15542a71430138cfb51174ed"}

PQ_V19_SUCCESSOR = 'config/pon/pq-current-source-successor-v19.json'
PQ_V19_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V19.json'
PQ_V19_CHECK = 'scripts/ci/check_pq_current_source_successor_v19.py'
PQ_V19_TEST = 'scripts/ci/test_pq_current_source_successor_v19.py'
PQ_V19_PATHS = (PQ_V19_SUCCESSOR, PQ_V19_REVIEW, PQ_V19_CHECK, PQ_V19_TEST)
PQ_V19_PREVIOUS = {"commit":"277feaf7e65620ce7a9f57bc1177176681fd96d7","tree":"22e3a3dc8db59ee06caea7d2d8db647854a2a265","manifest_blob":"284a1c3341cbb5ffcdf619110df28f6a3e003b0a","manifest_sha256":"d8ef0913ac11dfe4060062cefe79c159ca6edb1e27467352ce2c43db9fce10f2","review_blob":"d89fd2c15e9ddc7a0d4a422787bad7bd4f60d43c","review_sha256":"136c8a15a71b7fcf089241cf9659bad651900a421c081e01c955769b15f4a18c","current_delta_sha256":"ee9d8ed81060b21705d64424522fa6f9996bbb880538c4d9a6e03f6d7d7e120a","exact_entry_count":683}
PQ_V19_ENTRY_COUNT = 685
PQ_V19_DELTA_PATHS = frozenset([".github/workflows/pon-confirmation-process-cost-diagnostic.yml","docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md","scripts/ci/check_pq_current_source_successor_v19.py","scripts/ci/project_boundary.py","scripts/ci/test_from_zero_host_ci.py","scripts/ci/test_pq_current_source_successor_v19.py","scripts/ci/test_project_boundary.py","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"])
PQ_V19_EXACT_SOURCE_BLOBS = {".github/workflows/pon-confirmation-process-cost-diagnostic.yml":"c5fc2a7ce08f79c6633c212c295a8405676c9cce","scripts/ci/test_from_zero_host_ci.py":"69ca98e21afb1704f0ead04b8e0fdc6fd07fb4f3","docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md":"17cdb93746972d6d5d5c95a6bf8ef64dffcd5ee9","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs":"e01903b4522cb183194a8b61561b1f8d6e0e0473"}

PQ_V20_SUCCESSOR = 'config/pon/pq-current-source-successor-v20.json'
PQ_V20_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V20.json'
PQ_V20_CHECK = 'scripts/ci/check_pq_current_source_successor_v20.py'
PQ_V20_TEST = 'scripts/ci/test_pq_current_source_successor_v20.py'
PQ_V20_PATHS = (PQ_V20_SUCCESSOR, PQ_V20_REVIEW, PQ_V20_CHECK, PQ_V20_TEST)
PQ_V20_PREVIOUS = {"commit":"9ba0a3103fa9459869c774d0821e5491d46ab20d","tree":"5fb615f6b6ae78308bea843fc8f8318c76342fd9","manifest_blob":"f458c5dff0fd5e09dcf1f241d34f2bdea7c46c04","manifest_sha256":"0b7874a89de2ba9be2779657083f9f5d35da02814b1f622d5c01bb4b4f248373","review_blob":"dbc5fbf8da14c770586fb631603faa6d13f0fad6","review_sha256":"8e7e606e2b7465d35555f20adf0662226db514af1c5c970b0239ec7fe6753044","current_delta_sha256":"d48c5013bb18872891631e5862443a6eb85451a94281e585d3f592a33b4ca16b","exact_entry_count":685}
PQ_V20_SOURCE_BASE_BRIDGE = {"previous_commit":"9ba0a3103fa9459869c774d0821e5491d46ab20d","previous_tree":"5fb615f6b6ae78308bea843fc8f8318c76342fd9","commit":"b5a8c4b0008c5edbda7e9388089b24716eccae2d","tree":"f4f4d12b13faa9698953b95c698399f69a49e226","parent":"9ba0a3103fa9459869c774d0821e5491d46ab20d","added_paths":{"docs/development/evidence/native_confirmation_c19_readback_20261228/README.zh-CN.md":{"mode":"100644","blob":"ad360e5478d41f043618f078d81178642946fe92"},"docs/development/evidence/native_confirmation_c19_readback_20261228/SOURCE_MANIFEST.json":{"mode":"100644","blob":"0eb43f5767bf44aa19dfd68db8e852cc7698c585"},"docs/development/evidence/native_confirmation_c19_readback_20261228/functional_readback.json":{"mode":"100644","blob":"93191f62c825d39c3a08b53add4130d44c52888f"},"docs/development/evidence/native_confirmation_c19_readback_20261228/process_cost_readback.json":{"mode":"100644","blob":"b825cbf8a47e8c535fa2067f7dc79a5b5471d62c"}}}
PQ_V20_ENTRY_COUNT = 703
PQ_V20_DELTA_PATHS = frozenset(["docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md","docs/development/specs/pon/CELL_RECOVERY_AND_PFT_RECEIPT_V1.md","docs/development/specs/pon/NODE_LOCAL_CELL_ADOPTION_V1.md","scripts/ci/check_pq_current_source_successor_v20.py","scripts/ci/project_boundary.py","scripts/ci/test_pq_current_source_successor_v20.py","scripts/ci/test_project_boundary.py","scripts/dev_tca1_recovery_state_model.py","trillionnium/crates/trnm-data-availability/src/bin/trnm-cell-adoption.rs","trillionnium/crates/trnm-data-availability/src/cell.rs","trillionnium/crates/trnm-data-availability/src/cell/adoption.rs","trillionnium/crates/trnm-data-availability/src/cell/adoption/store.rs","trillionnium/crates/trnm-data-availability/src/cell/adoption/tests.rs","trillionnium/crates/trnm-data-availability/src/cell/adoption/tests/process_crash.rs","trillionnium/crates/trnm-data-availability/src/cell/adoption/tests/receipt_query.rs","trillionnium/crates/trnm-data-availability/tests/cell_adoption_cli.rs","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs","trillionnium/crates/trnm-pon-node/src/lib.rs","trillionnium/crates/trnm-pon-node/src/pft_consumption_binding_v1.rs","trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests.rs","trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/consumption.rs","trillionnium/crates/trnm-service-settlement/src/engine.rs","trillionnium/crates/trnm-service-settlement/src/engine/receipt_builder.rs","trillionnium/crates/trnm-service-settlement/src/store.rs","trillionnium/crates/trnm-service-settlement/src/store/receipt_builder.rs"])
PQ_V20_ADDED_SOURCE_PATHS = frozenset(["docs/development/specs/pon/CELL_RECOVERY_AND_PFT_RECEIPT_V1.md","docs/development/specs/pon/NODE_LOCAL_CELL_ADOPTION_V1.md","scripts/ci/check_pq_current_source_successor_v20.py","scripts/ci/test_pq_current_source_successor_v20.py","scripts/dev_tca1_recovery_state_model.py","trillionnium/crates/trnm-data-availability/src/bin/trnm-cell-adoption.rs","trillionnium/crates/trnm-data-availability/src/cell/adoption.rs","trillionnium/crates/trnm-data-availability/src/cell/adoption/store.rs","trillionnium/crates/trnm-data-availability/src/cell/adoption/tests.rs","trillionnium/crates/trnm-data-availability/src/cell/adoption/tests/process_crash.rs","trillionnium/crates/trnm-data-availability/src/cell/adoption/tests/receipt_query.rs","trillionnium/crates/trnm-data-availability/tests/cell_adoption_cli.rs","trillionnium/crates/trnm-pon-node/src/pft_consumption_binding_v1.rs","trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/consumption.rs","trillionnium/crates/trnm-service-settlement/src/engine.rs","trillionnium/crates/trnm-service-settlement/src/engine/receipt_builder.rs","trillionnium/crates/trnm-service-settlement/src/store.rs","trillionnium/crates/trnm-service-settlement/src/store/receipt_builder.rs"])
PQ_V20_CYCLIC_SOURCE_PATHS = frozenset(["scripts/ci/check_pq_current_source_successor_v20.py","scripts/ci/test_pq_current_source_successor_v20.py","scripts/ci/project_boundary.py","scripts/ci/test_project_boundary.py"])
PQ_V20_EXACT_SOURCE_BLOBS = {"docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md":"a6c5d663430834b74d2dfbaf3a6f4c246e13cadb","docs/development/specs/pon/CELL_RECOVERY_AND_PFT_RECEIPT_V1.md":"6a0ceef66fa6d85a18218e22b44dc4e06c8b2699","docs/development/specs/pon/NODE_LOCAL_CELL_ADOPTION_V1.md":"0d4db0c56047b0a794cb3ffbfc8aa79f8c8018d8","scripts/dev_tca1_recovery_state_model.py":"575f762b6cce73ae944160fb1cea1efbfc9ed904","trillionnium/crates/trnm-data-availability/src/bin/trnm-cell-adoption.rs":"d4f13d68868481a221876f144c13b6e0b0b1d35a","trillionnium/crates/trnm-data-availability/src/cell.rs":"2fda8404b20944f5cba88b1515b13b5667041593","trillionnium/crates/trnm-data-availability/src/cell/adoption.rs":"381ea1b2677acb94e0441c0e5d0b11439604a011","trillionnium/crates/trnm-data-availability/src/cell/adoption/store.rs":"8065817183d5462abb43432b265f3e93ca56a09a","trillionnium/crates/trnm-data-availability/src/cell/adoption/tests.rs":"3fa06455efefc691e57d75795d81b9410584be73","trillionnium/crates/trnm-data-availability/src/cell/adoption/tests/process_crash.rs":"4703712c55d69207d338dd869c4c8c2df960c1e6","trillionnium/crates/trnm-data-availability/src/cell/adoption/tests/receipt_query.rs":"55e9cb06b3312506222ca3b023100b9a8fa10143","trillionnium/crates/trnm-data-availability/tests/cell_adoption_cli.rs":"7a47ec571b42d471ca85c5af96000774838ec4d4","trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs":"9efee2e733f1f3997d579758dbab462be34dd313","trillionnium/crates/trnm-pon-node/src/lib.rs":"bc2ba76a6bf8ec98d645ed2fb8e59c4a2efbc3ba","trillionnium/crates/trnm-pon-node/src/pft_consumption_binding_v1.rs":"e95ce2736006e72e638ee14b7f6298d0149777fd","trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests.rs":"12ab43f6ba4115a4835ac6dae7210a53c398b458","trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/consumption.rs":"d88bab01fd491494ad9423a2b15476dbd162978e","trillionnium/crates/trnm-service-settlement/src/engine.rs":"289339f9057b0ee3ce4a30757109d98c03aa534f","trillionnium/crates/trnm-service-settlement/src/engine/receipt_builder.rs":"6c515d2fc9a14ff3b79c33c37135f2bc755a4d21","trillionnium/crates/trnm-service-settlement/src/store.rs":"6799853521e9a6c941a7c86c868fbc4daeec3099","trillionnium/crates/trnm-service-settlement/src/store/receipt_builder.rs":"dc790577d330d3da167d6c2ca8c9e37e5345820d"}


PQ_V21_SUCCESSOR = 'config/pon/pq-current-source-successor-v21.json'
PQ_V21_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V21.json'
PQ_V21_CHECK = 'scripts/ci/check_pq_current_source_successor_v21.py'
PQ_V21_TEST = 'scripts/ci/test_pq_current_source_successor_v21.py'
PQ_V21_PATHS = (PQ_V21_SUCCESSOR, PQ_V21_REVIEW, PQ_V21_CHECK, PQ_V21_TEST)
PQ_V21_PREVIOUS = {
    "commit": "121e975a631f57f26fae733a11f3610d17c2e389",
    "current_delta_sha256": "97ccfedb94380b0eb0cf1d8500f872c1e6acd68b57137cf62cd7076d0a1a7430",
    "exact_entry_count": 703,
    "manifest_blob": "94ea9f863489ed5c9bec211c1457558c31c41814",
    "manifest_sha256": "2c8d1dd389f5066892a2c27864bce8c31fb098b3fac8f85c6d994552b1e10864",
    "review_blob": "126ea972e08d7e47507640c585fbc06f7eadd15f",
    "review_sha256": "ce32e0adcf3aaefa6711d18d731a91a5fc99b0c2105a6e7fb63ec5a96be838dd",
    "tree": "3f196096a5bf04d30ac13dcc3df71f47f27e397d"
}
PQ_V21_ENTRY_COUNT = 726
PQ_V21_DELTA_PATHS = frozenset([
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
    "docs/development/specs/pon/CELL_ADOPTION_EXTERNAL_FLOOR_V1.md",
    "scripts/ci/check_pq_current_source_successor_v21.py",
    "scripts/ci/project_boundary.py",
    "scripts/ci/test_pq_current_source_successor_v21.py",
    "scripts/ci/test_project_boundary.py",
    "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-checkpoint-store/Cargo.toml",
    "trillionnium/crates/trnm-checkpoint-store/README.md",
    "trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs",
    "trillionnium/crates/trnm-checkpoint-store/src/cell_adoption_floor_v1.rs",
    "trillionnium/crates/trnm-checkpoint-store/src/cell_adoption_floor_v1/pin_file.rs",
    "trillionnium/crates/trnm-checkpoint-store/src/cell_adoption_floor_v1/tests.rs",
    "trillionnium/crates/trnm-checkpoint-store/src/engine_profile_v1.rs",
    "trillionnium/crates/trnm-checkpoint-store/src/lib.rs",
    "trillionnium/crates/trnm-checkpoint-store/src/live_journal_v2.rs",
    "trillionnium/crates/trnm-checkpoint-types/src/cell_adoption_floor_v1.rs",
    "trillionnium/crates/trnm-checkpoint-types/src/lib.rs",
    "trillionnium/crates/trnm-pon-node/Cargo.toml",
    "trillionnium/crates/trnm-pon-node/examples/pft_historical_selected_readout.rs",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs",
    "trillionnium/crates/trnm-pon-node/src/cell_adoption_floor_v1.rs",
    "trillionnium/crates/trnm-pon-node/src/lib.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/consumption.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/external_floor.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/external_floor/two_host_v1.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1/task_execution.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_selected_readout_v1.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests.rs"
])
PQ_V21_ADDED_SOURCE_PATHS = frozenset([
    "docs/development/specs/pon/CELL_ADOPTION_EXTERNAL_FLOOR_V1.md",
    "scripts/ci/check_pq_current_source_successor_v21.py",
    "scripts/ci/test_pq_current_source_successor_v21.py",
    "trillionnium/crates/trnm-checkpoint-store/Cargo.toml",
    "trillionnium/crates/trnm-checkpoint-store/README.md",
    "trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs",
    "trillionnium/crates/trnm-checkpoint-store/src/cell_adoption_floor_v1.rs",
    "trillionnium/crates/trnm-checkpoint-store/src/cell_adoption_floor_v1/pin_file.rs",
    "trillionnium/crates/trnm-checkpoint-store/src/cell_adoption_floor_v1/tests.rs",
    "trillionnium/crates/trnm-checkpoint-store/src/engine_profile_v1.rs",
    "trillionnium/crates/trnm-checkpoint-store/src/lib.rs",
    "trillionnium/crates/trnm-checkpoint-store/src/live_journal_v2.rs",
    "trillionnium/crates/trnm-checkpoint-types/src/cell_adoption_floor_v1.rs",
    "trillionnium/crates/trnm-checkpoint-types/src/lib.rs",
    "trillionnium/crates/trnm-pon-node/Cargo.toml",
    "trillionnium/crates/trnm-pon-node/examples/pft_historical_selected_readout.rs",
    "trillionnium/crates/trnm-pon-node/src/cell_adoption_floor_v1.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/external_floor.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/external_floor/two_host_v1.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1/task_execution.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_selected_readout_v1.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests.rs"
])
PQ_V21_CYCLIC_SOURCE_PATHS = frozenset([
    "scripts/ci/check_pq_current_source_successor_v21.py",
    "scripts/ci/project_boundary.py",
    "scripts/ci/test_pq_current_source_successor_v21.py",
    "scripts/ci/test_project_boundary.py"
])
PQ_V21_EXACT_SOURCE_BLOBS = {
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md": "0fde0ff99f332ce5772cb678d8d0c9ad956545b5",
    "docs/development/specs/pon/CELL_ADOPTION_EXTERNAL_FLOOR_V1.md": "1519b42c984e67698788f097b7e8c82137339aa3",
    "trillionnium/Cargo.lock": "5b381844124da0d4b4337a30bc7113606488860a",
    "trillionnium/crates/trnm-checkpoint-store/Cargo.toml": "8c86526db69ff8c432aa376ab2bad47e1b396f75",
    "trillionnium/crates/trnm-checkpoint-store/README.md": "498ea0f0a802793c7820cd63af493ce54b7461d0",
    "trillionnium/crates/trnm-checkpoint-store/src/bin/trnm-cell-adoption-floor-v1.rs": "b03cb0ef0b37790e261a202f572dea978fccb691",
    "trillionnium/crates/trnm-checkpoint-store/src/cell_adoption_floor_v1.rs": "6e13f1e340bf42ee218f4f14d703b729d6450b14",
    "trillionnium/crates/trnm-checkpoint-store/src/cell_adoption_floor_v1/pin_file.rs": "b1fb3b0a5dfd0bfdf8d5b0f8bfaa805a72231731",
    "trillionnium/crates/trnm-checkpoint-store/src/cell_adoption_floor_v1/tests.rs": "e16faf5762f14d4d2699a70adb409fbaa1023095",
    "trillionnium/crates/trnm-checkpoint-store/src/engine_profile_v1.rs": "61b898c9d7dc5d0044702cbbb23fcd9af026b5fa",
    "trillionnium/crates/trnm-checkpoint-store/src/lib.rs": "ab59bae27be3252d6acea87fbc96db7c2a9f7795",
    "trillionnium/crates/trnm-checkpoint-store/src/live_journal_v2.rs": "c0a74bdce9307e91eb78ade675bcf20b26760199",
    "trillionnium/crates/trnm-checkpoint-types/src/cell_adoption_floor_v1.rs": "a61597f9dd08c5459f9f7803c427e41be0cf1abf",
    "trillionnium/crates/trnm-checkpoint-types/src/lib.rs": "d575fd911763535d457b3fcc037a24b0988dd933",
    "trillionnium/crates/trnm-pon-node/Cargo.toml": "4e6f65b7bc9a89c12a9b976dfbe8ed7c677b333e",
    "trillionnium/crates/trnm-pon-node/examples/pft_historical_selected_readout.rs": "a68d8a284d8e8f046bc2e10dc03db56d126cf8b1",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs": "66d2893e228d6345f6334f9b0de0b066ac366d5c",
    "trillionnium/crates/trnm-pon-node/src/cell_adoption_floor_v1.rs": "7102776aa8f9841536098be24741c3ac3f91c834",
    "trillionnium/crates/trnm-pon-node/src/lib.rs": "b36ce095208dd0f16eff02542dfd900aaba6741e",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests.rs": "e11acbfbd9ddfb18eca7a6efda16282757a1e519",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/consumption.rs": "553592c2af839e000001e89a67649819d655181c",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/external_floor.rs": "cd4f371921623ec13dd4342c44e33b0861e1af34",
    "trillionnium/crates/trnm-pon-node/src/pft_fresh_current_tests/external_floor/two_host_v1.rs": "9dd762eaf5d81c81876c575b2affb769c631e696",
    "trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1.rs": "1dfa035bc2d245657c8ff5cd460a022c95e30424",
    "trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1/task_execution.rs": "157db0aa9d5130990d4515cdb8346fe2ed2c397f",
    "trillionnium/crates/trnm-pon-node/src/pft_selected_readout_v1.rs": "c4f6c89a7cb8112da9e18c96b2cc62af404fd757",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation.rs": "cd69c584fba5d61dcbd4e77f07b294531ab9bc97",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs": "564fb9b5ee5ba4de909e0011b42ef1cb31c337e4",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests.rs": "27ce91a6eab80974c528a51c1ea10a5cfb78cede"
}

PQ_V22_SUCCESSOR = 'config/pon/pq-current-source-successor-v22.json'
PQ_V22_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V22.json'
PQ_V22_CHECK = 'scripts/ci/check_pq_current_source_successor_v22.py'
PQ_V22_TEST = 'scripts/ci/test_pq_current_source_successor_v22.py'
PQ_V22_PATHS = (PQ_V22_SUCCESSOR, PQ_V22_REVIEW, PQ_V22_CHECK, PQ_V22_TEST)
PQ_V22_PREVIOUS = {
    "commit": "7bcb488fbf7971a3d8571ea2fa5987e30a42ca23",
    "current_delta_sha256": "2b263b835323cc279239dcd44b81f2ab4c3863b2021451c5b9eba4bae2d1aa53",
    "exact_entry_count": 726,
    "manifest_blob": "9f8029cbb9dcaebd59db8c783f78f7434520640c",
    "manifest_sha256": "0d430aa3af8bd131404490ac60ec4bc842db10a90bbae6d27e6dbc31ffdaa67c",
    "review_blob": "d048d5f964523984a0ee3901755c2938061e0d70",
    "review_sha256": "18f62296370b6cff0e31135e4281dc9d546e175b9f474c692e3714aed968bffd",
    "tree": "1bd48aee8f0a18eb23fa367017a46d92f212c3a6"
}
PQ_V22_ENTRY_COUNT = 730
PQ_V22_DELTA_PATHS = frozenset([
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
    "scripts/ci/check_pq_current_source_successor_v22.py",
    "scripts/ci/project_boundary.py",
    "scripts/ci/test_pq_current_source_successor_v22.py",
    "scripts/ci/test_project_boundary.py",
    "trillionnium/crates/trnm-data-availability/src/cell/version/network/tests.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/version/network/tests/process.rs",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"
])
PQ_V22_ADDED_SOURCE_PATHS = frozenset([
    "scripts/ci/check_pq_current_source_successor_v22.py",
    "scripts/ci/test_pq_current_source_successor_v22.py",
    "trillionnium/crates/trnm-data-availability/src/cell/version/network/tests.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/version/network/tests/process.rs"
])
PQ_V22_CYCLIC_SOURCE_PATHS = frozenset([
    "scripts/ci/check_pq_current_source_successor_v22.py",
    "scripts/ci/project_boundary.py",
    "scripts/ci/test_pq_current_source_successor_v22.py",
    "scripts/ci/test_project_boundary.py"
])
PQ_V22_EXACT_SOURCE_BLOBS = {
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md": "c997decbff1ebf95db5fab9718421417854af63f",
    "trillionnium/crates/trnm-data-availability/src/cell/version/network/tests.rs": "5d1eb7778f1213ce8414f0cf19b2dbbefa2968eb",
    "trillionnium/crates/trnm-data-availability/src/cell/version/network/tests/process.rs": "cbef1d75d79fabaa9d683d3b84d28011e62644ed",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs": "c5c0c1799fe83a48129e3099393b6143fe9af188"
}


PQ_V23_SUCCESSOR = 'config/pon/pq-current-source-successor-v23.json'
PQ_V23_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V23.json'
PQ_V23_CHECK = 'scripts/ci/check_pq_current_source_successor_v23.py'
PQ_V23_TEST = 'scripts/ci/test_pq_current_source_successor_v23.py'
PQ_V23_PATHS = (PQ_V23_SUCCESSOR, PQ_V23_REVIEW, PQ_V23_CHECK, PQ_V23_TEST)
PQ_V23_PREVIOUS = {
    "commit": "0073ecd7a54b91f8135fdf4f25be1e5a9dcd134a",
    "current_delta_sha256": "f351c6dc44602d7d50c47e5c56c4023f080898e5f8ffdd502375d67fd34f0d99",
    "exact_entry_count": 730,
    "manifest_blob": "ab67384e98274f2522686d24d9434665fbe7547b",
    "manifest_sha256": "3a3907827802f56774686c23780dc56ef5c0e105bec7c7b352f56248c9ed9bb0",
    "review_blob": "f67551df0ebdd4974b4ae09acc068f889da369ac",
    "review_sha256": "788bc59c78ddecd54b3d98ca77ca49e1c1f7d6b06843c491f62cb2667ccf8943",
    "tree": "73af5f311bcfad541d5ebfdf6692d1b09da155bb"
}
PQ_V23_ENTRY_COUNT = 738
PQ_V23_DELTA_PATHS = frozenset([
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
    "docs/development/specs/pon/NATIVE_PFT_TASK_RESULT_HISTORY_V1.md",
    "scripts/ci/check_pq_current_source_successor_v23.py",
    "scripts/ci/project_boundary.py",
    "scripts/ci/test_pq_current_source_successor_v23.py",
    "scripts/ci/test_project_boundary.py",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1.rs",
    "trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1/task_history.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history/decode.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/result_history.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/result_history/process.rs"
])
PQ_V23_ADDED_SOURCE_PATHS = frozenset([
    "docs/development/specs/pon/NATIVE_PFT_TASK_RESULT_HISTORY_V1.md",
    "scripts/ci/check_pq_current_source_successor_v23.py",
    "scripts/ci/test_pq_current_source_successor_v23.py",
    "trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1/task_history.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history/decode.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/result_history.rs",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/result_history/process.rs"
])
PQ_V23_CYCLIC_SOURCE_PATHS = frozenset([
    "scripts/ci/check_pq_current_source_successor_v23.py",
    "scripts/ci/project_boundary.py",
    "scripts/ci/test_pq_current_source_successor_v23.py",
    "scripts/ci/test_project_boundary.py"
])
PQ_V23_EXACT_SOURCE_BLOBS = {
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md": "486dfe55b5744131eb78a5005ce539673f4b5b55",
    "docs/development/specs/pon/NATIVE_PFT_TASK_RESULT_HISTORY_V1.md": "753ec4b198516b95c74a3f2420f87425655f8cc8",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs": "911d63e18e103f7d747aa65098d089d5351b62d9",
    "trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1.rs": "93f41ce669ac370af4eb4cb0137773c2eb020d37",
    "trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1/task_history.rs": "ff7067e8ceb54fb43404df264c2b951d7ce45085",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2.rs": "5d9b441cf995ae5fb2eff9893b028346cb048eea",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs": "6e8b12b9096281edfac625e1341b5e13376d5c58",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history.rs": "a287638b1e826416ca884756ed6653636294ab29",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history/decode.rs": "c0f0e085b381d94ad5541a30db99d61643c66386",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests.rs": "f0552ebce7f8f839eb5cc8cd5c774ac9e04b5044",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/result_history.rs": "96455d300d3f4654abe90578e1b5c7f5087ea537",
    "trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/result_history/process.rs": "aecd1ecc1706e06aace5c2bb95900298d325752d"
}


PQ_V24_SUCCESSOR = 'config/pon/pq-current-source-successor-v24.json'
PQ_V24_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V24.json'
PQ_V24_CHECK = 'scripts/ci/check_pq_current_source_successor_v24.py'
PQ_V24_TEST = 'scripts/ci/test_pq_current_source_successor_v24.py'
PQ_V24_PATHS = (PQ_V24_SUCCESSOR, PQ_V24_REVIEW, PQ_V24_CHECK, PQ_V24_TEST)
PQ_V24_PREVIOUS = {
    "commit": "115d6d21ed4e047a4558652e279da16e9a588ed6",
    "current_delta_sha256": "44ffa246ab46eaeb4e9a6acc49c4f935b3e243019618ac5a964f2c84cd99342f",
    "exact_entry_count": 738,
    "manifest_blob": "14099b38ca42c1a4cb014cdd60f08f265b2aa94d",
    "manifest_sha256": "ff2b8f6bfc66438343da5a06586cc25e23e43d6933c0dba0aeea018699702e88",
    "review_blob": "1dd93e2d25240368d904d94cf1f5965b39b80b1e",
    "review_sha256": "893be5fb42f840e84387893f1a0c16376b2bea5869beec719de7ac65149052b9",
    "tree": "428428cee477ff2c22a969f072827a90a547d16a"
}
PQ_V24_ENTRY_COUNT = 751
PQ_V24_DELTA_PATHS = frozenset([
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
    "docs/development/specs/pon/COMPLETE_DELIVERY_SERVICE_BOUND_V1.md",
    "docs/development/specs/pon/STRATIFIED_NET_USEFULNESS_V3.md",
    "scripts/check_complete_delivery_budget.py",
    "scripts/ci/check_pq_current_source_successor_v24.py",
    "scripts/ci/project_boundary.py",
    "scripts/ci/test_pq_current_source_successor_v24.py",
    "scripts/ci/test_project_boundary.py",
    "scripts/complete_delivery_budget.py",
    "scripts/dev_clustered_usefulness.py",
    "scripts/diagnose_retained_smollm_scores.py",
    "scripts/test_dev_clustered_usefulness_v3.py",
    "scripts/test_diagnose_retained_smollm_scores.py",
    "trillionnium/crates/trnm-data-availability/src/cell/retention.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/retention/payload_read.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/retention/payload_read/tests.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/retention/tests.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/retention/tests/layout_cost.rs",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"
])
# First successor-review coverage is distinct from newly created Git files.
PQ_V24_ADDED_SOURCE_PATHS = frozenset([
    "docs/development/specs/pon/COMPLETE_DELIVERY_SERVICE_BOUND_V1.md",
    "docs/development/specs/pon/STRATIFIED_NET_USEFULNESS_V3.md",
    "scripts/check_complete_delivery_budget.py",
    "scripts/ci/check_pq_current_source_successor_v24.py",
    "scripts/ci/test_pq_current_source_successor_v24.py",
    "scripts/complete_delivery_budget.py",
    "scripts/diagnose_retained_smollm_scores.py",
    "scripts/test_dev_clustered_usefulness_v3.py",
    "scripts/test_diagnose_retained_smollm_scores.py",
    "trillionnium/crates/trnm-data-availability/src/cell/retention.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/retention/payload_read.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/retention/payload_read/tests.rs",
    "trillionnium/crates/trnm-data-availability/src/cell/retention/tests/layout_cost.rs"
])
PQ_V24_CYCLIC_SOURCE_PATHS = frozenset([
    "scripts/ci/check_pq_current_source_successor_v24.py",
    "scripts/ci/project_boundary.py",
    "scripts/ci/test_pq_current_source_successor_v24.py",
    "scripts/ci/test_project_boundary.py"
])
PQ_V24_EXACT_SOURCE_BLOBS = {
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md": "dd909f4ee675b3263fbcef0846b430a3993561a8",
    "docs/development/specs/pon/COMPLETE_DELIVERY_SERVICE_BOUND_V1.md": "53e78cf806b007ee18974c6481dc31d461ec2e06",
    "docs/development/specs/pon/STRATIFIED_NET_USEFULNESS_V3.md": "994e839e8c61bf6bee0697546e0e647e3de1260e",
    "scripts/check_complete_delivery_budget.py": "3c8dcd1c2320f73a7601d5777e12cfb66b87990a",
    "scripts/complete_delivery_budget.py": "6a0281baccfd3f5a09c803cea14e4b25fc5de57c",
    "scripts/dev_clustered_usefulness.py": "f99a70282be84cef0d3d4c52c4ed4200d7bf5d1e",
    "scripts/diagnose_retained_smollm_scores.py": "f2d1845a4d170a1e0b2de5a0c5434c7df4c198e9",
    "scripts/test_dev_clustered_usefulness_v3.py": "d4540f6517d84b31f3f0fe7f3a9e96bceb83e4d4",
    "scripts/test_diagnose_retained_smollm_scores.py": "720555045995b5d81a2f354832a4eb98346c8d61",
    "trillionnium/crates/trnm-data-availability/src/cell/retention.rs": "23bcc8004e05dd08b33a98bf29c98ec1579948e6",
    "trillionnium/crates/trnm-data-availability/src/cell/retention/payload_read.rs": "8f39022b6d584005a242b96ea34e7bd4672b300f",
    "trillionnium/crates/trnm-data-availability/src/cell/retention/payload_read/tests.rs": "54cd9209ad6b8a37466b41d47b8414b0f398d90e",
    "trillionnium/crates/trnm-data-availability/src/cell/retention/tests.rs": "c474855665c8a663980e8f3f0f16f67e3953dad6",
    "trillionnium/crates/trnm-data-availability/src/cell/retention/tests/layout_cost.rs": "07c10493c6c444eec59af43090d70de358935924",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs": "9d91924f0010a3ded2e04eba5cbda4f8189ff8b0"
}


PQ_V25_SUCCESSOR = 'config/pon/pq-current-source-successor-v25.json'
PQ_V25_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V25.json'
PQ_V25_CHECK = 'scripts/ci/check_pq_current_source_successor_v25.py'
PQ_V25_TEST = 'scripts/ci/test_pq_current_source_successor_v25.py'
PQ_V25_PATHS = (PQ_V25_SUCCESSOR, PQ_V25_REVIEW, PQ_V25_CHECK, PQ_V25_TEST)
PQ_V25_PREVIOUS = {'commit': '0b7b9d045542d104f83cbe05db9a0fbc49696448',
 'current_delta_sha256': 'ccc57b0763ae299988a9ffaedc132fd8186b6ab7256c4b61a71fa4406d3e7271',
 'exact_entry_count': 751,
 'manifest_blob': 'aac18c690d7a4a7ca46d6a54ab0ba95985607865',
 'manifest_sha256': 'db0ec70adcdf1649c0f7fdfda9bbb1c9de3db7c0aed10165cb961f713b6f51ef',
 'review_blob': 'eaf4748ca234d72c663ede1025bdaebf3800cee0',
 'review_sha256': '28502913bd77426c223eea6ed92db80757957cdadd7d805704d65d21588c8055',
 'tree': 'b6cc18f92e83da9c486f1424b10d83acfae16d4b'}
PQ_V25_ENTRY_COUNT = 785
PQ_V25_DELTA_PATHS = frozenset(['docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md',
 'docs/development/specs/pon/CELL_RESIDENCY_EVICTION_COST_V1.md',
 'docs/development/specs/pon/COMPLETE_DELIVERY_RESOURCE_RESERVATIONS_V1.md',
 'docs/development/specs/pon/NATIVE_PFT_ARTIFACT_TARGET_V1.md',
 'scripts/check_complete_delivery_reservations.py',
 'scripts/ci/check_pq_current_source_successor_v25.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v25.py',
 'scripts/ci/test_project_boundary.py',
 'scripts/complete_delivery_reservations.py',
 'scripts/hcsn_head_edit_v1/LICENSE.upstream.txt',
 'scripts/hcsn_head_edit_v1/MATHEMATICAL_SCOPE.md',
 'scripts/hcsn_head_edit_v1/PROTOCOL_V1.md',
 'scripts/hcsn_head_edit_v1/README.md',
 'scripts/hcsn_head_edit_v1/UPSTREAM_PROVENANCE.json',
 'scripts/hcsn_head_edit_v1/acquire_kth_v1.py',
 'scripts/hcsn_head_edit_v1/decode_kth_v1.py',
 'scripts/hcsn_head_edit_v1/evaluate_frozen_v1.py',
 'scripts/hcsn_head_edit_v1/head_edit_v1.py',
 'scripts/hcsn_head_edit_v1/kth_metadata/CAPTURE_PLAN.json',
 'scripts/hcsn_head_edit_v1/kth_metadata/SELECTION.json',
 'scripts/hcsn_head_edit_v1/make_cloud_bundle.py',
 'scripts/hcsn_head_edit_v1/make_input_manifest.py',
 'scripts/hcsn_head_edit_v1/patch_models.py',
 'scripts/hcsn_head_edit_v1/pinned_upstream/config.py',
 'scripts/hcsn_head_edit_v1/pinned_upstream/model.py',
 'scripts/hcsn_head_edit_v1/run.py',
 'scripts/hcsn_head_edit_v1/video_metrics.py',
 'trillionnium/crates/trnm-data-availability/src/cell/residency.rs',
 'trillionnium/crates/trnm-data-availability/src/cell/residency/eviction_cost_tests.rs',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history/versioned_v2.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/task_delivery.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/task_delivery/intents.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/task_delivery.rs',
 'trillionnium/crates/trnm-service-settlement/src/native_budget.rs',
 'trillionnium/crates/trnm-service-settlement/src/native_budget/task_artifact_target_v1.rs',
 'trillionnium/crates/trnm-service-settlement/src/native_budget/task_artifact_target_v1/tests.rs'])
# First successor-review coverage is distinct from newly created Git files.
PQ_V25_ADDED_SOURCE_PATHS = frozenset(['docs/development/specs/pon/CELL_RESIDENCY_EVICTION_COST_V1.md',
 'docs/development/specs/pon/COMPLETE_DELIVERY_RESOURCE_RESERVATIONS_V1.md',
 'docs/development/specs/pon/NATIVE_PFT_ARTIFACT_TARGET_V1.md',
 'scripts/check_complete_delivery_reservations.py',
 'scripts/ci/check_pq_current_source_successor_v25.py',
 'scripts/ci/test_pq_current_source_successor_v25.py',
 'scripts/complete_delivery_reservations.py',
 'scripts/hcsn_head_edit_v1/LICENSE.upstream.txt',
 'scripts/hcsn_head_edit_v1/MATHEMATICAL_SCOPE.md',
 'scripts/hcsn_head_edit_v1/PROTOCOL_V1.md',
 'scripts/hcsn_head_edit_v1/README.md',
 'scripts/hcsn_head_edit_v1/UPSTREAM_PROVENANCE.json',
 'scripts/hcsn_head_edit_v1/acquire_kth_v1.py',
 'scripts/hcsn_head_edit_v1/decode_kth_v1.py',
 'scripts/hcsn_head_edit_v1/evaluate_frozen_v1.py',
 'scripts/hcsn_head_edit_v1/head_edit_v1.py',
 'scripts/hcsn_head_edit_v1/kth_metadata/CAPTURE_PLAN.json',
 'scripts/hcsn_head_edit_v1/kth_metadata/SELECTION.json',
 'scripts/hcsn_head_edit_v1/make_cloud_bundle.py',
 'scripts/hcsn_head_edit_v1/make_input_manifest.py',
 'scripts/hcsn_head_edit_v1/patch_models.py',
 'scripts/hcsn_head_edit_v1/pinned_upstream/config.py',
 'scripts/hcsn_head_edit_v1/pinned_upstream/model.py',
 'scripts/hcsn_head_edit_v1/run.py',
 'scripts/hcsn_head_edit_v1/video_metrics.py',
 'trillionnium/crates/trnm-data-availability/src/cell/residency.rs',
 'trillionnium/crates/trnm-data-availability/src/cell/residency/eviction_cost_tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history/versioned_v2.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/task_delivery.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/task_delivery/intents.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/task_delivery.rs',
 'trillionnium/crates/trnm-service-settlement/src/native_budget.rs',
 'trillionnium/crates/trnm-service-settlement/src/native_budget/task_artifact_target_v1.rs',
 'trillionnium/crates/trnm-service-settlement/src/native_budget/task_artifact_target_v1/tests.rs'])
PQ_V25_CYCLIC_SOURCE_PATHS = frozenset([
    "scripts/ci/check_pq_current_source_successor_v25.py",
    "scripts/ci/project_boundary.py",
    "scripts/ci/test_pq_current_source_successor_v25.py",
    "scripts/ci/test_project_boundary.py"
])
PQ_V25_EXACT_SOURCE_BLOBS = {'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md': '8c4646899b4f52e9c8388fbdef998a450cfbc80d',
 'docs/development/specs/pon/CELL_RESIDENCY_EVICTION_COST_V1.md': '3fef397ecad271ef83d17e9bbbeb73ce97c00b0b',
 'docs/development/specs/pon/COMPLETE_DELIVERY_RESOURCE_RESERVATIONS_V1.md': '22a2e8e6e6e66b856ee1abe73d57dc03ee925a91',
 'docs/development/specs/pon/NATIVE_PFT_ARTIFACT_TARGET_V1.md': 'fb9aee56dffa63cd86d1bc74fc310a8023930c4f',
 'scripts/check_complete_delivery_reservations.py': '85cbcc62b4fee7061a0729238814ac10beb3a699',
 'scripts/complete_delivery_reservations.py': 'd874018c351f2722c01d4f9e20167cae12696763',
 'scripts/hcsn_head_edit_v1/LICENSE.upstream.txt': '4606e72e042564097e8780d66c1d4dcb611869bd',
 'scripts/hcsn_head_edit_v1/MATHEMATICAL_SCOPE.md': '4ffb1e0ad661c0a49611506a9e2915ce09c69deb',
 'scripts/hcsn_head_edit_v1/PROTOCOL_V1.md': '9cc56c4a949caffba68e9bbbce5f7b3ffe024f2d',
 'scripts/hcsn_head_edit_v1/README.md': 'e29e2ccdd5fa9fa99a18a43f9887debc80c5dbf7',
 'scripts/hcsn_head_edit_v1/UPSTREAM_PROVENANCE.json': '054cbe89450f2bae65b6e41c2d26dcbd07757df7',
 'scripts/hcsn_head_edit_v1/acquire_kth_v1.py': 'e16c0be946ec3d79865b1a0aa1db2b8605328796',
 'scripts/hcsn_head_edit_v1/decode_kth_v1.py': 'ea62b71c29edea163c9c8445886dfe930640d108',
 'scripts/hcsn_head_edit_v1/evaluate_frozen_v1.py': 'ea4a3a250a6b1bb5f5a3a9160b96301da8284760',
 'scripts/hcsn_head_edit_v1/head_edit_v1.py': 'c17a3f7a0c0bcdd49d04f4ad3159e3ef671c3563',
 'scripts/hcsn_head_edit_v1/kth_metadata/CAPTURE_PLAN.json': '67faf99e77b54e5e8f63b9bc5a2ff509ca2a11cc',
 'scripts/hcsn_head_edit_v1/kth_metadata/SELECTION.json': '2cee100636ec378d18b7510eafba5921a65ce2bf',
 'scripts/hcsn_head_edit_v1/make_cloud_bundle.py': '46f89744eeac58bec16bfed0a8ac9227a72b5083',
 'scripts/hcsn_head_edit_v1/make_input_manifest.py': '85a07d4bc6855f3c440b49ce11998cadfe2fe976',
 'scripts/hcsn_head_edit_v1/patch_models.py': '5cc92c815dad2eb0e10495e2363f1908c6f86846',
 'scripts/hcsn_head_edit_v1/pinned_upstream/config.py': '2d8cece354840fc1aa952d3d54ea67e97fe9d892',
 'scripts/hcsn_head_edit_v1/pinned_upstream/model.py': '36f6c71d0b01cfab16bb28f2d6e22041587444cd',
 'scripts/hcsn_head_edit_v1/run.py': 'cdb7c6f2f94003306c2fbe9938dcb6e9b50a3edf',
 'scripts/hcsn_head_edit_v1/video_metrics.py': '554551189d94df594eb6060e8709306f07659031',
 'trillionnium/crates/trnm-data-availability/src/cell/residency.rs': '242b05e8740d9205f8fe9bb47aaffe92454ed286',
 'trillionnium/crates/trnm-data-availability/src/cell/residency/eviction_cost_tests.rs': '6ef845f95546b46e23047a3a1ba5aaac6e035844',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': '716c5ef4f641c3bb52e4b6e6e704b97a6527cead',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs': 'fb627347ecb693bc9905578f275925ee5a91e190',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history.rs': 'bc3c2e1c1c33b1cd1375556bc0b1874b971fc0a6',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history/versioned_v2.rs': 'a228af51cdee6b6a8bb202c0d6a1455d8ad313e3',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/task_delivery.rs': 'e08b11313e312f108513e3d5f08db7769acf10ac',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/task_delivery/intents.rs': '626d4ec94e32082187e260b86b3d5c28b8ab53e5',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests.rs': 'd02b8f0674beecdf8aaa108c73ecda657b13c9f2',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/task_delivery.rs': 'c57fd9769ed2f024545a91660e9c8053842978fd',
 'trillionnium/crates/trnm-service-settlement/src/native_budget.rs': '224e172f92e07514158c9afa4e3798a3b8630621',
 'trillionnium/crates/trnm-service-settlement/src/native_budget/task_artifact_target_v1.rs': '16a852041522e49c76f94534f53c7021a9839e2f',
 'trillionnium/crates/trnm-service-settlement/src/native_budget/task_artifact_target_v1/tests.rs': '988918a973f989f5e9f8780422ad20aed3b6b9ea'}


PQ_V26_SUCCESSOR = 'config/pon/pq-current-source-successor-v26.json'
PQ_V26_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V26.json'
PQ_V26_CHECK = 'scripts/ci/check_pq_current_source_successor_v26.py'
PQ_V26_TEST = 'scripts/ci/test_pq_current_source_successor_v26.py'
PQ_V26_PATHS = (PQ_V26_SUCCESSOR, PQ_V26_REVIEW, PQ_V26_CHECK, PQ_V26_TEST)
PQ_V26_PREVIOUS = {'commit': 'b2c9d0204d3f5cfd1f2a9e9d5d4f27adaba01180',
 'current_delta_sha256': 'b0f0ffb0eb74560c57d1366cb678b200ad626b66405e9e50333e024c409241fe',
 'exact_entry_count': 785,
 'manifest_blob': '4cc9a376c4d2d2e3e6b684373403d53f4a909a3e',
 'manifest_sha256': 'd0c5ed1a9df6779d26a18411e273660cff56791f9ed4835f5fc1914ad0acdf8a',
 'review_blob': '07dc31557a055960c09f2ba0dc5dfc06e8cd72f0',
 'review_sha256': '10eab8d86865c8a053cc29a3f01973adffc829ff3d6c5202ac04b69795acebd2',
 'tree': '028cdae91576bf278c256e179d5ca6968e1dc5d7'}
PQ_V26_ENTRY_COUNT = 818
PQ_V26_DELTA_PATHS = frozenset(['docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md',
 'docs/development/specs/pon/PFT_NATIVE_METADATA_NAMESPACE_READER_V1.md',
 'docs/development/specs/pon/PFT_NATIVE_TASK_DELEGATE_V1.md',
 'scripts/ci/check_pq_current_source_successor_v26.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v26.py',
 'scripts/ci/test_project_boundary.py',
 'scripts/hcsn_conservative_round2_v1/EVALUATION_BINDING.json',
 'scripts/hcsn_conservative_round2_v1/HOLDOUT_ROSTER_ROUND2.json',
 'scripts/hcsn_conservative_round2_v1/LICENSE.upstream.txt',
 'scripts/hcsn_conservative_round2_v1/MATHEMATICAL_SCOPE_ROUND2.md',
 'scripts/hcsn_conservative_round2_v1/PACKAGE_SOURCE_MANIFEST_FINAL.json',
 'scripts/hcsn_conservative_round2_v1/PROTOCOL_ROUND2.md',
 'scripts/hcsn_conservative_round2_v1/README.md',
 'scripts/hcsn_conservative_round2_v1/UPSTREAM_PROVENANCE.json',
 'scripts/hcsn_conservative_round2_v1/acquire_kth_round2.py',
 'scripts/hcsn_conservative_round2_v1/calibrate_output_v2.py',
 'scripts/hcsn_conservative_round2_v1/correction_diagnostics_v2.py',
 'scripts/hcsn_conservative_round2_v1/decode_kth_round2.py',
 'scripts/hcsn_conservative_round2_v1/evaluate_round2.py',
 'scripts/hcsn_conservative_round2_v1/evaluation_aggregates_v2.py',
 'scripts/hcsn_conservative_round2_v1/evaluation_inputs_v2.py',
 'scripts/hcsn_conservative_round2_v1/frozen_cloud_sources/COLAB_EVALUATION_SOURCE_V1.py',
 'scripts/hcsn_conservative_round2_v1/frozen_cloud_sources/COLAB_SELECTION_SOURCE_V1.py',
 'scripts/hcsn_conservative_round2_v1/input_io.py',
 'scripts/hcsn_conservative_round2_v1/make_private_manifest_round2.py',
 'scripts/hcsn_conservative_round2_v1/patch_models.py',
 'scripts/hcsn_conservative_round2_v1/pinned_upstream/config.py',
 'scripts/hcsn_conservative_round2_v1/pinned_upstream/model.py',
 'scripts/hcsn_conservative_round2_v1/plan_kth_round2.py',
 'scripts/hcsn_conservative_round2_v1/run_round2.py',
 'scripts/hcsn_conservative_round2_v1/video_metrics.py',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs',
 'trillionnium/crates/trnm-pon-node/src/lib.rs',
 'trillionnium/crates/trnm-pon-node/src/pft_task_delegate_v1.rs',
 'trillionnium/crates/trnm-pon-node/src/pft_task_delegate_v1/tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/bounded_metadata.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/bounded_metadata/tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history/versioned_v2.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/task_delivery/intents.rs'])
PQ_V26_ADDED_SOURCE_PATHS = frozenset(['docs/development/specs/pon/PFT_NATIVE_METADATA_NAMESPACE_READER_V1.md',
 'docs/development/specs/pon/PFT_NATIVE_TASK_DELEGATE_V1.md',
 'scripts/ci/check_pq_current_source_successor_v26.py',
 'scripts/ci/test_pq_current_source_successor_v26.py',
 'scripts/hcsn_conservative_round2_v1/EVALUATION_BINDING.json',
 'scripts/hcsn_conservative_round2_v1/HOLDOUT_ROSTER_ROUND2.json',
 'scripts/hcsn_conservative_round2_v1/LICENSE.upstream.txt',
 'scripts/hcsn_conservative_round2_v1/MATHEMATICAL_SCOPE_ROUND2.md',
 'scripts/hcsn_conservative_round2_v1/PACKAGE_SOURCE_MANIFEST_FINAL.json',
 'scripts/hcsn_conservative_round2_v1/PROTOCOL_ROUND2.md',
 'scripts/hcsn_conservative_round2_v1/README.md',
 'scripts/hcsn_conservative_round2_v1/UPSTREAM_PROVENANCE.json',
 'scripts/hcsn_conservative_round2_v1/acquire_kth_round2.py',
 'scripts/hcsn_conservative_round2_v1/calibrate_output_v2.py',
 'scripts/hcsn_conservative_round2_v1/correction_diagnostics_v2.py',
 'scripts/hcsn_conservative_round2_v1/decode_kth_round2.py',
 'scripts/hcsn_conservative_round2_v1/evaluate_round2.py',
 'scripts/hcsn_conservative_round2_v1/evaluation_aggregates_v2.py',
 'scripts/hcsn_conservative_round2_v1/evaluation_inputs_v2.py',
 'scripts/hcsn_conservative_round2_v1/frozen_cloud_sources/COLAB_EVALUATION_SOURCE_V1.py',
 'scripts/hcsn_conservative_round2_v1/frozen_cloud_sources/COLAB_SELECTION_SOURCE_V1.py',
 'scripts/hcsn_conservative_round2_v1/input_io.py',
 'scripts/hcsn_conservative_round2_v1/make_private_manifest_round2.py',
 'scripts/hcsn_conservative_round2_v1/patch_models.py',
 'scripts/hcsn_conservative_round2_v1/pinned_upstream/config.py',
 'scripts/hcsn_conservative_round2_v1/pinned_upstream/model.py',
 'scripts/hcsn_conservative_round2_v1/plan_kth_round2.py',
 'scripts/hcsn_conservative_round2_v1/run_round2.py',
 'scripts/hcsn_conservative_round2_v1/video_metrics.py',
 'trillionnium/crates/trnm-pon-node/src/pft_task_delegate_v1.rs',
 'trillionnium/crates/trnm-pon-node/src/pft_task_delegate_v1/tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/bounded_metadata.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/bounded_metadata/tests.rs'])
PQ_V26_CYCLIC_SOURCE_PATHS = frozenset(['scripts/ci/check_pq_current_source_successor_v26.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v26.py',
 'scripts/ci/test_project_boundary.py'])
PQ_V26_EXACT_SOURCE_BLOBS = {'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md': '8387dab4e0189e79cf20e98021061f475a66911a',
 'docs/development/specs/pon/PFT_NATIVE_METADATA_NAMESPACE_READER_V1.md': '277bcb0035a29d86bcbf51409319944751795a71',
 'docs/development/specs/pon/PFT_NATIVE_TASK_DELEGATE_V1.md': '69beecd91932e24170fcb379692d1c9f0ad8a97f',
 'scripts/hcsn_conservative_round2_v1/EVALUATION_BINDING.json': '53561d8195869e9be342ddcdd7efb9e4297afaf3',
 'scripts/hcsn_conservative_round2_v1/HOLDOUT_ROSTER_ROUND2.json': '1b4525f6cc2f447a8a9f0c1a45842ff6f73fc5f9',
 'scripts/hcsn_conservative_round2_v1/LICENSE.upstream.txt': '4606e72e042564097e8780d66c1d4dcb611869bd',
 'scripts/hcsn_conservative_round2_v1/MATHEMATICAL_SCOPE_ROUND2.md': 'edff41ceea1f7bc4ac6050ae4a8e208a72034d2f',
 'scripts/hcsn_conservative_round2_v1/PACKAGE_SOURCE_MANIFEST_FINAL.json': 'b65f73737069fd7e87ec612bf2c2e88e9e0cef01',
 'scripts/hcsn_conservative_round2_v1/PROTOCOL_ROUND2.md': 'd4fdffb29005576d0d31eb79e2365b0da593e21d',
 'scripts/hcsn_conservative_round2_v1/README.md': 'e7f2b4de4fe1654a40a7500e05cf3580915e0508',
 'scripts/hcsn_conservative_round2_v1/UPSTREAM_PROVENANCE.json': '054cbe89450f2bae65b6e41c2d26dcbd07757df7',
 'scripts/hcsn_conservative_round2_v1/acquire_kth_round2.py': '0e1cfefdefb3e8934d87d9e7e25c44e6cc06c498',
 'scripts/hcsn_conservative_round2_v1/calibrate_output_v2.py': '55ef29b8c91768e83b3e34c5802893d4fb7dd5aa',
 'scripts/hcsn_conservative_round2_v1/correction_diagnostics_v2.py': 'b38d8df9d05ac50c4e93b4038412c8a26adff5a3',
 'scripts/hcsn_conservative_round2_v1/decode_kth_round2.py': '9673825e23667b30c1cab20871cf1e1dc2421652',
 'scripts/hcsn_conservative_round2_v1/evaluate_round2.py': 'd5427baa5fa5f01c69717dc36b502377fee3f903',
 'scripts/hcsn_conservative_round2_v1/evaluation_aggregates_v2.py': 'd7ad2762a7f06c2bd66ab3a25071ba7a232b59ef',
 'scripts/hcsn_conservative_round2_v1/evaluation_inputs_v2.py': '8d5c85817ca55383100a84932cef94ae435f1beb',
 'scripts/hcsn_conservative_round2_v1/frozen_cloud_sources/COLAB_EVALUATION_SOURCE_V1.py': 'ab7ab3f7fc8b959542d790dd84cfa78a637b4081',
 'scripts/hcsn_conservative_round2_v1/frozen_cloud_sources/COLAB_SELECTION_SOURCE_V1.py': 'ee79570ac1b8ef125b93ca2d47830d11fa3ff81d',
 'scripts/hcsn_conservative_round2_v1/input_io.py': '1d051a1ff680dfff26206b519feb7aece685b1fc',
 'scripts/hcsn_conservative_round2_v1/make_private_manifest_round2.py': '67e03862519aaf0050f0399b18319539b3ad3d12',
 'scripts/hcsn_conservative_round2_v1/patch_models.py': '5cc92c815dad2eb0e10495e2363f1908c6f86846',
 'scripts/hcsn_conservative_round2_v1/pinned_upstream/config.py': '2d8cece354840fc1aa952d3d54ea67e97fe9d892',
 'scripts/hcsn_conservative_round2_v1/pinned_upstream/model.py': '36f6c71d0b01cfab16bb28f2d6e22041587444cd',
 'scripts/hcsn_conservative_round2_v1/plan_kth_round2.py': 'c6411c715ddb85f7eca1ba87ffc7434b7db08ccc',
 'scripts/hcsn_conservative_round2_v1/run_round2.py': 'e0a53c3a8082c1854ee3731cd9c539f83a5ea69b',
 'scripts/hcsn_conservative_round2_v1/video_metrics.py': '554551189d94df594eb6060e8709306f07659031',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': 'ab522556aa9885884ef7ca1ff6bb6bb7f3ef340d',
 'trillionnium/crates/trnm-pon-node/src/lib.rs': 'fa18e4c2bee3f9b206c8f7eb7aec0720adb8aee3',
 'trillionnium/crates/trnm-pon-node/src/pft_task_delegate_v1.rs': '1af6ff92377049a024015e0ddc55b255eaf23a00',
 'trillionnium/crates/trnm-pon-node/src/pft_task_delegate_v1/tests.rs': '38552588a70bdefbc8fff07a23e1269cfa5fd4a7',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs': 'cec859c195aa55d7cd07ec23e812031f4ca7c4b1',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/bounded_metadata.rs': '060b46a86300cd404950b145b1b7207c2307dc57',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/bounded_metadata/tests.rs': 'bb00728f8267351db239247dbc31e4dd96e5f694',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history.rs': 'e86fbdc0331225cf7f8287401f81aa6227603b08',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/result_history/versioned_v2.rs': '34f18c48a389ed83fc6b60a30c5d25e7fcd854f7',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/task_delivery/intents.rs': '74025661211827fbf11ae2932a661bda211862a8'}


# Explicit V27 continuation from the published C26 metadata child.
PQ_V27_SUCCESSOR = 'config/pon/pq-current-source-successor-v27.json'
PQ_V27_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V27.json'
PQ_V27_CHECK = 'scripts/ci/check_pq_current_source_successor_v27.py'
PQ_V27_TEST = 'scripts/ci/test_pq_current_source_successor_v27.py'
PQ_V27_PATHS = (PQ_V27_SUCCESSOR, PQ_V27_REVIEW, PQ_V27_CHECK, PQ_V27_TEST)
PQ_V27_PREVIOUS = {'commit': '8ec1f0edb1258f0a66386e58aba0ddc1a3df585c',
 'current_delta_sha256': 'e4353a7af51fad24695ccc1ca916c8fd68f8747ce2d0fa3143968a9d35f64489',
 'exact_entry_count': 818,
 'manifest_blob': '3600399f1fcd9af72e477a7adee1ea4ce3c50fe6',
 'manifest_sha256': '87d4dae0fe384cf2d0a7c8493040577ab08882226783d86e999fa272ae175206',
 'review_blob': 'd5974e422521cf810c33147233d6919cde316b3b',
 'review_sha256': '445cd0f56aae9e378f91f523022fb21cbd084e02ee7cbd57d1bfc7a6bc4f3148',
 'tree': '3ffd163a4a083887192e5bd7cc45b739eb4bce95'}
PQ_V27_ENTRY_COUNT = 832
PQ_V27_DELTA_PATHS = frozenset(['docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md',
 'docs/development/specs/pon/PNRL1_BOUNDED_READER_V2.md',
 'scripts/ci/check_pq_current_source_successor_v27.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v27.py',
 'scripts/ci/test_project_boundary.py',
 'scripts/ci/test_throughput_cost_coverage.py',
 'scripts/ci/throughput_cost_coverage.py',
 'scripts/pon_native_risk_reader_v2.py',
 'scripts/test_pon_native_risk_reader_v2.py',
 'trillionnium/crates/trnm-data-availability/examples/cell_cache_read_observer_v1.rs',
 'trillionnium/crates/trnm-data-availability/src/cell/cache_read_statement_tests.rs',
 'trillionnium/crates/trnm-data-availability/src/cell/store.rs',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs',
 'trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1.rs',
 'trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1/task_completion_binding.rs',
 'trillionnium/crates/trnm-pon-node/src/store.rs',
 'trillionnium/crates/trnm-pon-node/src/store/canonical_snapshot.rs',
 'trillionnium/crates/trnm-pon-node/src/store/header_projection_inline_tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/completion_readback.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/result_completion.rs'])
PQ_V27_ADDED_SOURCE_PATHS = frozenset(['docs/development/specs/pon/PNRL1_BOUNDED_READER_V2.md',
 'scripts/ci/check_pq_current_source_successor_v27.py',
 'scripts/ci/test_pq_current_source_successor_v27.py',
 'scripts/ci/test_throughput_cost_coverage.py',
 'scripts/ci/throughput_cost_coverage.py',
 'scripts/pon_native_risk_reader_v2.py',
 'scripts/test_pon_native_risk_reader_v2.py',
 'trillionnium/crates/trnm-data-availability/examples/cell_cache_read_observer_v1.rs',
 'trillionnium/crates/trnm-data-availability/src/cell/cache_read_statement_tests.rs',
 'trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1/task_completion_binding.rs',
 'trillionnium/crates/trnm-pon-node/src/store/canonical_snapshot.rs',
 'trillionnium/crates/trnm-pon-node/src/store/header_projection_inline_tests.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/completion_readback.rs',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/result_completion.rs'])
PQ_V27_CYCLIC_SOURCE_PATHS = frozenset(['scripts/ci/check_pq_current_source_successor_v27.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v27.py',
 'scripts/ci/test_project_boundary.py'])
PQ_V27_EXACT_SOURCE_BLOBS = {'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md': '4e320d7f6a3f66af301057e6cffdef008f96e90a',
 'docs/development/specs/pon/PNRL1_BOUNDED_READER_V2.md': '6d59349282336eda2b973d4c9471955edf59683f',
 'scripts/ci/test_throughput_cost_coverage.py': 'b544307d334b5b1df67115a1faf97b0b229a2d48',
 'scripts/ci/throughput_cost_coverage.py': '5e9e30a64e5c65e9697038de0b34cbd37d524f68',
 'scripts/pon_native_risk_reader_v2.py': '45c58a6c94031b69dfef4058b12dd3fabaa1ced8',
 'scripts/test_pon_native_risk_reader_v2.py': '353bfed6f87461a6850cbd0ece81e4209c18e704',
 'trillionnium/crates/trnm-data-availability/examples/cell_cache_read_observer_v1.rs': '4208069a66453b655b32a8d8b9d10d2e1100833e',
 'trillionnium/crates/trnm-data-availability/src/cell/cache_read_statement_tests.rs': '50459ff6eb905064b1d8a1807d6ce73c3e9e5018',
 'trillionnium/crates/trnm-data-availability/src/cell/store.rs': 'd85c4e780beb36c1b7fdc7f18c765f7d93c4c54e',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': 'aa815d5c1d7c638a23d5769274761e6e926b63c3',
 'trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1.rs': '4f76382dfe21fa7ee7c9265727d2f14ec74221f7',
 'trillionnium/crates/trnm-pon-node/src/pft_native_loader_v1/task_completion_binding.rs': '0a86bdde21c217223ea567ce13d0dbc0dc2e4512',
 'trillionnium/crates/trnm-pon-node/src/store.rs': '27ef8335822736d1fe76b755908d6cb20fed80b6',
 'trillionnium/crates/trnm-pon-node/src/store/canonical_snapshot.rs': 'f0b4707aa3e0dcc847fe7b1670f2833726246c6a',
 'trillionnium/crates/trnm-pon-node/src/store/header_projection_inline_tests.rs': '4c635b2147e5e41ca268653f869a564f793227b8',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1.rs': '97d56bde2cdc53540a877065a6552c0ce214b765',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/completion_readback.rs': '80a88873933a1fdb282da13e802593c737811aa3',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests.rs': '2319b4fcd1c66ac7c38bc9f40ba9f16883383ac2',
 'trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/pft_task_execution_v1/tests/result_completion.rs': 'dcd40b78deab307b748755d9f786e74ea7a60dba'}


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


# Explicit V28 checkpoint-boundary continuation from published C27 metadata.
PQ_V28_SUCCESSOR = 'config/pon/pq-current-source-successor-v28.json'
PQ_V28_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V28.json'
PQ_V28_CHECK = 'scripts/ci/check_pq_current_source_successor_v28.py'
PQ_V28_TEST = 'scripts/ci/test_pq_current_source_successor_v28.py'
PQ_V28_PATHS = (PQ_V28_SUCCESSOR, PQ_V28_REVIEW, PQ_V28_CHECK, PQ_V28_TEST)
PQ_V28_PREVIOUS = {'commit': '789696240ca79e80c703f76a939fa8a83385c29a',
 'current_delta_sha256': '456a7ad0aaa0c516e9f67f770432f0ea5442a4b80080ba2d872ff9bc2941671e',
 'exact_entry_count': 832,
 'manifest_blob': '3e8c75d756e828a8cd81887a939fd145b743b8f7',
 'manifest_sha256': 'ae1c2d17a93cc9c36cf8c1a1ccd9683e25672ccda1a5b57fe0e580b1de29597f',
 'review_blob': '4879a4c0fda5bb0b09e6cc00d997457f6b66ff79',
 'review_sha256': '23b30351dc1ff66b717f3959a757271551737adfd890acbe2edb0a86f878e1b0',
 'tree': '7146a8b51caa7650405d82d2c3196a9e8aae8c8d'}
PQ_V28_ENTRY_COUNT = 835
PQ_V28_DELTA_PATHS = frozenset({'scripts/ci/check_pq_current_source_successor_v28.py',
           'scripts/ci/project_boundary.py',
           'scripts/ci/test_pq_current_source_successor_v28.py',
           'scripts/ci/test_project_boundary.py',
           'trillionnium/crates/trnm-checkpoint-store/Cargo.toml',
           'trillionnium/crates/trnm-checkpoint-store/src/lib.rs',
           'trillionnium/crates/trnm-checkpoint-store/tests/cold_recovery.rs',
           'trillionnium/crates/trnm-checkpoint-store/tests/fork_drop_owner.rs',
           'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'})
PQ_V28_ADDED_SOURCE_PATHS = frozenset({'scripts/ci/check_pq_current_source_successor_v28.py',
           'scripts/ci/test_pq_current_source_successor_v28.py',
           'trillionnium/crates/trnm-checkpoint-store/tests/fork_drop_owner.rs'})
PQ_V28_CYCLIC_SOURCE_PATHS = frozenset({'scripts/ci/check_pq_current_source_successor_v28.py',
           'scripts/ci/project_boundary.py',
           'scripts/ci/test_pq_current_source_successor_v28.py',
           'scripts/ci/test_project_boundary.py'})
PQ_V28_EXACT_SOURCE_BLOBS = {'trillionnium/crates/trnm-checkpoint-store/Cargo.toml': '6d31c391a59c765b511fae36db100b9a4b7722cb',
 'trillionnium/crates/trnm-checkpoint-store/src/lib.rs': '3730250ee6a1ca888eb603ad8e6f48e91b7ede54',
 'trillionnium/crates/trnm-checkpoint-store/tests/cold_recovery.rs': 'ab2ce177ea08a81314f7bb0eac5fcb828dd7e3f1',
 'trillionnium/crates/trnm-checkpoint-store/tests/fork_drop_owner.rs': '4985b5bce08854b1bba3d9bec9c736599c8049f0',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': '65c92c817f425b887f8b6d2c3987274857a7399f'}


# Explicit V29 finite CI input continuation from published C28 metadata.
PQ_V29_SUCCESSOR = 'config/pon/pq-current-source-successor-v29.json'
PQ_V29_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V29.json'
PQ_V29_CHECK = 'scripts/ci/check_pq_current_source_successor_v29.py'
PQ_V29_TEST = 'scripts/ci/test_pq_current_source_successor_v29.py'
PQ_V29_PATHS = (PQ_V29_SUCCESSOR, PQ_V29_REVIEW, PQ_V29_CHECK, PQ_V29_TEST)
PQ_V29_PREVIOUS = {'commit': 'ee99419a7c773f9d1ca1d940faf5bd7b0031915a',
 'current_delta_sha256': '23c788afca3fe846b0fe94170ae0eb737599397ea8fad7bb9090a45d57d8288f',
 'exact_entry_count': 835,
 'manifest_blob': '4bd7663d6a95b9130eb5f707e26bc33a688b29b9',
 'manifest_sha256': 'bcf978e939b97a2776c295664fc3583bf342f1b3621414ba13521d0e2e1babef',
 'review_blob': '53a2a69fc6ce4a487ce5ddeb0c4fb20f0da6233e',
 'review_sha256': 'a2499345d34f38f2e573ceeb21806b85c131c569359d8ff5d3d3cff9937adc4a',
 'tree': '02ba0f861234e4b64b73bee64d87ea7c51887204'}
PQ_V29_ENTRY_COUNT = 842
PQ_V29_DELTA_PATHS = frozenset({'config/pon/w1-qrom-current-required-tests-v2.json',
           'config/pon/w1-qrom-implementation-current-v2-source-continuation-20261231.json',
           'config/pon/w1-qrom-supplemental-tests-v2.json',
           'scripts/ci/check_pq_current_source_successor_v29.py',
           'scripts/ci/project_boundary.py',
           'scripts/ci/test_pq_current_source_successor_v29.py',
           'scripts/ci/test_project_boundary.py',
           'scripts/ci/test_w1_qrom_current_ci.py',
           'scripts/ci/test_w1_qrom_current_implementation_audit.py',
           'scripts/ci/test_w1_qrom_workflow_gate.py',
           'scripts/ci/w1_qrom_current_ci.py',
           'scripts/ci/w1_qrom_supplemental_controls.py',
           'scripts/w1_qrom_current_implementation_audit.py',
           'tests/fuzz/Cargo.lock',
           'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'})
PQ_V29_ADDED_SOURCE_PATHS = frozenset({'config/pon/w1-qrom-current-required-tests-v2.json',
           'config/pon/w1-qrom-implementation-current-v2-source-continuation-20261231.json',
           'config/pon/w1-qrom-supplemental-tests-v2.json',
           'scripts/ci/check_pq_current_source_successor_v29.py',
           'scripts/ci/test_pq_current_source_successor_v29.py',
           'scripts/ci/test_w1_qrom_workflow_gate.py',
           'scripts/ci/w1_qrom_supplemental_controls.py'})
PQ_V29_CYCLIC_SOURCE_PATHS = frozenset({'scripts/ci/check_pq_current_source_successor_v29.py',
           'scripts/ci/project_boundary.py',
           'scripts/ci/test_pq_current_source_successor_v29.py',
           'scripts/ci/test_project_boundary.py'})
PQ_V29_EXACT_SOURCE_BLOBS = {'config/pon/w1-qrom-current-required-tests-v2.json': 'b0f6c2bc7b1293efe71878822c00a59570e172e9',
 'config/pon/w1-qrom-implementation-current-v2-source-continuation-20261231.json': 'f29fec8d1f3473d8eb6d4cd4fcf4dc2ff721e821',
 'config/pon/w1-qrom-supplemental-tests-v2.json': 'bac8cb064f783807583ead3088899c8cb924c0df',
 'scripts/ci/test_w1_qrom_current_ci.py': 'af17cbb75c8a66401c261bdf800489d6ea6ab6d9',
 'scripts/ci/test_w1_qrom_current_implementation_audit.py': '5a919a4401ff49c60f34a9afc9e79405d095c035',
 'scripts/ci/test_w1_qrom_workflow_gate.py': '978fca8d0297621179cda4f2ffb1dae007215b59',
 'scripts/ci/w1_qrom_current_ci.py': 'fcc422995ef7972ccdfc5934ab6341f7fd2a9e3f',
 'scripts/ci/w1_qrom_supplemental_controls.py': '8c982266faaa76de0a86d181bee105b14f91d784',
 'scripts/w1_qrom_current_implementation_audit.py': 'dd1c1edcf7ed43eabe1f7f51701d6ae3cb5d3d0c',
 'tests/fuzz/Cargo.lock': '084270d56076992d5055598b3eaa77909baec4da',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': 'be9de1d954d97cdcba12804ecfdc8adce13abda0'}



# Explicit V30 compatible-Q24 and prospective local-panel source continuation.
PQ_V30_SUCCESSOR = 'config/pon/pq-current-source-successor-v30.json'
PQ_V30_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V30.json'
PQ_V30_CHECK = 'scripts/ci/check_pq_current_source_successor_v30.py'
PQ_V30_TEST = 'scripts/ci/test_pq_current_source_successor_v30.py'
PQ_V30_PATHS = (PQ_V30_SUCCESSOR, PQ_V30_REVIEW, PQ_V30_CHECK, PQ_V30_TEST)
PQ_V30_PREVIOUS = {'commit': 'f47dd87a23cb8ab9793c5afcb94f21e2d468a70f',
 'current_delta_sha256': 'fe840a46c5634ed6033bca5ca54f7c663da17685629f952fbb078d43ef4baf5e',
 'exact_entry_count': 842,
 'manifest_blob': 'e609071e8e4810548e5d246f82296e0b5de96608',
 'manifest_sha256': '7b15bebd5707cbc782404108c343361531507a5254a41656b86131d237b68a36',
 'review_blob': '03bbe8a09bc4d9bf6de887c1c602d77891541340',
 'review_sha256': 'd3b1007d38e336dca09f9ea2d2e93a5e96bd5d91f8386457e934b7acf382ae46',
 'tree': '6b477441670820c5623ecda432df8595e67f5286'}
PQ_V30_ENTRY_COUNT = 846
PQ_V30_DELTA_PATHS = frozenset({'scripts/ci/check_pq_current_source_successor_v30.py',
           'scripts/ci/project_boundary.py',
           'scripts/ci/test_pq_current_source_successor_v30.py',
           'scripts/ci/test_project_boundary.py',
           'scripts/dev_native_head_cluster_review.py',
           'scripts/dev_q24_retained_pair.py',
           'scripts/dev_retained_panel_ledger.py',
           'scripts/test_dev_q24_retained_pair.py',
           'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'})
PQ_V30_ADDED_SOURCE_PATHS = frozenset({'scripts/ci/check_pq_current_source_successor_v30.py',
           'scripts/ci/test_pq_current_source_successor_v30.py',
           'scripts/dev_q24_retained_pair.py',
           'scripts/test_dev_q24_retained_pair.py'})
PQ_V30_CYCLIC_SOURCE_PATHS = frozenset({'scripts/ci/check_pq_current_source_successor_v30.py',
           'scripts/ci/project_boundary.py',
           'scripts/ci/test_pq_current_source_successor_v30.py',
           'scripts/ci/test_project_boundary.py'})
PQ_V30_EXACT_SOURCE_BLOBS = {'scripts/dev_native_head_cluster_review.py': '2611eb85b0927c957d2590f13a3e53f53355f319',
 'scripts/dev_q24_retained_pair.py': 'c40e9ac7f9f182f333042cd55275bd7019b61e56',
 'scripts/dev_retained_panel_ledger.py': 'f47d31ac02f9b30346c306657a3a34adbbeea815',
 'scripts/test_dev_q24_retained_pair.py': 'a0a29174c89621d4785eeac00852ad9c5eaae563',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': '9726d2f6de25fb923a5cbcee2f36ce1455663475'}


# Explicit V31 finite source/profile continuity and mean-benefit continuation.
PQ_V31_SUCCESSOR = 'config/pon/pq-current-source-successor-v31.json'
PQ_V31_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V31.json'
PQ_V31_CHECK = 'scripts/ci/check_pq_current_source_successor_v31.py'
PQ_V31_TEST = 'scripts/ci/test_pq_current_source_successor_v31.py'
PQ_V31_PATHS = (PQ_V31_SUCCESSOR, PQ_V31_REVIEW, PQ_V31_CHECK, PQ_V31_TEST)
PQ_V31_PREVIOUS = {'commit': '720d318ed183b0fd8cc5da7d19731a9f8021a954',
 'current_delta_sha256': '1ddf5b7f18d27c21e9b6e011cd12ef45ffa2215630efad26e6f074117f43e2c1',
 'exact_entry_count': 846,
 'manifest_blob': 'c5f806b9e223b35cf6dbc3fa2c4a592380375366',
 'manifest_sha256': 'e2fc8864340ba9adbe54e8c558e05aedf2c0f3181f347a20cf4d90aacd6b443f',
 'review_blob': '1f139db9c2344d62f4a0e7de0a93886268f47cfe',
 'review_sha256': '90e61a45ee961aa3f66e464208fbdf44d06c693120a34d025822a835ebc34a1c',
 'tree': '4c7ba23413d7ea9c34ee8df42dfaf093e2744e4f'}
PQ_V31_ENTRY_COUNT = 874
PQ_V31_DELTA_PATHS = frozenset(['.github/workflows/chain-hepta-closure-candidate.yml',
 'docs/development/evidence/chain-cell-audit-20261231/CHAIN_AUDIT_20261231.md',
 'docs/development/evidence/chain-cell-audit-20261231/MEAN_BENEFIT_PROOF.md',
 'docs/development/evidence/chain-cell-audit-20261231/ci_confirmation_diagnosis.json',
 'docs/development/evidence/chain-cell-audit-20261231/ci_failure_readback.json',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-0.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-1.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-2.stdout.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure_after.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure_before.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure_descriptor_derivation.json',
 'docs/development/evidence/chain-cell-audit-20261231/closure_final_execution.json',
 'docs/development/evidence/chain-cell-audit-20261231/final-command-0.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/final-command-1.stdout.txt',
 'docs/development/evidence/chain-cell-audit-20261231/final_execution.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe_bound.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe_repository.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_tests.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/wsp_chain_continuity_review.json',
 'docs/development/evidence/chain-cell-audit-20261231/wsp_chain_mean_review.json',
 'scripts/ci/check_pq_current_source_successor_v31.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v31.py',
 'scripts/ci/test_pq_proof_profile_binding.py',
 'scripts/ci/test_project_boundary.py',
 'scripts/ci/test_w1_upstream_security.py',
 'scripts/ci/w1_upstream_security.py',
 'scripts/dev_fixed_mean_benefit_v1.py',
 'scripts/probe_mean_benefit_v1.py',
 'scripts/test_fixed_mean_benefit_v1.py',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs',
 'trillionnium/crates/trnm-pon-node/src/ingress.rs',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import.rs',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/kernel_cpu_observation.rs',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/observation.rs',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/sample_coverage.rs',
 'trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero.rs',
 'trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero/request_cost.rs'])
PQ_V31_ADDED_SOURCE_PATHS = frozenset(['docs/development/evidence/chain-cell-audit-20261231/CHAIN_AUDIT_20261231.md',
 'docs/development/evidence/chain-cell-audit-20261231/MEAN_BENEFIT_PROOF.md',
 'docs/development/evidence/chain-cell-audit-20261231/ci_confirmation_diagnosis.json',
 'docs/development/evidence/chain-cell-audit-20261231/ci_failure_readback.json',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-0.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-1.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-2.stdout.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure_after.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure_before.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/closure_descriptor_derivation.json',
 'docs/development/evidence/chain-cell-audit-20261231/closure_final_execution.json',
 'docs/development/evidence/chain-cell-audit-20261231/final-command-0.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/final-command-1.stdout.txt',
 'docs/development/evidence/chain-cell-audit-20261231/final_execution.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe_bound.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe_repository.json',
 'docs/development/evidence/chain-cell-audit-20261231/mean_tests.stderr.txt',
 'docs/development/evidence/chain-cell-audit-20261231/wsp_chain_continuity_review.json',
 'docs/development/evidence/chain-cell-audit-20261231/wsp_chain_mean_review.json',
 'scripts/ci/check_pq_current_source_successor_v31.py',
 'scripts/ci/test_pq_current_source_successor_v31.py',
 'scripts/dev_fixed_mean_benefit_v1.py',
 'scripts/probe_mean_benefit_v1.py',
 'scripts/test_fixed_mean_benefit_v1.py',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/kernel_cpu_observation.rs',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/sample_coverage.rs',
 'trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero/request_cost.rs'])
PQ_V31_CYCLIC_SOURCE_PATHS = frozenset({'scripts/ci/check_pq_current_source_successor_v31.py',
           'scripts/ci/project_boundary.py',
           'scripts/ci/test_pq_current_source_successor_v31.py',
           'scripts/ci/test_project_boundary.py'})
PQ_V31_EXACT_SOURCE_BLOBS = {'.github/workflows/chain-hepta-closure-candidate.yml': 'c55454d67b36fdd29e67c667b532c3e582abab33',
 'docs/development/evidence/chain-cell-audit-20261231/CHAIN_AUDIT_20261231.md': '42d44c8a055e1c3be7690688af268d2dbeb48272',
 'docs/development/evidence/chain-cell-audit-20261231/MEAN_BENEFIT_PROOF.md': '00d0397b784102818512ffc1e8e6a67bafeabc6b',
 'docs/development/evidence/chain-cell-audit-20261231/ci_confirmation_diagnosis.json': 'fd2f50f0ad7f07923bc4c36fabbebd2938a97834',
 'docs/development/evidence/chain-cell-audit-20261231/ci_failure_readback.json': '608221b936150efa3e70aadcc1b223fb8b967a50',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-0.stderr.txt': 'aa7232ed2c9611c414bc352b1666439d73296f24',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-1.stderr.txt': '32dc6c3d883ec852008e6d8bc85d1e2f41804b25',
 'docs/development/evidence/chain-cell-audit-20261231/closure-final-2.stdout.txt': '7fc731ab4f3f203b96c809c817a25b32df8aab77',
 'docs/development/evidence/chain-cell-audit-20261231/closure_after.stderr.txt': 'f6c764054503d3d0c5ce274c7d031f0ed8b95266',
 'docs/development/evidence/chain-cell-audit-20261231/closure_before.stderr.txt': '18ad6be119fde9711b509a8a203c7668031129d9',
 'docs/development/evidence/chain-cell-audit-20261231/closure_descriptor_derivation.json': '68b53d5b99b2ece544ed41a50606ddc4722f7a74',
 'docs/development/evidence/chain-cell-audit-20261231/closure_final_execution.json': 'cb0eba2cae01c34864eb59521754ee8e8d1606de',
 'docs/development/evidence/chain-cell-audit-20261231/final-command-0.stderr.txt': '6a39e40cb8ba1f052d08eb4293cf5626c260f12e',
 'docs/development/evidence/chain-cell-audit-20261231/final-command-1.stdout.txt': '4126d59f707646c0c3f9d0f6cfd8950952f33fb8',
 'docs/development/evidence/chain-cell-audit-20261231/final_execution.json': '8326df0b48f5ee6875d1b99049dd1056547efcfb',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe.json': '1a793e8f8c8de7c1bd9774ec6b2d7f0ba1db7d03',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe_bound.json': '1f307b3bc14d026715e579354b75f07c51b10370',
 'docs/development/evidence/chain-cell-audit-20261231/mean_benefit_probe_repository.json': '51e526aa29ae7d5c5aa51788ce7b5696e0f580e0',
 'docs/development/evidence/chain-cell-audit-20261231/mean_tests.stderr.txt': 'a31d497d087600bd634b5f494bc4e158a1b159ff',
 'docs/development/evidence/chain-cell-audit-20261231/wsp_chain_continuity_review.json': '91e312d2415d518039d602f87e38bb946f30ca3c',
 'docs/development/evidence/chain-cell-audit-20261231/wsp_chain_mean_review.json': '1cb000961a10d0f73b5a69cc9244e50abebdcc99',
 'scripts/ci/test_pq_proof_profile_binding.py': 'b8b1ddaedd2ce2811d225c91abe02aac648a4b0e',
 'scripts/ci/test_w1_upstream_security.py': 'fc1775137076c6e1b25355bb71c513dca839e7a5',
 'scripts/ci/w1_upstream_security.py': '1013553a6b2dbf23ab66acfe9f342c4f974207b7',
 'scripts/dev_fixed_mean_benefit_v1.py': 'e89de8c454de1be328279c41ac092afd2d2c4a11',
 'scripts/probe_mean_benefit_v1.py': '59584804663d25c000acda9c26047b116d1dd90d',
 'scripts/test_fixed_mean_benefit_v1.py': '2e9bd9fa8c204181b15084d5fef37b7564993a4c',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': '863c49878d856eb3f2d99f9ab5b5d80d266a3641',
 'trillionnium/crates/trnm-pon-node/src/ingress.rs': '05007ffaa38d9d188039e94bb182250e0f4ff36c',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import.rs': '2fb9d04fcdc55424241fb26d4653ca1ec8d9788e',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/kernel_cpu_observation.rs': '9d634ebf93284c05f8bcd2c5a88261311736d4ca',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/observation.rs': '988e0a62004560c8dc410c27dd898ab644ef89e1',
 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/sample_coverage.rs': '15e12a6e6694cf0469c1db1c2014074a2e0ab51d',
 'trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero.rs': 'af362c380409fbd5922a5bf823272d0c7f8ddc21',
 'trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero/request_cost.rs': '1f8101a37b284c1c2cc7e10d1645262ba51aabe2'}

# Explicit V32 ordinary retained-panel V3 controller source identity continuation.
PQ_V32_SUCCESSOR = 'config/pon/pq-current-source-successor-v32.json'
PQ_V32_REVIEW = 'docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V32.json'
PQ_V32_CHECK = 'scripts/ci/check_pq_current_source_successor_v32.py'
PQ_V32_TEST = 'scripts/ci/test_pq_current_source_successor_v32.py'
PQ_V32_PATHS = (PQ_V32_SUCCESSOR, PQ_V32_REVIEW, PQ_V32_CHECK, PQ_V32_TEST)
PQ_V32_PREVIOUS = {'commit': '403c99e82d97fe160eaedcfb5a496bac3ca16605',
 'current_delta_sha256': '1e7bc33be71861470af3ebb3d7974feb7cc1baffd82d34e57b16ec12bc73c683',
 'exact_entry_count': 874,
 'manifest_blob': '8b1adf04b124977faac5a8d3627921fc9cad8003',
 'manifest_sha256': '7b8561ca12de2b081c7a43fc3ea6229bfa1bc13be58860660709cdfd44adc228',
 'review_blob': 'a330bcf17eac098e7b3502b8e61aafd25fdfe0b8',
 'review_sha256': 'b0076ff8ad455d67ffb8cc3d8692523b92c7873d4da55a4cec85f1741dcb2bda',
 'tree': '93a46799ec5e0af7a33edfa8e67cc1e8e941b0cf'}
PQ_V32_ENTRY_COUNT = 898
PQ_V32_DELTA_PATHS = frozenset(['docs/development/evidence/native-panel-stratified-v3-20270102/REPORT.md',
 'docs/development/evidence/native-panel-stratified-v3-20270102/controller-unit004.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/controller-unit004.stderr.txt',
 'docs/development/evidence/native-panel-stratified-v3-20270102/current-input-review001.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/current-input-unit001.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/current-input-unit001.stderr.txt',
 'docs/development/evidence/native-panel-stratified-v3-20270102/native-build001.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification-summary.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification001.failed.process.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification001.failed.results.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.precheck-correction002.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.precheck-correction003.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.precheck.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.process.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.results.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.stderr.txt',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.stdout.txt',
 'docs/development/evidence/native-panel-stratified-v3-20270102/root-controller-review004.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/root-current-input-review001.json',
 'scripts/ci/check_pq_current_source_successor_v32.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v32.py',
 'scripts/ci/test_project_boundary.py',
 'scripts/dev_clustered_usefulness.py',
 'scripts/dev_retained_panel_ledger.py',
 'scripts/qualify_retained_panel_stratified.py',
 'scripts/test_dev_retained_panel_mixture.py',
 'scripts/test_dev_retained_panel_stratified.py',
 'scripts/test_qualify_retained_panel_stratified.py',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs'])
PQ_V32_ADDED_SOURCE_PATHS = frozenset(['docs/development/evidence/native-panel-stratified-v3-20270102/REPORT.md',
 'docs/development/evidence/native-panel-stratified-v3-20270102/controller-unit004.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/controller-unit004.stderr.txt',
 'docs/development/evidence/native-panel-stratified-v3-20270102/current-input-review001.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/current-input-unit001.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/current-input-unit001.stderr.txt',
 'docs/development/evidence/native-panel-stratified-v3-20270102/native-build001.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification-summary.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification001.failed.process.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification001.failed.results.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.precheck-correction002.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.precheck-correction003.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.precheck.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.process.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.results.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.stderr.txt',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.stdout.txt',
 'docs/development/evidence/native-panel-stratified-v3-20270102/root-controller-review004.json',
 'docs/development/evidence/native-panel-stratified-v3-20270102/root-current-input-review001.json',
 'scripts/ci/check_pq_current_source_successor_v32.py',
 'scripts/ci/test_pq_current_source_successor_v32.py',
 'scripts/qualify_retained_panel_stratified.py',
 'scripts/test_dev_retained_panel_stratified.py',
 'scripts/test_qualify_retained_panel_stratified.py'])
PQ_V32_CYCLIC_SOURCE_PATHS = frozenset(['scripts/ci/check_pq_current_source_successor_v32.py',
 'scripts/ci/project_boundary.py',
 'scripts/ci/test_pq_current_source_successor_v32.py',
 'scripts/ci/test_project_boundary.py'])
PQ_V32_EXACT_SOURCE_BLOBS = {'docs/development/evidence/native-panel-stratified-v3-20270102/REPORT.md': '74b3ee233de0eb731be7bab06fe004dd25b67705',
 'docs/development/evidence/native-panel-stratified-v3-20270102/controller-unit004.json': '948c5bf8ad7baedee83d7f68123cb54afde9048e',
 'docs/development/evidence/native-panel-stratified-v3-20270102/controller-unit004.stderr.txt': '8f3b675bd12651eb3c45a56cfee5fdcb4f5578eb',
 'docs/development/evidence/native-panel-stratified-v3-20270102/current-input-review001.json': '2161e2630c8de278c7848ef263d815ee3c9ecad5',
 'docs/development/evidence/native-panel-stratified-v3-20270102/current-input-unit001.json': 'e961bc71f12675462a2adec90a3233f46ae103ab',
 'docs/development/evidence/native-panel-stratified-v3-20270102/current-input-unit001.stderr.txt': '627dd1b095e1152cdba60c5a7bb60fd9f4575684',
 'docs/development/evidence/native-panel-stratified-v3-20270102/native-build001.json': '0852c0fefae0ce7bb6963a2aa5d3922bdb228ea3',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification-summary.json': '3e233c5c14894eeb6d57c07d29d770ab0a80f16f',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification001.failed.process.json': 'ff7d7840a6dbc66d7e8e429b5e221699a2a843fc',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification001.failed.results.json': '12b086903991145b91df4c09fbc326e5a86cbe8b',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.precheck-correction002.json': 'df33fe4d7287c06f744f3384a5bab302b2c2e123',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.precheck-correction003.json': 'c3c045a5566b10be5f0d030f09e089751f9540fd',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.precheck.json': 'fff94b3dd9209bb5085b9ddab53c19e513f0062e',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.process.json': '1115ea1f87301bbdbf790da51676eef89ac95312',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.results.json': '72b6c0b3a0ae1d91febcea2ca2b1b1b5d71b719d',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.stderr.txt': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
 'docs/development/evidence/native-panel-stratified-v3-20270102/qualification002.stdout.txt': '0c49acfc5331391b4603311bad162f4fcb45d688',
 'docs/development/evidence/native-panel-stratified-v3-20270102/root-controller-review004.json': 'eb6340a5c9debdec35d74ac372af9a55ad0327ca',
 'docs/development/evidence/native-panel-stratified-v3-20270102/root-current-input-review001.json': '966e68fa3d9fd1ccda4d9935ebd400825cdd29b2',
 'scripts/dev_clustered_usefulness.py': '20ccd0a2b39534ecc6f6deba274f451aea1730c9',
 'scripts/dev_retained_panel_ledger.py': '64e4cd427816829ebf21a7ef514342abbbf450fc',
 'scripts/qualify_retained_panel_stratified.py': 'd3f6e32ec24aa29ae70f8a80036ee6d05af732dc',
 'scripts/test_dev_retained_panel_mixture.py': '1e88333e8ef8a60197131459711ff765b9aa3068',
 'scripts/test_dev_retained_panel_stratified.py': '875477bac57f4df4d8a270173b5fa44d343853ff',
 'scripts/test_qualify_retained_panel_stratified.py': '41ce0d614eb9b9f69b4f17466d754f1779784ae6',
 'trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs': 'fd45d3facc281a6bf785431fe3a37b1f53335148'}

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


def require_source_base_bridge(previous,bridge,git_bytes,fail_unless):
    """Check the one fixed docs-only bridge before the unchanged checkpoint rule."""
    fail_unless(type(bridge) is dict and set(bridge)=={
        'previous_commit','previous_tree','commit','tree','parent','added_paths'},
        'invalid source base bridge fields')
    fail_unless(bridge['previous_commit']==previous['commit'] and
                bridge['previous_tree']==previous['tree'] and
                bridge['parent']==previous['commit'], 'source base bridge predecessor identity differs')
    fail_unless(all(type(bridge[k]) is str and re.fullmatch('[0-9a-f]{40}',bridge[k])
                    for k in ('previous_commit','previous_tree','commit','tree','parent')),
                'invalid source base bridge identity')
    added=bridge['added_paths']
    fail_unless(type(added) is dict and set(added)==set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                'source base bridge requires the exact four document paths')
    for path,entry in added.items():
        fail_unless(type(entry) is dict and set(entry)=={'mode','blob'} and
                    entry['mode']=='100644' and type(entry['blob']) is str and
                    re.fullmatch('[0-9a-f]{40}',entry['blob']),
                    'invalid source base bridge document mode/blob')
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'source base bridge previous tree differs')
    header=git_bytes('cat-file','commit',bridge['commit']).split(b'\n\n',1)[0]
    parents=[line[7:].decode('ascii') for line in header.splitlines() if line.startswith(b'parent ')]
    fail_unless(parents==[previous['commit']], 'source base bridge is not the exact direct child')
    fail_unless(git_bytes('rev-parse',bridge['commit']+'^{tree}').decode().strip()==bridge['tree'],
                'source base bridge tree differs')
    changed={p.decode('utf-8') for p in git_bytes('diff-tree','-r','--no-commit-id',
        '--no-ext-diff','--no-textconv','--no-renames','--name-only','-z',
        previous['commit'],bridge['commit']).split(b'\0') if p}
    fail_unless(changed==set(added), 'source base bridge path set differs')
    for path,entry in added.items():
        before=git_bytes('ls-tree','-z',previous['commit'],'--',path)
        after=git_bytes('ls-tree','-z',bridge['commit'],'--',path)
        expected=(entry['mode']+' blob '+entry['blob']+'\t'+path+'\0').encode('utf-8')
        fail_unless(not before and after==expected, 'source base bridge added mode/blob differs: '+path)
    return {'commit':bridge['commit'],'tree':bridge['tree']}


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


def require_v21_source_base(previous,bridge_previous,bridge,git_bytes,fail_unless):
    """The historical document bridge is not the parent of the V21 checkpoint."""
    historical=require_source_base_bridge(bridge_previous,bridge,git_bytes,fail_unless)
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'frozen previous source tree differs')
    git_bytes('merge-base','--is-ancestor',historical['commit'],previous['commit'])
    return {'commit':previous['commit'],'tree':previous['tree']}


def require_v22_source_base(previous,bridge_previous,bridge,git_bytes,fail_unless):
    """The historical document bridge is not the parent of the V22 checkpoint."""
    historical=require_source_base_bridge(bridge_previous,bridge,git_bytes,fail_unless)
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'frozen previous source tree differs')
    git_bytes('merge-base','--is-ancestor',historical['commit'],previous['commit'])
    return {'commit':previous['commit'],'tree':previous['tree']}


def require_v23_source_base(previous,bridge_previous,bridge,git_bytes,fail_unless):
    """The historical document bridge is not the parent of the V23 checkpoint."""
    historical=require_source_base_bridge(bridge_previous,bridge,git_bytes,fail_unless)
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'frozen previous source tree differs')
    git_bytes('merge-base','--is-ancestor',historical['commit'],previous['commit'])
    return {'commit':previous['commit'],'tree':previous['tree']}


def require_v24_source_base(previous,bridge_previous,bridge,git_bytes,fail_unless):
    """The historical document bridge is not the parent of the V24 checkpoint."""
    historical=require_source_base_bridge(bridge_previous,bridge,git_bytes,fail_unless)
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'frozen previous source tree differs')
    git_bytes('merge-base','--is-ancestor',historical['commit'],previous['commit'])
    return {'commit':previous['commit'],'tree':previous['tree']}


def require_v25_source_base(previous,bridge_previous,bridge,git_bytes,fail_unless):
    """The historical document bridge is not the parent of the V25 checkpoint."""
    historical=require_source_base_bridge(bridge_previous,bridge,git_bytes,fail_unless)
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'frozen previous source tree differs')
    git_bytes('merge-base','--is-ancestor',historical['commit'],previous['commit'])
    return {'commit':previous['commit'],'tree':previous['tree']}


def require_v26_source_base(previous,bridge_previous,bridge,git_bytes,fail_unless):
    """The historical document bridge is not the parent of the V26 checkpoint."""
    historical=require_source_base_bridge(bridge_previous,bridge,git_bytes,fail_unless)
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'frozen previous source tree differs')
    git_bytes('merge-base','--is-ancestor',historical['commit'],previous['commit'])
    return {'commit':previous['commit'],'tree':previous['tree']}


def require_v27_source_base(previous,bridge_previous,bridge,git_bytes,fail_unless):
    """The historical document bridge is not the parent of the V27 checkpoint."""
    historical=require_source_base_bridge(bridge_previous,bridge,git_bytes,fail_unless)
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'frozen previous source tree differs')
    git_bytes('merge-base','--is-ancestor',historical['commit'],previous['commit'])
    return {'commit':previous['commit'],'tree':previous['tree']}


def require_v28_source_base(previous,bridge_previous,bridge,git_bytes,fail_unless):
    """The historical document bridge is not the parent of the V28 checkpoint."""
    historical=require_source_base_bridge(bridge_previous,bridge,git_bytes,fail_unless)
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'frozen previous source tree differs')
    git_bytes('merge-base','--is-ancestor',historical['commit'],previous['commit'])
    return {'commit':previous['commit'],'tree':previous['tree']}


def require_v29_source_base(previous,bridge_previous,bridge,git_bytes,fail_unless):
    """The historical document bridge is not the parent of the V29 checkpoint."""
    historical=require_source_base_bridge(bridge_previous,bridge,git_bytes,fail_unless)
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'frozen previous source tree differs')
    git_bytes('merge-base','--is-ancestor',historical['commit'],previous['commit'])
    return {'commit':previous['commit'],'tree':previous['tree']}


def require_v30_source_base(previous,bridge_previous,bridge,git_bytes,fail_unless):
    """The historical document bridge is not the parent of the V30 checkpoint."""
    historical=require_source_base_bridge(bridge_previous,bridge,git_bytes,fail_unless)
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'frozen previous source tree differs')
    git_bytes('merge-base','--is-ancestor',historical['commit'],previous['commit'])
    return {'commit':previous['commit'],'tree':previous['tree']}


def require_v31_source_base(previous,bridge_previous,bridge,git_bytes,fail_unless):
    """The historical document bridge is not the parent of the V31 checkpoint."""
    historical=require_source_base_bridge(bridge_previous,bridge,git_bytes,fail_unless)
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'frozen previous source tree differs')
    git_bytes('merge-base','--is-ancestor',historical['commit'],previous['commit'])
    return {'commit':previous['commit'],'tree':previous['tree']}


def require_v32_source_base(previous,bridge_previous,bridge,git_bytes,fail_unless):
    """The historical document bridge is not the parent of the V32 checkpoint."""
    historical=require_source_base_bridge(bridge_previous,bridge,git_bytes,fail_unless)
    fail_unless(git_bytes('rev-parse',previous['commit']+'^{tree}').decode().strip()==previous['tree'],
                'frozen previous source tree differs')
    git_bytes('merge-base','--is-ancestor',historical['commit'],previous['commit'])
    return {'commit':previous['commit'],'tree':previous['tree']}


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
        fail_unless(marker is None or int(marker[1])<=32,'unsupported future publication marker')
    current_v32 = any(path.encode() in entries for path in PQ_V32_PATHS)
    if current_v32:
        fail_unless(all(path.encode() in entries for path in PQ_V32_PATHS),
                    'incomplete explicit v32 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V31_PATHS),
                    'v32 previous v31 publication paths absent')
    current_v31 = any(path.encode() in entries for path in PQ_V31_PATHS)
    if current_v31:
        fail_unless(all(path.encode() in entries for path in PQ_V31_PATHS),
                    'incomplete explicit v31 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V30_PATHS),
                    'v31 previous v30 publication paths absent')
    current_v30 = any(path.encode() in entries for path in PQ_V30_PATHS)
    if current_v30:
        fail_unless(all(path.encode() in entries for path in PQ_V30_PATHS),
                    'incomplete explicit v30 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V29_PATHS),
                    'v30 previous v29 publication paths absent')
    current_v29 = any(path.encode() in entries for path in PQ_V29_PATHS)
    if current_v29:
        fail_unless(all(path.encode() in entries for path in PQ_V29_PATHS),
                    'incomplete explicit v29 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V28_PATHS),
                    'v29 previous v28 publication paths absent')
    current_v28 = any(path.encode() in entries for path in PQ_V28_PATHS)
    if current_v28:
        fail_unless(all(path.encode() in entries for path in PQ_V28_PATHS),
                    'incomplete explicit v28 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V27_PATHS),
                    'v28 previous v27 publication paths absent')
    current_v27 = any(path.encode() in entries for path in PQ_V27_PATHS)
    if current_v27:
        fail_unless(all(path.encode() in entries for path in PQ_V27_PATHS),
                    'incomplete explicit v27 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V26_PATHS),
                    'v27 previous v26 publication paths absent')
    current_v26 = any(path.encode() in entries for path in PQ_V26_PATHS)
    if current_v26:
        fail_unless(all(path.encode() in entries for path in PQ_V26_PATHS),
                    'incomplete explicit v26 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V25_PATHS),
                    'v26 previous v25 publication paths absent')
    current_v25 = any(path.encode() in entries for path in PQ_V25_PATHS)
    if current_v25:
        fail_unless(all(path.encode() in entries for path in PQ_V25_PATHS),
                    'incomplete explicit v25 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V24_PATHS),
                    'v25 previous v24 publication paths absent')
    current_v24 = any(path.encode() in entries for path in PQ_V24_PATHS)
    if current_v24:
        fail_unless(all(path.encode() in entries for path in PQ_V24_PATHS),
                    'incomplete explicit v24 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V23_PATHS),
                    'v24 previous v23 publication paths absent')
    current_v23 = any(path.encode() in entries for path in PQ_V23_PATHS)
    if current_v23:
        fail_unless(all(path.encode() in entries for path in PQ_V23_PATHS),
                    'incomplete explicit v23 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V22_PATHS),
                    'v23 previous v22 publication paths absent')
    current_v22 = any(path.encode() in entries for path in PQ_V22_PATHS)
    if current_v22:
        fail_unless(all(path.encode() in entries for path in PQ_V22_PATHS),
                    'incomplete explicit v22 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V21_PATHS),
                    'v22 previous v21 publication paths absent')
    current_v21 = any(path.encode() in entries for path in PQ_V21_PATHS)
    if current_v21:
        fail_unless(all(path.encode() in entries for path in PQ_V21_PATHS),
                    'incomplete explicit v21 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V20_PATHS),
                    'v21 previous v20 publication paths absent')
    current_v20 = any(path.encode() in entries for path in PQ_V20_PATHS)
    if current_v20:
        fail_unless(all(path.encode() in entries for path in PQ_V20_PATHS),
                    'incomplete explicit v20 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V19_PATHS),
                    'v20 previous v19 publication paths absent')
    current_v19 = any(path.encode() in entries for path in PQ_V19_PATHS)
    if current_v19:
        fail_unless(all(path.encode() in entries for path in PQ_V19_PATHS),
                    'incomplete explicit v19 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V18_PATHS),
                    'v19 previous v18 publication paths absent')
    current_v18 = any(path.encode() in entries for path in PQ_V18_PATHS)
    if current_v18:
        fail_unless(all(path.encode() in entries for path in PQ_V18_PATHS),
                    'incomplete explicit v18 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V17_PATHS),
                    'v18 previous v17 publication paths absent')
    current_v17 = any(path.encode() in entries for path in PQ_V17_PATHS)
    if current_v17:
        fail_unless(all(path.encode() in entries for path in PQ_V17_PATHS),
                    'incomplete explicit v17 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V16_PATHS),
                    'v17 previous v16 publication paths absent')
    current_v16 = any(path.encode() in entries for path in PQ_V16_PATHS)
    if current_v16:
        fail_unless(all(path.encode() in entries for path in PQ_V16_PATHS),
                    'incomplete explicit v16 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V15_PATHS),
                    'v16 previous v15 publication paths absent')
    current_v15 = any(path.encode() in entries for path in PQ_V15_PATHS)
    if current_v15:
        fail_unless(all(path.encode() in entries for path in PQ_V15_PATHS),
                    'incomplete explicit v15 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V14_PATHS),
                    'v15 previous v14 publication paths absent')
    current_v14 = any(path.encode() in entries for path in PQ_V14_PATHS)
    if current_v14:
        fail_unless(all(path.encode() in entries for path in PQ_V14_PATHS),
                    'incomplete explicit v14 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V13_PATHS),
                    'v14 previous v13 publication paths absent')
    current_v13 = any(path.encode() in entries for path in PQ_V13_PATHS)
    if current_v13:
        fail_unless(all(path.encode() in entries for path in PQ_V13_PATHS),
                    'incomplete explicit v13 publication paths')
        fail_unless(all(path.encode() in entries for path in PQ_V12_PATHS),
                    'v13 previous v12 publication paths absent')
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
    if current_v13:
        fail_unless(regular_oid(PQ_V12_SUCCESSOR)==PQ_V13_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V12_REVIEW)==PQ_V13_PREVIOUS['review_blob'],
                    'v13 frozen previous v12 manifest/review differs')
        old_v12_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V12_SUCCESSOR))
        old_v12_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V12_REVIEW))
        fail_unless(hashlib.sha256(old_v12_manifest_raw).hexdigest()==PQ_V13_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v12_review_raw).hexdigest()==PQ_V13_PREVIOUS['review_sha256'],
                    'v13 frozen previous v12 raw identity differs')
        prior=json.loads(old_v12_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v12_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v13',PQ_V13_SUCCESSOR,PQ_V13_REVIEW
    if current_v14:
        fail_unless(regular_oid(PQ_V13_SUCCESSOR)==PQ_V14_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V13_REVIEW)==PQ_V14_PREVIOUS['review_blob'],
                    'v14 frozen previous v13 manifest/review differs')
        old_v13_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V13_SUCCESSOR))
        old_v13_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V13_REVIEW))
        fail_unless(hashlib.sha256(old_v13_manifest_raw).hexdigest()==PQ_V14_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v13_review_raw).hexdigest()==PQ_V14_PREVIOUS['review_sha256'],
                    'v14 frozen previous v13 raw identity differs')
        prior=json.loads(old_v13_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v13_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v14',PQ_V14_SUCCESSOR,PQ_V14_REVIEW
    if current_v15:
        fail_unless(regular_oid(PQ_V14_SUCCESSOR)==PQ_V15_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V14_REVIEW)==PQ_V15_PREVIOUS['review_blob'],
                    'v15 frozen previous v14 manifest/review differs')
        old_v14_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V14_SUCCESSOR))
        old_v14_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V14_REVIEW))
        fail_unless(hashlib.sha256(old_v14_manifest_raw).hexdigest()==PQ_V15_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v14_review_raw).hexdigest()==PQ_V15_PREVIOUS['review_sha256'],
                    'v15 frozen previous v14 raw identity differs')
        prior=json.loads(old_v14_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v14_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v15',PQ_V15_SUCCESSOR,PQ_V15_REVIEW
    if current_v16:
        fail_unless(regular_oid(PQ_V15_SUCCESSOR)==PQ_V16_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V15_REVIEW)==PQ_V16_PREVIOUS['review_blob'],
                    'v16 frozen previous v15 manifest/review differs')
        old_v15_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V15_SUCCESSOR))
        old_v15_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V15_REVIEW))
        fail_unless(hashlib.sha256(old_v15_manifest_raw).hexdigest()==PQ_V16_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v15_review_raw).hexdigest()==PQ_V16_PREVIOUS['review_sha256'],
                    'v16 frozen previous v15 raw identity differs')
        prior=json.loads(old_v15_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v15_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v16',PQ_V16_SUCCESSOR,PQ_V16_REVIEW
    if current_v17:
        fail_unless(regular_oid(PQ_V16_SUCCESSOR)==PQ_V17_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V16_REVIEW)==PQ_V17_PREVIOUS['review_blob'],
                    'v17 frozen previous v16 manifest/review differs')
        old_v16_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V16_SUCCESSOR))
        old_v16_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V16_REVIEW))
        fail_unless(hashlib.sha256(old_v16_manifest_raw).hexdigest()==PQ_V17_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v16_review_raw).hexdigest()==PQ_V17_PREVIOUS['review_sha256'],
                    'v17 frozen previous v16 raw identity differs')
        prior=json.loads(old_v16_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v16_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v17',PQ_V17_SUCCESSOR,PQ_V17_REVIEW
    if current_v18:
        fail_unless(regular_oid(PQ_V17_SUCCESSOR)==PQ_V18_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V17_REVIEW)==PQ_V18_PREVIOUS['review_blob'],
                    'v18 frozen previous v17 manifest/review differs')
        old_v17_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V17_SUCCESSOR))
        old_v17_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V17_REVIEW))
        fail_unless(hashlib.sha256(old_v17_manifest_raw).hexdigest()==PQ_V18_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v17_review_raw).hexdigest()==PQ_V18_PREVIOUS['review_sha256'],
                    'v18 frozen previous v17 raw identity differs')
        prior=json.loads(old_v17_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v17_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v18',PQ_V18_SUCCESSOR,PQ_V18_REVIEW
    if current_v19:
        fail_unless(regular_oid(PQ_V18_SUCCESSOR)==PQ_V19_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V18_REVIEW)==PQ_V19_PREVIOUS['review_blob'],
                    'v19 frozen previous v18 manifest/review differs')
        old_v18_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V18_SUCCESSOR))
        old_v18_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V18_REVIEW))
        fail_unless(hashlib.sha256(old_v18_manifest_raw).hexdigest()==PQ_V19_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v18_review_raw).hexdigest()==PQ_V19_PREVIOUS['review_sha256'],
                    'v19 frozen previous v18 raw identity differs')
        prior=json.loads(old_v18_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v18_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v19',PQ_V19_SUCCESSOR,PQ_V19_REVIEW
    if current_v20:
        fail_unless(regular_oid(PQ_V19_SUCCESSOR)==PQ_V20_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V19_REVIEW)==PQ_V20_PREVIOUS['review_blob'],
                    'v20 frozen previous v19 manifest/review differs')
        old_v19_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V19_SUCCESSOR))
        old_v19_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V19_REVIEW))
        fail_unless(hashlib.sha256(old_v19_manifest_raw).hexdigest()==PQ_V20_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v19_review_raw).hexdigest()==PQ_V20_PREVIOUS['review_sha256'],
                    'v20 frozen previous v19 raw identity differs')
        prior=json.loads(old_v19_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v19_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v20',PQ_V20_SUCCESSOR,PQ_V20_REVIEW
    if current_v21:
        fail_unless(regular_oid(PQ_V20_SUCCESSOR)==PQ_V21_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V20_REVIEW)==PQ_V21_PREVIOUS['review_blob'],
                    'v21 frozen previous v20 manifest/review differs')
        old_v20_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V20_SUCCESSOR))
        old_v20_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V20_REVIEW))
        fail_unless(hashlib.sha256(old_v20_manifest_raw).hexdigest()==PQ_V21_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v20_review_raw).hexdigest()==PQ_V21_PREVIOUS['review_sha256'],
                    'v21 frozen previous v20 raw identity differs')
        prior=json.loads(old_v20_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v20_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v21',PQ_V21_SUCCESSOR,PQ_V21_REVIEW
    if current_v22:
        fail_unless(regular_oid(PQ_V21_SUCCESSOR)==PQ_V22_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V21_REVIEW)==PQ_V22_PREVIOUS['review_blob'],
                    'v22 frozen previous v21 manifest/review differs')
        old_v21_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V21_SUCCESSOR))
        old_v21_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V21_REVIEW))
        fail_unless(hashlib.sha256(old_v21_manifest_raw).hexdigest()==PQ_V22_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v21_review_raw).hexdigest()==PQ_V22_PREVIOUS['review_sha256'],
                    'v22 frozen previous v21 raw identity differs')
        prior=json.loads(old_v21_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v21_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v22',PQ_V22_SUCCESSOR,PQ_V22_REVIEW
    if current_v23:
        fail_unless(regular_oid(PQ_V22_SUCCESSOR)==PQ_V23_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V22_REVIEW)==PQ_V23_PREVIOUS['review_blob'],
                    'v23 frozen previous v22 manifest/review differs')
        old_v22_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V22_SUCCESSOR))
        old_v22_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V22_REVIEW))
        fail_unless(hashlib.sha256(old_v22_manifest_raw).hexdigest()==PQ_V23_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v22_review_raw).hexdigest()==PQ_V23_PREVIOUS['review_sha256'],
                    'v23 frozen previous v22 raw identity differs')
        prior=json.loads(old_v22_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v22_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v23',PQ_V23_SUCCESSOR,PQ_V23_REVIEW
    if current_v24:
        fail_unless(regular_oid(PQ_V23_SUCCESSOR)==PQ_V24_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V23_REVIEW)==PQ_V24_PREVIOUS['review_blob'],
                    'v24 frozen previous v23 manifest/review differs')
        old_v23_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V23_SUCCESSOR))
        old_v23_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V23_REVIEW))
        fail_unless(hashlib.sha256(old_v23_manifest_raw).hexdigest()==PQ_V24_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v23_review_raw).hexdigest()==PQ_V24_PREVIOUS['review_sha256'],
                    'v24 frozen previous v23 raw identity differs')
        prior=json.loads(old_v23_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v23_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v24',PQ_V24_SUCCESSOR,PQ_V24_REVIEW
    if current_v25:
        fail_unless(regular_oid(PQ_V24_SUCCESSOR)==PQ_V25_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V24_REVIEW)==PQ_V25_PREVIOUS['review_blob'],
                    'v25 frozen previous v24 manifest/review differs')
        old_v24_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V24_SUCCESSOR))
        old_v24_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V24_REVIEW))
        fail_unless(hashlib.sha256(old_v24_manifest_raw).hexdigest()==PQ_V25_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v24_review_raw).hexdigest()==PQ_V25_PREVIOUS['review_sha256'],
                    'v25 frozen previous v24 raw identity differs')
        prior=json.loads(old_v24_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v24_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v25',PQ_V25_SUCCESSOR,PQ_V25_REVIEW
    if current_v26:
        fail_unless(regular_oid(PQ_V25_SUCCESSOR)==PQ_V26_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V25_REVIEW)==PQ_V26_PREVIOUS['review_blob'],
                    'v26 frozen previous v25 manifest/review differs')
        old_v25_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V25_SUCCESSOR))
        old_v25_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V25_REVIEW))
        fail_unless(hashlib.sha256(old_v25_manifest_raw).hexdigest()==PQ_V26_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v25_review_raw).hexdigest()==PQ_V26_PREVIOUS['review_sha256'],
                    'v26 frozen previous v25 raw identity differs')
        prior=json.loads(old_v25_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v25_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v26',PQ_V26_SUCCESSOR,PQ_V26_REVIEW
    if current_v27:
        fail_unless(regular_oid(PQ_V26_SUCCESSOR)==PQ_V27_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V26_REVIEW)==PQ_V27_PREVIOUS['review_blob'],
                    'v27 frozen previous v26 manifest/review differs')
        old_v26_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V26_SUCCESSOR))
        old_v26_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V26_REVIEW))
        fail_unless(hashlib.sha256(old_v26_manifest_raw).hexdigest()==PQ_V27_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v26_review_raw).hexdigest()==PQ_V27_PREVIOUS['review_sha256'],
                    'v27 frozen previous v26 raw identity differs')
        prior=json.loads(old_v26_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v26_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v27',PQ_V27_SUCCESSOR,PQ_V27_REVIEW
    if current_v28:
        fail_unless(regular_oid(PQ_V27_SUCCESSOR)==PQ_V28_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V27_REVIEW)==PQ_V28_PREVIOUS['review_blob'],
                    'v28 frozen previous v27 manifest/review differs')
        old_v27_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V27_SUCCESSOR))
        old_v27_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V27_REVIEW))
        fail_unless(hashlib.sha256(old_v27_manifest_raw).hexdigest()==PQ_V28_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v27_review_raw).hexdigest()==PQ_V28_PREVIOUS['review_sha256'],
                    'v28 frozen previous v27 raw identity differs')
        prior=json.loads(old_v27_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v27_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v28',PQ_V28_SUCCESSOR,PQ_V28_REVIEW
    if current_v29:
        fail_unless(regular_oid(PQ_V28_SUCCESSOR)==PQ_V29_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V28_REVIEW)==PQ_V29_PREVIOUS['review_blob'],
                    'v29 frozen previous v28 manifest/review differs')
        old_v28_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V28_SUCCESSOR))
        old_v28_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V28_REVIEW))
        fail_unless(hashlib.sha256(old_v28_manifest_raw).hexdigest()==PQ_V29_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v28_review_raw).hexdigest()==PQ_V29_PREVIOUS['review_sha256'],
                    'v29 frozen previous v28 raw identity differs')
        prior=json.loads(old_v28_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v28_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v29',PQ_V29_SUCCESSOR,PQ_V29_REVIEW
    if current_v30:
        fail_unless(regular_oid(PQ_V29_SUCCESSOR)==PQ_V30_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V29_REVIEW)==PQ_V30_PREVIOUS['review_blob'],
                    'v30 frozen previous v29 manifest/review differs')
        old_v29_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V29_SUCCESSOR))
        old_v29_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V29_REVIEW))
        fail_unless(hashlib.sha256(old_v29_manifest_raw).hexdigest()==PQ_V30_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v29_review_raw).hexdigest()==PQ_V30_PREVIOUS['review_sha256'],
                    'v30 frozen previous v29 raw identity differs')
        prior=json.loads(old_v29_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v29_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v30',PQ_V30_SUCCESSOR,PQ_V30_REVIEW
    if current_v31:
        fail_unless(regular_oid(PQ_V30_SUCCESSOR)==PQ_V31_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V30_REVIEW)==PQ_V31_PREVIOUS['review_blob'],
                    'v31 frozen previous v30 manifest/review differs')
        old_v30_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V30_SUCCESSOR))
        old_v30_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V30_REVIEW))
        fail_unless(hashlib.sha256(old_v30_manifest_raw).hexdigest()==PQ_V31_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v30_review_raw).hexdigest()==PQ_V31_PREVIOUS['review_sha256'],
                    'v31 frozen previous v30 raw identity differs')
        prior=json.loads(old_v30_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v30_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v31',PQ_V31_SUCCESSOR,PQ_V31_REVIEW
    if current_v32:
        fail_unless(regular_oid(PQ_V31_SUCCESSOR)==PQ_V32_PREVIOUS['manifest_blob'] and
                    regular_oid(PQ_V31_REVIEW)==PQ_V32_PREVIOUS['review_blob'],
                    'v32 frozen previous v31 manifest/review differs')
        old_v31_manifest_raw=git_bytes('cat-file','blob',regular_oid(PQ_V31_SUCCESSOR))
        old_v31_review_raw=git_bytes('cat-file','blob',regular_oid(PQ_V31_REVIEW))
        fail_unless(hashlib.sha256(old_v31_manifest_raw).hexdigest()==PQ_V32_PREVIOUS['manifest_sha256'] and
                    hashlib.sha256(old_v31_review_raw).hexdigest()==PQ_V32_PREVIOUS['review_sha256'],
                    'v32 frozen previous v31 raw identity differs')
        prior=json.loads(old_v31_manifest_raw,object_pairs_hook=unique)
        prior_review=json.loads(old_v31_review_raw,object_pairs_hook=unique)
        version,successor_path,review_path='v32',PQ_V32_SUCCESSOR,PQ_V32_REVIEW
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
        if current_v32 or current_v31 or current_v30 or current_v29 or current_v28 or current_v27 or current_v26 or current_v25 or current_v24 or current_v23 or current_v22 or current_v21 or current_v20 or current_v19 or current_v18 or current_v17 or current_v16 or current_v15 or current_v14 or current_v13 or current_v12 or current_v11 or current_v10:
            current = next(version for version, selected in (
                (32, current_v32), (31, current_v31), (30, current_v30), (29, current_v29), (28, current_v28), (27, current_v27), (26, current_v26), (25, current_v25), (24, current_v24), (23, current_v23), (22, current_v22), (21, current_v21), (20, current_v20), (19, current_v19), (18, current_v18), (17, current_v17), (16, current_v16), (15, current_v15), (14, current_v14),
                (13, current_v13), (12, current_v12), (11, current_v11), (10, current_v10))
                if selected)
            prior_identity,exact_count,exact_paths,exact_donors = {
                10:(PQ_V10_PREVIOUS,PQ_V10_ENTRY_COUNT,PQ_V10_DELTA_PATHS,PQ_V10_EXACT_SOURCE_BLOBS),
                11:(PQ_V11_PREVIOUS,PQ_V11_ENTRY_COUNT,PQ_V11_DELTA_PATHS,PQ_V11_EXACT_SOURCE_BLOBS),
                12:(PQ_V12_PREVIOUS,PQ_V12_ENTRY_COUNT,PQ_V12_DELTA_PATHS,PQ_V12_EXACT_SOURCE_BLOBS),
                13:(PQ_V13_PREVIOUS,PQ_V13_ENTRY_COUNT,PQ_V13_DELTA_PATHS,PQ_V13_EXACT_SOURCE_BLOBS),
                14:(PQ_V14_PREVIOUS,PQ_V14_ENTRY_COUNT,PQ_V14_DELTA_PATHS,PQ_V14_EXACT_SOURCE_BLOBS),
                15:(PQ_V15_PREVIOUS,PQ_V15_ENTRY_COUNT,PQ_V15_DELTA_PATHS,PQ_V15_EXACT_SOURCE_BLOBS),
                16:(PQ_V16_PREVIOUS,PQ_V16_ENTRY_COUNT,PQ_V16_DELTA_PATHS,PQ_V16_EXACT_SOURCE_BLOBS),
                17:(PQ_V17_PREVIOUS,PQ_V17_ENTRY_COUNT,PQ_V17_DELTA_PATHS,PQ_V17_EXACT_SOURCE_BLOBS),
                18:(PQ_V18_PREVIOUS,PQ_V18_ENTRY_COUNT,PQ_V18_DELTA_PATHS,PQ_V18_EXACT_SOURCE_BLOBS),
                19:(PQ_V19_PREVIOUS,PQ_V19_ENTRY_COUNT,PQ_V19_DELTA_PATHS,PQ_V19_EXACT_SOURCE_BLOBS),
                20:(PQ_V20_PREVIOUS,PQ_V20_ENTRY_COUNT,PQ_V20_DELTA_PATHS,PQ_V20_EXACT_SOURCE_BLOBS),
                21:(PQ_V21_PREVIOUS,PQ_V21_ENTRY_COUNT,PQ_V21_DELTA_PATHS,PQ_V21_EXACT_SOURCE_BLOBS),
                22:(PQ_V22_PREVIOUS,PQ_V22_ENTRY_COUNT,PQ_V22_DELTA_PATHS,PQ_V22_EXACT_SOURCE_BLOBS),
                23:(PQ_V23_PREVIOUS,PQ_V23_ENTRY_COUNT,PQ_V23_DELTA_PATHS,PQ_V23_EXACT_SOURCE_BLOBS),
                24:(PQ_V24_PREVIOUS,PQ_V24_ENTRY_COUNT,PQ_V24_DELTA_PATHS,PQ_V24_EXACT_SOURCE_BLOBS),
                25:(PQ_V25_PREVIOUS,PQ_V25_ENTRY_COUNT,PQ_V25_DELTA_PATHS,PQ_V25_EXACT_SOURCE_BLOBS),
                26:(PQ_V26_PREVIOUS,PQ_V26_ENTRY_COUNT,PQ_V26_DELTA_PATHS,PQ_V26_EXACT_SOURCE_BLOBS),
                27:(PQ_V27_PREVIOUS,PQ_V27_ENTRY_COUNT,PQ_V27_DELTA_PATHS,PQ_V27_EXACT_SOURCE_BLOBS),
                28:(PQ_V28_PREVIOUS,PQ_V28_ENTRY_COUNT,PQ_V28_DELTA_PATHS,PQ_V28_EXACT_SOURCE_BLOBS),
                29:(PQ_V29_PREVIOUS,PQ_V29_ENTRY_COUNT,PQ_V29_DELTA_PATHS,PQ_V29_EXACT_SOURCE_BLOBS),
                30:(PQ_V30_PREVIOUS,PQ_V30_ENTRY_COUNT,PQ_V30_DELTA_PATHS,PQ_V30_EXACT_SOURCE_BLOBS),
                31:(PQ_V31_PREVIOUS,PQ_V31_ENTRY_COUNT,PQ_V31_DELTA_PATHS,PQ_V31_EXACT_SOURCE_BLOBS),
                32:(PQ_V32_PREVIOUS,PQ_V32_ENTRY_COUNT,PQ_V32_DELTA_PATHS,PQ_V32_EXACT_SOURCE_BLOBS),
            }[current]
            extra_fields={'previous_v'+str(current-1)}
            if current == 20:
                extra_fields.add('source_base_bridge')
            fail_unless(set(successor)==set(prior)|extra_fields and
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
                         11:PQ_V12_PREVIOUS,12:PQ_V13_PREVIOUS,13:PQ_V14_PREVIOUS,
                         14:PQ_V15_PREVIOUS,15:PQ_V16_PREVIOUS,16:PQ_V17_PREVIOUS,17:PQ_V18_PREVIOUS,18:PQ_V19_PREVIOUS,19:PQ_V20_PREVIOUS,20:PQ_V21_PREVIOUS,21:PQ_V22_PREVIOUS,22:PQ_V23_PREVIOUS,23:PQ_V24_PREVIOUS,24:PQ_V25_PREVIOUS,25:PQ_V26_PREVIOUS,26:PQ_V27_PREVIOUS,27:PQ_V28_PREVIOUS,28:PQ_V29_PREVIOUS,29:PQ_V30_PREVIOUS,30:PQ_V31_PREVIOUS,31:PQ_V32_PREVIOUS}
            fail_unless(all(successor.get('previous_v'+str(v))==envelopes[v]
                            for v in range(2,current)),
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
            if current == 20:
                fail_unless(set(new_map)==set(old_map)|PQ_V20_ADDED_SOURCE_PATHS,
                            'v20 exact newly reviewed source coverage differs')
                fail_unless(set(exact_donors)==exact_paths-PQ_V20_CYCLIC_SOURCE_PATHS,
                            'v20 complete non-cyclic donor roster differs')
                fail_unless(successor.get('source_base_bridge')==PQ_V20_SOURCE_BASE_BRIDGE,
                            'v20 source base bridge identity differs')
                fail_unless(not exact_paths & set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                            'v20 source delta cannot rewrite the frozen document bridge')
            if current == 21:
                fail_unless(set(new_map)==set(old_map)|PQ_V21_ADDED_SOURCE_PATHS,
                            'v21 exact newly reviewed source coverage differs')
                fail_unless(set(exact_donors)==exact_paths-PQ_V21_CYCLIC_SOURCE_PATHS,
                            'v21 complete non-cyclic donor roster differs')
                fail_unless(successor.get('source_base_bridge')==prior.get('source_base_bridge')
                            ==PQ_V20_SOURCE_BASE_BRIDGE,
                            'v21 frozen historical source base bridge differs')
                fail_unless(not exact_paths & set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                            'v21 source delta cannot rewrite the frozen document bridge')
            if current == 22:
                fail_unless(set(new_map)==set(old_map)|PQ_V22_ADDED_SOURCE_PATHS,
                            'v22 exact newly reviewed source coverage differs')
                fail_unless(set(exact_donors)==exact_paths-PQ_V22_CYCLIC_SOURCE_PATHS,
                            'v22 complete non-cyclic donor roster differs')
                fail_unless(successor.get('source_base_bridge')==prior.get('source_base_bridge')
                            ==PQ_V20_SOURCE_BASE_BRIDGE,
                            'v22 frozen historical source base bridge differs')
                fail_unless(not exact_paths & set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                            'v22 source delta cannot rewrite the frozen document bridge')
            if current == 23:
                fail_unless(set(new_map)==set(old_map)|PQ_V23_ADDED_SOURCE_PATHS,
                            'v23 exact newly reviewed source coverage differs')
                fail_unless(set(exact_donors)==exact_paths-PQ_V23_CYCLIC_SOURCE_PATHS,
                            'v23 complete non-cyclic donor roster differs')
                fail_unless(successor.get('source_base_bridge')==prior.get('source_base_bridge')
                            ==PQ_V20_SOURCE_BASE_BRIDGE,
                            'v23 frozen historical source base bridge differs')
                fail_unless(not exact_paths & set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                            'v23 source delta cannot rewrite the frozen document bridge')
            if current == 24:
                fail_unless(set(new_map)==set(old_map)|PQ_V24_ADDED_SOURCE_PATHS,
                            'v24 exact newly reviewed source coverage differs')
                fail_unless(set(exact_donors)==exact_paths-PQ_V24_CYCLIC_SOURCE_PATHS,
                            'v24 complete non-cyclic donor roster differs')
                fail_unless(successor.get('source_base_bridge')==prior.get('source_base_bridge')
                            ==PQ_V20_SOURCE_BASE_BRIDGE,
                            'v24 frozen historical source base bridge differs')
                fail_unless(not exact_paths & set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                            'v24 source delta cannot rewrite the frozen document bridge')
            if current == 25:
                fail_unless(set(new_map)==set(old_map)|PQ_V25_ADDED_SOURCE_PATHS,
                            'v25 exact newly reviewed source coverage differs')
                fail_unless(set(exact_donors)==exact_paths-PQ_V25_CYCLIC_SOURCE_PATHS,
                            'v25 complete non-cyclic donor roster differs')
                fail_unless(successor.get('source_base_bridge')==prior.get('source_base_bridge')
                            ==PQ_V20_SOURCE_BASE_BRIDGE,
                            'v25 frozen historical source base bridge differs')
                fail_unless(not exact_paths & set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                            'v25 source delta cannot rewrite the frozen document bridge')
            if current == 26:
                fail_unless(set(new_map)==set(old_map)|PQ_V26_ADDED_SOURCE_PATHS,
                            'v26 exact newly reviewed source coverage differs')
                fail_unless(set(exact_donors)==exact_paths-PQ_V26_CYCLIC_SOURCE_PATHS,
                            'v26 complete non-cyclic donor roster differs')
                fail_unless(successor.get('source_base_bridge')==prior.get('source_base_bridge')
                            ==PQ_V20_SOURCE_BASE_BRIDGE,
                            'v26 frozen historical source base bridge differs')
                fail_unless(not exact_paths & set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                            'v26 source delta cannot rewrite the frozen document bridge')
            if current == 27:
                fail_unless(set(new_map)==set(old_map)|PQ_V27_ADDED_SOURCE_PATHS,
                            'v27 exact newly reviewed source coverage differs')
                fail_unless(set(exact_donors)==exact_paths-PQ_V27_CYCLIC_SOURCE_PATHS,
                            'v27 complete non-cyclic donor roster differs')
                fail_unless(successor.get('source_base_bridge')==prior.get('source_base_bridge')
                            ==PQ_V20_SOURCE_BASE_BRIDGE,
                            'v27 frozen historical source base bridge differs')
                fail_unless(not exact_paths & set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                            'v27 source delta cannot rewrite the frozen document bridge')
            if current == 28:
                fail_unless(set(new_map)==set(old_map)|PQ_V28_ADDED_SOURCE_PATHS,
                            'v28 exact newly reviewed source coverage differs')
                fail_unless(set(exact_donors)==exact_paths-PQ_V28_CYCLIC_SOURCE_PATHS,
                            'v28 complete non-cyclic donor roster differs')
                fail_unless(successor.get('source_base_bridge')==prior.get('source_base_bridge')
                            ==PQ_V20_SOURCE_BASE_BRIDGE,
                            'v28 frozen historical source base bridge differs')
                fail_unless(not exact_paths & set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                            'v28 source delta cannot rewrite the frozen document bridge')
            if current == 29:
                fail_unless(set(new_map)==set(old_map)|PQ_V29_ADDED_SOURCE_PATHS,
                            'v29 exact newly reviewed source coverage differs')
                fail_unless(set(exact_donors)==exact_paths-PQ_V29_CYCLIC_SOURCE_PATHS,
                            'v29 complete non-cyclic donor roster differs')
                fail_unless(successor.get('source_base_bridge')==prior.get('source_base_bridge')
                            ==PQ_V20_SOURCE_BASE_BRIDGE,
                            'v29 frozen historical source base bridge differs')
                fail_unless(not exact_paths & set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                            'v29 source delta cannot rewrite the frozen document bridge')
            if current == 30:
                fail_unless(set(new_map)==set(old_map)|PQ_V30_ADDED_SOURCE_PATHS,
                            'v30 exact newly reviewed source coverage differs')
                fail_unless(set(exact_donors)==exact_paths-PQ_V30_CYCLIC_SOURCE_PATHS,
                            'v30 complete non-cyclic donor roster differs')
                fail_unless(successor.get('source_base_bridge')==prior.get('source_base_bridge')
                            ==PQ_V20_SOURCE_BASE_BRIDGE,
                            'v30 frozen historical source base bridge differs')
                fail_unless(not exact_paths & set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                            'v30 source delta cannot rewrite the frozen document bridge')
            if current == 31:
                fail_unless(set(new_map)==set(old_map)|PQ_V31_ADDED_SOURCE_PATHS,
                            'v31 exact newly reviewed source coverage differs')
                fail_unless(set(exact_donors)==exact_paths-PQ_V31_CYCLIC_SOURCE_PATHS,
                            'v31 complete non-cyclic donor roster differs')
                fail_unless(successor.get('source_base_bridge')==prior.get('source_base_bridge')
                            ==PQ_V20_SOURCE_BASE_BRIDGE,
                            'v31 frozen historical source base bridge differs')
                fail_unless(not exact_paths & set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                            'v31 source delta cannot rewrite the frozen document bridge')
            if current == 32:
                fail_unless(set(new_map)==set(old_map)|PQ_V32_ADDED_SOURCE_PATHS,
                            'v32 exact newly reviewed source coverage differs')
                fail_unless(set(exact_donors)==exact_paths-PQ_V32_CYCLIC_SOURCE_PATHS,
                            'v32 complete non-cyclic donor roster differs')
                fail_unless(successor.get('source_base_bridge')==prior.get('source_base_bridge')
                            ==PQ_V20_SOURCE_BASE_BRIDGE,
                            'v32 frozen historical source base bridge differs')
                fail_unless(not exact_paths & set(PQ_V20_SOURCE_BASE_BRIDGE['added_paths']),
                            'v32 source delta cannot rewrite the frozen document bridge')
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
            if current_v32 or current_v31 or current_v30 or current_v29 or current_v28 or current_v27 or current_v26 or current_v25 or current_v24 or current_v23 or current_v22 or current_v21 or current_v20 or current_v19 or current_v18 or current_v17 or current_v16 or current_v15 or current_v14 or current_v13 or current_v12 or current_v11:
                executed='scripts/ci/project_boundary.py'
                raw_executed=(ROOT/executed).read_bytes()
                executed_oid=hashlib.sha1(b'blob '+str(len(raw_executed)).encode()+b'\0'+raw_executed).hexdigest()
                fail_unless(not (ROOT/executed).is_symlink() and executed_oid==regular_oid(executed),
                            'executed publication guard differs from selected source')
                # V15 and its explicit successors preserve the owner-cleared
                # empty README. Older routes retain their frozen V11 identity.
                expected_readme = (PQ_V15_EXACT_SOURCE_BLOBS['README.md'] if current_v15
                                   else PQ_V11_EXACT_SOURCE_BLOBS['README.md'])
                fail_unless(new.get('README.md',{}).get('old_blob') is None and
                            new.get('README.md',{}).get('new_blob')==expected_readme,
                            ('v15 exact owner-cleared README coverage differs' if current_v15
                             else 'v11 exact new-only README coverage differs'))
                checkpoint_previous=prior_identity
                if current == 20:
                    checkpoint_previous=require_source_base_bridge(
                        prior_identity,PQ_V20_SOURCE_BASE_BRIDGE,git_bytes,fail_unless)
                elif current == 21:
                    checkpoint_previous=require_v21_source_base(
                        prior_identity,PQ_V20_PREVIOUS,PQ_V20_SOURCE_BASE_BRIDGE,git_bytes,fail_unless)
                elif current == 22:
                    checkpoint_previous=require_v22_source_base(
                        prior_identity,PQ_V20_PREVIOUS,PQ_V20_SOURCE_BASE_BRIDGE,git_bytes,fail_unless)
                elif current == 23:
                    checkpoint_previous=require_v23_source_base(
                        prior_identity,PQ_V20_PREVIOUS,PQ_V20_SOURCE_BASE_BRIDGE,git_bytes,fail_unless)
                elif current == 24:
                    checkpoint_previous=require_v24_source_base(
                        prior_identity,PQ_V20_PREVIOUS,PQ_V20_SOURCE_BASE_BRIDGE,git_bytes,fail_unless)
                elif current == 25:
                    checkpoint_previous=require_v25_source_base(
                        prior_identity,PQ_V20_PREVIOUS,PQ_V20_SOURCE_BASE_BRIDGE,git_bytes,fail_unless)
                elif current == 26:
                    checkpoint_previous=require_v26_source_base(
                        prior_identity,PQ_V20_PREVIOUS,PQ_V20_SOURCE_BASE_BRIDGE,git_bytes,fail_unless)
                elif current == 27:
                    checkpoint_previous=require_v27_source_base(
                        prior_identity,PQ_V20_PREVIOUS,PQ_V20_SOURCE_BASE_BRIDGE,git_bytes,fail_unless)
                elif current == 28:
                    checkpoint_previous=require_v28_source_base(
                        prior_identity,PQ_V20_PREVIOUS,PQ_V20_SOURCE_BASE_BRIDGE,git_bytes,fail_unless)
                elif current == 29:
                    checkpoint_previous=require_v29_source_base(
                        prior_identity,PQ_V20_PREVIOUS,PQ_V20_SOURCE_BASE_BRIDGE,git_bytes,fail_unless)
                elif current == 30:
                    checkpoint_previous=require_v30_source_base(
                        prior_identity,PQ_V20_PREVIOUS,PQ_V20_SOURCE_BASE_BRIDGE,git_bytes,fail_unless)
                elif current == 31:
                    checkpoint_previous=require_v31_source_base(
                        prior_identity,PQ_V20_PREVIOUS,PQ_V20_SOURCE_BASE_BRIDGE,git_bytes,fail_unless)
                elif current == 32:
                    checkpoint_previous=require_v32_source_base(
                        prior_identity,PQ_V20_PREVIOUS,PQ_V20_SOURCE_BASE_BRIDGE,git_bytes,fail_unless)
                require_source_checkpoint(mode,head,successor,ledger,git_bytes,regular_oid,fail_unless,
                                          checkpoint_previous,exact_paths,{successor_path,review_path})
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
