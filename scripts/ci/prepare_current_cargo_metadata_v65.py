#!/usr/bin/env python3
"""Materialize the finite V65 Git inputs before the offline metadata gate."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import time

sys.dont_write_bytecode = True
SELF = "scripts/ci/prepare_current_cargo_metadata_v65.py"
AUTHORITY = "config/pon/hia-current-cargo-graph-v65.json"
AUTHORITY_SHA = "07ab10d1afe45851b172d26d1523c65e953fc045946125bbace50cae7813ab86"
OLD = "2565b636c352783d9f23e90856375e1dc4bb6e56"
OLD_TREE = "4f88f122302772f7401f05f9ded3e34c984dfe53"
RELATION = "config/pon/hia-current-source-successor-v64.json"
SCHEMA = "trnm.current-cargo-preparation.v65"
MAX_FILE = 8 << 20
MAX_TOTAL = 128 << 20
COUNTS = {"documents": 34, "targets": 484, "readmes": 24, "extra": 299}
FALSE_CLAIMS = (
    "historical_native_qualifies_current", "native_execution_qualified",
    "fuzz_execution_qualified", "whole_chain_native", "physical_arm64_qualified",
    "production_activation",
)
SUPPORT = (
    '.gitattributes',
    '.github/workflow-history/current-cargo-v62/scripts/ci/hia_current_execution_scope_v48.py',
    '.github/workflow-history/current-cargo-v62/scripts/ci/join_generation_current_consumers_v48.py',
    '.github/workflows/hia-current-cargo-graph-v56.yml',
    '.github/workflows/hia-current-cargo-graph-v58.yml',
    '.github/workflows/hia-current-cargo-graph-v60.yml',
    '.github/workflows/hia-current-cargo-graph-v61.yml',
    '.github/workflows/hia-current-cargo-graph-v62.yml',
    '.github/workflows/hia-current-cargo-graph-v63.yml',
    '.github/workflows/hia-current-cargo-graph-v65.yml',
    '.gitignore',
    'AGENTS.md',
    'PROJECT_BOUNDARY.json',
    'PROJECT_ID',
    'config/pon/hia-current-cargo-graph-v49.json',
    'config/pon/hia-current-cargo-graph-v50.json',
    'config/pon/hia-current-cargo-graph-v51.json',
    'config/pon/hia-current-cargo-graph-v52.json',
    'config/pon/hia-current-cargo-graph-v53.json',
    'config/pon/hia-current-cargo-graph-v54.json',
    'config/pon/hia-current-cargo-graph-v55.json',
    'config/pon/hia-current-cargo-graph-v56.json',
    'config/pon/hia-current-cargo-graph-v58.json',
    'config/pon/hia-current-cargo-graph-v60.json',
    'config/pon/hia-current-cargo-graph-v61.json',
    'config/pon/hia-current-cargo-graph-v62.json',
    'config/pon/hia-current-cargo-graph-v63.json',
    'config/pon/hia-current-cargo-graph-v65.json',
    'config/pon/hia-current-source-successor-v64.json',
    'config/portability-inventory-v1.json',
    'hia/qualification/current-cargo-graph-v49/historical-workflow.yml',
    'hia/qualification/current-cargo-graph-v49/normalized-graphs.json.gz',
    'hia/qualification/current-cargo-graph-v50/historical-workflow.yml',
    'hia/qualification/current-cargo-graph-v50/normalized-graphs.json.gz',
    'hia/qualification/current-cargo-graph-v50/observation.json',
    'hia/qualification/current-cargo-graph-v51/historical-workflow.yml',
    'hia/qualification/current-cargo-graph-v51/normalized-graphs.json.gz',
    'hia/qualification/current-cargo-graph-v51/observation.json',
    'hia/qualification/current-cargo-graph-v52/historical-workflow.yml',
    'hia/qualification/current-cargo-graph-v52/normalized-graphs.json.gz',
    'hia/qualification/current-cargo-graph-v52/observation.json',
    'hia/qualification/current-cargo-graph-v53/historical-workflow.yml',
    'hia/qualification/current-cargo-graph-v53/normalized-graphs.json.gz',
    'hia/qualification/current-cargo-graph-v53/observation.json',
    'hia/qualification/current-cargo-graph-v54/historical-workflow.yml',
    'hia/qualification/current-cargo-graph-v54/normalized-graphs.json.gz',
    'hia/qualification/current-cargo-graph-v54/observation.json',
    'hia/qualification/current-cargo-graph-v55/historical-workflow.yml',
    'hia/qualification/current-cargo-graph-v55/normalized-graphs.json.gz',
    'hia/qualification/current-cargo-graph-v55/observation.json',
    'hia/qualification/current-cargo-graph-v56/historical-workflow.yml',
    'hia/qualification/current-cargo-graph-v56/normalized-graphs.json.gz',
    'hia/qualification/current-cargo-graph-v56/observation.json',
    'hia/qualification/current-cargo-graph-v57-bpro-inert-20261224/observation.json',
    'hia/qualification/current-cargo-graph-v58/normalized-graphs.json.gz',
    'hia/qualification/current-cargo-graph-v60/README.md',
    'hia/qualification/current-cargo-graph-v60/historical-v58-dispatcher.yml',
    'hia/qualification/current-cargo-graph-v60/normalized-graphs.json.gz',
    'hia/qualification/current-cargo-graph-v61/README.md',
    'hia/qualification/current-cargo-graph-v61/historical-v60-dispatcher.yml',
    'hia/qualification/current-cargo-graph-v61/normalized-graphs.json.gz',
    'hia/qualification/current-cargo-graph-v62/historical-v61-dispatcher.yml',
    'hia/qualification/current-cargo-graph-v62/normalized-graphs.json.gz',
    'hia/qualification/current-cargo-graph-v63/historical-v62-dispatcher.yml',
    'hia/qualification/current-cargo-graph-v63/normalized-graphs.json.gz',
    'hia/qualification/current-cargo-graph-v65/README.md',
    'hia/qualification/current-cargo-graph-v65/normalized-graphs.json.gz',
    'scripts/ci/hia_current_cargo_graph_v48.py',
    'scripts/ci/hia_current_cargo_graph_v48_v63.py',
    'scripts/ci/hia_current_cargo_graph_v48_v64.py',
    'scripts/ci/hia_current_cargo_graph_v48_v65.py',
    'scripts/ci/hia_current_execution_scope_current_v48.py',
    'scripts/ci/hia_current_execution_scope_v48.json',
    'scripts/ci/hia_current_graph_compat_current_v48.py',
    'scripts/ci/hia_current_graph_compat_current_v48_v63.py',
    'scripts/ci/hia_current_inputs_workflow_v48.py',
    'scripts/ci/hia_current_source_successor_v64.py',
    'scripts/ci/hia_current_v61_history_v1.py',
    'scripts/ci/hia_exact_ci_graph_v42.py',
    'scripts/ci/hia_exact_ci_graph_v49.py',
    'scripts/ci/hia_exact_ci_graph_v50.py',
    'scripts/ci/hia_exact_ci_graph_v51.py',
    'scripts/ci/hia_exact_ci_graph_v52.py',
    'scripts/ci/hia_exact_ci_graph_v53.py',
    'scripts/ci/hia_exact_ci_graph_v54.py',
    'scripts/ci/hia_exact_ci_graph_v55.py',
    'scripts/ci/hia_exact_ci_graph_v56.py',
    'scripts/ci/hia_exact_ci_graph_v58.py',
    'scripts/ci/hia_exact_ci_graph_v60.py',
    'scripts/ci/hia_exact_ci_graph_v61.py',
    'scripts/ci/hia_exact_ci_graph_v62.py',
    'scripts/ci/hia_exact_ci_graph_v63.py',
    'scripts/ci/hia_exact_ci_graph_v65.py',
    'scripts/ci/hia_exact_ci_inputs_current_v48.py',
    'scripts/ci/hia_exact_ci_inputs_current_v48_v63.py',
    'scripts/ci/hia_exact_ci_inputs_v42.py',
    'scripts/ci/hia_registry_source_snapshot_current_v48.py',
    'scripts/ci/prepare_current_cargo_metadata_v65.py',
    'scripts/ci/project_boundary.py',
    'scripts/ci/run_current_cargo_metadata_v65.py',
    'scripts/ci/test_hia_current_cargo_metadata_v65.py',
    'scripts/ci/test_hia_current_v61_history_v1.py',
    'scripts/ci/test_hia_exact_ci_graph_v42.py',
    'scripts/ci/test_hia_exact_ci_graph_v49.py',
    'scripts/ci/test_hia_exact_ci_graph_v50.py',
    'scripts/ci/test_hia_exact_ci_graph_v51.py',
    'scripts/ci/test_hia_exact_ci_graph_v52.py',
    'scripts/ci/test_hia_exact_ci_graph_v53.py',
    'scripts/ci/test_hia_exact_ci_graph_v54.py',
    'scripts/ci/test_hia_exact_ci_graph_v55.py',
    'scripts/ci/test_hia_exact_ci_graph_v56.py',
    'scripts/ci/test_hia_exact_ci_graph_v58.py',
    'scripts/ci/test_hia_exact_ci_graph_v60.py',
    'scripts/ci/test_hia_exact_ci_graph_v61.py',
    'scripts/ci/test_hia_exact_ci_graph_v62.py',
    'scripts/ci/test_hia_exact_ci_graph_v63.py',
    'scripts/ci/test_hia_exact_ci_graph_v63_observed.py',
    'scripts/ci/test_hia_exact_ci_graph_v65.py',
    'scripts/project-preflight.sh',
)


WORKER_HISTORY_INPUTS = {
  "hia/platform/worker_subreaper_consumer_v1/source_contract.py": {
    "bytes": 11314,
    "sha256": "b9f87d10920a8dffe6a2e2daa704da5f79d2cc3ee3589b83867c8839f64e5395"
  },
  "hia/platform/worker_subreaper_current_v2/publish.py": {
    "bytes": 6344,
    "sha256": "74e18fb34dc16cdb646f1897ed8ee3d66baa7eb4a6858d30573956ddf0963b41"
  },
  "hia/platform/worker_subreaper_current_v2/source-transition.json": {
    "bytes": 9738,
    "sha256": "eb2d0922a685b9acd347370d0f7117917a6f650486d084e4a579995aea8bc5d5"
  },
  "hia/platform/worker_subreaper_current_v2/source_contract.py": {
    "bytes": 10330,
    "sha256": "c076fdbf683472a6a4df436dd4c2eebfc92124a92c3f2403a138f9da9add5e7f"
  },
  "hia/tests/worker_subreaper_consumer_current_scope_v2.py": {
    "bytes": 3339,
    "sha256": "59733a456d6ca13b18e30fa87ec2a53753916e53c921c4e871996290ae548070"
  }
}
WORKER_HISTORY = {
  "010f1261d7afa6de31965a71b9ad878f9a0c4060": {
    "blob_count": 60,
    "blobs": {
      "hia/components.json": {
        "bytes": 1101573,
        "git_blob": "4fe454773746513a42fec7cebc1a6113b29d206e",
        "mode": 420,
        "sha256": "817317cbc295f58f31d38ddd43e2f35bdc4c292b982a7958d30e094d47c11d68"
      },
      "hia/platform/bench/main_build.py": {
        "bytes": 21076,
        "git_blob": "b98de4b0a324dbe2bc83251d552fa5702f6a91de",
        "mode": 420,
        "sha256": "50aa213d6786909c544c0a0d8f24722422831d28bbf65b4a62acb7cd7b25d10e"
      },
      "hia/platform/build.py": {
        "bytes": 11808,
        "git_blob": "dc87e6202baa0635957c8cf38d5564b8e5ba6a41",
        "mode": 420,
        "sha256": "b99abc5b06230d186b45dab86af4124246515de4a294531c69d83747e8a05129"
      },
      "hia/platform/worker_pidfd_v1/CONTRACT.md": {
        "bytes": 3333,
        "git_blob": "2c078f0b2fc0384086a0f49df15818154548bb5c",
        "mode": 420,
        "sha256": "9911b8e4753be8979dcc1c88d9ee8b93fff12b501095c19220df08716216b670"
      },
      "hia/platform/worker_pidfd_v1/abi_check.c": {
        "bytes": 509,
        "git_blob": "63f9521cb85c103af3577ea9e8be738bbba8ffdc",
        "mode": 420,
        "sha256": "310b13d71a02e0c5403d79ddb6d30b4030f45981c4f76b193037c9f1f2e612e3"
      },
      "hia/platform/worker_pidfd_v1/linux_x64.S": {
        "bytes": 322,
        "git_blob": "f2be0302a29f9194ad29c2acc5c1060489b11bae",
        "mode": 420,
        "sha256": "d1ee37437ea400053438a2feacbdd1816a5cd94083d080c9f5709e7807576565"
      },
      "hia/platform/worker_pidfd_v1/static_build.py": {
        "bytes": 8229,
        "git_blob": "1e7e499ee8d80d1440facd82c808a0d0d8ad63bf",
        "mode": 420,
        "sha256": "6dfd983254ead3d265f1878816bfde1dcaab4e027977899b5ad3b11de8b05a59"
      },
      "hia/platform/worker_pidfd_v1/step.hepta": {
        "bytes": 7718,
        "git_blob": "f9c53fd53708245541e79365fa3aaf464cd6124a",
        "mode": 420,
        "sha256": "ec54ee713fbe6ca555f6537890ab1979940227b28181895cffa13897fdbf3ce8"
      },
      "hia/platform/worker_pipe_drain/contract.py": {
        "bytes": 1932,
        "git_blob": "8646e6592db6369922f6fa84c65e319e1029e426",
        "mode": 420,
        "sha256": "6fe3f149e21ce9cbdedad38449bcc262b978933b4b961bbce900aa80f6800508"
      },
      "hia/platform/worker_pipe_drain/original.py": {
        "bytes": 10116,
        "git_blob": "664a3c13d95e8fca7ad8c1999b58d077ed0a02af",
        "mode": 420,
        "sha256": "63453085070c43689f91fc07c0a0a670aad619705ccda5c8c6b1db3c5b5ebc42"
      },
      "hia/platform/worker_proc_children_callable_v1/static_build.py": {
        "bytes": 15368,
        "git_blob": "3730ca40fa74972fd9c04bfdbc8361956a21b176",
        "mode": 420,
        "sha256": "c2ab6fd4b3ac0bc3854edc86de3f29efe3d79e084b72fe4652d64c38307d3d8c"
      },
      "hia/platform/worker_proc_children_consumer_v1/publish.py": {
        "bytes": 17099,
        "git_blob": "0dd924df4d61a91d9dbb3b076dd83fafc3b6fb8e",
        "mode": 420,
        "sha256": "558e394c6fee0e5233d88bb709ff50f93596d512744faf20023c4899f2fcea33"
      },
      "hia/platform/worker_proc_identity/abi.json": {
        "bytes": 1530,
        "git_blob": "1f54484090eaf1279df797d1a38846f56f38544e",
        "mode": 420,
        "sha256": "d802d2531c8cf74e0b38b10b96ff58be7e78a6c653bde1a5b6f7cc20cf1111de"
      },
      "hia/platform/worker_proc_identity/adapter_linux_x64.S": {
        "bytes": 4126,
        "git_blob": "ea3238f6e94a73ed2e51b03c68730cd25135edfc",
        "mode": 420,
        "sha256": "84e89c8db7fd6d70dd206ea3e82fcca5cab39c470a4ed86714bcdf4554d3217e"
      },
      "hia/platform/worker_proc_identity/authoring/generate_emitter.py": {
        "bytes": 9375,
        "git_blob": "264c7b26f6260afc16854fdaa919e4f4fd8e06b7",
        "mode": 420,
        "sha256": "1fb765c4b0e21493ae0df891f5d7c51535a61518435fb21a125a1a2abc410cc8"
      },
      "hia/platform/worker_proc_identity/build.py": {
        "bytes": 12291,
        "git_blob": "338ff0aeb425baae4d2f6eba5f2b7faa09c48908",
        "mode": 420,
        "sha256": "8d065ac837542237563b2054bdc6aa6eb20338466c41c44fef7198d3c065f1d9"
      },
      "hia/platform/worker_proc_identity/emitter.hepta": {
        "bytes": 30381,
        "git_blob": "85f40ebc0c36c21784090cc71c15596a58d7d28f",
        "mode": 420,
        "sha256": "a44583992b7dd2a7787ca2e0599d7f5e1f7f5e6c9d671c7e9d13bf4aebfb9eb9"
      },
      "hia/platform/worker_subreaper_install/README.md": {
        "bytes": 17137,
        "git_blob": "9ec15f624db1ee18698ae20b736f9379475ec022",
        "mode": 420,
        "sha256": "b46976bd3524553d53c8d6629f4313a846f12756a54890e993e348c53bb4c280"
      },
      "hia/platform/worker_subreaper_install/abi.json": {
        "bytes": 5115,
        "git_blob": "b61d451225c003082cd69944302e58a762348224",
        "mode": 420,
        "sha256": "1d1acddda06dbd2eaada0806e5fe860d398f4ab86006effaed4d08e3da094100"
      },
      "hia/platform/worker_subreaper_install/adapter_linux_x64.S": {
        "bytes": 12510,
        "git_blob": "de6d9508dd4ee6af33242793d443a66718b950fb",
        "mode": 420,
        "sha256": "aa7a7165e7185d741c12191eb96023f6bcdf1f4d0c9eb51f14e6c792f722dc95"
      },
      "hia/platform/worker_subreaper_install/authoring/generate_emitter.py": {
        "bytes": 6728,
        "git_blob": "6f2be37f94a1acbcf897853b9b1578230ee1dc4a",
        "mode": 420,
        "sha256": "ce8c02ae5cd67c3c346c33341ec720313b931927993e237ebcedc4288a9fa809"
      },
      "hia/platform/worker_subreaper_install/build.py": {
        "bytes": 15239,
        "git_blob": "2d5847bdfc4ea8b9ecf5c38af56f673712f00b30",
        "mode": 420,
        "sha256": "4f57ce730d7bc225e26e7238e5cf4cef3dee8df180ef83092253da026f713b70"
      },
      "hia/platform/worker_subreaper_install/emitter.hepta": {
        "bytes": 75287,
        "git_blob": "49b1b451fb71a19ad4320d6fb29691b550f8fa18",
        "mode": 420,
        "sha256": "2b68e2e65b080aed99ecfcb31b3696bdd4246616f9df27e3a64e97f369987553"
      },
      "hia/platform/worker_subreaper_install/libc_profile.py": {
        "bytes": 3233,
        "git_blob": "e056af42d3587bb56c48526a74621aaf1ea35d09",
        "mode": 420,
        "sha256": "3ef486222d15d0611d0f7d68adb7cd0434c93c61cb71d27c71cbc2eea4784854"
      },
      "hia/platform/worker_subreaper_install/original.py": {
        "bytes": 11579,
        "git_blob": "91381b3a26d18bfd3ecb260e4b9789f321d31d35",
        "mode": 420,
        "sha256": "a4fcd045f8287851b0fd4cfe1ce5ab98f93bf3e2e353c202109d33baa382b449"
      },
      "hia/platform/worker_subreaper_shared/README.md": {
        "bytes": 8891,
        "git_blob": "40c17c3a1cf7c1338a0898a62868566016f0645f",
        "mode": 420,
        "sha256": "275915113cc1dc8840eeb1b6c476ad62d76d181e28638430fc216da2ae9e43f4"
      },
      "hia/platform/worker_subreaper_shared/adapter_linux_x64.S": {
        "bytes": 6260,
        "git_blob": "c338171714199769dd22cac88e022ebf4c717467",
        "mode": 420,
        "sha256": "c90e24a78e70510afa6f9c83359a6302b58515feb8e2a952265c780704b83988"
      },
      "hia/platform/worker_subreaper_shared/authoring/generate_emitter.py": {
        "bytes": 6221,
        "git_blob": "d5b89afcc1ed7427e678062a7f2993d134de27f5",
        "mode": 420,
        "sha256": "56c4e42642b11121bf390e85f26b6a325f02f9729230d343c04f12e2536832e0"
      },
      "hia/platform/worker_subreaper_shared/build.py": {
        "bytes": 13840,
        "git_blob": "b4a680fc64a7062d712ccaa52004bbb0bda635bb",
        "mode": 420,
        "sha256": "3048c3d2b2810eac04810a01b43878119b5db0867e9085739a650f6b69cf20c3"
      },
      "hia/platform/worker_subreaper_shared/contract.py": {
        "bytes": 4395,
        "git_blob": "4dc16be18f76de94e1e14622b657c21282d06427",
        "mode": 420,
        "sha256": "4a81c7b38aa8cb7d92c1f2fd8e7492514f943096d7890431110a33fc5de1d3a7"
      },
      "hia/platform/worker_subreaper_shared/controls.py": {
        "bytes": 16895,
        "git_blob": "16ea751fd71fc32b079b2b669e377508136b5996",
        "mode": 420,
        "sha256": "fe20ea7e6c63920df67b0c53b6feb5126444967d3173bd0dea79d064743e6231"
      },
      "hia/platform/worker_subreaper_shared/emitter.hepta": {
        "bytes": 36464,
        "git_blob": "31931248f4155e19fda4715ee367a04436318459",
        "mode": 420,
        "sha256": "55a46e44b44be5faa0d0469265782c39ed9d75ced7aa53d1b7104b82bd271fff"
      },
      "hia/platform/worker_subreaper_shared/normal.py": {
        "bytes": 5959,
        "git_blob": "9e5b5dcb5e075a02752fbff9ac89fc5a7bed980f",
        "mode": 420,
        "sha256": "2f9373e6638d7c6323966432be1db6bca3ddc8b7f7cc1a50edde53edb986de28"
      },
      "hia/platform/worker_subreaper_shared/original.py": {
        "bytes": 6046,
        "git_blob": "4f714e14f8dce1855a3b9b6b24628b06c18f1a8a",
        "mode": 420,
        "sha256": "3f1c357e409c00812f283b5207bc4f1b07c81e2d3215cb19e3943052dc91f042"
      },
      "hia/platform/worker_subreaper_shared/qualify.py": {
        "bytes": 18256,
        "git_blob": "ebf1ea0c017fd084975175e358241678418b5cb8",
        "mode": 420,
        "sha256": "a274384f74bd27838b269fd60efb7e665d8e207f420e59133236539648586e87"
      },
      "hia/platform/worker_subreaper_shared/rust_reference.rs": {
        "bytes": 6259,
        "git_blob": "7fa83377ea33e89ff006a77af5ca71d4b5367054",
        "mode": 420,
        "sha256": "f7852eeaf24955183ed25a14b3c372ee76e5b67eadbaf4efbb081a92fcd47fb5"
      },
      "hia/platform/worker_subreaper_shared/verification.py": {
        "bytes": 37299,
        "git_blob": "78c5edd3b27ae3059604e57ef423f4cc0778e0f8",
        "mode": 420,
        "sha256": "4ec2c49e3098317efe283b5e10e3a87c8ba2ba11360f5824d6904a6cfdf43766"
      },
      "hia/platform/worker_subreaper_shared/worker_subreaper_shared.h": {
        "bytes": 1714,
        "git_blob": "29faf9d3551be4724ef00d34addd56414dfbbaae",
        "mode": 420,
        "sha256": "26c7fd31c9183ecbbe71ca41a8204f3addeefe9c39546a6d2b0339b66b1a05d9"
      },
      "hia/qualification/compiler-binding.json": {
        "bytes": 878,
        "git_blob": "1139c7228b26dd75cef247134fc4e0aec2ded5d2",
        "mode": 420,
        "sha256": "06d76a266bfe06b9cbef4bc4d58cc956e1e9fb94d1ae992e2338834572a67636"
      },
      "hia/src/codec/json_primitives.hepta": {
        "bytes": 8258,
        "git_blob": "659234f8508a42d9bbdcad7653b3f44cc66c8ce4",
        "mode": 420,
        "sha256": "63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f"
      },
      "hia/src/worker_agent/audit_metadata_normalize.hepta": {
        "bytes": 10356,
        "git_blob": "1c14155522d2b5a928b3e001546503a9866c60bf",
        "mode": 420,
        "sha256": "9d8068628c27a6f4f1a57558b78d2b396ad50a175f226332ac937a5986b234c9"
      },
      "hia/src/worker_agent/proc_identity.hepta": {
        "bytes": 9430,
        "git_blob": "abcce4481f30a1df2338621513383e4d15ab70b3",
        "mode": 420,
        "sha256": "557c603923fb97a31816a800d08c4bf001e4f7f6000ea4e62f63ed1ddccbfd37"
      },
      "hia/tests/__init__.py": {
        "bytes": 67,
        "git_blob": "5ff2967951ec0bcf585a6cdbb8b4051f3106ec8c",
        "mode": 420,
        "sha256": "ee993341b42b684a9bdfb9df86302b0c52c39b7350aed8d10270c9106a804c30"
      },
      "hia/tests/native_support.py": {
        "bytes": 11826,
        "git_blob": "bcb626e1705c99db0ce98c0f19d1cb9fb0b158e0",
        "mode": 420,
        "sha256": "dd811b4b314d5e7420fba1e1e33a789345c4de92e28ba3c38f8e92418be3345b"
      },
      "hia/tests/test_worker_proc_identity.py": {
        "bytes": 12015,
        "git_blob": "cff6f744cf8676a96ad385dd91550dba6759b19f",
        "mode": 420,
        "sha256": "5456f24e78e10c5ad2cb7de2d7ea5073fd0ac77bff52d70c165cb71683c1a9a0"
      },
      "hia/toolchain.lock.json": {
        "bytes": 221,
        "git_blob": "72455394a26b79b134218b1f3a6d010ac9f7c0f6",
        "mode": 420,
        "sha256": "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71"
      },
      "hia/tools/ml_dsa_original.py": {
        "bytes": 16262,
        "git_blob": "a3eac65f4877d63b5252b55be35099a2184d18cf",
        "mode": 420,
        "sha256": "431f2db8c40a43e9fc66f2910438aba1e013d87f5ba0662ef680838f0571b992"
      },
      "hia/tools/toolchain.py": {
        "bytes": 14370,
        "git_blob": "fcb35ce207397b5b0bf78dec5ba8b2a38a3424e8",
        "mode": 420,
        "sha256": "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63"
      },
      "rust-toolchain.toml": {
        "bytes": 86,
        "git_blob": "8770b1d875864c5356dc4abad904b69ec484817f",
        "mode": 420,
        "sha256": "24ef3b9d3edbd850aa386cb0a98e10450b0030991a4537cb359f54d49dbbb33a"
      },
      "trillionnium/Cargo.lock": {
        "bytes": 42774,
        "git_blob": "6427d6a15c34747ca49768ef271b6fd102e67e4f",
        "mode": 420,
        "sha256": "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"
      },
      "trillionnium/Cargo.toml": {
        "bytes": 2366,
        "git_blob": "97489b8835be600182af1323349bf7778c5e2b03",
        "mode": 420,
        "sha256": "8a28574f2a6050e1286fe455fc7795d9edb699adb3f1cc7fa370db7bb88aab7d"
      },
      "trillionnium/crates/trnm-worker-agent/Cargo.toml": {
        "bytes": 2532,
        "git_blob": "ddcbfc52a7ae20d2c64e1a3e24c717827ca101fa",
        "mode": 420,
        "sha256": "d1466905f40e1dee2d9a8b82314703789791947f2a27e4cc02d1facb3c5ff028"
      },
      "trillionnium/crates/trnm-worker-agent/build.rs": {
        "bytes": 26302,
        "git_blob": "c9a3d3b5c1fa1a0839c55b48cb03032bd11f31ef",
        "mode": 420,
        "sha256": "d2de58a3bd14688b22bedc3afa82febd2e6c111a90a1cf5308a3747a0ab5c436"
      },
      "trillionnium/crates/trnm-worker-agent/build_worker_pidfd.rs": {
        "bytes": 4669,
        "git_blob": "ce767b10680e0bacebf6dc8539d71a32450fac45",
        "mode": 420,
        "sha256": "2a87c5ebc1cbed82c167732706a54a8919a6b11598a263af62146898a8615e5a"
      },
      "trillionnium/crates/trnm-worker-agent/native/worker_pidfd_archive.hex": {
        "bytes": 18181,
        "git_blob": "2aeaf3190a484690be861a87473c1404c827b8f3",
        "mode": 420,
        "sha256": "b7279f6f8625b9d7105dda8ef800053df09f99b299ca3c991a4e6c1791f798b7"
      },
      "trillionnium/crates/trnm-worker-agent/native/worker_pidfd_binding.rs": {
        "bytes": 3257,
        "git_blob": "9a05555185be181634618f9c10e81e89bb62640c",
        "mode": 420,
        "sha256": "e29d3c05f5bac5116ad031f0c63e3d93a397e016fd8a375ae897ae5af58c3bec"
      },
      "trillionnium/crates/trnm-worker-agent/native/worker_pidfd_manifest.json": {
        "bytes": 16946,
        "git_blob": "f5c97c7410f0410ea9acc7076b96e3a454fe5819",
        "mode": 420,
        "sha256": "039c833c12b795e79ae2e9788cabaca6f05dea17edf938c1ca2cf2f9b7532e60"
      },
      "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs": {
        "bytes": 36569,
        "git_blob": "4f60457259b4eea9a8df5271ae36f468b8180df0",
        "mode": 420,
        "sha256": "3213d2fea4214951de125d025283e53d378d0303009c0526384ed660dc32454a"
      },
      "trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia.rs": {
        "bytes": 3051,
        "git_blob": "5876acf5ab25145164e1cd3240f42679cdd80d11",
        "mode": 420,
        "sha256": "1e90fb8fb6aef87cbaf59cb2561844081c15b5c0c2cee41f3cd2b7f9f29cab79"
      },
      "trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia_tests.rs": {
        "bytes": 9870,
        "git_blob": "91cce3370dcc118df9d4a2fa35895ea01a4a8098",
        "mode": 420,
        "sha256": "f88262de36fad5c75275d05c7ea766c4deaa1e7a3e08b46e7daf40244520c763"
      }
    },
    "commit_bytes": 959,
    "commit_sha256": "47802d4d58ffda07f40c033dfef1ce3bf83e286572c141e12d9c13081634824c",
    "path_tree_count": 25,
    "path_trees": {
      "": "d23fc83d2cd33a07500fec7100e0ae99324e5d53",
      "hia": "5f2db0999a77d5ea51bcb0ce66cb183e3ff04058",
      "hia/platform": "59917f1b1de7ce56b0ad1bd69effddb7d0bcdd06",
      "hia/platform/bench": "1c4b5da7943512e818468fe2c83cc69129f981f8",
      "hia/platform/worker_pidfd_v1": "184b7dd05b91260d6d816b0caa1d691715553f23",
      "hia/platform/worker_pipe_drain": "81ddf153414a91a15a53266936e34e7130be32fa",
      "hia/platform/worker_proc_children_callable_v1": "70c06c2d04bbb858f7c21cec1eaa0543f1ffa60b",
      "hia/platform/worker_proc_children_consumer_v1": "55ca74914fe9e0ddbbba7eec9b0f81e425785d73",
      "hia/platform/worker_proc_identity": "ea5c3b0f97a7463379b795180b48deb906e64aa2",
      "hia/platform/worker_proc_identity/authoring": "763bdb452a7e1a0a1a7a49b90e04ea32dae08364",
      "hia/platform/worker_subreaper_install": "28439999adf11be3f4241df633cc7c8bd8921369",
      "hia/platform/worker_subreaper_install/authoring": "7ae43ca2e50f0001077c6a46c3b5f8d9a72f4b20",
      "hia/platform/worker_subreaper_shared": "7b71beb357667d6709c117cf82f9aa35eb3f4981",
      "hia/platform/worker_subreaper_shared/authoring": "5d2217e42a9ed57c84b9201e50e34b02ca64fb7e",
      "hia/qualification": "b96b3bac3e1643da678fd083b6b2c6abcc76bd8d",
      "hia/src": "5ce7aee1347a78f892a81baf5d337a1c54e49c72",
      "hia/src/codec": "6615a403ba8ea473ce06fb20b53cda3514c3525c",
      "hia/src/worker_agent": "42d1a3862146faff897e331be56cd98be23ee9bb",
      "hia/tests": "202c350724c4651251f07b86e0dc497b7c2e328c",
      "hia/tools": "749b7d7e82380ed1fc445e7e32c974eec31f7783",
      "trillionnium": "b301025b5a1dd4a3bd218331737dac5a7a5623c8",
      "trillionnium/crates": "c5768716e058b399b2c757a8204bfdc3063937d5",
      "trillionnium/crates/trnm-worker-agent": "51198c6f44e05ce9a19801d39d4accfde742ced7",
      "trillionnium/crates/trnm-worker-agent/native": "c4e872e85c719c42127a507f6007b6adb3eb8b64",
      "trillionnium/crates/trnm-worker-agent/src": "49508bc9da11f7fdbf6f7711eb2293170df7b865"
    },
    "role": "baseline",
    "root_tree": "d23fc83d2cd33a07500fec7100e0ae99324e5d53"
  },
  "41bc9f68e072c5fd1ecb4b5a31c00e1caf5dff23": {
    "blob_count": 21,
    "blobs": {
      "hia/platform/worker_proc_children_consumer_v1/coexist.py": {
        "bytes": 23175,
        "git_blob": "0c4a8d5eff88eeb08d5a72c965c559f5574b1ddb",
        "mode": 420,
        "sha256": "a5c31f36e2ecd07c15d550e321e8431d23384cec57bfc84a6a586a9b51317c96"
      },
      "hia/platform/worker_subreaper_consumer_v1/CONTRACT.md": {
        "bytes": 4407,
        "git_blob": "0ac90360ca641417b130369bc6e2bc46917ec513",
        "mode": 420,
        "sha256": "39f9cb62dbe8221636509ea68b5598ac37a53fded29f02b000839ad9f8add986"
      },
      "hia/platform/worker_subreaper_consumer_v1/authoring.py": {
        "bytes": 8806,
        "git_blob": "b5ecef5e64d959cdb69dc376c0f96c216383c7cb",
        "mode": 420,
        "sha256": "8fc32b316c36a2db54ec1106a98011d57aff735f8b4229b7656c516da5da91fc"
      },
      "hia/platform/worker_subreaper_consumer_v1/binding.rs": {
        "bytes": 20749,
        "git_blob": "3995ecddc67d962324e0fd9739b4a9c8c50736d9",
        "mode": 420,
        "sha256": "9c9c3213dd92eb5d8cf4b176ed0bc19a29ec36dd724bc229921a6571e6e9758d"
      },
      "hia/platform/worker_subreaper_consumer_v1/constructor.py": {
        "bytes": 14705,
        "git_blob": "fd0d0fe60da64f2cbaf2f4d80e1bc5af6bf3c514",
        "mode": 420,
        "sha256": "6f340fbb5891350f5a2f82e95f2d63a53986cc29c9bca9ef4434707c1fe4d5a3"
      },
      "hia/platform/worker_subreaper_consumer_v1/controls.py": {
        "bytes": 8185,
        "git_blob": "a3fbe5bf619d04cec0f745f4414246a32d33791a",
        "mode": 420,
        "sha256": "c698080c40ad7f9c854726ae297ecd77162079e8f6c64c80db004a6bf2060936"
      },
      "hia/platform/worker_subreaper_consumer_v1/emitter.hepta": {
        "bytes": 77446,
        "git_blob": "a2b9f98ec9769c4b9b8da6a5b8e4c1c4393f5fba",
        "mode": 420,
        "sha256": "28724ed2797a23dd2196b0bddae7df43806ae87a5637465b8a4843186cdc746a"
      },
      "hia/platform/worker_subreaper_consumer_v1/libc_profile.py": {
        "bytes": 3416,
        "git_blob": "ee9413d9c12afb2d132803d49b752649ec633bb4",
        "mode": 420,
        "sha256": "1b21bace15e11ea0382ef1b1c3e1cdd2181551a3d6998d36b59ca4675f571250"
      },
      "hia/platform/worker_subreaper_consumer_v1/oracle.py": {
        "bytes": 5304,
        "git_blob": "f493e69ae4aadf15344186ffdd57b7cb8b577df7",
        "mode": 420,
        "sha256": "7ea4c6ecc722c9b05ec3cba1b7e81e99ecf128d44edc1c185324f320ef58bc19"
      },
      "hia/platform/worker_subreaper_consumer_v1/pidfd_callback_linux_x64.S": {
        "bytes": 989,
        "git_blob": "96836ebd937af443b2e8c129590702edcbc8a46d",
        "mode": 420,
        "sha256": "34c22abe71653c2e6620a6db6009d24cb4234ba021f6bd009915d7ff1faf0c70"
      },
      "hia/platform/worker_subreaper_consumer_v1/provenance.py": {
        "bytes": 2625,
        "git_blob": "da958c851a536c0ee1e1a6d1e741571eb1152fc3",
        "mode": 420,
        "sha256": "1bf91f3a47bca5395385456d7f4dd8341c4d26fb53862f86e8f13104d797e961"
      },
      "hia/platform/worker_subreaper_consumer_v1/publish.py": {
        "bytes": 7853,
        "git_blob": "b790ce3877e5f81e284e7afbacf302de98c6fe93",
        "mode": 420,
        "sha256": "3c808e4ac37edd5f24a90eaef70d55e4abe7a16329b98fe22fbbf1ecbb865887"
      },
      "hia/platform/worker_subreaper_consumer_v1/qualify.py": {
        "bytes": 21465,
        "git_blob": "fa8cc2e7cf38e18e3ff8047b945cc8fca1372252",
        "mode": 420,
        "sha256": "4ea8e6390e81c0b9705baf4d27dbab50dff40ae57ea80fb8c1128cf749a3509e"
      },
      "hia/platform/worker_subreaper_consumer_v1/qualify_ordinary.py": {
        "bytes": 11542,
        "git_blob": "c5b93b93ac280aa5af4df5c6249a3add28861c56",
        "mode": 420,
        "sha256": "8af159eb739e0f08fb2b2910a853056f90f0af292fd5b765c0b4c702275a1f00"
      },
      "hia/platform/worker_subreaper_consumer_v1/rust_boundary.rs": {
        "bytes": 16613,
        "git_blob": "3d86362e9e7b1722f6eeed136e76e5a5cebd0c91",
        "mode": 420,
        "sha256": "756562315ec2d4139918248bb3f4e0a9fc08761aec47fd1a309cb6ab32b1c4c5"
      },
      "hia/platform/worker_subreaper_consumer_v1/source_contract.py": {
        "bytes": 11314,
        "git_blob": "f1bd5abacb69d9cb8aa832ffdb42dfdd632324eb",
        "mode": 420,
        "sha256": "b9f87d10920a8dffe6a2e2daa704da5f79d2cc3ee3589b83867c8839f64e5395"
      },
      "hia/platform/worker_subreaper_consumer_v1/unwind_return_linux_x64.S": {
        "bytes": 460,
        "git_blob": "4516de240bf6f27f7137099645ed8ec3b8cd48f1",
        "mode": 420,
        "sha256": "e20836b31362a06f458ab5f809d688de27386552f80e3b4667cbaa6ed6ba86ae"
      },
      "hia/platform/worker_subreaper_consumer_v1/verification.py": {
        "bytes": 9982,
        "git_blob": "8b593e7a65eff694067ae950a088c948eed5ea1a",
        "mode": 420,
        "sha256": "eb7d7b194666b09bc6fe763061b8bf3ce9254f8523289c4ac722a2e94de8746b"
      },
      "hia/tests/test_worker_subreaper_consumer.py": {
        "bytes": 4932,
        "git_blob": "7797285ad2ae6bab09ca1ca605081da38aba27d5",
        "mode": 420,
        "sha256": "ddcb37d663e8b94c1579043379dc2a0b94d88b71a7514e7f16bc75e9236207a5"
      },
      "trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs": {
        "bytes": 12613,
        "git_blob": "2bc06b114e1405d3940f39641e287eda67985bce",
        "mode": 420,
        "sha256": "e9ae8a0564a042399c1aa09029e5f6894764d7bcee4ed1f2184c4d2e2910fc17"
      },
      "trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs": {
        "bytes": 3818,
        "git_blob": "f85c6328d10bccac0fc09fd09f5aaeaefe1efb5b",
        "mode": 420,
        "sha256": "174c917d356b2f65986142d1260cd5be954c78ac12d7642ed32ba3a6d8fa52fc"
      }
    },
    "commit_bytes": 544,
    "commit_sha256": "c835f74c81774e612085369c511819b4f7c848407a4861eb29f0ffb1b243eb36",
    "path_tree_count": 10,
    "path_trees": {
      "": "cab5ffae100405478f5e5528cdd75dfe9bce281c",
      "hia": "ac8ea6b97c9f3d0db4aae5464387021671af6378",
      "hia/platform": "742e4e18c14f76d09f7698b2663fcd89522ef3ca",
      "hia/platform/worker_proc_children_consumer_v1": "303c697daecde0970dff02e289bf117a0489029b",
      "hia/platform/worker_subreaper_consumer_v1": "d402085dd2ad7fbaf5234c634843ab8a7d25a746",
      "hia/tests": "034d46795560e90de2e650287f936d986b15d402",
      "trillionnium": "6979bdc275805df6326ffff872cb91c71efba962",
      "trillionnium/crates": "39e14d3d67f010eccab3bb57cd0d30659c77749e",
      "trillionnium/crates/trnm-worker-agent": "ea738584f7d26c61c3b716165be96102d2282d7f",
      "trillionnium/crates/trnm-worker-agent/src": "c7822383e069ad266effee39dc986fe416dd265f"
    },
    "role": "donor",
    "root_tree": "cab5ffae100405478f5e5528cdd75dfe9bce281c"
  }
}


def require(condition, message):
    if not condition:
        raise ValueError("V65 source preparation: " + message)


def strict_json(raw):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON field")
        return result

    def constant(value):
        raise ValueError("V65 source preparation: nonfinite JSON constant " + value)

    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=constant)


def paths(names):
    result = []
    for name in names:
        require(type(name) is str and name and PurePosixPath(name).as_posix() == name
                and not PurePosixPath(name).is_absolute()
                and not any(part in ("", ".", "..", ".git") for part in name.split("/"))
                and not any(character in name for character in "\r\n\0\\*?[]!#"),
                "nonliteral repository input path")
        result.append(name)
    require(len(result) == len(set(result)) and len(result) <= 2048,
            "duplicate or oversized path roster")
    return sorted(result)


def identity(raw):
    return {
        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest(),
    }


def regular(root, name):
    paths((name,))
    path = root / name
    require(path.resolve(strict=True) == path and not path.is_symlink(), "source path aliases: " + name)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and stat.S_IMODE(before.st_mode) in (0o644, 0o755)
            and before.st_size <= MAX_FILE, "nonregular source, mode or size: " + name)
    physical = lambda value: (
        value.st_dev, value.st_ino, value.st_mode, value.st_nlink, value.st_size,
        value.st_mtime_ns, value.st_ctime_ns)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        require(physical(os.fstat(stream.fileno())) == physical(before), "source changed before read")
        raw = stream.read(MAX_FILE + 1)
        require(physical(os.fstat(stream.fileno())) == physical(before), "source changed during read")
    require(len(raw) == before.st_size and physical(path.lstat()) == physical(before),
            "source changed after read")
    return raw, stat.S_IMODE(before.st_mode)


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    path.write_bytes(raw)
    return identity(raw)


def source_maps(document):
    require(document.get("schema") == "trnm.current-cargo-graph-authority.v65"
            and document.get("historical_commit") == OLD
            and document.get("historical_tree") == OLD_TREE
            and document.get("source_counts") == COUNTS
            and all(document.get(name) is False for name in FALSE_CLAIMS),
            "reviewed source authority role differs")
    maps = document["source_maps"]
    require(set(maps) == {"old", "current"}, "source periods differ")
    result = {}
    for period in ("old", "current"):
        require({name: len(rows) for name, rows in maps[period].items()} == COUNTS,
                "complete source denominator differs")
        rows = {}
        for field in COUNTS:
            for name, row in maps[period][field].items():
                require(name not in rows, "source appears in multiple fields")
                rows[name] = row
        paths(rows)
        require(len(rows) == 841, "complete source roster differs")
        require(set(document["source_modes"][period]) == set(rows), "source mode roster differs")
        for name, row in rows.items():
            mode = document["source_modes"][period][name]
            if row is None:
                require(period == "old" and mode is None, "unexpected source absence")
            else:
                require(set(row) == {"bytes", "sha256", "git_blob"}
                        and type(row["bytes"]) is int and 0 <= row["bytes"] <= MAX_FILE
                        and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is not None
                        and re.fullmatch(r"[0-9a-f]{40}", row["git_blob"]) is not None
                        and mode in (0o644, 0o755), "malformed source identity")
        result[period] = rows
    require(set(result["old"]) == set(result["current"])
            and sum(row is None for row in result["old"].values()) == 61
            and all(row is not None for row in result["current"].values()),
            "historical absence denominator differs")
    return result


def document(root):
    raw, mode = regular(root, AUTHORITY)
    require(mode == 0o644 and identity(raw)["sha256"] == AUTHORITY_SHA,
            "unreviewed V65 authority")
    result = strict_json(raw)
    source_maps(result)
    return result


class Git:
    """All fetching is confined to explicit preparation materialization calls."""
    def __init__(self, root, output, timeout=900):
        self.root, self.output = root, output
        self.deadline = time.monotonic() + timeout
        self.commands = []

    def run(self, root, *arguments, data=None, fetch=False):
        remaining = self.deadline - time.monotonic()
        require(remaining > 0, "preparation time budget exhausted")
        environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        environment.update(
            LC_ALL="C", LANG="C", GIT_NO_REPLACE_OBJECTS="1",
            GIT_NO_LAZY_FETCH="0" if fetch else "1", GIT_TERMINAL_PROMPT="0",
            GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_OPTIONAL_LOCKS="0",
            GIT_ASKPASS="/usr/bin/false", SSH_ASKPASS="/usr/bin/false")
        command = ["/usr/bin/git", "--no-replace-objects", "-c", "credential.helper=",
                   "-c", "http.extraHeader=", *arguments]
        row = {"cwd": str(root), "args": command, "fetch_allowed": fetch}
        number = len(self.commands)
        try:
            process = subprocess.run(command, cwd=root, env=environment, input=data,
                                     capture_output=True, timeout=min(300, remaining), check=False)
            row.update(returncode=process.returncode, timed_out=False)
            streams = {"stdout": process.stdout, "stderr": process.stderr}
        except subprocess.TimeoutExpired as error:
            row.update(returncode=None, timed_out=True)
            streams = {"stdout": error.stdout or b"", "stderr": error.stderr or b""}
        for label, raw in streams.items():
            require(len(raw) <= 4 << 20, "Git preparation output exceeded bound")
            name = "git-" + str(number).zfill(3) + "." + label + ".raw"
            (self.output / name).write_bytes(raw)
            row[label] = {"path": name, **identity(raw)}
        self.commands.append(row)
        write_json(self.output / "commands.json", self.commands)
        require(row["returncode"] == 0 and not row["timed_out"],
                "Git preparation command failed: " + " ".join(arguments))
        return streams["stdout"]


def tree(git, root, commit, names):
    names = paths(names)
    rows = {}
    for raw in git.run(root, "ls-tree", "-rz", commit, "--", *names).split(b"\0"):
        if raw:
            header, name = raw.split(b"\t", 1)
            name = name.decode("utf-8")
            entry = header.decode("ascii").split()
            require(name in names and name not in rows and len(entry) == 3
                    and entry[0] in ("100644", "100755") and entry[1] == "blob"
                    and re.fullmatch(r"[0-9a-f]{40}", entry[2]) is not None,
                    "nonregular or unexpected Git input")
            rows[name] = entry
    return rows


def bind(rows, expected, modes):
    require(set(rows) == {name for name, row in expected.items() if row is not None},
            "Git source/absence roster differs")
    for name, row in expected.items():
        if row is not None:
            require(rows[name] == ["100" + format(modes[name], "o"), "blob", row["git_blob"]],
                    "Git source mode/blob differs: " + name)


def materialize(git, root, commit, names, create=False):
    names = paths(names)
    if create:
        require(not root.exists() and root.resolve(strict=False) == root,
                "historical materialization destination already exists or aliases")
        git.run(git.root, "worktree", "add", "--detach", "--no-checkout", str(root), commit)
    require(git.run(root, "rev-parse", "HEAD").decode().strip() == commit, "checkout head differs")
    git.run(root, "sparse-checkout", "set", "--no-cone", "--stdin",
            data=("".join("/" + name + "\n" for name in names)).encode("utf-8"), fetch=True)
    git.run(root, "read-tree", "--reset", "-u", commit, fetch=True)
    require(git.run(root, "sparse-checkout", "list").decode().splitlines()
            == ["/" + name for name in names], "physical sparse roster differs")
    require(not git.run(root, "status", "--porcelain=v1", "--untracked-files=no").strip(),
            "materialization changed tracked source")


def files(root, entries, expected=None):
    result = {}
    for name, entry in sorted(entries.items()):
        raw, mode = regular(root, name)
        row = identity(raw)
        require(row["git_blob"] == entry[2] and mode == int(entry[0][3:], 8),
                "materialized source is not its genuine Git blob/mode: " + name)
        if expected is not None:
            require(row == expected[name], "materialized source identity differs: " + name)
        result[name] = {**row, "mode": mode}
    require(sum(row["bytes"] for row in result.values()) <= MAX_TOTAL,
            "materialized source byte budget exceeded")
    return result


def local_objects(git, entries):
    oids = sorted({row[2] for rows in entries for row in rows.values()})
    require(0 < len(oids) <= 2048, "local object denominator differs")
    raw = git.run(git.root, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)",
                  data=("\n".join(oids) + "\n").encode("ascii"))
    lines = raw.decode("ascii").splitlines()
    require(len(lines) == len(oids), "incomplete local Git object readback")
    sizes = {}
    for oid, line in zip(oids, lines):
        parts = line.split()
        require(len(parts) == 3 and parts[:2] == [oid, "blob"] and parts[2].isdigit()
                and int(parts[2]) <= MAX_FILE, "required object is absent locally or oversized")
        sizes[oid] = int(parts[2])
    require(sum(sizes.values()) <= MAX_TOTAL, "complete local object byte budget exceeded")
    return sizes


def historical_objects(history):
    """Construct the finite object roster from actual commit/path bindings."""
    require(type(history) is dict and len(history) == 2,
            "two native historical commit bindings required")
    objects = {}

    def add(oid, kind, size=None, sha=None):
        require(type(oid) is str and re.fullmatch(r"[0-9a-f]{40}", oid) is not None,
                "literal native historical object required")
        require(kind in ("commit", "tree", "blob")
                and (size is None or type(size) is int and 0 <= size <= MAX_FILE)
                and (sha is None or type(sha) is str
                     and re.fullmatch(r"[0-9a-f]{64}", sha) is not None),
                "invalid native historical object identity")
        row = {"type": kind, "bytes": size, "sha256": sha}
        require(oid not in objects or objects[oid] == row,
                "conflicting native historical object bindings")
        objects[oid] = row

    roles = set()
    for commit, row in history.items():
        require(row["role"] in ("baseline", "donor") and row["role"] not in roles,
                "native historical roles differ")
        roles.add(row["role"])
        add(commit, "commit", row["commit_bytes"], row["commit_sha256"])
        require(row["path_trees"].get("") == row["root_tree"],
                "native historical root tree differs")
        required_trees = {""}
        for name in paths(row["blobs"]):
            required_trees.update(str(parent) for parent in PurePosixPath(name).parents
                                  if str(parent) != ".")
        require(set(row["path_trees"]) == required_trees,
                "native historical path tree roster differs")
        for oid in row["path_trees"].values():
            add(oid, "tree")
        require(row["blob_count"] == len(row["blobs"])
                and row["path_tree_count"] == len(row["path_trees"]),
                "native historical path denominator differs")
        for pin in row["blobs"].values():
            require(pin["mode"] in (0o644, 0o755), "native historical mode differs")
            add(pin["git_blob"], "blob", pin["bytes"], pin["sha256"])
    require(0 < len(objects) <= 2048, "native historical object budget exceeded")
    return dict(sorted(objects.items()))


def historical_object_sizes(git, objects, require_present=True):
    """Never enable lazy fetching while establishing local object availability."""
    oids = sorted(objects)
    raw = git.run(git.root, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)",
                  data=("\n".join(oids) + "\n").encode("ascii"))
    lines = raw.decode("ascii").splitlines()
    require(len(lines) == len(oids), "native historical object readback is incomplete")
    sizes, missing = {}, []
    for oid, line in zip(oids, lines):
        parts = line.split()
        if parts == [oid, "missing"]:
            missing.append(oid)
            continue
        expected = objects[oid]
        require(len(parts) == 3 and parts[:2] == [oid, expected["type"]]
                and parts[2].isdigit() and int(parts[2]) <= MAX_FILE
                and (expected["bytes"] is None or int(parts[2]) == expected["bytes"]),
                "native historical object type/size differs")
        sizes[oid] = int(parts[2])
    require(not require_present or not missing,
            "required historical object is absent locally: " + ",".join(missing))
    require(sum(sizes.values()) <= MAX_TOTAL, "native historical byte budget exceeded")
    return sizes, missing


def read_historical_objects(git, objects):
    sizes, _ = historical_object_sizes(git, objects)
    groups, group, size = [], [], 0
    for oid in sorted(objects):
        cost = sizes[oid] + 128
        require(cost <= 4 << 20, "native historical raw object exceeds command log budget")
        if group and size + cost > 3 << 20:
            groups.append(group)
            group, size = [], 0
        group.append(oid)
        size += cost
    if group:
        groups.append(group)
    result = {}
    for group in groups:
        raw = git.run(git.root, "cat-file", "--batch",
                      data=("\n".join(group) + "\n").encode("ascii"))
        offset = 0
        for oid in group:
            newline = raw.find(b"\n", offset)
            require(newline >= offset, "native historical object header missing")
            expected = objects[oid]
            require(raw[offset:newline].decode("ascii").split()
                    == [oid, expected["type"], str(sizes[oid])],
                    "native historical object stream differs")
            start, end = newline + 1, newline + 1 + sizes[oid]
            body = raw[start:end]
            require(len(body) == sizes[oid] and raw[end:end + 1] == b"\n",
                    "native historical object body is incomplete")
            header = (expected["type"] + " " + str(len(body))).encode("ascii") + b"\0"
            sha = hashlib.sha256(body).hexdigest()
            require(hashlib.sha1(header + body).hexdigest() == oid
                    and (expected["sha256"] is None or sha == expected["sha256"]),
                    "native historical object content identity differs")
            result[oid] = {"type": expected["type"], "bytes": len(body), "sha256": sha}
            offset = end + 1
        require(offset == len(raw), "native historical object stream has extra bytes")
    return result


def prepare_historical_objects(git, history, fetch=False):
    objects = historical_objects(history)
    _, missing = historical_object_sizes(git, objects, require_present=not fetch)
    if missing:
        # Keep commit, tree and blob wants separate: mixed tree:0 wants can
        # omit requested blobs. Each phase retains only its explicit objects
        # plus complete commit ancestry; no unselected donor tree is fetched.
        commits = [oid for oid in missing if objects[oid]["type"] == "commit"]
        trees = [oid for oid in missing if objects[oid]["type"] == "tree"]
        blobs = [oid for oid in missing if objects[oid]["type"] == "blob"]
        for selection, filter_spec in ((commits, "tree:0"), (trees, "tree:0"), (blobs, "blob:none")):
            if selection:
                git.run(git.root, "fetch", "--filter=" + filter_spec, "--no-tags",
                        "--no-write-fetch-head", "--no-auto-maintenance", "origin", *selection, fetch=True)
    actual = read_historical_objects(git, objects)
    for commit, row in history.items():
        require(git.run(git.root, "rev-parse", commit + "^{tree}").decode().strip()
                == row["root_tree"], "native historical commit/tree relation differs")
        for name, oid in row["path_trees"].items():
            if name:
                require(git.run(git.root, "rev-parse", commit + ":" + name).decode().strip() == oid,
                        "native historical path tree identity differs")
        entries = tree(git, git.root, commit, row["blobs"])
        bind(entries, {name: {key: value for key, value in pin.items() if key != "mode"}
                       for name, pin in row["blobs"].items()},
             {name: pin["mode"] for name, pin in row["blobs"].items()})
    return actual


def worker_history(git, root, head, fetch=False):
    require({row["role"]: row["blob_count"] for row in WORKER_HISTORY.values()}
            == {"baseline": 60, "donor": 21}, "native historical source denominator differs")
    for name, expected in WORKER_HISTORY_INPUTS.items():
        raw, mode = regular(root, name)
        require(mode == 0o644 and len(raw) == expected["bytes"]
                and hashlib.sha256(raw).hexdigest() == expected["sha256"],
                "native historical reader source differs: " + name)
    actual = prepare_historical_objects(git, WORKER_HISTORY, fetch=fetch)
    baseline = next(commit for commit, row in WORKER_HISTORY.items() if row["role"] == "baseline")
    git.run(root, "merge-base", "--is-ancestor", baseline, head)
    return {"historical_commits": 2, "historical_blob_paths": 81, "historical_path_trees": 35,
            "local_object_count": len(actual), "local_object_bytes": sum(row["bytes"] for row in actual.values()),
            "objects": actual, "baseline_ancestry_verified": True,
            "donor_ancestry_assumed": False, "lazy_fetch_enabled_during_readback": False}


def prepare(root, old_root, head, output):
    require(re.fullmatch(r"[0-9a-f]{40}", head or "") is not None, "literal current head required")
    require(root != old_root and root not in old_root.parents and old_root not in root.parents
            and root not in output.parents and old_root not in output.parents
            and output not in (root, old_root)
            and not output.exists() and output.resolve(strict=False) == output,
            "fresh independent preparation paths required")
    output.mkdir(parents=True)
    git = Git(root, output)
    report = {"schema": SCHEMA, "status": "RUNNING", "head": head,
              "root": str(root), "historical_root": str(old_root),
              "exact_committed_metadata_qualified": False,
              **{name: False for name in FALSE_CLAIMS}}
    write_json(output / "preparation.json", report)
    previous_umask = os.umask(0o022)
    try:
        require(git.run(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
                and git.run(root, "rev-parse", "HEAD").decode().strip() == head,
                "actual current root/head differs")
        require(git.run(root, "rev-parse", "--is-shallow-repository").decode().strip() == "false",
                "complete commit ancestry required")
        require(git.run(root, "config", "--get", "remote.origin.promisor").decode().strip() == "true"
                and git.run(root, "config", "--get", "remote.origin.partialclonefilter").decode().strip() == "blob:none",
                "explicit blob:none partial clone required")
        require(not git.run(root, "status", "--porcelain=v1").strip(), "initial checkout is not clean")
        bootstrap = tree(git, root, head, (SELF, AUTHORITY))
        require(len(bootstrap) == 2, "bootstrap Git inputs missing")
        files(root, bootstrap)
        doc = document(root)
        maps = source_maps(doc)
        names = paths(set(maps["current"]) | set(SUPPORT) | {SELF})
        current = tree(git, root, head, names)
        require(set(current) == set(names), "complete current support closure missing from candidate Git")
        bind({name: current[name] for name in maps["current"]},
             maps["current"], doc["source_modes"]["current"])
        git.run(root, "merge-base", "--is-ancestor", OLD, head)
        require(git.run(root, "rev-parse", OLD + "^{tree}").decode().strip() == OLD_TREE,
                "genuine V64 tree differs")
        old = tree(git, root, OLD, maps["old"])
        bind(old, maps["old"], doc["source_modes"]["old"])
        materialize(git, root, head, names)
        report["current_files"] = files(root, current)
        materialize(git, old_root, OLD, old, create=True)
        report["old_files"] = files(old_root, old, maps["old"])
        for name, row in maps["old"].items():
            if row is None:
                path = old_root / name
                require(not path.exists() and not path.is_symlink()
                        and path.resolve(strict=False) == path, "historical absence was materialized")
        historical = doc["frozen_authority_binding"]["historical_git"]
        require(len(historical["entries"]) == 69
                and git.run(root, "rev-parse", historical["commit"] + "^{tree}").decode().strip() == historical["tree"],
                "genuine 69-input retained Git authority differs")
        frozen = tree(git, root, historical["commit"], historical["entries"])
        require(frozen == historical["entries"], "retained historical Git bindings differ")
        frozen_root = output / "retained-git-source"
        materialize(git, frozen_root, historical["commit"], frozen, create=True)
        report["retained_git_files"] = files(frozen_root, frozen)
        raw, _ = regular(root, RELATION)
        require(identity(raw) == doc["frozen_authority_binding"]["v64_relation"], "frozen V64 relation differs")
        relation = strict_json(raw)
        require(relation["after_commit"] == OLD and len(relation["changes"]) == 2
                and git.run(root, "rev-parse", relation["before_commit"] + "^{tree}").decode().strip() == relation["before_tree"],
                "genuine V64 predecessor differs")
        predecessor = tree(git, root, relation["before_commit"], relation["changes"])
        expected = {name: row["before"] for name, row in relation["changes"].items()}
        bind(predecessor, expected, {name: 0o644 for name in expected})
        predecessor_root = output / "v64-predecessor-source"
        materialize(git, predecessor_root, relation["before_commit"], predecessor, create=True)
        report["v64_predecessor_files"] = files(predecessor_root, predecessor, expected)
        report["native_git_history"] = worker_history(git, root, head, fetch=True)
        objects = local_objects(git, (current, old, frozen, predecessor))
        require(sum(objects.values()) + report["native_git_history"]["local_object_bytes"] <= MAX_TOTAL,
                "combined source and historical object byte budget exceeded")
        require(files(root, current) == report["current_files"]
                and files(old_root, old, maps["old"]) == report["old_files"],
                "prepared source interval changed")
        report.update(status="PREPARED_LOCAL_GIT_INPUTS_NOT_METADATA_QUALIFICATION",
                      current_source_entries=841, historical_present_entries=780,
                      historical_absent_entries=61, retained_git_entries=69,
                      local_object_count=len(objects), local_object_bytes=sum(objects.values()),
                      local_objects=objects, commands=git.commands, network_disabled_readback=True)
        write_json(output / "preparation.json", report)
        return report
    except Exception as error:
        report.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)},
                      commands=git.commands)
        write_json(output / "preparation.json", report)
        raise
    finally:
        os.umask(previous_umask)


def verify(root, old_root, head, output):
    """Run the unchanged complete historical and committed source guards offline."""
    require(os.environ.get("GIT_NO_LAZY_FETCH") == "1", "offline Git readback must be explicit")
    before = (output / "preparation.json").read_bytes()
    preparation = strict_json(before)
    require(preparation["status"] == "PREPARED_LOCAL_GIT_INPUTS_NOT_METADATA_QUALIFICATION"
            and preparation["head"] == head and preparation["root"] == str(root)
            and preparation["historical_root"] == str(old_root),
            "preparation belongs to another source interval")
    historical_output = output / "offline-native-history"
    require(not historical_output.exists(), "fresh offline historical readback evidence required")
    historical_output.mkdir()
    historical_git = Git(root, historical_output)
    require(worker_history(historical_git, root, head) == preparation["native_git_history"],
            "offline native historical source binding differs")
    import hia_exact_ci_graph_v65 as observed
    observed._roots(root, old_root, head, True)
    baseline, retained_graphs, frozen_binding = observed.frozen(root)
    native_names, native_binding = observed.native_roster(root, head)
    maps, modes, delta, physical = observed._source_admission(root, old_root, baseline, native_names, head)
    document, graphs, admission = observed.admit(root, head)
    require(maps == document["source_maps"] and modes == document["source_modes"]
            and delta == document["source_transition"]
            and frozen_binding == document["frozen_authority_binding"]
            and native_binding == document["native_input_roster"],
            "complete offline source authority differs")
    require(len(observed.retained.retained_replay_source_snapshot(root)) == 81,
            "complete frozen physical replay denominator differs")
    require((output / "preparation.json").read_bytes() == before
            and observed._source_admission(root, old_root, baseline, native_names, head)
            == (maps, modes, delta, physical)
            and observed.admit(root, head) == (document, graphs, admission),
            "offline source verification interval changed")
    result = {"schema": SCHEMA, "status": "PASS_OFFLINE_FULL_SOURCE_REPLAY_NOT_METADATA_QUALIFICATION",
              "head": head, "source_entries": 841, "retained_git_entries": 69,
              "frozen_physical_entries": 81, "git_lazy_fetch_disabled": True,
              "native_historical_blob_paths": 81, "native_historical_commits": 2,
              "preparation": identity(before), "exact_committed_metadata_qualified": False,
              **{name: False for name in FALSE_CLAIMS}}
    write_json(output / "offline-verified.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("materialize", "verify"), required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--historical-root", type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    old_root, output = args.historical_root.absolute(), args.output.absolute()
    require(Path(__file__).resolve(strict=True) == root / SELF, "executing preparer belongs to another root")
    report = (prepare(root, old_root, args.head, output) if args.phase == "materialize"
              else verify(root, old_root.resolve(strict=True), args.head, output.resolve(strict=True)))
    print(report["status"])


if __name__ == "__main__":
    main()
