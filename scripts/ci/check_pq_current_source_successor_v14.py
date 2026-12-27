#!/usr/bin/env python3
"""Exact V14 continuation of the public immutable V2 through V12 source chain.

V14 names public V12 as its direct predecessor. The separate unpublished V13
is neither an ancestor requirement nor an admitted marker. A finite reviewed
source checkpoint and its exact metadata-only child remain mandatory. Source
identity confers no cryptographic, private-evidence or production qualification.
The original complete private validator is retained as a separate explicit
entry. Structural verification never claims that validator was executed.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess
import sys
import check_pq_current_source_successor_v12 as v12
v11=v12.v11
v10=v11.v10
v9=v10.v9
v8=v9.v8
v7=v8.v7
v6=v7.v6
v5=v6.v5
v4=v5.v4
v3=v4.v3

v2=v3.v2
original=v3.original
require,canonical,sha=v3.require,v3.canonical,v3.sha
strict_json,exact_fields,digest=v3.strict_json,v3.exact_fields,v3.digest
safe_source,SuccessorError=v3.safe_source,v3.SuccessorError
HEX40,HEX64=v3.HEX40,v3.HEX64
HISTORICAL_CORPUS_COMMIT,HISTORICAL_CORPUS_BLOB=v3.HISTORICAL_CORPUS_COMMIT,v3.HISTORICAL_CORPUS_BLOB
REVIEWED_PREDECESSOR_BLOB,PROVIDER_PROFILE=v3.REVIEWED_PREDECESSOR_BLOB,v3.PROVIDER_PROFILE
NEW_FORMAL_SOURCE_PATHS,NEW_FORMAL_CONFIG_PATH=v3.NEW_FORMAL_SOURCE_PATHS,v3.NEW_FORMAL_CONFIG_PATH
NEW_RETAINED_HOST_SOURCE_PATHS=v3.NEW_RETAINED_HOST_SOURCE_PATHS
NEW_CURRENT_HOST_LOCK_BLOBS=v3.NEW_CURRENT_HOST_LOCK_BLOBS
NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS=v3.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS
NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS=v3.NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS
NEW_TAIL_CONFIDENCE_FORMAL_BLOBS=v3.NEW_TAIL_CONFIDENCE_FORMAL_BLOBS
NEW_W1_RECEIPT_FORMAL_BLOBS=v3.NEW_W1_RECEIPT_FORMAL_BLOBS
NEW_JOINT_LIFETIME_FORMAL_BLOBS=v3.NEW_JOINT_LIFETIME_FORMAL_BLOBS
NEW_NATIVE_CREDIT_FORMAL_BLOBS=v3.NEW_NATIVE_CREDIT_FORMAL_BLOBS
NEW_REVOCATION_FORMAL_BLOBS=v3.NEW_REVOCATION_FORMAL_BLOBS
NEW_MM3_QUALIFICATION_BLOBS=v3.NEW_MM3_QUALIFICATION_BLOBS
SCHEMA="trnm-pq-current-source-successor-v14"
REVIEW_SCHEMA="trnm-pq-current-source-successor-review-v14"
MANIFEST="config/pon/pq-current-source-successor-v14.json"
REVIEW_LEDGER="docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V14.json"
PREVIOUS_V2=v3.PREVIOUS_V2
PREVIOUS_V3={
    "commit":"91fa7f9b46085e0de5ac86ec05570e65043acc80",
    "tree":"37483d09be1a5fb0226342cddecd39bbbab1e890",
    "manifest_blob":"9de7a58896ec8554eee33c6476857b9e2f6cd162",
    "manifest_sha256":"96f4b6ddd1f2d31d1bb5b942fb2d29523c78b0efc49017386542314f48c5ec7c",
    "review_blob":"baf88a8fddab2c6000846951bf90faf102316c54",
    "review_sha256":"9d0cfe56cdf19dcb99c110ffe4812cc07b5d1ee28f80ae07b5f1a795e2ce3526",
    "current_delta_sha256":"520504246ae2026ff01d2ecc85b01a03ffe581a14a978150410adb26da499bdf",
    "exact_entry_count":539,
}
# Final reviewed exact V4 path roster and donor blob identities, not a
# generic new source family allowlist. The two V4 checker/test self paths
# are independently bound by the manifest and separately supplied delta hash.
NEW_MM3_REPLAY_QUALIFICATION_BLOBS = {
    "qualification/decentralized_learning_20261205/cell_relation_cost/compare_packing.py": "fddfb4b1d40b052de30bfbc754503003698ae70f",
    "qualification/decentralized_learning_20261205/cell_relation_cost/test_packed_comparison.py": "d1e310330c30c5337da435c65c9666e0faa21451"
}
PREVIOUS_V4 = {
    "commit": "fced39a872dafebc2e3b5f83e6c34d6c11d84f71",
    "current_delta_sha256": "6014112fdbaa83eebb1d65124f99b3ced3fa0a48df46e478ed8cb04fdaee4a9d",
    "exact_entry_count": 603,
    "manifest_blob": "3c44d00ef196d0ee16f9c12140e3c6eb74e7c39b",
    "manifest_sha256": "6a74ad6a384b18987596eaa95502900212a4bccd40c9f47c175628c2dc872b29",
    "review_blob": "4c8a3555a219dfa1b14318b015373f920d41f799",
    "review_sha256": "6d1d802bb77cee359e5b9839403dea980cb1fbcc445ff715def26b93cec858b6",
    "tree": "8c93a09fdb826fa489061635118168dbd336ab68"
}
PREVIOUS_V5 = {
    "commit": "953114a9050953d57919ac002bd0c17dc15dfae1",
    "current_delta_sha256": "df072c6582f8c2be8469dc1af4c270bab7252f9391fcae212e8f40de11bc2280",
    "exact_entry_count": 606,
    "manifest_blob": "8f22d6bb1a8212253a05e85b324eb9f812816e68",
    "manifest_sha256": "45dd4997250b9802834fdda1fe1d5ef87b188f125ae987318ccf2c47153b9579",
    "review_blob": "01c7b5f0518e0444a57bb25a131a24e94c1f06df",
    "review_sha256": "30390eb524ad587797b16332ee4f0fc2f8c0fb991bf1f3965f068f8f00e9eccc",
    "tree": "876399e6e40e0abcf05e0a5807d0cc4f1a81678c"
}
PREVIOUS_V6 = {
    "commit": "21bae55ba7da08f79ac015caa4fdc52ea333d55c",
    "current_delta_sha256": "8e8b9891665b1be3d91ecab877ca9bcdb4a282d2bd5a939f74295a496109709e",
    "exact_entry_count": 608,
    "manifest_blob": "6dec9360549d0ab54a0a27d6895ac0d820151a3d",
    "manifest_sha256": "07f4ddcb0203168cfe771a1dad41adf8e4e5eb05d66e662e498beaf71d5612e2",
    "review_blob": "5fa98bdd373969b55804dca0a58a447642997807",
    "review_sha256": "d0b45c4bf134f822b674ee07fcdc3142fb57c595a261637f13d975bb8bff26cb",
    "tree": "015ecf5b1bbd34f456684b6cfbdd2535026a8c13"
}
PREVIOUS_V7 = {
    "commit": "85e6cfd547bc92c9f7c3d91d0bedadd24a277232",
    "current_delta_sha256": "cb4d537513fcd87aaae4ca712931babc572603dda9cccdb5f4405a1ee4e3b247",
    "exact_entry_count": 611,
    "manifest_blob": "2d424d5ccfc360979862dadbff13f57e67180297",
    "manifest_sha256": "2de5cf385c3e8626d49a334dcf6f282af8bd77ec7dff6a41d84083ee8734bb7c",
    "review_blob": "b129314b10cc2d7b85d5de092f2f13a328830911",
    "review_sha256": "70cdbb20c301611f7927fed067c24b2072cc5a4046eff481f490dc59dca4de44",
    "tree": "301db19dc1b62bb56531bb2e52df1f09596d5d0b"
}
PREVIOUS_V8 = {
    "commit": "56b7bce07de87ad83a063769ed6b27cc92496086",
    "current_delta_sha256": "1d57ff5f255bf8f04e096b953800096eea1ac617e8e999a15c20312610146ec9",
    "exact_entry_count": 616,
    "manifest_blob": "638f038b29dc9e00700c76408b4bec381347f5f9",
    "manifest_sha256": "8ed3d49f3a2f1edcd436b26549a4abfeba512b0468c978d7f55dda8aeb7c3c32",
    "review_blob": "706a2a345908876fd15153bf2a05ecae9e175b63",
    "review_sha256": "3871eaea1fb0512bcf9c0849cf6f7b158335ddd80996fdf0edf6ccb1ff6a16b6",
    "tree": "84099909dbc47dfc4b2ec3307bc28739d447fc69"
}
PREVIOUS_V9 = {
    "commit": "800125f7ef772c33ad41270e190828332d40fea5",
    "current_delta_sha256": "61cff23afc9ac3bf312f3190b7ff75655547137dae47fae118d4aeab06e1edee",
    "exact_entry_count": 626,
    "manifest_blob": "bc805a41fdfa5d01da79f21c6f6264e24f18878a",
    "manifest_sha256": "1f1b4b9072f3059d9eab72833f5ad1d46de30bce3d6903394432b63f817d64d2",
    "review_blob": "8806de73c592b661c6e3fc172d014e5eedcb9b80",
    "review_sha256": "38c3ea774aadb45f51db658a26ee691ab8843ddad47960a5bc61bf785315fdfc",
    "tree": "1368ae1b38f6a74c4d0f0ac309a2d8f00d3f8dda"
}
PREVIOUS_V10 = {'commit': '7f00287d4b0a1a6af9bc55d33b002afc1de5556c', 'tree': '61d589a3f3803d3a5d2cf4dde7c6987d912e8c51', 'manifest_blob': 'e71397bb3487a084afc6648fe64de4dc7f1d612c', 'manifest_sha256': 'd79b7ce224c46a9e9a2b0c8618dc4afba99fbfcca56dade24c957518f1748329', 'review_blob': '3b2de9648d86b9ce966d2bd73735c4e525093a36', 'review_sha256': '6d5d9c1be315b2c1cf901dd2a2a87649553c1d1306f628d4ce0fd6775578a2b9', 'current_delta_sha256': '27241d7473147b9e4ec1f7a290d702d5c973221961b9fae2762b15b4807285ca', 'exact_entry_count': 642}
PREVIOUS_V11 = {'commit': '66585be5b018df47fcc005ea9cb9ef544dd3e88d', 'tree': 'd21ed868cdca076817ba0cdb8f004fd1bcda58ed', 'manifest_blob': '1e6ff12f74714d4da5a999fc2b11ca89bcc62284', 'review_blob': 'f13048c5a49139311edf26c2b5653578eac30d06', 'manifest_sha256': 'a1311ff2aef59121b3c835bd85e587a9f7e07f697276489b95d02c72ae140e46', 'review_sha256': 'f13a11f03a11f7c6b34092a6fa1340d18afaa57cd675044f9d0a9eee3b9b7d17', 'current_delta_sha256': 'c330312744cb4ab05664f98c9b091e9968d6192dbb14fbf78921b2218cd449b0', 'exact_entry_count': 645}
PREVIOUS_V12 = {
    "commit": "7036395693dc3d8512d6fe15b41281c0254c8afe",
    "tree": "75cb3be97c47080e2cadd2ce17acdd3b22778ce5",
    "manifest_blob": "5efce7a9a563cbf090579b537a9909ff0105e2d4",
    "manifest_sha256": "e2abfa5455c6b9a956b8096ff3aeabe516d42a9ab8751045c42e5f4593029051",
    "review_blob": "1ea818be8aedfa750586e539ca0a8e888159cb8d",
    "review_sha256": "bd2adff1119004e63aecfb251ef15f3f5b3fa9ec6f402473558609270721595c",
    "current_delta_sha256": "715319a7c2afa1e85397969544a748e392e9af913e3d968b6ed75a2824645b61",
    "exact_entry_count": 650,
}
CURRENT_DELTA_PATHS = frozenset(['docs/audit/20261227-consensus.md',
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
EXACT_DONOR_CURRENT_BLOBS = {'docs/audit/20261227-consensus.md': '74cf44a939f450204affaa717644f3ae552e01e1',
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
NEW_CURRENT_DOCUMENT_BLOBS = {'README.md': 'bc88ace802b1c68fadfad43553c573962b07e822', 'docs/audit/CELL_TRAJECTORY_CIRCUIT_AUDIT_20261227.md': '27ec71abbd84af688cf10fbccc652beaffdd845a'}
MAX_ADVANCEMENTS = 721

SELF_BOUND_SOURCE_PATHS = frozenset({
    "scripts/ci/check_pq_current_source_successor_v14.py",
    "scripts/ci/test_pq_current_source_successor_v14.py",
    "scripts/ci/project_boundary.py",
    "scripts/ci/test_project_boundary.py",
})


def require_frozen_scope():
    """An unfinished binding refuses; there is no permissive development mode."""
    require(type(CURRENT_DELTA_PATHS) is frozenset and bool(CURRENT_DELTA_PATHS)
            and type(EXACT_DONOR_CURRENT_BLOBS) is dict and bool(EXACT_DONOR_CURRENT_BLOBS)
            and type(MAX_ADVANCEMENTS) is int and MAX_ADVANCEMENTS > PREVIOUS_V12["exact_entry_count"],
            "V14 source binding is not frozen")
    require(SELF_BOUND_SOURCE_PATHS <= CURRENT_DELTA_PATHS
            and set(EXACT_DONOR_CURRENT_BLOBS) == CURRENT_DELTA_PATHS - SELF_BOUND_SOURCE_PATHS
            and not {MANIFEST, REVIEW_LEDGER} & CURRENT_DELTA_PATHS
            and not any(path.startswith(("formal/", "qualification/", "evidence/"))
                        for path in CURRENT_DELTA_PATHS),
            "V14 frozen source scope is inconsistent")
    for blob in EXACT_DONOR_CURRENT_BLOBS.values():
        digest(blob, HEX40, "frozen V14 donor blob")


def _validate_current(predecessor, manifest, review):
    """Check structural and exact review correspondence; no source-byte claims."""
    require_frozen_scope()
    exact_fields(manifest, ("schema","status","historical_corpus_commit",
                            "historical_corpus_blob","predecessor_corpus_blob",
                            "reviewed_source_commit","reviewed_source_tree",
                            "source_advancements","new_coverage_paths",
                            "review_ledger_sha256","provider_contract","qualification","previous_v2","previous_v3","previous_v4","previous_v5","previous_v6","previous_v7","previous_v8","previous_v9","previous_v10","previous_v11","previous_v12","current_delta_sha256"), "successor")
    require(manifest["schema"]==SCHEMA and manifest["status"]=="research-only-hold-no-go",
            "unsupported current successor status")
    require(manifest["historical_corpus_commit"]==HISTORICAL_CORPUS_COMMIT
            and manifest["historical_corpus_blob"]==HISTORICAL_CORPUS_BLOB
            and manifest["predecessor_corpus_blob"]==REVIEWED_PREDECESSOR_BLOB,
            "historical/predecessor identity changed")
    for key in ("reviewed_source_commit","reviewed_source_tree"):
        digest(manifest[key],HEX40,key)
    require(canonical(manifest["provider_contract"])==canonical(PROVIDER_PROFILE),
            "unreviewed current canonical provider profile")
    q={"historical_corpus_qualified":False,"whole_chain_pq_qualified":False,
       "cryptographic_acceptance":False,"production_activation":False,
       "public_projection_substitutes_original":False}
    require(canonical(manifest["qualification"])==canonical(q),"qualification promotion")
    require(predecessor.get("schema")=="trnm-pq-cross-branch-corpus-v1"
            and predecessor.get("status")=="research-only-hold-no-go",
            "invalid predecessor HOLD corpus")
    pins=predecessor.get("pinned_blobs");required=predecessor.get("required_paths")
    require(type(pins) is dict and type(required) is list and set(required)<=set(pins),
            "invalid predecessor roster")
    diff,new=manifest["source_advancements"],manifest["new_coverage_paths"]
    require(type(diff) is dict and type(new) is dict and len(diff)+len(new)==MAX_ADVANCEMENTS
            and not set(diff)&set(new), "invalid successor path roster")
    require(set(diff)<=set(pins) and not set(new)&set(pins),
            "old pin omitted or replaced by new-path declaration")
    # This isolated opt-in scope is complete or absent, never a partial claim.
    # All pre-existing formal pins still follow the original frozen rule below.
    selected_formal = set(new) & NEW_FORMAL_SOURCE_PATHS
    require(not selected_formal or selected_formal == NEW_FORMAL_SOURCE_PATHS,
            "incomplete isolated new formal source coverage")
    require((NEW_FORMAL_CONFIG_PATH in new) == bool(selected_formal),
            "isolated new formal source/configuration correspondence differs")
    selected_retained_host = set(new) & NEW_RETAINED_HOST_SOURCE_PATHS
    require(not selected_retained_host or selected_retained_host == NEW_RETAINED_HOST_SOURCE_PATHS,
            "incomplete distinct retained-host source coverage")
    for group in (NEW_CURRENT_HOST_LOCK_BLOBS, NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS,
                  NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS, NEW_TAIL_CONFIDENCE_FORMAL_BLOBS,
                  NEW_W1_RECEIPT_FORMAL_BLOBS, NEW_JOINT_LIFETIME_FORMAL_BLOBS,
                  NEW_NATIVE_CREDIT_FORMAL_BLOBS, NEW_REVOCATION_FORMAL_BLOBS,
                  NEW_MM3_QUALIFICATION_BLOBS, NEW_MM3_REPLAY_QUALIFICATION_BLOBS,
                  NEW_CURRENT_DOCUMENT_BLOBS):
        selected = set(new) & set(group)
        require(not selected or selected == set(group),
                "incomplete exact new-only reviewed source group")
        for path in selected:
            require(type(new[path]) is dict and new[path].get("new_blob") == group[path],
                    "exact new-only reviewed source blob differs")
    require(bool(set(new) & set(NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS))
            == bool(set(new) & set(NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS)),
            "current utility and attribution scopes must be reviewed together")
    digest(manifest["review_ledger_sha256"],HEX64,"review ledger identity")
    exact_fields(review,("schema","reviewed_source_commit","reviewed_source_tree","rows","receipt_index"),"review")
    require(review["schema"]==REVIEW_SCHEMA and
            review["reviewed_source_commit"]==manifest["reviewed_source_commit"] and
            review["reviewed_source_tree"]==manifest["reviewed_source_tree"],
            "review/source identity mismatch")
    rows=review["rows"]
    require(type(rows) is dict and set(rows)==set(diff)|set(new),"unreviewed/extra path")
    receipt_index=review["receipt_index"]
    require(type(receipt_index) is dict and 0<len(receipt_index)<=MAX_ADVANCEMENTS*8,
            "missing/excessive independent receipt index")
    for identity,record in receipt_index.items():
        digest(identity,HEX64,"receipt identity")
        exact_fields(record,("kind","scope","tested_source_commit","log_sha256",
                             "observation","limitations"),"receipt contents")
        require(sha(canonical(record))==identity,"receipt contents differ from bound identity")
        require(record["kind"] in ("actual-test-log-digest","test-observation-without-raw-log",
                                   "manual-static-delta-review"),"unknown validation evidence kind")
        require(type(record["scope"]) is str and 10<=len(record["scope"])<=300,
                "invalid receipt scope")
        if record["tested_source_commit"] is not None:
            digest(record["tested_source_commit"],HEX40,"tested receipt source commit")
        if record["kind"]=="actual-test-log-digest":
            digest(record["log_sha256"],HEX64,"actual raw log digest")
        else:
            require(record["log_sha256"] is None,"non-log observation cannot claim raw log digest")
        for key in ("observation","limitations"):
            require(type(record[key]) is str and 10<=len(record[key])<=4000,
                    "missing receipt observation or limitations")
    used_receipts=set()
    merged=dict(pins)
    for path,pin in sorted({**diff,**new}.items()):
        require(safe_source(path) or (path in new and path in
                (NEW_FORMAL_SOURCE_PATHS | NEW_RETAINED_HOST_SOURCE_PATHS
                 | set(NEW_CURRENT_HOST_LOCK_BLOBS) | set(NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS)
                 | set(NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS) | set(NEW_TAIL_CONFIDENCE_FORMAL_BLOBS)
                 | set(NEW_W1_RECEIPT_FORMAL_BLOBS) | set(NEW_JOINT_LIFETIME_FORMAL_BLOBS)
                 | set(NEW_NATIVE_CREDIT_FORMAL_BLOBS)
                 | set(NEW_REVOCATION_FORMAL_BLOBS) | set(NEW_MM3_QUALIFICATION_BLOBS)
                 | set(NEW_MM3_REPLAY_QUALIFICATION_BLOBS) | set(NEW_CURRENT_DOCUMENT_BLOBS))),
                "non-current-source/evidence advancement refused")
        exact_fields(pin,("old_blob","new_blob","review_row_sha256"),"path binding")
        digest(pin["new_blob"],HEX40,"new Git blob")
        digest(pin["review_row_sha256"],HEX64,"review row identity")
        require(pin["old_blob"]==pins.get(path) and pin["new_blob"]!=pin["old_blob"],
                "wrong original pin or unchanged advancement")
        row=rows[path]
        exact_fields(row,("path","old_blob","new_blob","origin_commit",
                          "source_diff_sha256","review_scope","review_notes",
                          "validation_receipts"),"review row")
        require(row["path"]==path and row["old_blob"]==pin["old_blob"] and
                row["new_blob"]==pin["new_blob"] and
                sha(canonical(row))==pin["review_row_sha256"],
                "review row not bound to exact path identities")
        digest(row["origin_commit"],HEX40,"review origin")
        digest(row["source_diff_sha256"],HEX64,"exact source delta")
        require(row["review_scope"]=="current-source-identity-and-bounded-review",
                "unsupported review scope")
        require(type(row["review_notes"]) is str and 20<=len(row["review_notes"])<=4000,
                "missing path review explanation")
        receipts=row["validation_receipts"]
        require(type(receipts) is list and 0<len(receipts)<=32,"missing validation receipts")
        for r in receipts:
            exact_fields(r,("scope","sha256"),"validation receipt")
            require(type(r["scope"]) is str and 10<=len(r["scope"])<=300,"invalid receipt scope")
            digest(r["sha256"],HEX64,"validation receipt digest")
            require(r["sha256"] in receipt_index and
                    receipt_index[r["sha256"]]["scope"]==r["scope"],
                    "unbound or mismatched validation receipt")
            used_receipts.add(r["sha256"])
        merged[path]=pin["new_blob"]
    require(used_receipts==set(receipt_index),"unused review receipt")
    result=dict(predecessor)
    result["pinned_blobs"]=merged
    result["required_paths"]=required+sorted(new)
    historic=predecessor.get("native_network_owner_slice_v2")
    require(type(historic) is dict and
            historic.get("canonical_provider")==PROVIDER_PROFILE["historical_provider"],
            "historical provider contract identity differs")
    candidate=dict(historic)
    candidate["canonical_provider"]=PROVIDER_PROFILE["current_provider"]
    result["native_network_owner_slice_v2"]=candidate
    require(all(result[k]==predecessor[k] for k in predecessor if k not in
                ("pinned_blobs","required_paths","native_network_owner_slice_v2")),
            "predecessor semantic declaration changed")
    require({k for k in historic if historic[k]!=candidate[k]}=={"canonical_provider"},
            "non-provider historical contract field changed")
    require(all(merged[p]==oid for p,oid in pins.items() if p.startswith(("evidence/","formal/","qualification/"))),
            "historical pin substituted")
    return result




path_blob_roster=v3.path_blob_roster


def delta_map(prior_manifest,current_manifest):
    prior,now=path_blob_roster(prior_manifest),path_blob_roster(current_manifest)
    require(set(prior)<=set(now),"previous v12 reviewed path omitted")
    return {p:{"previous_blob":prior.get(p),"current_blob":blob}
            for p,blob in now.items() if prior.get(p)!=blob}


def validate_successor(predecessor,prior_v2_manifest_raw,prior_v2_review_raw,
                       prior_v3_manifest_raw,prior_v3_review_raw,prior_v4_manifest_raw,prior_v4_review_raw,
                       prior_v5_manifest_raw,prior_v5_review_raw,prior_v6_manifest_raw,prior_v6_review_raw,
                       prior_v7_manifest_raw,prior_v7_review_raw,prior_v8_manifest_raw,prior_v8_review_raw,
                       prior_v9_manifest_raw,prior_v9_review_raw,prior_v10_manifest_raw,prior_v10_review_raw,
                       prior_v11_manifest_raw,prior_v11_review_raw,
                       prior_v12_manifest_raw,prior_v12_review_raw,manifest,review,
                       expected_current_delta_sha256):
    """Require immutable V2 through V12 and only the finite V14 source delta."""
    require_frozen_scope()
    require(type(prior_v12_manifest_raw) is bytes and type(prior_v12_review_raw) is bytes,
            "previous v12 raw identity required")
    require(sha(prior_v12_manifest_raw)==PREVIOUS_V12["manifest_sha256"]
            and original._git_blob(prior_v12_manifest_raw)==PREVIOUS_V12["manifest_blob"]
            and sha(prior_v12_review_raw)==PREVIOUS_V12["review_sha256"]
            and original._git_blob(prior_v12_review_raw)==PREVIOUS_V12["review_blob"],
            "previous v12 frozen manifest/review differs")
    require(v12.MAX_ADVANCEMENTS==PREVIOUS_V12["exact_entry_count"],
            "previous v12 original exact bound changed")
    pm,pr=strict_json(prior_v12_manifest_raw),strict_json(prior_v12_review_raw)
    old_effective=v12.validate_successor(predecessor,prior_v2_manifest_raw,prior_v2_review_raw,
        prior_v3_manifest_raw,prior_v3_review_raw,prior_v4_manifest_raw,prior_v4_review_raw,
        prior_v5_manifest_raw,prior_v5_review_raw,prior_v6_manifest_raw,prior_v6_review_raw,
        prior_v7_manifest_raw,prior_v7_review_raw,prior_v8_manifest_raw,prior_v8_review_raw,
        prior_v9_manifest_raw,prior_v9_review_raw,prior_v10_manifest_raw,prior_v10_review_raw,
        prior_v11_manifest_raw,prior_v11_review_raw,pm,pr,PREVIOUS_V12["current_delta_sha256"])
    require(len(path_blob_roster(pm))==PREVIOUS_V12["exact_entry_count"],
            "previous v12 exact roster differs")
    previous_versions=(PREVIOUS_V2,PREVIOUS_V3,PREVIOUS_V4,PREVIOUS_V5,PREVIOUS_V6,
                       PREVIOUS_V7,PREVIOUS_V8,PREVIOUS_V9,PREVIOUS_V10,PREVIOUS_V11,PREVIOUS_V12)
    require(all(manifest.get("previous_v"+str(version))==identity
                for version,identity in enumerate(previous_versions,2)),
            "previous frozen envelope identity differs")
    digest(expected_current_delta_sha256,HEX64,"trusted exact current v14 delta digest")
    require(manifest.get("current_delta_sha256")==expected_current_delta_sha256,
            "external exact current v14 delta identity differs")
    effective=_validate_current(predecessor,manifest,review)
    delta=delta_map(pm,manifest)
    require(set(delta)==CURRENT_DELTA_PATHS,"partial, extra, or substituted current v14 delta roster")
    require(sha(canonical(delta))==expected_current_delta_sha256,
            "exact current v14 path/blob delta differs")
    for path,blob in EXACT_DONOR_CURRENT_BLOBS.items():
        require(delta[path]["current_blob"]==blob,"explicit current donor blob differs: "+path)
    require(all(effective["pinned_blobs"][p]==oid for p,oid in old_effective["pinned_blobs"].items()
                if p not in delta),"unreviewed prior effective byte changed")
    require(all(review["rows"][p]==row for p,row in pr["rows"].items() if p not in delta),
            "unchanged prior v12 review row substituted")
    for path,row in pr["rows"].items():
        if path not in delta:
            require(all(review["receipt_index"][item["sha256"]]==pr["receipt_index"][item["sha256"]]
                        for item in row["validation_receipts"]),"unchanged prior v12 receipt substituted")
    return effective



INVENTORY_PATH = "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"


def verify_inventory_roster(root, entries):
    """Match the existing native inventory renderer using exact tree metadata."""
    paths={p for p in entries if p.startswith(("trillionnium/crates/","config/"))
           and (Path(p).suffix in {".rs",".json",".der"} or Path(p).name=="Cargo.toml")}
    paths.update(("trillionnium/Cargo.toml","trillionnium/Cargo.lock",INVENTORY_PATH))
    require(all(entries.get(p,())[:2] in (("100644","blob"),("100755","blob")) for p in paths),
            "native inventory tree path missing or nonregular")
    rows=["// Embedded exact bytes. Regenerate inventory when adding native source files.",
          "pub const FILES: &[(&str, &[u8])] = &["]
    for p in sorted(paths):
        rows.extend(("    (",f'        "{p}",',"        include_bytes!(concat!(",
                     '            env!("CARGO_MANIFEST_DIR"),',f'            "/../../../{p}"',"        )),","    ),"))
    rows.append("];")
    require(original._safe_regular(root,INVENTORY_PATH)==("\n".join(rows)+"\n").encode("utf-8"),
            "native source inventory path roster differs from exact committed tree")
    return len(paths)


def source_diff_bytes(root, path, checkpoint):
    return v2.git_metadata(root,"diff","--binary","--full-index","--no-color",
                           "--no-ext-diff","--no-textconv","--no-renames",
                           PREVIOUS_V12["commit"],checkpoint,"--",path)


def verify_source_checkpoint(root,expected_head,expected_tree,manifest,review,effective):
    """Bind the direct source checkpoint and exact metadata-only child without raw evidence."""
    require_frozen_scope()
    metadata=v2.git_metadata;safe=original._safe_regular
    require(root.resolve(strict=True)==root and
            metadata(root,"rev-parse","--show-toplevel").decode().strip()==str(root),
            "aliased or wrong worktree")
    require(metadata(root,"rev-parse","HEAD").decode().strip()==expected_head and
            metadata(root,"rev-parse","HEAD^{tree}").decode().strip()==expected_tree,
            "current HEAD/tree differs from independently supplied identity")
    checkpoint=manifest["reviewed_source_commit"]
    require(metadata(root,"rev-parse",checkpoint+"^{tree}").decode().strip()==manifest["reviewed_source_tree"],
            "reviewed source checkpoint tree mismatch")
    require(metadata(root,"rev-list","--parents","-n","1",checkpoint).decode().split()==[checkpoint,PREVIOUS_V12["commit"]],
            "reviewed source checkpoint is not direct V12 child")
    require(metadata(root,"rev-list","--parents","-n","1",expected_head).decode().split()==[expected_head,checkpoint],
            "current metadata commit is not direct reviewed source child")
    def changed(a,b):
        return {p.decode("utf-8") for p in metadata(root,"diff-tree","-r","--no-commit-id",
                    "--no-renames","--name-only","-z",a,b).split(b"\0") if p}
    require(changed(PREVIOUS_V12["commit"],checkpoint)==CURRENT_DELTA_PATHS,
            "reviewed source checkpoint path set differs")
    require(changed(checkpoint,expected_head)=={MANIFEST,REVIEW_LEDGER},
            "unexpected metadata-child source change")
    entries=v2.committed_entries(root,expected_head)
    source_entries=v2.committed_entries(root,checkpoint)
    inventory_count=verify_inventory_roster(root,entries)
    roster=path_blob_roster(manifest)
    for p in sorted(CURRENT_DELTA_PATHS):
        row=review["rows"][p];oid=roster[p]
        require(row["origin_commit"]==checkpoint,"current delta origin checkpoint differs: "+p)
        require(sha(source_diff_bytes(root,p,checkpoint))==row["source_diff_sha256"],
                "reviewed source delta bytes differ: "+p)
        require(source_entries.get(p)==entries.get(p) and entries[p][2]==oid and
                original._git_blob(safe(root,p))==oid,
                "current delta working/committed source differs: "+p)
    # Check exact current committed metadata even in structure-only mode.
    for p in (MANIFEST,REVIEW_LEDGER):
        require(entries.get(p,())[:2] in (("100644","blob"),("100755","blob")) and
                original._git_blob(safe(root,p))==entries[p][2],
                "current working metadata is not the committed object: "+p)
    # Preserve effective committed non-evidence pins and enumerate source
    # coverage by immutable tree metadata. Original raw historical bytes are
    # outside this check and remain required for the full overlay validator.
    pins=effective["pinned_blobs"]
    for p,oid in pins.items():
        require(p in entries and entries[p][:2] in (("100644","blob"),("100755","blob")),
                "committed pin path missing or nonregular: "+p)
        if not p.startswith("evidence/"):
            require(entries[p][2]==oid,"current committed source pin differs: "+p)
    for directory in original.PQ_SOURCE_DIRS:
        for path,entry in entries.items():
            if not path.startswith(directory+"/"):
                continue
            rel=Path(path[len(directory)+1:])
            if rel.suffix not in (".rs",".py",".c") or (
                    directory not in original.COMPLETE_OWNER_SOURCE_DIRS and
                    not original.is_pq_source(rel.parts)):
                continue
            require(entry[:2] in (("100644","blob"),("100755","blob")) and pins.get(path)==entry[2],
                    "unreviewed committed current PQ coverage path: "+path)
    return inventory_count


def inspect(root,expected_head,expected_tree,expected_manifest_sha256,
            expected_review_sha256,expected_current_delta_sha256,*,structure_only=False):
    root=Path(root).absolute()
    digest(expected_head,HEX40,"trusted expected head")
    digest(expected_tree,HEX40,"trusted expected tree")
    digest(expected_manifest_sha256,HEX64,"trusted current v14 manifest digest")
    digest(expected_review_sha256,HEX64,"trusted current v14 review digest")
    digest(expected_current_delta_sha256,HEX64,"trusted exact current v14 delta digest")
    metadata=v2.git_metadata;safe=original._safe_regular
    # These are real ancestry checks on the qualified archive/PR head,
    # never a claim that a later linear squash commit has the same ancestry.
    for prior,module in ((PREVIOUS_V2,v2),(PREVIOUS_V3,v3),(PREVIOUS_V4,v4),(PREVIOUS_V5,v5),(PREVIOUS_V6,v6),(PREVIOUS_V7,v7),(PREVIOUS_V8,v8),(PREVIOUS_V9,v9),(PREVIOUS_V10,v10),(PREVIOUS_V11,v11),(PREVIOUS_V12,v12)):
        metadata(root,"merge-base","--is-ancestor",prior["commit"],expected_head)
        require(metadata(root,"rev-parse",prior["commit"]+"^{tree}").decode().strip()==prior["tree"],
                "previous historical source tree differs")
        for path,key in ((module.MANIFEST,"manifest_blob"),(module.REVIEW_LEDGER,"review_blob")):
            require(metadata(root,"rev-parse",prior["commit"]+":"+path).decode().strip()==prior[key],
                    "previous frozen committed metadata differs")
    raw2m,raw2r=safe(root,v2.MANIFEST),safe(root,v2.REVIEW_LEDGER)
    raw3m,raw3r=safe(root,v3.MANIFEST),safe(root,v3.REVIEW_LEDGER)
    raw4m,raw4r=safe(root,v4.MANIFEST),safe(root,v4.REVIEW_LEDGER)
    raw5m,raw5r=safe(root,v5.MANIFEST),safe(root,v5.REVIEW_LEDGER)
    raw6m,raw6r=safe(root,v6.MANIFEST),safe(root,v6.REVIEW_LEDGER)
    raw7m,raw7r=safe(root,v7.MANIFEST),safe(root,v7.REVIEW_LEDGER)
    raw8m,raw8r=safe(root,v8.MANIFEST),safe(root,v8.REVIEW_LEDGER)
    raw9m,raw9r=safe(root,v9.MANIFEST),safe(root,v9.REVIEW_LEDGER)
    raw10m,raw10r=safe(root,v10.MANIFEST),safe(root,v10.REVIEW_LEDGER)
    raw11m,raw11r=safe(root,v11.MANIFEST),safe(root,v11.REVIEW_LEDGER)
    raw12m,raw12r=safe(root,v12.MANIFEST),safe(root,v12.REVIEW_LEDGER)
    predecessor_raw=safe(root,original.REL_MANIFEST)
    require(original._git_blob(predecessor_raw)==REVIEWED_PREDECESSOR_BLOB,
            "predecessor corpus working bytes changed")
    manifest_raw,review_raw=safe(root,MANIFEST),safe(root,REVIEW_LEDGER)
    require(sha(manifest_raw)==expected_manifest_sha256 and sha(review_raw)==expected_review_sha256,
            "external reviewed v14 manifest/review digest mismatch")
    predecessor,manifest,review=map(strict_json,(predecessor_raw,manifest_raw,review_raw))
    require(manifest["review_ledger_sha256"]==expected_review_sha256,"review ledger identity mismatch")
    effective=validate_successor(predecessor,raw2m,raw2r,raw3m,raw3r,raw4m,raw4r,raw5m,raw5r,raw6m,raw6r,raw7m,raw7r,raw8m,raw8r,raw9m,raw9r,raw10m,raw10r,raw11m,raw11r,raw12m,raw12r,
                                 manifest,review,expected_current_delta_sha256)
    inventory_count=verify_source_checkpoint(root,expected_head,expected_tree,manifest,review,effective)
    if structure_only:
        # No original private bytes are read on this entry. Fail if working
        # metadata or changed source files differ from the exact Git objects.
        require(not metadata(root,"diff","--no-ext-diff","--no-renames","--name-only","-z")
                and not metadata(root,"diff","--cached","--name-only","-z")
                and not metadata(root,"ls-files","--others","--exclude-standard","-z"),
                "structural-only verification requires clean tracked inputs")
        return {"schema":"trnm-pq-current-source-successor-check-v14-structure-only",
                "status":"PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO",
                "tested_commit":expected_head,"tested_tree":expected_tree,
                "manifest_sha256":expected_manifest_sha256,"review_ledger_sha256":expected_review_sha256,
                "current_delta_sha256":expected_current_delta_sha256,
                "previous_v9_manifest_sha256":PREVIOUS_V9["manifest_sha256"],
                "previous_v10_manifest_sha256":PREVIOUS_V10["manifest_sha256"],
                "previous_v11_manifest_sha256":PREVIOUS_V11["manifest_sha256"],
                "previous_v12_manifest_sha256":PREVIOUS_V12["manifest_sha256"],
                "previous_v9_exact_bound":PREVIOUS_V9["exact_entry_count"],
                "previous_v10_exact_bound":PREVIOUS_V10["exact_entry_count"],
                "previous_v11_exact_bound":PREVIOUS_V11["exact_entry_count"],
                "previous_v12_exact_bound":PREVIOUS_V12["exact_entry_count"],
                "current_delta_entries":len(CURRENT_DELTA_PATHS),
                "committed_native_inventory_paths":inventory_count,
                "current_source_advancements":len(manifest["source_advancements"]),
                "new_source_coverage_paths":len(manifest["new_coverage_paths"]),
                "full_original_private_validator_executed":False,
                "full_physical_worktree_verified":False,
                "review_owner_authenticated_here":False,
                "historical_semantics_qualified":False,"cryptographic_acceptance":False,
                "production_activation":False,"whole_chain_pq_qualified":False,
                "public_projection_substitution_used":False}
    selected=v2.overlay_scope(root,expected_head,expected_tree,manifest,effective)
    provider=v2.current_provider_lock(root)
    observed=original._check_manifest(root,effective,expected_provider_version=PROVIDER_PROFILE["current_version"])
    require(observed["status"]=="HOLD_NO_GO" and observed["cryptographic_acceptance"] is False,
            "original complete validator did not retain HOLD")
    require(all(safe(root,path)==raw for path,raw in
                ((original.REL_MANIFEST,predecessor_raw),(v2.MANIFEST,raw2m),(v2.REVIEW_LEDGER,raw2r),
                 (v3.MANIFEST,raw3m),(v3.REVIEW_LEDGER,raw3r),
                 (v4.MANIFEST,raw4m),(v4.REVIEW_LEDGER,raw4r),
                 (v5.MANIFEST,raw5m),(v5.REVIEW_LEDGER,raw5r),
                 (v6.MANIFEST,raw6m),(v6.REVIEW_LEDGER,raw6r),
                 (v7.MANIFEST,raw7m),(v7.REVIEW_LEDGER,raw7r),
                 (v8.MANIFEST,raw8m),(v8.REVIEW_LEDGER,raw8r),(v9.MANIFEST,raw9m),(v9.REVIEW_LEDGER,raw9r),
                 (v10.MANIFEST,raw10m),(v10.REVIEW_LEDGER,raw10r),
                 (v11.MANIFEST,raw11m),(v11.REVIEW_LEDGER,raw11r),
                 (v12.MANIFEST,raw12m),(v12.REVIEW_LEDGER,raw12r),(MANIFEST,manifest_raw),(REVIEW_LEDGER,review_raw))),
            "metadata changed during complete verification")
    require(v2.overlay_scope(root,expected_head,expected_tree,manifest,effective)==selected,
            "private overlay/source identity changed during original verification")
    return {"schema":"trnm-pq-current-source-successor-check-v14",
            "status":"PASS_CURRENT_SUCCESSOR_CONTRACT_HOLD_NO_GO",
            "tested_commit":expected_head,"tested_tree":expected_tree,
            "private_original_overlay_paths":len(selected),
            "manifest_sha256":expected_manifest_sha256,"review_ledger_sha256":expected_review_sha256,
            "current_delta_sha256":expected_current_delta_sha256,
            "previous_v2_manifest_sha256":PREVIOUS_V2["manifest_sha256"],
            "previous_v3_manifest_sha256":PREVIOUS_V3["manifest_sha256"],
            "previous_v4_manifest_sha256":PREVIOUS_V4["manifest_sha256"],
            "previous_v5_manifest_sha256":PREVIOUS_V5["manifest_sha256"],
            "previous_v6_manifest_sha256":PREVIOUS_V6["manifest_sha256"],
            "previous_v7_manifest_sha256":PREVIOUS_V7["manifest_sha256"],
            "previous_v8_manifest_sha256":PREVIOUS_V8["manifest_sha256"],
            "previous_v9_manifest_sha256":PREVIOUS_V9["manifest_sha256"],
                "previous_v10_manifest_sha256":PREVIOUS_V10["manifest_sha256"],
                "previous_v11_manifest_sha256":PREVIOUS_V11["manifest_sha256"],
                "previous_v12_manifest_sha256":PREVIOUS_V12["manifest_sha256"],
            "previous_v2_bound":PREVIOUS_V2["maximum_advancements"],
            "previous_v3_exact_bound":PREVIOUS_V3["exact_entry_count"],
            "previous_v4_exact_bound":PREVIOUS_V4["exact_entry_count"],
            "previous_v5_exact_bound":PREVIOUS_V5["exact_entry_count"],
            "previous_v6_exact_bound":PREVIOUS_V6["exact_entry_count"],
            "previous_v7_exact_bound":PREVIOUS_V7["exact_entry_count"],
            "previous_v8_exact_bound":PREVIOUS_V8["exact_entry_count"],
            "previous_v9_exact_bound":PREVIOUS_V9["exact_entry_count"],
                "previous_v10_exact_bound":PREVIOUS_V10["exact_entry_count"],
                "previous_v11_exact_bound":PREVIOUS_V11["exact_entry_count"],
                "previous_v12_exact_bound":PREVIOUS_V12["exact_entry_count"],
            "current_source_advancements":len(manifest["source_advancements"]),
            "new_source_coverage_paths":len(manifest["new_coverage_paths"]),
            "current_delta_entries":len(CURRENT_DELTA_PATHS),
            "original_corpus_unchanged":True,"original_complete_validator":observed,
            "explicit_current_provider":provider,"historical_semantics_qualified":False,
            "independent_review_identity_supplied_externally":True,"review_owner_authenticated_here":False,
            "production_activation":False,"whole_chain_pq_qualified":False,
            "public_projection_substitution_used":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--expected-head",required=True)
    p.add_argument("--expected-tree",required=True)
    p.add_argument("--expected-manifest-sha256",required=True)
    p.add_argument("--expected-review-sha256",required=True)
    p.add_argument("--expected-current-delta-sha256",required=True)
    p.add_argument("--structure-only",action="store_true",help="Verify only reviewed Git source identity, never original private overlay acceptance.")
    a=p.parse_args()
    try:
        result=inspect(a.root,a.expected_head,a.expected_tree,a.expected_manifest_sha256,
                       a.expected_review_sha256,a.expected_current_delta_sha256,structure_only=a.structure_only)
    except (SuccessorError,original.IntegrityError,OSError,subprocess.SubprocessError,ValueError,
            KeyError,TypeError,RecursionError,UnicodeError) as exc:
        print(json.dumps({"status":"REFUSE_CURRENT_SUCCESSOR_V14","reason":str(exc),
                          "whole_chain_pq_qualified":False,"production_activation":False},sort_keys=True),file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
