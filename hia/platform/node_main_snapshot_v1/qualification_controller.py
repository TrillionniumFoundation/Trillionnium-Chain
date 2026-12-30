"""Eleven-root main Node successor; original product gates remain unchanged."""
from __future__ import annotations
import argparse, ast, base64, builtins, copy, gzip, hashlib, json, os, platform, re, stat, struct
import subprocess, sys, threading, traceback, types
from contextlib import contextmanager
from pathlib import Path
from hia.platform.node_integrated_source_v3 import publish
from hia.platform.worker_followup_main_profile_source_v1 import node as merged
from . import native_receipts

ROOT = publish.ROOT
SELF = "hia/platform/node_main_snapshot_v1/qualification_controller.py"
CORE_PREFIX = "hia/platform/node_initialization_current_v1/"
HISTORICAL_COMMIT = "9e081861ec1b6eccb6c6ff6fb828c2f2fb64dfa4"
HISTORICAL_TREE = "b36de36ba8fb5cbf365f6596a0cc6e52294ab3c7"
ADMISSION_SCHEMA = "trnm.node-main-snapshot.source-admission.v1"
QUALIFICATION_SCHEMA = "trnm.node-main-snapshot.qualification.v1"
HISTORY_SCHEMA = "trnm.node-current-snapshot.retained-view.v1"
EXPECTED_MEMBERS = {"initialization": 29, "directory": 2, "database": 2, "owner": 2, "path": 12, "existing": 2}
CORE_MODULES = (
    "node_init_elf", "directory_archive", "db_metadata_archive", "db_metadata_source",
    "owner_metadata_archive", "owner_metadata_source", "path_primitives_archive",
    "path_primitives_source", "existing_owner_archive", "existing_owner_source",
    "existing_io_source", "source_census", "merged_projection", "directory_joint27_source",
    "directory_joint27_qualification", "directory_names29_source",
    "directory_names29_qualification", "qualification_common", "qualify", "qualification_controller",
)
PINNED_CORE = {
 "node_init_elf": [25733, "55fa9032f4bc617f1342e8dfa1b12f092db5c01732985ac3d1799b9a500820aa"],
 "directory_archive": [16395, "04e3c576b550343d2c3b28c9d384393650508e6c23cf134b3b985db06101f2b6"],
 "db_metadata_archive": [21944, "a14bd86360d31b02d3a1418c069ad969116114bb43cb3357ec01922250916080"],
 "db_metadata_source": [11339, "1c5539253f72ccda635e9fb6bd1485dbec9898f2553c16f1084da71e199e9e7d"],
 "owner_metadata_archive": [22083, "3fc02f2d81a41de7c0d2c15d767b71cf2a900a40ee04ebbf9ea700869eb25945"],
 "owner_metadata_source": [11288, "c297c725c253ca702cdebb2677fde7225df31c8e5719bbfce62a1f4dad1a74b7"],
 "path_primitives_archive": [55177, "c4d240d6c83b4b2b7c3e83fc6873f0f248685cfaed8e0e8f8cd8de06909e450b"],
 "path_primitives_source": [13172, "95a1b0b0d04c3aae51303346c47b5670c93b427647735d6ff44cb9f1b02f3439"],
 "existing_owner_archive": [23281, "be0d1ee9fb8af15bea23ed2c985b8324a90d2a21383b9a1bb3510cec4ee3d6a9"],
 "existing_owner_source": [10457, "13acf98a231a8a88ae4312808cfafd9be22009f5961b6bf902427143bc3ce460"],
 "existing_io_source": [10821, "2f78274220356c0ec5aba23f0201f191f284ab75de1418557a896b0d36bcdcf5"],
 "source_census": [9178, "ea4a6c2a4b70657fe987620684d4fb5ed9294894736e296c0ab878053517f2b6"],
 "merged_projection": [39124, "9abaa5fddc8c88fae125ef2d2a438b43a71385330c7494cde4120eb2e2b27cac"],
 "directory_joint27_source": [14861, "745c06d05e01e9ddbf3dc11b2fe97fd0b32f24f051fe3b780a825b0527ed73ca"],
 "directory_joint27_qualification": [7181, "a87ebb282744ca6e1c66d9a3a5f9396934e2e9ad26c1e526746d2b7e6388ed93"],
 "directory_names29_source": [21487, "54ac6812a3b91b0fcab8b99dc93780fcfb621004c255f29e5625c8fa4f643c84"],
 "directory_names29_qualification": [10479, "3a68e8e907704f4d8c0db2822b3f1b425d141957030b9ba4629632822b444ecc"],
 "qualification_common": [88886, "c272b7f63dc0abd555614623c81093aa9479795382622cdcef2d40c11eac48c4"],
 "qualify": [78280, "0b3c956523fbffbd6127c4bf1bbe8230355b35a105516a78ee95ffe1a03fcc3d"],
 "qualification_controller": [16103, "69884453c9395b9f20572486995b8dea7a7b89a021dcaa0ed371f71f3718e878"],
}
INCOMING_REVIEWED_CALLERS = {'hia/components.json': [1100655, '94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b'],
 'hia/platform/node_canonicalize_suffix_v1/CONTRACT.md': [2942,
                                                          'f90b7f0d9ea376456a24b6122de61ebb695c59791f96e801ca9a87861d68c8a2'],
 'hia/platform/node_canonicalize_suffix_v1/step.hepta': [4795,
                                                         '3e502dfa1315c5a0f8beb689b681f037a5bb64940af4e1110e53d5428b08f939'],
 'hia/platform/node_canonicalize_v1/CONTRACT.md': [4920,
                                                   '8fb3eae69fc7ae0189b34af26aa5011c386fe7f81ce7d131cb25d735cc0b5860'],
 'hia/platform/node_canonicalize_v1/step.hepta': [60754,
                                                  '1aec384f3f8f16d05a7fba261fdfd169a949b0bd4d44b0986c0d362a8771b9e1'],
 'hia/platform/node_db_metadata_statx_v1/CONTRACT.md': [4432,
                                                        '501639e7dee34679d75d25b4e4a308b6ae99b739197ed1b9cc66cb49563f8bd3'],
 'hia/platform/node_db_metadata_statx_v1/linux_x64.S': [5103,
                                                        '106da76b96a3f5e375d3676d896b3c330eaab26d8fab53a45fb80b0828a5fbde'],
 'hia/platform/node_db_metadata_statx_v1/static_build.py': [10781,
                                                            '14e457d506e7028d6cdbab51398edddce4b776f6847b2c1ee5e72de25e505933'],
 'hia/platform/node_db_metadata_statx_v1/step.hepta': [21709,
                                                       'b75903daed34d7085ef8e0ea6a694025d4791618ed47b2f611bf710e81d0c1cb'],
 'hia/platform/node_directory_create_all_v1/CONTRACT.md': [15224,
                                                           '69c185a3db242ecffa1d51698eaa2f81286bd630ec41b27979ec6c3380146ded'],
 'hia/platform/node_directory_create_all_v1/INHERITANCE.md': [4642,
                                                              '986ed2956b13ae43a8f91280683139707c0a57497a188f0bad1d4557a3ea8edf'],
 'hia/platform/node_directory_create_all_v1/consumer_delta_v2.json': [6695,
                                                                      'f4cf890e53b8973e9ee7de1eca02a2d170c9251ddf930b205b0c140a08615a97'],
 'hia/platform/node_directory_create_all_v1/consumer_delta_v2.py': [7272,
                                                                    '02a5883b933613f5c24c15ffb3a125d0c900e53f63b2cd0d012e501e168c1c89'],
 'hia/platform/node_directory_create_all_v1/linux_x64.S': [6956,
                                                           '8fb9f9ecb065f44eb39dc0abb359c8aa952ff43268feb7a6827bd6e357fe3769'],
 'hia/platform/node_directory_create_all_v1/step.hepta': [44096,
                                                          '2b300311e6c8704f0332329adeb99a30458f16485038cfd9ee301a4a904d5cbc'],
 'hia/platform/node_directory_joint27_v1/merged_projection.py': [53595,
                                                                 'dbe54e7d2679eb392ca30a0f55d7ec259cd0926ba7e45a7e8fb1bfd1085f3304'],
 'hia/platform/node_directory_joint27_v1/node_init_elf.py': [29127,
                                                             '7f6cdbe1995edb5e7cd931438580f2425a659ee4f18fb59f59084632c249ca15'],
 'hia/platform/node_directory_joint27_v1/projection_contract.json': [65309,
                                                                     'e51a9129d3878f5fe56d602f14da95d8fa47fd2aadf0f2331ce225d5386e1899'],
 'hia/platform/node_directory_joint27_v1/static_build.py': [22472,
                                                            'fddb6e32da183b281881f90bfd37b13a7115427775c0c4126e031236f4def8d4'],
 'hia/platform/node_directory_metadata_statx_v1/CONTRACT.md': [14473,
                                                               '306c2971b6fc4a11c77ab90e104b2c106e6aa6113cfff75d6af183eeff082f03'],
 'hia/platform/node_directory_metadata_statx_v1/consumer_inverse.json': [17218,
                                                                         '809eb009cc41dd02a4d3a54e393417a49aea2bde99222dbf95b1ad7859fb8553'],
 'hia/platform/node_directory_metadata_statx_v1/consumer_original.py': [4911,
                                                                        '9deebda22878d28fd295cd40678ad902f98e310b54c4db5d8caccad25a01de6c'],
 'hia/platform/node_directory_metadata_statx_v1/linux_x64.S': [5574,
                                                               'e42c9649418eefaf4b18790780bca880795ad66919a8dd0fdf1591927befa439'],
 'hia/platform/node_directory_metadata_statx_v1/step.hepta': [21716,
                                                              '601309acdf086f574d1a362afe43c5c98289755de6554888b06002ee442ad985'],
 'hia/platform/node_directory_names29_v1/merged_projection.py': [66366,
                                                                 'a20a0bd26bd9babda88b507fe2374f880528b6a50922c7ebad9e76081fc3589d'],
 'hia/platform/node_directory_names29_v1/projection_contract.json': [53055,
                                                                     '07eeb7e9f6b187dd29a04363be04e3c4a71fa96ad693350cb5a2e0bf25e9293b'],
 'hia/platform/node_directory_names29_v1/static_build.py': [20243,
                                                            '9db3a40df687e44f96c46e67b7eb31ce39f7051407cc222f690f8dde6e950612'],
 'hia/platform/node_directory_names_v1/CONTRACT.md': [1739,
                                                      '604776f13df788bf4bbf79c2719731b5923b1e3e512eb3c1c0ebc110070d4e5b'],
 'hia/platform/node_directory_names_v1/INHERITANCE.md': [1293,
                                                         'ff31dc8e906e997002bfccd08b091cf56fd4b6c7ce7a926d3abe8f41b9560355'],
 'hia/platform/node_directory_names_v1/consumer_source.py': [5336,
                                                             'd1dc5a50cd85738f86658895ddea4d62fd5d6ef47ce38172c0bb873eb2c8f1d5'],
 'hia/platform/node_directory_names_v1/linux_x64.S': [10341,
                                                      'a3bdea7b0dbfdcfc367952f1b41de19d4846b637d786fa9a33c5ad54fa246d62'],
 'hia/platform/node_directory_names_v1/step.hepta': [47478,
                                                     '3018cf12a716702f43ae4188c26f77666af1d4bd8e33c2274700b77ea924f67a'],
 'hia/platform/node_directory_permissions_v1/CONTRACT.md': [9450,
                                                            'b138045558b4c61ed82325b563c83c04e3dc92c41000e3d0eb1b7ef8241d1f88'],
 'hia/platform/node_directory_permissions_v1/INHERITANCE.md': [4238,
                                                               'c7e5526c593576f40e66fffe3420513961ff6efe92520ad6dfbd8d1e578d5728'],
 'hia/platform/node_directory_permissions_v1/consumer_delta_v2.json': [6950,
                                                                       'b588733a9d54864447009fa65ec25d262cf0eb656c31bd04fc94bdc4302ef8ee'],
 'hia/platform/node_directory_permissions_v1/consumer_delta_v2.py': [7132,
                                                                     'b90be4ec5ae151a86dd6355997c0fe687b526730dc24729a306f5acbbf490158'],
 'hia/platform/node_directory_permissions_v1/linux_x64.S': [3268,
                                                            'dd065ac135e5f16fb5b14c338a0531bb25ceb268e49761ad5cb1bb0e3ee64687'],
 'hia/platform/node_directory_permissions_v1/step.hepta': [10682,
                                                           'c8342a2897928994df2080391cd6e2d00586376114bb577f942c674824d221fe'],
 'hia/platform/node_effective_access_v1/CONTRACT.md': [4089,
                                                       'db37a2b739812fb2d0072fe84fa6426cc77747940fbd7de1cd219319f5b2ae81'],
 'hia/platform/node_effective_access_v1/linux_x64.S': [3124,
                                                       'e5d8ed687d789fc9fc7f9dc534fa3e453e85007bd95d5d767c2b2796ceb6872d'],
 'hia/platform/node_effective_access_v1/step.hepta': [13119,
                                                      '98458f4c8bb93a045c4bc27926e720a107352c8ed53921e3e02721ea44c9f340'],
 'hia/platform/node_existing_owner_lock_v1/CONTRACT.md': [2997,
                                                          '7e535f292a0ec2546b708b044f44a83fab1986c2c6e11228328388faa550a0a5'],
 'hia/platform/node_existing_owner_lock_v1/linux_x64.S': [7194,
                                                          '146a422158aeced8fdfa3920683346df1da5ee549c59c5689b61086195f2dfe0'],
 'hia/platform/node_existing_owner_lock_v1/static_build.py': [11181,
                                                              '1650d6248bbfdd08b84d670ca35bcc391b83738136535f3a4205f6a457527961'],
 'hia/platform/node_existing_owner_lock_v1/step.hepta': [14527,
                                                         '002e4faa6599d45a9e372f47a45caf17f241e5f3b22ebfac792e37b0d6fed304'],
 'hia/platform/node_getcwd_entries_v1/linux_x64.S': [10409,
                                                     '8b4b305fab84bb697606908a28e69185cc9c9762afc95dbd9845cd3c399dcc17'],
 'hia/platform/node_getcwd_entries_v1/step.hepta': [45702,
                                                    '01509b0e837e8b09b779a4691ec5e80479c5e7eb28893eb0529b30b494c80807'],
 'hia/platform/node_getcwd_fallback_v1/CONTRACT.md': [5266,
                                                      '6814b8be23cff99e53b6d62f626998b40ad42a9b68cbc0a7d6c5a3df93d6364f'],
 'hia/platform/node_getcwd_fallback_v1/linux_x64.S': [2975,
                                                      '4be28c4d760c39d1afa1a32d9ba4175e4bf7a5b6b761a9e957a5fae4cdb987e7'],
 'hia/platform/node_getcwd_fallback_v1/step.hepta': [87743,
                                                     '257a696f3d2f6b789f5736b5840f09c138d45b80214aa07bf8d583bafa12eb48'],
 'hia/platform/node_getcwd_v1/CONTRACT.md': [4827,
                                             'faeb130adb5b096e03e31159cc4f90784d14dbb7c0e9341da511cb6e095f8f9c'],
 'hia/platform/node_getcwd_v1/linux_x64.S': [2421,
                                             '5dce06642b504215b61bffa083b99b2a82f93c76fa89e3f44e6483212eb926f4'],
 'hia/platform/node_getcwd_v1/step.hepta': [8005,
                                            '0199759c609cd493e6a6ac8ad3183367dbe75aab6695ebe10cd87a646cb33289'],
 'hia/platform/node_init_io_v1/static_build.py': [12457,
                                                  'aa20692246eb5b688b1b0edfd81cfd4759c23b4548a36d5f0dfe2497991554d7'],
 'hia/platform/node_init_schema_validation_v1/node_init_elf.py': [41799,
                                                                  '2daa9f63cfc0b3f075cc5d3f6ed7148837118c6dd187b57659a92f498be4fa80'],
 'hia/platform/node_initialization_current_v1/DIRECTORY_JOINT27.md': [6499,
                                                                      'bf620d61aa46e3dc1fcabccad8f9dd79d8da0d0287cd4d98802dcfbfd128a527'],
 'hia/platform/node_initialization_current_v1/DIRECTORY_NAMES29.md': [2016,
                                                                      '1925c38216a6bc051d8526276fc03e969a25333971947c3edecf993b53bdac88'],
 'hia/platform/node_initialization_current_v1/db_metadata_archive.py': [21944,
                                                                        'a14bd86360d31b02d3a1418c069ad969116114bb43cb3357ec01922250916080'],
 'hia/platform/node_initialization_current_v1/db_metadata_source.py': [11339,
                                                                       '1c5539253f72ccda635e9fb6bd1485dbec9898f2553c16f1084da71e199e9e7d'],
 'hia/platform/node_initialization_current_v1/db_metadata_source_contract.json': [11465,
                                                                                  '8b1a95b3e6262aa7497f52360a0faddbf63e7ca915d5d3c285bac909822066f7'],
 'hia/platform/node_initialization_current_v1/directory_joint27_contract.json': [26140,
                                                                                 'ba89a5a2c08afaa66a8e7609003714b86bb9af50f7d966651343408044295a0e'],
 'hia/platform/node_initialization_current_v1/directory_joint27_qualification.py': [7181,
                                                                                    'a87ebb282744ca6e1c66d9a3a5f9396934e2e9ad26c1e526746d2b7e6388ed93'],
 'hia/platform/node_initialization_current_v1/directory_joint27_source.py': [14861,
                                                                             '745c06d05e01e9ddbf3dc11b2fe97fd0b32f24f051fe3b780a825b0527ed73ca'],
 'hia/platform/node_initialization_current_v1/directory_names29_contract.json': [17850,
                                                                                 'ffc417769608860d813748446c9ea962670ea7d9ef418b6a6d5e12f81e4c06e6'],
 'hia/platform/node_initialization_current_v1/directory_names29_qualification.py': [10479,
                                                                                    '3a68e8e907704f4d8c0db2822b3f1b425d141957030b9ba4629632822b444ecc'],
 'hia/platform/node_initialization_current_v1/directory_names29_source.py': [21487,
                                                                             '54ac6812a3b91b0fcab8b99dc93780fcfb621004c255f29e5625c8fa4f643c84'],
 'hia/platform/node_initialization_current_v1/existing49_parent_contract.json': [11090,
                                                                                 'af56ccf6970b5caa0450c790c526b2ba10931bb5e710f7234a97e200cdc1f848'],
 'hia/platform/node_initialization_current_v1/existing49_projection.py': [54650,
                                                                          '62fbe10622f2d48c3368a77368e5bf14920442572499a396c93a8ea8accd5cb4'],
 'hia/platform/node_initialization_current_v1/existing_io_source.py': [10821,
                                                                       '2f78274220356c0ec5aba23f0201f191f284ab75de1418557a896b0d36bcdcf5'],
 'hia/platform/node_initialization_current_v1/existing_io_source_contract.json': [17660,
                                                                                  'b69b9e21609d2985c8f276b6459a7c77a308781bd2d328795f153ba294cb6c36'],
 'hia/platform/node_initialization_current_v1/existing_owner_archive.py': [23281,
                                                                           'be0d1ee9fb8af15bea23ed2c985b8324a90d2a21383b9a1bb3510cec4ee3d6a9'],
 'hia/platform/node_initialization_current_v1/existing_owner_source.py': [10457,
                                                                          '13acf98a231a8a88ae4312808cfafd9be22009f5961b6bf902427143bc3ce460'],
 'hia/platform/node_initialization_current_v1/existing_owner_source_contract.json': [8941,
                                                                                     'f638bc32055ced93fdaef5994050c5f0bbec7f844a48caad1412bb7f31f6c758'],
 'hia/platform/node_initialization_current_v1/existingio49_parent_contract.json': [10062,
                                                                                   'f1e9d6c51359dff61b26d140cad852d49b3258472d9420a990a2ac594963a122'],
 'hia/platform/node_initialization_current_v1/existingio49_projection.py': [55065,
                                                                            'eaa16b85b6e6c0c621514d60991f997012c7859bd38eb39cc4095bdc24aaedb0'],
 'hia/platform/node_initialization_current_v1/owner35_parent_contract.json': [3862,
                                                                              'e0c9eb774fc208d5df292bc4f91f3dfaa547fb4b39b5cf2f41682b646f84e4ae'],
 'hia/platform/node_initialization_current_v1/owner35_projection.py': [47710,
                                                                       '7372c6906fa716efb1571239bf729ecb710f632db833c12406901ab2a6dd48fe'],
 'hia/platform/node_initialization_current_v1/owner_metadata_archive.py': [22083,
                                                                           '3fc02f2d81a41de7c0d2c15d767b71cf2a900a40ee04ebbf9ea700869eb25945'],
 'hia/platform/node_initialization_current_v1/owner_metadata_source.py': [11288,
                                                                          'c297c725c253ca702cdebb2677fde7225df31c8e5719bbfce62a1f4dad1a74b7'],
 'hia/platform/node_initialization_current_v1/owner_metadata_source_contract.json': [14991,
                                                                                     'be1bf67be231afaedb04f096391a178fd2f40d1f27eb796d81e036cf32393fab'],
 'hia/platform/node_initialization_current_v1/path47_parent_contract.json': [7341,
                                                                             '890fd629075b385d1284547bde08946868fce1928b074177a74661977f355a0d'],
 'hia/platform/node_initialization_current_v1/path47_projection.py': [49630,
                                                                      'bd2da413b45b23c8509ffa04183e40aa483e02c16d043d16e435bb1b85c626ff'],
 'hia/platform/node_initialization_current_v1/path_primitives_archive.py': [55177,
                                                                            'c4d240d6c83b4b2b7c3e83fc6873f0f248685cfaed8e0e8f8cd8de06909e450b'],
 'hia/platform/node_initialization_current_v1/path_primitives_source.py': [13172,
                                                                           '95a1b0b0d04c3aae51303346c47b5670c93b427647735d6ff44cb9f1b02f3439'],
 'hia/platform/node_initialization_current_v1/path_primitives_source_contract.json': [15173,
                                                                                      '7087d6d6f9e5910fa140820eb3a93a32e8feca08a2d642759644decec387ca46'],
 'hia/platform/node_initialization_current_v1/source_census.py': [9178,
                                                                  'ea4a6c2a4b70657fe987620684d4fb5ed9294894736e296c0ab878053517f2b6'],
 'hia/platform/node_marker_create_v1/CONTRACT.md': [9308,
                                                    '4430e30eaa209add1fd4ace505455a8346edea2fc24a61c96710d9e8df719dea'],
 'hia/platform/node_marker_create_v1/linux_x64.S': [3838,
                                                    '9b73d9617b25e15c45440bfc9587d16102a1c33ed7c194b008d328161d8cd4a2'],
 'hia/platform/node_marker_create_v1/node_init_elf.py': [21821,
                                                         '450fe2e4df803ebfbba0465366298a6c772abb69b540679625e07aa16775e32e'],
 'hia/platform/node_marker_create_v1/static_build.py': [16237,
                                                        '125d8e033202bc0d01305213d969214c6932101b74dbb1e9384ccb5d3efe2aea'],
 'hia/platform/node_marker_create_v1/step.hepta': [10773,
                                                   '62c5088cb7cfb9613bb7caad468b306e0939e93325291baba32563a854b90514'],
 'hia/platform/node_marker_metadata_statx_v1/CONTRACT.md': [5726,
                                                            '7f6be6a4e57932589b63e0d56f2358b200424be51bf6872702353a761a76bb22'],
 'hia/platform/node_marker_metadata_statx_v1/linux_x64.S': [2931,
                                                            'e8642b275e06ab55bb91276e94cc47a25021b47e651c73eaff6ea89dc162cca6'],
 'hia/platform/node_marker_metadata_statx_v1/node_init_elf.py': [18475,
                                                                 '5510bae0d9ffb8f24c08ed76a0ccd4168b5ae4091adbc4441da2aa3872e7eb51'],
 'hia/platform/node_marker_metadata_statx_v1/static_build.py': [15126,
                                                                'cc7f9a54c881ebc960e7505eff4d85527a872af6af54d7e5d1190f50f7c0cb7e'],
 'hia/platform/node_marker_metadata_statx_v1/step.hepta': [15519,
                                                           '980ede1b1410317fb7dfb040b5950d0b55db29cb42447786a8eff1c06a9a9efb'],
 'hia/platform/node_marker_open_v1/CONTRACT.md': [7961,
                                                  'e7a0a79b1ad7f7ab77cbf35b34a249a9bd5d134d4834bd39dd547d043c120c34'],
 'hia/platform/node_marker_open_v1/linux_x64.S': [3712,
                                                  'cd67c3b6c5155087093f5ae689aba09b23455d813955e5e6ddc48c39837ad1bf'],
 'hia/platform/node_marker_open_v1/node_init_elf.py': [18927,
                                                       '54318fb01ea5870f8ae0250a90b214b431d5c84498f3f166b4e097e7875e4960'],
 'hia/platform/node_marker_open_v1/static_build.py': [15250,
                                                      '06a9318d2853353408df2a646dc13aa83f434604576d814992348128e352dae5'],
 'hia/platform/node_marker_open_v1/step.hepta': [10771,
                                                 '67196ef47abbe9ac6b3934bd44ae82a37d99a957c4a480cc91f4eb0a52741352'],
 'hia/platform/node_owner_lock_v1/CONTRACT.md': [13778,
                                                 'eac65915893c6f16a40963620545ccc6fe440d70181e768bf37bdf4cef871d35'],
 'hia/platform/node_owner_lock_v1/linux_x64.S': [6288,
                                                 '45b45c05f1bbe4b50f1c6accff7b7ee3cb9bad866194cc247623508ae15a37a7'],
 'hia/platform/node_owner_lock_v1/node_init_elf.py': [20717,
                                                      'b58db2144ae0506596ade78406f7c8c8c841b7a39163dc1c86811f5f44110bdd'],
 'hia/platform/node_owner_lock_v1/static_build.py': [15834,
                                                     '1ea742b8131ad995a984cab099d68b407d7a1efd8839dc5caa49f0efeee97fd3'],
 'hia/platform/node_owner_lock_v1/step.hepta': [14472,
                                                '6ad0fd61ea627ca84cb8de8af5f6759c93c580a95817de194de47ea6cc80a107'],
 'hia/platform/node_owner_metadata_statx_v1/CONTRACT.md': [2866,
                                                           'a3c83ee9f6e04e4d650f5bb1eef0387f0441f66228e73a76be1dfeb676918829'],
 'hia/platform/node_owner_metadata_statx_v1/linux_x64.S': [2947,
                                                           'a5e8cc3170bed5f6bf80df9f5636997cc8b1b7dc4c60c751870cfd0e841cca2b'],
 'hia/platform/node_owner_metadata_statx_v1/static_build.py': [10823,
                                                               '1a69264deeab9a62b5523ec7c79e84e4112858bd93a54c4873db4de66a455a54'],
 'hia/platform/node_owner_metadata_statx_v1/step.hepta': [16705,
                                                          'a3648744f4bcf1e683d87ddff08ca506f29be1cf5de5123bc06416770100aa4c'],
 'hia/platform/node_path_exists_v1/CONTRACT.md': [9946,
                                                  'e07dca4cf90b5815d9bb061dcc7d64288b4780f723924b0d2b3a18c0b432d836'],
 'hia/platform/node_path_exists_v1/linux_x64.S': [3459,
                                                  '2cde0a655be65a1a3584db854b15ec07fc7e8b3c434809ad97d6385128a0fe5c'],
 'hia/platform/node_path_exists_v1/node_init_elf.py': [22407,
                                                       'ce5aaa7f7d4ca08856e7274bcc7562baa5fb84a39b4eeb0b075bc71fb86a54b3'],
 'hia/platform/node_path_exists_v1/static_build.py': [16411,
                                                      'b7d2c18862153145368319f9376b8343af61858c65593ad309cddefd4929527b'],
 'hia/platform/node_path_exists_v1/step.hepta': [18008,
                                                 '8b6a1d3b5111d2d8b140b9da9912602797b78816debade4b1f9a384359daf669'],
 'hia/platform/node_path_metadata_statx_v1/CONTRACT.md': [6127,
                                                          'c8c3db609d870be6c6b2bc54c8b0eaab395db84ea2c11bde0831d13c8fff0171'],
 'hia/platform/node_path_metadata_statx_v1/linux_x64.S': [3436,
                                                          'e283992db45b03963360f2b5f6a1d17f3828de4de56ea811d42794a126534679'],
 'hia/platform/node_path_metadata_statx_v1/node_init_elf.py': [20187,
                                                               '2d1a84c8b81308ebd049df13ccfa33e831888911c164b6278edf9fc1ea08219d'],
 'hia/platform/node_path_metadata_statx_v1/static_build.py': [15821,
                                                              'd52829d9c415e3f33d088443fea4aefe09c43aade92ad1217e4bfe42e7703817'],
 'hia/platform/node_path_metadata_statx_v1/step.hepta': [19474,
                                                         '121b110b68b3ca4464e5679be9e982307512dfc2fb2890bed5d3909eab187f48'],
 'hia/platform/node_path_primitives_v1/CONTRACT.md': [4259,
                                                      'a40b14b6c62e060b1f7f7f1f7f3e8a5a8155a1151c4044f8b6757d915f1bb56c'],
 'hia/platform/node_path_primitives_v1/static_build.py': [22688,
                                                          '93b7c517e9470e2c94dcdb5988f09680a75c338c69d6d6fee6b828c4ca2eb9db'],
 'hia/platform/node_readlink_v1/CONTRACT.md': [3852,
                                               'e7df8ab1129a9832197fb5755d9324a4ab05fb5baedc28ca4e19f3dcd54aeb1a'],
 'hia/platform/node_readlink_v1/linux_x64.S': [2753,
                                               '45d1ad6aeb2ec75d0d838efc0e7e1078edd76a97be277754078ff076e0cc7384'],
 'hia/platform/node_readlink_v1/step.hepta': [11029,
                                              'cb63208043abb002237e9b921a10d0e5d69cde7236d60d2f925e02e3cfcf88e0'],
 'hia/tests/c_node_canonicalize_suffix_oracle.c': [1757,
                                                   '3bbbc13643d0ad811510489033cbf67fc6129ca5ac744db396156de0c7d2ec1f'],
 'hia/tests/getcwd_reference/config.h': [362, '3943f0116e3daed03e271fb0098d23d2a5a7150631b4f0f12011413e89a1f5f9'],
 'hia/tests/getcwd_reference/glibc_generic_getcwd.c': [14098,
                                                       '6c80f27fe356490ef4de4b544760e8f947fbd22b8689cf178af15735098e4ad1'],
 'hia/tests/getcwd_reference/pathmax.h': [20, 'd103e54fea2dcd6be9157554a791f876d8f41ca9ac1cb22245e33e2d18145ca3'],
 'hia/tests/node_directory_create_all_layout.c': [2125,
                                                  'a9cbbab4bd79fcd27cb980d8ac870b044ed68187980c53b168cb375e7f2d1ae8'],
 'hia/tests/node_directory_metadata_statx_layout.c': [6077,
                                                      'e665a78b279003807f21927677a15be54e78625f1dd4b1b742fa04f385056936'],
 'hia/tests/node_directory_names_native.rs': [9402,
                                              '64704df2a4cf6f6dee8f5e4c4e06f8016866fcb03582314721e362d5771849a4'],
 'hia/tests/node_directory_names_step.c': [9859,
                                           '681aa630c356259385cfe60b1c8240b4542c594c24e1dc56266902bd1a0c35e8'],
 'hia/tests/node_directory_names_transport.c': [4293,
                                                'abad5598bda7d333c33b1db5b7304a57bf54ca440e515a88c9f9007cad58a02d'],
 'hia/tests/node_directory_names_wrapper.rs': [4878,
                                               '8a2ed6e3cdced0534dc53a08dc8107d79e8964b9dfd67b1a9b1696598d93e32a'],
 'hia/tests/node_directory_permissions_constants.c': [1195,
                                                      '5ed18a1e7f5930782cbde5f4240fa6df8b458fc3d59acbe8a5e63a313635536a'],
 'hia/tests/node_existing_owner_lock_layout.c': [2548,
                                                 '87384cd3ce7c9d1cc3c85b682c70c690c266bd61bb28f16b29e6f479deaa891a'],
 'hia/tests/node_init_cleanup_original_v15.py': [4231,
                                                 '6999838e01cd47cdcb1ed066989204a5b94f4220f05a2f8ad767f28120665060'],
 'hia/tests/node_init_cleanup_qualify_original_v15.py': [26036,
                                                         '2a67df0d19c7c2ae396a85b9dd26bbd783b390c0971115f2db83478f896acb3c'],
 'hia/tests/node_init_path_plain_source.rs': [1633,
                                              '4481ca912a44c6797e6b6e47c9f63f940b8914c7eb641f8f1bf4d1e1501c1262'],
 'hia/tests/node_marker_create_layout.c': [1986,
                                           '078b21b93a96467a7e940f5d5569d1e698a3b8f65312441f9ead3e292fa8fc30'],
 'hia/tests/node_marker_metadata_statx_layout.c': [1899,
                                                   'b7eafaf7af03f3d18b2b11e96909cf522245ec2b58b48279868c9c49e2340c4e'],
 'hia/tests/node_marker_open_layout.c': [1727, 'a64d39c961bb0afb7094c631b6675fb7ab68e6c26c9d12dcdf065d967ba5c01d'],
 'hia/tests/node_owner_lock_layout.c': [2430, '088997ba12131efd15ce9ebe81d442f0af79b7a44733e8e2656d3a43a8ed259e'],
 'hia/tests/node_path_exists_layout.c': [1828, '4f4cc34bcf41a01e88ffb2caefdf0904bab02d8112e2d3e8049d152ebee6c4df'],
 'hia/tests/node_path_metadata_statx_layout.c': [3243,
                                                 '14b6aa6989b6fd430f02e3b11a8c8a50d54b01eddb5a9c16f28ed5b8da05306f'],
 'hia/tests/rust_node_canonicalize_filesystem.rs': [8032,
                                                    'aa198c2ed1aa7e60e6ce6a9245e715d2ba9f3997fb3c50292778882160efbcd9'],
 'hia/tests/rust_node_canonicalize_step.rs': [8713,
                                              '26d90b6bd8a8c9b793e38bd5152fdce57ae31219a1edece11bffecc8ab20279c'],
 'hia/tests/rust_node_canonicalize_suffix.rs': [5812,
                                                '442b345165a6d2f241afda577bfe5f487b36d7ab6c85dd213a868b941aa7428e'],
 'hia/tests/rust_node_db_metadata_statx_filesystem.rs': [13266,
                                                         '2d8891ed76e737f6614933c954104216795fa28095347a5773aeff4ea54ec87c'],
 'hia/tests/rust_node_db_metadata_statx_step.rs': [14008,
                                                   'd26135fa68027b0b98f91e62e6b7690b3c709651f87381699acdc071651e02e1'],
 'hia/tests/rust_node_directory_create_all_filesystem.rs': [8138,
                                                            '58b6e72e335e0db513c276e4e21ee1e21c94149feb1d3349f1358ee1ba23940a'],
 'hia/tests/rust_node_directory_create_all_mock.rs': [3183,
                                                      '8f8cade82807a66feadba9fa0dddd19e7343eb8bbaf3ac324596173e613e8132'],
 'hia/tests/rust_node_directory_create_all_step.rs': [13330,
                                                      '3f8fa637eed71e394126b8fef191e8b6325cb652108dbca69fb19d5ccdaaa486'],
 'hia/tests/rust_node_directory_create_all_transport_mock.rs': [9071,
                                                                '09b22216ad938db7fbf53ccbeab631eccd123d88904523e04f9d98413e71d6c9'],
 'hia/tests/rust_node_directory_metadata_statx_filesystem.rs': [11861,
                                                                '0efef111ae0df17568b312b81acdeaa911ea62a260de669fc66bdeba8b0bd4e0'],
 'hia/tests/rust_node_directory_metadata_statx_mock.rs': [7000,
                                                          '2b23209bcc05fe15dbda71ac9e9b704788dd9d0c6e9c2a748d47b8cb8490d03d'],
 'hia/tests/rust_node_directory_metadata_statx_step.rs': [14060,
                                                          '28cdbeb2107da8e6f75dfbe7560037eb45cbbb7a9b61e29861becbdb558009f3'],
 'hia/tests/rust_node_directory_metadata_statx_transport_mock.rs': [9830,
                                                                    '877de6b6dc75ee7a7d1007f76873aeb44dbcde89e18d5c80efdf39e112ab6ada'],
 'hia/tests/rust_node_directory_names_consumer.rs': [11950,
                                                     '3a28d6eb363123f9a9cd6ed29ef3ed7e690a42b173cb0ff9533c1198c2630520'],
 'hia/tests/rust_node_directory_permissions_filesystem.rs': [8502,
                                                             '9e88061c66a0ec3891cfbd66391fd980c29787f700d4fad8ac32174361beeaa0'],
 'hia/tests/rust_node_directory_permissions_mock.rs': [2831,
                                                       '2071c89d6437469b26ce3972cbf9fa4285bcac6ec1bae78a6751d260f54d5959'],
 'hia/tests/rust_node_directory_permissions_step.rs': [4557,
                                                       'aef8abd1a41e5bc213e616ceab4b31d6f4a330b7ba83aefb166a9471570b8dd0'],
 'hia/tests/rust_node_directory_permissions_transport_mock.rs': [5924,
                                                                 '3332faa69a2df61c7c6d345311d45a9e9ace22772661c6d2b11420e7ba10d4a1'],
 'hia/tests/rust_node_directory_sync_boundary.rs': [4532,
                                                    'db0c8d3881136bb5fa5e36adf070a04d3cee6ff96f61e7eb7a92f26485e756da'],
 'hia/tests/rust_node_effective_access_filesystem.rs': [9801,
                                                        '28b2f67c7e3daedfc9c74de06b4022ebf35e78374afcf34968d16b0eef610071'],
 'hia/tests/rust_node_effective_access_step.rs': [6131,
                                                  'f20cc708526697ff49b72b333e966219aacace4763c90c3999586501e7543d15'],
 'hia/tests/rust_node_existing_owner_lock_filesystem.rs': [15088,
                                                           '5f47c548fa94093c80d0a76133166c3c5a6c2fcc014f7f3b0a31c0e47ecf02c1'],
 'hia/tests/rust_node_existing_owner_lock_mock.rs': [5759,
                                                     '296c7de7e0fa659dc353b8d98082e5793cdb3a50b1638bcf2f5253e4ebf8078d'],
 'hia/tests/rust_node_existing_owner_lock_step.rs': [5671,
                                                     '0fee4c8eec698b668aaaf5fba3cad9f6043c344cf4ceec96c301ab974832e7c8'],
 'hia/tests/rust_node_existing_owner_lock_transport_faults.rs': [10258,
                                                                 '066fde8080475c9dc20ba16a02cae8789cc438d99065afe3ec71f3101f6138f9'],
 'hia/tests/rust_node_getcwd_fallback_filesystem.rs': [13249,
                                                       '94255ca9838f068b8cb4016cfa480a371ed99c07cbccef3ac38a16dd3533a8c3'],
 'hia/tests/rust_node_getcwd_fallback_step.rs': [15653,
                                                 '43623fb505f21080ecdd5d9ac8cdbe4535fa0d03b7f8a97347b4f8ff769d1845'],
 'hia/tests/rust_node_getcwd_filesystem.rs': [16787,
                                              '9c110ac8db4c54270ee38c19786bf121d05f977581b799c58a1b1da5ee60255d'],
 'hia/tests/rust_node_getcwd_step.rs': [4702, '46844b07e0dfd47ea4369d291916d0dff74f2b132253e7ab739fd10f668ee154'],
 'hia/tests/rust_node_init_cleanup_boundary.rs': [8451,
                                                  'f3fccefe8a28ea14e5cd0d755b521dba718eb965f6d28caadba517be761b1518'],
 'hia/tests/rust_node_init_guard_validation_boundary.rs': [14955,
                                                           '8815294a6416ba9648984e4aff7b2e3ea03cd992e1adf40c612ec88700749aaf'],
 'hia/tests/rust_node_init_io_boundary.rs': [14256,
                                             '2b08dbcbbf12a5c60a03e047bdbdd23b32ca98e7f57ba0b0271d29cf8116cafd'],
 'hia/tests/rust_node_init_marker_validation_boundary.rs': [18602,
                                                            'a0a30dfdd9c8ba4c216f496ed3f408d2f31e7e529fc0b01ad5329e500bc6864b'],
 'hia/tests/rust_node_init_path_validation_boundary.rs': [15935,
                                                          'd0ee1d4a6a302a9bd647a2379c590476e0e6b5c26c41cfdc01448fdbc87b0d1c'],
 'hia/tests/rust_node_init_schema_validation_boundary.rs': [18951,
                                                            '984a1dc89c4b060ac031f12486e2fd7df2d4cf28f4ff0f13b36d741cbfa00e3e'],
 'hia/tests/rust_node_marker_create_filesystem.rs': [10147,
                                                     '81cc7d65c339c0723f760c14995716654e500ccd904effb01ea843db0f962970'],
 'hia/tests/rust_node_marker_create_mock.rs': [4983,
                                               '425c7a2ff7f0867961d89cc0c3f430a68a093a87e3fd3ab6590e5022b166c806'],
 'hia/tests/rust_node_marker_create_step.rs': [4555,
                                               '167a4d22ca242aaa3c9f19f8f1624dd93d4a7c7d0419b1ce98723424865def24'],
 'hia/tests/rust_node_marker_create_transport_faults.rs': [7975,
                                                           '416362ec3c0d621fa946d2fc122dfc12e375caa5c3f392dd5704b09fa20bfbde'],
 'hia/tests/rust_node_marker_metadata_statx_filesystem.rs': [13231,
                                                             '58463b1223dc19e421d9c4b2a7e57324283b2bc7899151622e633f135198cc16'],
 'hia/tests/rust_node_marker_metadata_statx_mock.rs': [3690,
                                                       'db0a4506b70d993589294b0ba2f01a080de923e8445f34f474e23118a8d6d449'],
 'hia/tests/rust_node_marker_metadata_statx_step.rs': [8792,
                                                       'aa2548227617c02cf18ac684d79cfeda856ee811be938dce7731f2d0be4e59e0'],
 'hia/tests/rust_node_marker_open_filesystem.rs': [7244,
                                                   '5490e08093a41afe33a506f4de9d67b86dac38f63ebd111d24b47cb9fbb3a5dd'],
 'hia/tests/rust_node_marker_open_mock.rs': [4694,
                                             '966dbf953d29f3c6002d5e883b084e02d192bc79584bdada35e31f9bc8f4ae47'],
 'hia/tests/rust_node_marker_open_step.rs': [4537,
                                             'fd994500a79c8cd94ece91ab96ff2f68d998b4c35dcff7999d0ebca258ea952b'],
 'hia/tests/rust_node_marker_open_transport_faults.rs': [6422,
                                                         '096df5936ff3037a5caeaca27b40a6253f8b7232e18e411ab00ffbe62324f773'],
 'hia/tests/rust_node_owner_lock_filesystem.rs': [14160,
                                                  'c1c2bd135eb7355908d07aaf9c5af1dfb82a5431c65c449a85bb5bc21ed04e15'],
 'hia/tests/rust_node_owner_lock_mock.rs': [5678,
                                            'f9580af0c5727753022fa6ffcaf623acabc3ec3b1344ca8986532f2c806603d0'],
 'hia/tests/rust_node_owner_lock_step.rs': [5441,
                                            'b383fddd2e07071483ebff3c1c28b61a67ed9a3439157a970bae957bb305b20f'],
 'hia/tests/rust_node_owner_lock_transport_faults.rs': [9912,
                                                        '17a18cf20bf967ae2164ecdfb3e9393e2457696b5f7e8d35750356bb9b824d5e'],
 'hia/tests/rust_node_owner_metadata_statx_filesystem.rs': [8139,
                                                            'b5b9ff83d3ecb614184468cf7f665276a7dc5bae2f6e90580e996b542fd3aa8e'],
 'hia/tests/rust_node_owner_metadata_statx_step.rs': [6594,
                                                      '0e27a530a3191c573762499c5cab2cfccfc0e3bb654faef1a67c58ecf0c65188'],
 'hia/tests/rust_node_path_exists_filesystem.rs': [9549,
                                                   '05728d5cf0ad67f8e432f47de98a87a5a4b90b62f4addb434866a6679df87ad2'],
 'hia/tests/rust_node_path_exists_mock.rs': [5023,
                                             'b0563d6e27bc9d3ce04cc0f2237ddcbdb2853eef81faeac423a2877b1a3ae17d'],
 'hia/tests/rust_node_path_exists_step.rs': [9423,
                                             '826683cfb3f7aace2d81c45c031395267c87f4b78120b2b6ffc05706c24ef447'],
 'hia/tests/rust_node_path_metadata_statx_filesystem.rs': [11094,
                                                           '035fbd4de0b44129a0bf054188c13356635e742af9875d0786278f0ab35b2854'],
 'hia/tests/rust_node_path_metadata_statx_mock.rs': [5677,
                                                     '97cd2f3af7b2e8fa94bdc1573274ba0bcd86473c3277e47a2f77739c87bdb116'],
 'hia/tests/rust_node_path_metadata_statx_step.rs': [11037,
                                                     '5647c1b3c3a6042a20bb9e028f78909a012a3eb505ce65e7913b06829cf37f92'],
 'hia/tests/rust_node_readlink_filesystem.rs': [8689,
                                                '76711628bc1583f1f2d87a50f2747b8f550e2927da20b39b05e42c0a01cbf047'],
 'hia/tests/rust_node_readlink_step.rs': [5295,
                                          '5f4d3f5e965209ffb8692b0a88a3dc4d7f41965f08499ddd1b5662e7713df7d3'],
 'hia/tests/test_node_init_cleanup_original.py': [4231,
                                                  '6999838e01cd47cdcb1ed066989204a5b94f4220f05a2f8ad767f28120665060'],
 'hia/toolchain.lock.json': [221, '8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71'],
 'hia/tools/toolchain.py': [14370, 'c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63'],
 'trillionnium/crates/trnm-pon-node/Cargo.toml': [5359,
                                                  '218c690ce4c93ae1e28fd1d97e1f069315540394a164cceadc26b53081f11ea3'],
 'trillionnium/crates/trnm-pon-node/src/ingress.rs': [245128,
                                                      '9f93c9c069019ef72a778bcdecc71562ccd75b1c9419dd4595c59210d7af09ef'],
 'trillionnium/crates/trnm-pon-node/src/ingress_tcp_frame_original.rs': [2395,
                                                                         'f8086a181a335b4c1b76ae9738d88b396367601a165150ed1378cfa3d6cc1275'],
 'trillionnium/crates/trnm-pon-node/src/ingress_tcp_frame_tests.rs': [9712,
                                                                      '5e6b669ca5a7d43195e674e75595f26438cb60220772ea5c1bd6c8cf697902d4'],
 'trillionnium/crates/trnm-pon-node/src/lib.rs': [38091,
                                                  '62ef01f168ad961054af83c29b14530775e172c9abe90ea1b54d3f57e8bc3bd0'],
 'trillionnium/crates/trnm-pon-node/src/main.rs': [130563,
                                                   '7d0d131c9487f2e4eb6fe6edf9b0afa8cf69c2faad9e922bdc739aa4c51e37d3'],
 'trillionnium/crates/trnm-pon-node/src/store.rs': [415613,
                                                    'c29078b1646e6f6d233e8ee3a23e0fb36a53c46dc7b45db832861487cb5ee1c4'],
 'trillionnium/crates/trnm-pon-node/tests/native_node.rs': [62584,
                                                            '733aa817d0aa25a915576ab85acd50acc21166afbff526e54895c3ca0ec6b05c'],
 'trillionnium/crates/trnm-pon-node/tests/support/current_elf_host.rs': [2996,
                                                                         'ef7582a4f8e00c0bb3162a951b3bfbe9f322e56c13244942b005e34398f9354e'],
 'trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml': [715,
                                                            'a226443744a2a434b310807ef0fd734140774484f836f452e70e19f8f1e011fb'],
 'trillionnium/crates/trnm-sqlite-io-boundary/build.rs': [21389,
                                                          '9deaf0b5d84716d0ea65b921c51dfe864d5ea07f7452d1758a375caf279d8a4f'],
 'trillionnium/crates/trnm-sqlite-io-boundary/build_node_db_metadata_statx.rs': [3518,
                                                                                 'c82080e4b5085a46cbded5703d309a46a32a9e876cb9aa8df779e5fbc1dd75f5'],
 'trillionnium/crates/trnm-sqlite-io-boundary/build_node_directory_sync.rs': [3450,
                                                                              '9d5aedd0dca7c97340f547ae85a7cb78e1a36bcafaf08a70924456bb5c415473'],
 'trillionnium/crates/trnm-sqlite-io-boundary/build_node_existing_owner_lock.rs': [3537,
                                                                                   'c6a2b7f414f4746bbfb024f225d78f519c72ea920c0443e9f40e47554e20202a'],
 'trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs': [9748,
                                                                       'b837b0349c4fa06ac793e7bb9d945f99b6d11925f4f0df37efe05e230ee32a36'],
 'trillionnium/crates/trnm-sqlite-io-boundary/build_node_owner_metadata_statx.rs': [3482,
                                                                                    '294ccf361aa02b0c0fb7d55baeb899b02fb4591204f259f2289c6482eb289795'],
 'trillionnium/crates/trnm-sqlite-io-boundary/build_node_path_primitives.rs': [3454,
                                                                               'c39bf9c22d709440571a8519509b561eed4cfdaea7b0816049a914c57cb7fb2c'],
 'trillionnium/crates/trnm-sqlite-io-boundary/build_tcp_frame.rs': [4671,
                                                                    'fd35e12133deaaf035712246c88f87863d9569e77f990db6778cd5df4e5b429f'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs': [5991,
                                                            '2dd19c8f595bc85c93af2828c06a280ff17ffd30d04cb34f89a9b10e2bf146c2'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_canonicalize.rs': [9090,
                                                                          'd56f407a18cc621e75f636b564954a42945a7e6bda20700e395736cf0145cc78'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_canonicalize_suffix.rs': [1776,
                                                                                 '746dfdcfef44a816a4af2c02698bdaed50d3f6b0d31d49823744626578fa205c'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_db_metadata_statx.rs': [6366,
                                                                               'e618d6a373e76db3cd0bd2573ce22570bd75d0a12dacfda44216477f8d72db4d'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_create_all.rs': [4603,
                                                                                  '3cf9285d4a323db0c6bf19f27c41f6627df17008e19aaa2981cf17ca51c2daec'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_metadata_statx.rs': [6376,
                                                                                      '6f0eaafa90798e68f99b3acc53731a5ff986bb0856e43db9771b88b76513d564'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs': [9821,
                                                                             '06708a4110be096add18f5f190d8de44427e861c88e532f26123c750c6987714'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_permissions.rs': [2916,
                                                                                   '1d00f7c5436c578141b2e32c2181b3aa66acd0c42e32564a6ebb716fbf23c9f0'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_sync.rs': [6758,
                                                                            'c70cfdb520b4dd79b5251fbc54d5f97fe6868d7e290c2feabd80052b268cd3f1'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_effective_access.rs': [2403,
                                                                              'be4e1fab75d7ffffdd9210e66d77bd59ec1901bc08f15937697e9db8682aeabb'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_existing_owner_lock.rs': [5035,
                                                                                 '4fef788dc61f49ba31994cc692fa2f4ab86825a8d03c54b47868c2ba727bb8a3'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_getcwd.rs': [2954,
                                                                    '85ff0efcaf2492b6dd6764b3f5962570de9631c4a671a6f8c0a9786cee4f70bc'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_getcwd_fallback.rs': [21230,
                                                                             '0e7b471ca83861b321f6f736e878bad467473aa2bd223b033658b8aaaa12944a'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_cleanup.rs': [7775,
                                                                          'edca47f7156716703a56202ef3fa44b09fd09e3c4bb34ee20eb7238338c72bb2'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_guard_validation.rs': [4953,
                                                                                   '8abf6271fd54e2f1238ef3c3a1cfeed0f8eaf6322f9a565952a57130dfeb9b70'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_io.rs': [9630,
                                                                     '1fbfa6eb3aa8d0f65b554b2f575a07ed237cd5bee099671c83404c65a378c0fa'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_marker_validation.rs': [10401,
                                                                                    'e0efce8bdd9eb9bb33a3c26762e0f9c5e14a10f01545f052c9f5249bb57b04ba'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_path_validation.rs': [4260,
                                                                                  '6ef69f98cad125f2dc82b207c8763454fbca52221f36df898f12998c936273e1'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_schema_validation.rs': [10902,
                                                                                    '9633f5769a37bdb3f57077fe7eedf3937bad02db841c1d3a3db1b13d77ddfd5c'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_create.rs': [3793,
                                                                           'b0e9ff01313e726f2d68ae3f57b40a72f7e2ec662008ff34bdc26c41da92a69c'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_metadata_statx.rs': [3213,
                                                                                   '4183e831dc9001da80af23ad4f8df242d47aceda2a438e777bf0a80dd7db187f'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_open.rs': [3744,
                                                                         '38102d55b19234bb65e1c7aded1bbe48462d1578a074eaca79fbe5f23f5c3e59'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_owner_lock.rs': [4875,
                                                                        '8dbe4c8eb3667f117de288f5dec93ffdd6ec9e6a84c88afa9a0706f8204ba162'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_owner_metadata_statx.rs': [3042,
                                                                                  'af597e99f94a802b47369a5314e99d1fa0efa3b8937f64b6629fbcee6b9ca07e'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_path_exists.rs': [5002,
                                                                         '8cf52c03f50227626947f051a5ba7f8b493b03e21e78cdf9ca22a8077619ea15'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_path_metadata_statx.rs': [5806,
                                                                                 '2e0c19ef398d8edb36e9578912150263e8d8fa1ceb460bf6b92d7dacf2da48ac'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_readlink.rs': [3103,
                                                                      'da79589a7d332aa22089619199bc64af5ddfbb7b777f9c1300e4cda50f86629d'],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/tcp_frame_io.rs': [6943,
                                                                     '2aa1d7ca5492eb3c0ce5dea5fc60ea3106af7ffd2a703d5576c0e8fbd2c6c6b6'],
 'trillionnium/crates/trnm-sqlite-io-boundary/unix_layout_witness.c': [3256,
                                                                       'c2951d602d504cb319be5367a8245b6e44a91f0a4f2ebf57f86599b289d1a2e1']}
CURRENT_BUILD_HELPERS = {
 "trillionnium/crates/trnm-data-availability/build.rs": (13113, "812b1e0e2679a44f090eeda7a71780a12b548eee41c1954dc39036d4d9c1fd42"),
 "trillionnium/crates/trnm-mempool/build.rs": (4931, "850fd5555eb1cde05f55ec0f03f690dd65d689f87f7efa990ea159f688accc01"),
 "trillionnium/crates/trnm-sqlite-io-boundary/build.rs": (21389, "9deaf0b5d84716d0ea65b921c51dfe864d5ea07f7452d1758a375caf279d8a4f"),
 "trillionnium/crates/trnm-transport/build.rs": (8686, "c01190eee60101d4d24c291bc77b5fc34a9646d9ffeeb9ffedc0e2a29b476452"),
}
HISTORY_PREFIXES = (".github/", "config/", "scripts/", "tests/", "formal/", "trillionnium/",
                    "hia/platform/", "hia/tests/", "hia/src/", "hia/storage/", "hia/tools/")
_LOCK = threading.RLock()



NATIVE_HELPER = "hia/platform/node_main_snapshot_v1/native_receipts.py"
OWN = (SELF, NATIVE_HELPER, "hia/platform/node_main_snapshot_v1/__init__.py",
       "hia/platform/node_main_snapshot_v1/README.md",
       "hia/tests/test_node_main_snapshot_qualification.py")
CALLER_SUCCESSORS = {
    "hia/components.json": (1101952, "65c47ce849d9fada10aee343630ea9155b3e7dbc3cc8dda8071ec0fcb6236ab8"),
    "trillionnium/crates/trnm-pon-node/src/ingress.rs":
        (252182, "4f079dce7c4be987afd3dc17d70957fea0fd62b81e65f00ad864c1e37b8acc1f"),
}
REVIEWED_CALLERS = dict(INCOMING_REVIEWED_CALLERS, **CALLER_SUCCESSORS)
RETAINED_INCOMING = {
    "hia/platform/node_current_snapshot_v1/qualification_controller.py":
        (103847, "9279764b6f3bcd4f9acb7ff2dabb80025ae27cb788c550784e8285bd48463cd5"),
    "hia/platform/node_current_snapshot_v1/README.md":
        (6866, "13597cc17e9497bc863c6e37dca80b01a3ab44bc9347c28680e7e38589f0d90a"),
    "hia/tests/test_node_current_snapshot_qualification.py":
        (19972, "d6e351c7a0d5292fefb15e442857f48cce5940ad5d11cb43d32d0a4a16c1749a"),
    "hia/tests/node_init_current_test_fixtures.py":
        (44023, "244570a8d27bfa35c8d49099672367d37e89398d16b5009873e0b9920b0692f1"),
    "hia/tests/test_node_init_current_test_fixtures.py":
        (16229, "e33aecde404a4bc5fffa85936b9b649bd28f4a92ceec6e30315994b0f3eebcff"),
}


CONTEXT_KEYS = ("root", "head", "baseline_root", "source_parent_root", "incoming_root",
                "publication_parent_root", "subreaper_root", "bounded_root",
                "arm_child_root", "subreaper_parent_root", "node_parent_root", "predecessor_root")
ROOT_ROLES = ("current", "baseline", "source_parent", "incoming", "publication_parent",
              "subreaper", "T", "S", "D", "N", "predecessor")
RETAINED_NODE_OWN = {
    "hia/platform/node_merged_snapshot_v1/qualification_controller.py":
        (120976, "b32d81a519cb6e5db3f93c231e28d9a6e7f545fb7e9b7d8508c5c1653e430255"),
    "hia/platform/node_merged_snapshot_v1/native_receipts.py":
        (14103, "95236460559843ce183aaa3290d33ef62e4799421c5f6cdf1209c9496abac2fd"),
    "hia/platform/node_merged_snapshot_v1/__init__.py":
        (80, "f698c0327a0c7443ce8ea6e93c615b106787bd7b8310e7fc4cc2135f000204ca"),
    "hia/platform/node_merged_snapshot_v1/README.md":
        (5669, "912cbe4095e86a2a556c23ef5536f81bd0ab0ed32ad0c398f3ecf8bafb009090"),
    "hia/tests/test_node_merged_snapshot_qualification.py":
        (33967, "b82d6b67f6c043d008c5faf489677036c721a2d26039cc8f1e97f194fee39d0d"),
}

RETAINED_PREDECESSOR_OWN = {'hia/platform/node_combined_snapshot_v1/qualification_controller.py': (130268, '2f43cd51a111f15af0b2cde9e04bdd2425bd68d82ea94088c681f330dec42cea'), 'hia/platform/node_combined_snapshot_v1/native_receipts.py': (14105, '23404639c2f1c93f7190885c71df316b53f23e4985d455677649a0c0fcd909c6'), 'hia/platform/node_combined_snapshot_v1/__init__.py': (83, 'c45cc0cb8bee8bb3b10c1ea4e684719e8670a6d0255ba7e2e890b40ecb97bb25'), 'hia/platform/node_combined_snapshot_v1/README.md': (6817, '92249df17b7db3e0d260bdd61f6bd5620dd7dc6be04c472f3a7ceb568785d790'), 'hia/tests/test_node_combined_snapshot_qualification.py': (49202, '9b856a741ae69caf33458ce798f747e1566903bdcb5764e2ec24ac1db4b4d7a7')}


def context_call(function, context, *args, **kwargs):
    return merged.core.context_call(function, context_args(context), *args, **kwargs)

def context_roots(context):
    args = context_args(context)
    return dict(zip(ROOT_ROLES, (args[0], *args[2:])))


def predecessor_consumer_relation(root, predecessor_root):
    """Read the real 059d consumer sources, without executing their old current gate."""
    predecessor = Path(predecessor_root)
    anchor = merged.core.history.PREDECESSOR
    merged.core.history.commit(predecessor, anchor["commit"], anchor["tree"], clean=True)
    before = {name: native_receipts.read(predecessor / name)
              for name in RETAINED_PREDECESSOR_OWN}
    for name, (raw, physical) in before.items():
        require(identity(raw) == expected_pin(RETAINED_PREDECESSOR_OWN[name])
                and raw == git_read(predecessor, ["show", anchor["commit"] + ":" + name])
                and raw == read_file(root / name)[0] and stat.S_IMODE(physical["state"][2]) == 0o644,
                "genuine 059d original Node64 consumer or current retained copy differs: " + name)
    require(all(native_receipts.read(predecessor / name) == row for name, row in before.items()),
            "genuine predecessor Node64 consumer source interval changed")
    merged.core.history.commit(predecessor, anchor["commit"], anchor["tree"], clean=True)
    return {name: row[1] for name, row in before.items()}


def current_reviewed_relation(context):
    """Extend the unchanged N/F/E relation with the explicit genuine predecessor."""
    context_args(context)
    relation = reviewed_relation(Path(context["root"]), Path(context["source_parent_root"]),
                                 Path(context["incoming_root"]), Path(context["node_parent_root"]))
    require("predecessor" not in relation, "predecessor relation must be explicit and unique")
    relation["predecessor"] = predecessor_consumer_relation(
        Path(context["root"]), Path(context["predecessor_root"]))
    return relation

def source_record_binding(record):
    """Keep every receipt field; normalize only the history API's verified locator."""
    merged.core.record_contract(record)
    result = copy.deepcopy(record)
    result["actual_source_contract_observation"] = merged.core.history.contract_binding(
        record["actual_source_contract_observation"])
    return result

def held_binding(held):
    fields = {"schema", "context", "committed_current", "source_record",
              "domains", "external", "historical_git"}
    require(type(held) is dict and set(held) == fields
            and held["schema"] == "trnm.node-main-snapshot.held-physical-interval.v1",
            "complete eleven-root held observation required")
    context_args(held["context"])
    require(set(held["domains"]) == set(ROOT_ROLES)
            and set(held["historical_git"]) == set(ROOT_ROLES[1:]),
            "all eleven physical domains and ten historical Git states required")
    result = copy.deepcopy(held)
    result["source_record"] = source_record_binding(held["source_record"])
    return result

def publication_binding(publication):
    require(type(publication) is dict and "current_source_observation" in publication,
            "complete current publication source observation required")
    result = copy.deepcopy(publication)
    result["current_source_observation"] = source_record_binding(
        publication["current_source_observation"])
    return result

def save_observation(path, value, context):
    path = Path(path)
    require(path.is_absolute() and path.parent.resolve(strict=True) == path.parent
            and not path.exists() and not path.is_symlink()
            and all(not path.is_relative_to(root) and not root.is_relative_to(path)
                    for root in context_roots(context).values()),
            "fresh external observation path required")
    with path.open("xb") as stream:
        stream.write(encoded(value))
    return reference(path)[0]

def validate_produced_source_record(context, record, current_record, producer_head, producer_tree):
    """Bind a real producer ancestor without changing its execution HEAD or receipts."""
    produced = merged.core.record_contract(record)
    current = merged.core.record_contract(current_record)
    roots = {role: str(path) for role, path in context_roots(context).items()}
    require(type(producer_head) is str and re.fullmatch(r"[0-9a-f]{40}", producer_head)
            and type(producer_tree) is str and re.fullmatch(r"[0-9a-f]{40}", producer_tree),
            "literal actual producer commit and tree required")
    for value in (produced, current):
        require(value["schema"] == merged.core.history.CHECK_SCHEMA
                and encoded(value["roots"]) == encoded(roots)
                and value["root"] == context["root"]
                and value["committed_source_verified"] is True
                and value["all_four_source_ancestors_verified"] is True
                and value["genuine_predecessor_verified"] is True
                and value["actual_main_ancestor_verified"] is True
                and value["genuine_task_directory_ancestor_verified"] is True
                and type(value["exact_main_evidence_pin_count"]) is int
                and value["exact_main_evidence_pin_count"] == 208
                and value["file_projection_performed"] is False
                and encoded(value["transition_identity"]) ==
                    encoded(merged.core.history.CONTRACT_IDENTITY),
                "actual producer or current eleven-root source context differs")
    require(current["expected_head"] == context["head"]
            and record["view"]["historical_root"] == context["baseline_root"]
            and current_record["view"]["historical_root"] == context["baseline_root"]
            and produced["expected_head"] == producer_head and produced["source_tree"] == producer_tree,
            "actual producer and current HEAD roles differ")
    expected = copy.deepcopy(current)
    expected["expected_head"] = producer_head
    expected["source_tree"] = producer_tree
    require(encoded(produced) == encoded(expected),
            "complete producer source contract differs beyond its actual ancestor HEAD and tree")
    return produced

def historical_domain_names(contract, publication, relation):
    """Hold all original domains and the real predecessor's complete source and consumer sets."""
    require(type(contract) is dict and type(contract["genuine_D_source_contract"]) is dict
            and set(contract["branch_source_states"]) == {"T", "S", "D", "N"},
            "complete main and unchanged genuine D historical source domains required")
    require(type(contract.get("predecessor_sources")) is dict
            and type(contract.get("predecessor_source_states")) is dict
            and contract["predecessor_sources"]
            and set(contract["predecessor_sources"]) == set(contract["predecessor_source_states"])
            and type(relation.get("predecessor")) is dict
            and set(relation["predecessor"]) == set(RETAINED_PREDECESSOR_OWN),
            "complete genuine predecessor sources, physical states and five consumers required")
    prior = contract["genuine_D_source_contract"]
    result = {role: set(prior[role + "_sources"]) for role in
              ("baseline", "source_parent", "incoming", "publication_parent", "subreaper")}
    result["baseline"].update(publication["genuine_c1_receipts"]["baseline_interval"])
    result["source_parent"].update(relation["source_parent"])
    result["incoming"].update(relation["incoming"])
    result["subreaper"].update(prior["historical_subreaper_verification"]["outputs"])
    result.update({role: set(contract["branch_source_states"][role])
                   for role in ("T", "S", "D", "N")})
    result["D"].update(prior["current_sources"])
    result["N"].update(relation["node_parent"])
    result["predecessor"] = set(contract["predecessor_sources"]) | set(relation["predecessor"])
    require(set(result) == set(ROOT_ROLES[1:]) and all(result.values()),
            "one or more declared historical source domains are missing")
    return result

def root_context(root, head, baseline_root, source_parent_root, incoming_root,
                 publication_parent_root, subreaper_root, *, bounded_root,
                 arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    args = merged.core.context_arguments(
        root, head, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root, bounded_root=bounded_root,
        arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root,
        node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    require(args[0] == ROOT and Path(__file__).resolve(strict=True) == args[0] / SELF
            and Path(native_receipts.__file__).resolve(strict=True) == args[0] / NATIVE_HELPER,
            "main consumer must execute its actual committed source files")
    merged.core.history.commit(args[0], head, clean=True)
    anchors = {**merged.core.history.HISTORICAL_ROOTS, **merged.core.history.ANCHORS,
               "predecessor": merged.core.history.PREDECESSOR}
    for role, path in zip(ROOT_ROLES[1:], args[2:]):
        expected = anchors[role]
        merged.core.history.commit(path, expected["commit"], expected["tree"], clean=True)
    return {key: (value if key == "head" else str(value))
            for key, value in zip(CONTEXT_KEYS, args)}


def context_args(context):
    require(type(context) is dict and set(context) == set(CONTEXT_KEYS),
            "current HEAD and eleven explicit source-root arguments required")
    require(type(context["head"]) is str and re.fullmatch(r"[0-9a-f]{40}", context["head"])
            and all(type(context[key]) is str and Path(context[key]).is_absolute()
                    for key in CONTEXT_KEYS if key != "head"),
            "exact typed absolute source-root context required")
    args = tuple(context[key] if key == "head" else Path(context[key]) for key in CONTEXT_KEYS)
    merged.core.context_keywords(args)
    return args


def reviewed_relation(root, source_parent_root, incoming_root, node_parent_root):
    """Bind the entire reviewed incoming roster and only two exact F successors."""
    incoming = Path(incoming_root)
    parent = Path(source_parent_root)
    require(set(REVIEWED_CALLERS) == set(INCOMING_REVIEWED_CALLERS)
            and set(CALLER_SUCCESSORS) == {"hia/components.json",
                "trillionnium/crates/trnm-pon-node/src/ingress.rs"},
            "finite current caller relation differs")
    incoming_names = set(INCOMING_REVIEWED_CALLERS) | set(CURRENT_BUILD_HELPERS) | set(RETAINED_INCOMING)
    before = {name: native_receipts.read(incoming / name) for name in sorted(incoming_names)}
    for name, (raw, unused) in before.items():
        expected = (INCOMING_REVIEWED_CALLERS if name in INCOMING_REVIEWED_CALLERS else
                    CURRENT_BUILD_HELPERS if name in CURRENT_BUILD_HELPERS else RETAINED_INCOMING)[name]
        require(identity(raw) == expected_pin(expected)
                and raw == git_read(incoming, ["show", merged.core.history.HISTORICAL_ROOTS["incoming"]["commit"] + ":" + name]),
                "actual incoming reviewed source differs: " + name)
    parent_before = {name: native_receipts.read(parent / name) for name in CALLER_SUCCESSORS}
    for name, pin in CALLER_SUCCESSORS.items():
        raw = parent_before[name][0]
        require(identity(raw) == expected_pin(pin)
                and raw == git_read(parent, ["show", merged.core.history.HISTORICAL_ROOTS["source_parent"]["commit"] + ":" + name])
                and read_file(root / name)[0] == raw,
                "exact reviewed source-parent caller successor differs: " + name)
    for name, expected in RETAINED_INCOMING.items():
        require(identity(read_file(root / name)[0]) == expected_pin(expected),
                "retained incoming Node controller or test changed: " + name)
    node_parent = Path(node_parent_root)
    node_before = {name: native_receipts.read(node_parent / name) for name in RETAINED_NODE_OWN}
    for name, (raw, unused) in node_before.items():
        require(identity(raw) == expected_pin(RETAINED_NODE_OWN[name])
                and raw == git_read(node_parent, ["show", merged.core.history.ANCHORS["N"]["commit"] + ":" + name])
                and raw == read_file(root / name)[0],
                "genuine N original Node64 source or current retained copy differs: " + name)
    require(all(native_receipts.read(node_parent / name) == row for name, row in node_before.items()),
            "genuine N original Node64 source interval changed")
    require(all(native_receipts.read(incoming / name) == row for name, row in before.items())
            and all(native_receipts.read(parent / name) == row for name, row in parent_before.items()),
            "reviewed historical source interval changed")
    return {"incoming": {name: row[1] for name, row in before.items()},
            "source_parent": {name: row[1] for name, row in parent_before.items()},
            "node_parent": {name: row[1] for name, row in node_before.items()},
            "current": reviewed_callers(root),
            "changed_callers": sorted(CALLER_SUCCESSORS),
            "file_projection_performed": False}


def validate_current_result(result, verified):
    keys = {"schema", "status", "installed", "ordinary_node_execution_claimed",
            "whole_node_qualified", "whole_chain_native", "production_activation",
            "current_native_emission_claimed", "native_archive_count", "native_member_count",
            "complete_file_count", "source_count", "source_map", "files",
            "source_interval_unchanged", "baseline_interval_unchanged", "committed_sources_verified",
            "committed_outputs_verified", "genuine_c1_native_production", "command",
            "actual_native_metadata_retained_external", "published_native_manifest_origin", "source_epoch"}
    require(type(result) is dict and set(result) == keys
            and result["schema"] == "trnm.worker-followup-main-profile-node.publication.v1"
            and result["status"] == "SIX_GENUINE_C1_ARCHIVES_CURRENT_FOUR_FOLLOWUPS_PROFILE_SOURCES_BOUND"
            and type(result["installed"]) is bool,
            "actual merged Node production result required")
    require(all(result[name] is False for name in ("ordinary_node_execution_claimed",
                "whole_node_qualified", "whole_chain_native", "production_activation",
                "current_native_emission_claimed", "committed_outputs_verified"))
            and all(result[name] is True for name in ("source_interval_unchanged",
                "baseline_interval_unchanged", "committed_sources_verified",
                "actual_native_metadata_retained_external"))
            and result["published_native_manifest_origin"] == "actual committed C1"
            and result["source_epoch"] == merged.core.history.CONTRACT_IDENTITY,
            "native and current source proof roles differ")
    for key, count in (("native_archive_count", 6), ("native_member_count", 49), ("complete_file_count", 18)):
        require(type(result[key]) is int and result[key] == count, "complete merged Node roster differs")
    require(verified["native_archive_count"] == 6 and verified["native_member_count"] == 49
            and verified["file_count"] == len(verified["outputs"]) == 18,
            "complete verified current six-archive group required")
    require(type(result["source_count"]) is int and result["source_count"] == len(verified["sources"])
            and set(result["source_map"]) == set(verified["sources"])
            and result["files"] == verified["outputs"], "complete actual current publication map differs")
    for name, row in result["source_map"].items():
        merged.core.pin_shape(row)
        require(row == {**verified["sources"][name], "mode": verified["source_modes"][name]},
                "actual native publication current source identity differs: " + name)


def native_receipt_readback(root, baseline_root, result_ref):
    argv = [sys.executable, "-I", "-B", "-S", str(root / NATIVE_HELPER),
            "--baseline-root", str(baseline_root), "--result", result_ref["path"],
            "--result-bytes", str(result_ref["bytes"]), "--result-sha256", result_ref["sha256"]]
    done = subprocess.run(argv, cwd=baseline_root, env=native_receipts.environment(),
                          capture_output=True, timeout=300)
    require(done.returncode == 0 and len(done.stdout) <= 32 << 20 and not done.stderr,
            "actual isolated C1 native receipt verifier refused: " + done.stderr.decode(errors="replace")[:4096])
    value = exact_json(done.stdout)
    require(value["schema"] == native_receipts.SCHEMA
            and value["status"] == "PASS_GENUINE_C1_NATIVE_RECEIPTS"
            and value["baseline_root"] == str(baseline_root)
            and value["baseline_commit"] == native_receipts.BASELINE_COMMIT
            and value["baseline_tree"] == native_receipts.BASELINE_TREE
            and value["result"] == result_ref and set(value["groups"]) == set(EXPECTED_MEMBERS)
            and value["native_archive_count"] == 6 and value["native_member_count"] == 49
            and value["native_execution_repeated"] is False
            and value["current_product_execution_claimed"] is False,
            "isolated verifier returned another native or source domain")
    return value, {"argv": argv, "cwd": str(baseline_root), "timeout_seconds": 300,
                   "returncode": done.returncode, "stdout": identity(done.stdout), "stderr": identity(done.stderr)}


def consumer_names(root):
    seeds = set(OWN) | set(RETAINED_INCOMING) | set(RETAINED_NODE_OWN) | set(RETAINED_PREDECESSOR_OWN) | set(REVIEWED_CALLERS) | set(CURRENT_BUILD_HELPERS)
    seeds.update(CORE_PREFIX + name + ".py" for name in CORE_MODULES)
    seeds.add("hia/platform/final_product_selection_v1/verify.py")
    return merged.core.closed_names(root, seeds, ())


def held_snapshot(root, context, publication, tcp_result_ref):
    """Retain complete actual observations while comparing their strict stable binding."""
    require(context_call(root_context, context) == context, "declared eleven-root context changed")
    record = context_call(merged.core.history.prepare_record, context)
    contract = merged.core.record_contract(record)
    names = set(publication["sources"]) | set(publication["generated"]) | set(publish.TCP_OUTPUTS)
    names.update(consumer_names(root))
    current = merged.core.capture(root, names)
    committed = merged.core.committed_files(root, context["head"], current)
    relation = current_reviewed_relation(context)
    roots = context_roots(context)
    domains = {"current": {name: row[1] for name, row in current.items()}}
    for role, historical_names in historical_domain_names(contract, publication, relation).items():
        domains[role] = native_receipts.capture(roots[role], historical_names)
    producer_folder = Path(publication["reference"]["path"]).parent
    tcp_folder = Path(tcp_result_ref["path"]).parent
    external = native_receipts.tree_capture(producer_folder)
    for name, row in native_receipts.tree_capture(tcp_folder).items():
        require(name not in external or external[name] == row, "conflicting external receipt identity")
        external[name] = row
    for name, row in publication["genuine_c1_receipts"]["tools_interval"].items():
        actual = native_receipts.read(Path(name))[1]
        require(actual == row, "actual original native tool identity changed")
        external[name] = actual
    require(all(merged.core.read(root, name)[1] == row[1] for name, row in current.items()),
            "current physical interval changed during held capture")
    return {"schema": "trnm.node-main-snapshot.held-physical-interval.v1",
            "context": context, "committed_current": committed, "source_record": record,
            "domains": domains, "external": external,
            "historical_git": {role: {
                "head": git_read(path, ["rev-parse", "HEAD"]).decode().strip(),
                "index": identity(git_read(path, ["ls-files", "--stage", "-z"])),
                "flags": identity(git_read(path, ["ls-files", "-v", "-z"])),
                "status": identity(git_read(path, ["status", "--porcelain=v1", "-z", "--untracked-files=all"]))}
                for role, path in roots.items() if role != "current"}}


def fresh_external_output(output, context, publication_ref=None, tcp_result_ref=None):
    output = Path(output)
    roots = [Path(value) for key, value in context.items() if key != "head"]
    roots.extend(Path(value["path"]).parent for value in (publication_ref, tcp_result_ref) if value is not None)
    require(output.is_absolute() and output.parent.resolve(strict=True) == output.parent
            and not output.exists() and not output.is_symlink()
            and all(not output.is_relative_to(path) and not path.is_relative_to(output) for path in roots),
            "fresh canonical output must be independent of all source and native evidence roots")
    return output


def require(condition, message):
    if not condition:
        raise ValueError("current Node qualification: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def exact_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def state(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink, value.st_size,
            value.st_mtime_ns, value.st_ctime_ns)


def read_file(path, *, maximum=512 << 20):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "canonical file required")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= maximum,
            "one bounded regular file required")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        require(state(os.fstat(stream.fileno())) == state(before), "file changed before reading")
        raw = stream.read(maximum + 1)
        require(len(raw) == before.st_size and state(os.fstat(stream.fileno())) == state(before),
                "file changed during reading")
    require(state(path.lstat()) == state(before), "file path changed during reading")
    return raw, state(before)


def reference(path, expected_sha256=None):
    raw, observed = read_file(path)
    if expected_sha256 is not None:
        require(isinstance(expected_sha256, str) and re.fullmatch(r"[0-9a-f]{64}", expected_sha256)
                and identity(raw)["sha256"] == expected_sha256, "reference digest differs")
    return {"path": str(path), **identity(raw)}, raw, observed


def read_reference(row):
    require(isinstance(row, dict) and set(row) == {"path", "bytes", "sha256"}, "exact external reference required")
    value, raw, _ = reference(Path(row["path"]), row["sha256"])
    require(value == row, "external reference extent differs")
    return raw


def relative(name):
    return publish.durable.relative(name)


def capture(root, names):
    result = {}
    for name in sorted(names):
        raw, observed = read_file(root / relative(name))
        result[name] = {**identity(raw), "mode": stat.S_IMODE(observed[2])}
    return result


def expected_pin(value):
    return {"bytes": value[0], "sha256": value[1]}


@contextmanager
def product_core(root=ROOT):
    """Private imports of complete unchanged retained product functions."""
    root = Path(root)
    require(set(PINNED_CORE) == set(CORE_MODULES), "retained module roster differs")
    captured = {name: read_file(root / CORE_PREFIX / (name + ".py")) for name in CORE_MODULES}
    for name, (raw, _) in captured.items():
        require(identity(raw) == expected_pin(PINNED_CORE[name]), "retained product source differs: " + name)
    modules = {}
    original_import = builtins.__import__
    path_before = list(sys.path)
    absent = object()
    aliases_before = {name: sys.modules.get(name, absent) for name in CORE_MODULES}

    def load(name):
        if name in modules:
            return modules[name]
        module = types.ModuleType("_node_current_product_" + name)
        module.__file__ = str(root / CORE_PREFIX / (name + ".py"))
        module.__package__ = "hia.platform.node_initialization_current_v1"
        module.__dict__["__builtins__"] = dict(vars(builtins), __import__=private_import)
        modules[name] = module
        exec(compile(captured[name][0], module.__file__, "exec"), module.__dict__)
        return module

    def private_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level == 0 and name in PINNED_CORE:
            return load(name)
        return original_import(name, globals, locals, fromlist, level)

    with _LOCK:
        try:
            for name in CORE_MODULES:
                load(name)
            require(sys.path == path_before and all(sys.modules.get(n, absent) is v for n, v in aliases_before.items()),
                    "retained imports changed public module aliases")
            yield modules
        finally:
            require(sys.path == path_before and all(sys.modules.get(n, absent) is v for n, v in aliases_before.items()),
                    "private product import scope escaped")
            require(all(read_file(root / CORE_PREFIX / (name + ".py")) == value for name, value in captured.items()),
                    "retained product source interval changed")


def inverse_row(current, current_mode, retained, retained_mode):
    """One complete reversible byte/mode transition, including file absence."""
    def pin(raw, mode):
        require((raw is None) == (mode is None), "inverse presence/mode differs")
        return None if raw is None else {**identity(raw), "mode": mode}
    left, right = current or b"", retained or b""
    prefix = len(os.path.commonprefix((left, right)))
    suffix = len(os.path.commonprefix((left[prefix:][::-1], right[prefix:][::-1])))
    left_end = len(left) - suffix if suffix else len(left)
    right_end = len(right) - suffix if suffix else len(right)
    return {"current": pin(current, current_mode), "retained": pin(retained, retained_mode),
            "prefix": prefix, "suffix": suffix,
            "current_middle": base64.b64encode(left[prefix:left_end]).decode(),
            "retained_middle": base64.b64encode(right[prefix:right_end]).decode()}


def apply_inverse(raw, mode, row, *, reverse=False):
    require(isinstance(row, dict) and set(row) == {"current", "retained", "prefix", "suffix",
            "current_middle", "retained_middle"}, "inverse row shape differs")
    source, target = ("retained", "current") if reverse else ("current", "retained")
    wanted, produced = row[source], row[target]
    actual = None if raw is None else {**identity(raw), "mode": mode}
    require((raw is None) == (mode is None) and actual == wanted, "complete inverse input differs")
    for value in (wanted, produced):
        require(value is None or (isinstance(value, dict) and set(value) == {"bytes", "sha256", "mode"}
                and type(value["bytes"]) is int and value["bytes"] >= 0
                and isinstance(value["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", value["sha256"])
                and type(value["mode"]) is int and 0 <= value["mode"] <= 0o777), "complete inverse pin differs")
    prefix, suffix = row["prefix"], row["suffix"]
    value = raw or b""
    require(type(prefix) is int and type(suffix) is int and prefix >= 0 and suffix >= 0
            and prefix + suffix <= len(value), "inverse byte extents overlap")
    middle = base64.b64decode(row[source + "_middle"], validate=True)
    replacement = base64.b64decode(row[target + "_middle"], validate=True)
    end = len(value) - suffix if suffix else len(value)
    require(value[prefix:end] == middle, "inverse byte span differs")
    result = value[:prefix] + replacement + (value[end:] if suffix else b"")
    if produced is None:
        require(result == b"", "removed historical view file is not empty")
        return None, None
    require(identity(result) == {key: produced[key] for key in ("bytes", "sha256")}, "complete inverse output differs")
    return result, produced["mode"]


def current_metadata_contract(common, root, data, mode):
    """Keep the complete old graph check and bind the four current build owners."""
    for name, pin in CURRENT_BUILD_HELPERS.items():
        require(identity(read_file(root / name)[0]) == expected_pin(pin), "current build helper differs: " + name)
    retained = common.metadata_contract
    globals_ = dict(retained.__globals__, ALLOWED_BUILD_SCRIPTS=set(CURRENT_BUILD_HELPERS))
    checked = types.FunctionType(retained.__code__, globals_, retained.__name__)
    result = checked(root, data, mode)
    resolve = {row["id"]: row for row in data["resolve"]["nodes"]}
    observed = set()
    for key in result["reachable_package_ids"]:
        package = result["packages"][key]
        if package.get("source") is not None:
            continue
        for target in package["targets"]:
            if target["kind"] == ["custom-build"]:
                name = Path(target["src_path"]).relative_to(root).as_posix()
                observed.add(name)
                if package["name"] != "trnm-sqlite-io-boundary":
                    require(set(resolve[key]["features"]) == {"default"},
                            "unrelated current native build feature became active")
    require(observed == set(CURRENT_BUILD_HELPERS), "current reachable build-helper roster differs")
    return result


def reviewed_callers(root):
    require(REVIEWED_CALLERS and "trillionnium/crates/trnm-pon-node/src/store.rs" in REVIEWED_CALLERS
            and "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs" in REVIEWED_CALLERS,
            "reviewed current consumer roster absent")
    for name, pin in REVIEWED_CALLERS.items():
        require(identity(read_file(root / name)[0]) == expected_pin(pin), "reviewed current consumer differs: " + name)
    return capture(root, REVIEWED_CALLERS)


def validate_publication(root, result_ref, modules, context):
    """Verify actual current envelopes and separately retained genuine C1 emission."""
    args = context_args(context)
    require(Path(root) == args[0] and context_call(root_context, context) == context, "current native root context differs")
    verified = context_call(merged.verify_existing, context)
    result = exact_json(read_reference(result_ref))
    validate_current_result(result, verified)
    folder = Path(result_ref["path"]).parent
    require(folder.is_absolute() and folder.resolve(strict=True) == folder
            and all(not folder.is_relative_to(path) and not path.is_relative_to(folder) for path in (args[0], *args[2:])),
            "actual production evidence must be outside all source roots")
    contract_ref = reference(folder / "source-contract.json")[0]
    produced_record = exact_json(read_reference(contract_ref))
    source_contract = merged.core.record_contract(produced_record)
    producer_head = source_contract["expected_head"]
    require(type(producer_head) is str and re.fullmatch(r"[0-9a-f]{40}", producer_head),
            "literal actual native producer HEAD required")
    git_read(root, ["merge-base", "--is-ancestor", producer_head, context["head"]])
    producer_tree = git_read(root, ["rev-parse", producer_head + "^{tree}"]).decode().strip()
    current_record = context_call(merged.core.history.prepare_record, context)
    validate_produced_source_record(context, produced_record, current_record, producer_head, producer_tree)
    native_folder = folder / "genuine-c1-native"
    native_ref = result["genuine_c1_native_production"]
    require(native_ref["path"] == str(native_folder / "result.json"), "fresh C1 result comes from another producer")
    record = exact_json(read_file(folder / "genuine-c1-node.command.json")[0])
    require(encoded(record) == encoded(result["command"])
            and set(record) == {"argv", "cwd", "timeout_seconds", "timed_out", "returncode",
                                "elapsed_seconds", "stdout", "stderr"}
            and record["cwd"] == context["baseline_root"] and record["timeout_seconds"] == 7200
            and record["timed_out"] is False and type(record["returncode"]) is int and record["returncode"] == 0
            and type(record["elapsed_seconds"]) in (int, float) and record["elapsed_seconds"] >= 0,
            "actual original C1 producer command or budget differs")
    program = (
        "import pathlib,sys; sys.path.insert(0,sys.argv[1]); "
        "from hia.platform.node_integrated_source_v4 import publish as p; "
        "assert pathlib.Path(p.__file__).resolve()==pathlib.Path(sys.argv[1])/"
        "'hia/platform/node_integrated_source_v4/publish.py'; "
        "p.build(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]),install=False)"
    )
    require(type(record["argv"]) is list and len(record["argv"]) == 8
            and record["argv"][1:6] == ["-I", "-B", "-c", program, context["baseline_root"]]
            and record["argv"][7] == str(native_folder),
            "original C1 production argv differs")
    for label in ("stdout", "stderr"):
        ref = record[label]
        require(ref["path"] == str(folder / ("genuine-c1-node." + label + ".raw")),
                "producer raw command stream is from another directory")
        read_reference(ref)
    receipts, receipt_command = native_receipt_readback(root, args[2], native_ref)
    require(receipts["sources"] and set(receipts["groups"]) == set(EXPECTED_MEMBERS),
            "complete original native source and member rosters required")
    groups = {}
    for group, unused_module, stem, validator_name in merged.GROUPS:
        row = receipts["groups"][group]
        archive_hex = read_reference(row["archive_hex"])
        public_raw = read_reference(row["public_manifest"])
        public = exact_json(public_raw)
        archive, members = merged.retained.prior.validate(
            group, modules[validator_name], public, archive_hex, receipts["sources"])
        require(len(members) == row["member_count"] == EXPECTED_MEMBERS[group]
                and archive == read_reference(row["archive"])
                and archive_hex == read_file(root / merged.retained.prior.NATIVE / (stem + "_selfhost.hex"))[0],
                "fresh C1 complete machine bytes differ from current installed native selection")
        groups[group] = {"archive": archive, "members": members, "manifest": public,
                         "manifest_raw": public_raw}
    for name, expected in result["files"].items():
        raw = read_file(root / name)[0]
        require(identity(raw) == expected and read_file(folder / "publication" / name)[0] == raw,
                "current committed Node envelope differs from actual generated candidate: " + name)
    all_names = set(verified["sources"]) | set(verified["outputs"]) | set(consumer_names(root))
    captured = merged.core.capture(root, all_names)
    current_git = merged.core.committed_files(root, context["head"], captured)
    for field in ("sources", "outputs"):
        for name, pin in verified[field].items():
            require(identity(captured[name][0]) == pin
                    and captured[name][1]["mode"] == verified["source_modes" if field == "sources" else "output_modes"][name],
                    "actual current Node byte or mode interval changed: " + name)
    merged.core.unchanged(root, captured)
    require(context_call(root_context, context) == context and read_reference(result_ref) == encoded(result),
            "actual source or production result interval changed")
    return {"reference": result_ref, "source_contract": contract_ref, "producer_head": producer_head,
            "sources": verified["sources"], "source_modes": verified["source_modes"],
            "generated": verified["outputs"], "members": EXPECTED_MEMBERS,
            "current_committed_verification": verified, "consumer_git": current_git,
            "current_source_observation": current_record,
            "genuine_c1_receipts": receipts, "genuine_c1_receipt_command": receipt_command,
            "fresh_emission_current_source_claimed": False}, groups

def git_environment():
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    if "GIT_SSL_CAINFO" in os.environ:
        env["GIT_SSL_CAINFO"] = os.environ["GIT_SSL_CAINFO"]
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    return env


def git_read(root, arguments):
    done = subprocess.run(["git", "--no-optional-locks", *arguments], cwd=root, env=git_environment(),
                          capture_output=True, timeout=120)
    require(done.returncode == 0, "required immutable Git input is unavailable: "
            + " ".join(arguments) + " " + done.stderr.decode(errors="replace"))
    return done.stdout


def historical_roster(root, current_names):
    require(git_read(root, ["rev-parse", HISTORICAL_COMMIT + "^{tree}"]).decode().strip() == HISTORICAL_TREE,
            "retained published tree differs")
    git_read(root, ["merge-base", "--is-ancestor", HISTORICAL_COMMIT, "HEAD"])
    selected = {}
    for row in git_read(root, ["ls-tree", "-rz", HISTORICAL_COMMIT]).split(b"\0"):
        if not row:
            continue
        fields, raw_name = row.split(b"\t", 1)
        name = relative(raw_name.decode())
        if "/" in name and not name.startswith(HISTORY_PREFIXES) and name not in current_names:
            continue
        mode, kind, oid = fields.decode().split()
        require(kind == "blob" and mode in ("100644", "100755") and re.fullmatch(r"[0-9a-f]{40}", oid),
                "retained source is not an ordinary Git file")
        selected[name] = {"mode": int(mode, 8) & 0o777, "git_blob": oid}
    require(all(CORE_PREFIX + name + ".py" in selected for name in CORE_MODULES),
            "retained product source roster is incomplete")
    return selected


def _read_exact(stream, size):
    chunks = []
    while size:
        chunk = stream.read(size)
        require(chunk, "truncated immutable Git object")
        chunks.append(chunk)
        size -= len(chunk)
    return b"".join(chunks)


@contextmanager
def git_blobs(root):
    process = subprocess.Popen(["git", "--no-optional-locks", "cat-file", "--batch"], cwd=root,
                               env=git_environment(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE)

    def read(oid):
        require(re.fullmatch(r"[0-9a-f]{40}", oid), "invalid immutable Git object name")
        process.stdin.write((oid + "\n").encode())
        process.stdin.flush()
        fields = process.stdout.readline().split()
        require(len(fields) == 3 and fields[0].decode() == oid and fields[1] == b"blob" and fields[2].isdigit(),
                "retained Git blob is unavailable: " + oid)
        size = int(fields[2])
        require(size <= 512 << 20, "retained Git blob exceeds source bound")
        raw = _read_exact(process.stdout, size)
        require(process.stdout.read(1) == b"\n", "immutable Git object framing differs")
        require(hashlib.sha1(b"blob " + str(size).encode() + b"\0" + raw).hexdigest() == oid,
                "complete committed blob bytes differ")
        return raw

    try:
        yield read
        process.stdin.close()
        require(process.wait(timeout=60) == 0, "immutable Git object reader failed")
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
        for stream in (process.stdin, process.stdout, process.stderr):
            if stream is not None and not stream.closed:
                stream.close()


def make_retained_view(root, output, current_names):
    """Create a source-only historical view with complete reversible evidence."""
    output = Path(output)
    require(output.is_absolute() and output.parent.resolve() == output.parent and not output.exists()
            and not output.is_symlink() and not output.is_relative_to(root) and not root.is_relative_to(output),
            "fresh external retained view required")
    roster = historical_roster(root, current_names)
    output.mkdir(mode=0o700)
    view = output / "source"
    view.mkdir(mode=0o700)
    transitions, current_files, historical_files = {}, {}, {}
    with git_blobs(root) as blob:
        for name in sorted(set(roster) | set(current_names)):
            path = root / name
            if path.exists() or path.is_symlink():
                current, observed = read_file(path)
                current_mode = stat.S_IMODE(observed[2])
                current_files[name] = {**identity(current), "mode": current_mode}
            else:
                current, current_mode = None, None
                current_files[name] = None
            retained = blob(roster[name]["git_blob"]) if name in roster else None
            retained_mode = roster[name]["mode"] if name in roster else None
            row = inverse_row(current, current_mode, retained, retained_mode)
            recovered, mode = apply_inverse(current, current_mode, row)
            require((recovered, mode) == (retained, retained_mode)
                    and apply_inverse(recovered, mode, row, reverse=True) == (current, current_mode),
                    "complete source/mode roundtrip differs: " + name)
            transitions[name] = row
            if retained is not None:
                target = view / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(recovered)
                target.chmod(mode)
                historical_files[name] = {**identity(retained), "mode": mode, "git_blob": roster[name]["git_blob"]}
    require(not (view / ".git").exists(), "source-only view must not fabricate Git HEAD")
    proof = {"schema": HISTORY_SCHEMA, "historical_commit": HISTORICAL_COMMIT, "historical_tree": HISTORICAL_TREE,
             "view": str(view), "current_root": str(root), "current_files": current_files,
             "retained_files": historical_files, "transitions": transitions, "source_only": True,
             "current_product_execution": False, "view_used_as_current_head": False,
             "all_complete_roundtrips_verified": True}
    path = output / "complete-inverse.json.gz"
    path.write_bytes(gzip.compress(encoded(proof), mtime=0))
    ref = reference(path)[0]
    verify_retained_view(root, ref)
    return ref


def verify_retained_view(root, proof_ref):
    import io
    with gzip.GzipFile(fileobj=io.BytesIO(read_reference(proof_ref))) as stream:
        raw = stream.read((512 << 20) + 1)
    require(len(raw) <= 512 << 20, "retained inverse proof exceeds bound")
    proof = exact_json(raw)
    keys = {"schema", "historical_commit", "historical_tree", "view", "current_root", "current_files",
            "retained_files", "transitions", "source_only", "current_product_execution",
            "view_used_as_current_head", "all_complete_roundtrips_verified"}
    require(isinstance(proof, dict) and set(proof) == keys
            and proof["schema"] == HISTORY_SCHEMA and proof["historical_commit"] == HISTORICAL_COMMIT
            and proof["historical_tree"] == HISTORICAL_TREE and proof["current_root"] == str(root)
            and proof["source_only"] is True and proof["current_product_execution"] is False
            and proof["view_used_as_current_head"] is False and proof["all_complete_roundtrips_verified"] is True,
            "retained proof roles differ")
    view = Path(proof["view"])
    require(view.is_absolute() and view.resolve(strict=True) == view and not view.is_relative_to(root)
            and not root.is_relative_to(view) and not (view / ".git").exists() and not (view / ".git").is_symlink(),
            "retained view is not an external source-only directory")
    require(set(proof["transitions"]) == set(proof["current_files"]), "retained inverse roster differs")
    roster = historical_roster(root, proof["current_files"])
    require(set(roster) == set(proof["retained_files"]), "committed retained file roster differs")
    for name, row in proof["transitions"].items():
        name = relative(name)
        before = proof["current_files"][name]
        path = root / name
        if before is None:
            require(not path.exists() and not path.is_symlink(), "absent current source appeared")
            current, mode = None, None
        else:
            current, observed = read_file(path)
            mode = stat.S_IMODE(observed[2])
            require({**identity(current), "mode": mode} == before, "current inverse input changed: " + name)
        retained, retained_mode = apply_inverse(current, mode, row)
        require(apply_inverse(retained, retained_mode, row, reverse=True) == (current, mode),
                "retained source roundtrip changed")
        target = view / name
        if name not in roster:
            require(retained is None and not target.exists() and not target.is_symlink(),
                    "new current file escaped into the historical view")
            continue
        actual, observed = read_file(target)
        expected = proof["retained_files"][name]
        require(actual == retained and stat.S_IMODE(observed[2]) == retained_mode == roster[name]["mode"]
                and {**identity(actual), "mode": retained_mode, "git_blob": roster[name]["git_blob"]} == expected
                and hashlib.sha1(b"blob " + str(len(actual)).encode() + b"\0" + actual).hexdigest() == roster[name]["git_blob"],
                "retained view differs from complete committed bytes: " + name)
    actual_names = set()
    for path in view.rglob("*"):
        mode = path.lstat().st_mode
        require(stat.S_ISDIR(mode) or stat.S_ISREG(mode), "retained view contains a symlink or special file")
        if stat.S_ISREG(mode):
            actual_names.add(path.relative_to(view).as_posix())
    require(actual_names == set(roster), "retained view has an unbound extra file")
    return proof


def original_roster():
    """The retained 44 product commands, in their original execution order."""
    labels = ["before-git-head", "before-git-index", "before-git-tracked-status",
              "original-project-preflight", "rustc-version", "versioned-binding-regressions"]
    for mode in ("default", "selected"):
        labels.extend(mode + "-" + name for name in (
            "metadata", "ordinary-build", "unit-build", "integration-build", "unit-roster",
            "ignored-child-roster", "integration-roster", "unit-test-0", "unit-test-1",
            "unit-test-2", "unit-test-3", "initialization-process-cuts", "strict-clippy"))
    labels.append("scoped-rustfmt")
    labels.extend("cli-" + backend + "-" + creator + "-" + command
                  for backend in ("legacy-v2", "authenticated-v1")
                  for creator in ("default", "selected") for command in ("status", "recover"))
    labels.extend(("after-git-head", "after-git-index", "after-git-tracked-status"))
    require(len(labels) == len(set(labels)) == 44, "retained complete command roster differs")
    return labels


def require_original_records(records):
    require([row["label"] for row in records] == original_roster(),
            "complete ordered original 44-command roster differs")


def exact_function(raw, name):
    text = raw.decode("utf-8")
    matches = [item for item in ast.parse(text).body if isinstance(item, ast.FunctionDef) and item.name == name]
    require(len(matches) == 1 and not matches[0].decorator_list, "one retained function required: " + name)
    return ast.get_source_segment(text, matches[0]), matches[0]


def transformed_function(raw, name, replacements, namespace):
    """Only explicit reversible admission/label substitutions are permitted."""
    original, _ = exact_function(raw, name)
    changed = original
    for before, after in replacements:
        require(before != after and changed.count(before) == 1 and after not in changed,
                "retained function successor boundary differs: " + name)
        changed = changed.replace(before, after)
    recovered = changed
    for before, after in reversed(replacements):
        require(recovered.count(after) == 1, "successor reverse boundary differs")
        recovered = recovered.replace(after, before)
    require(recovered == original, "complete retained function inverse differs")
    globals_ = dict(namespace)
    exec(compile(changed + "\n", namespace["__file__"] + "::<current-admission>", "exec"), globals_)
    return globals_[name]


def selection_auditor(root, admission, modules):
    """Keep every original TCP native, Cargo, ELF and interval refusal."""
    path = root / "hia/platform/final_product_selection_v1/verify.py"
    raw, _ = read_file(path)
    require(identity(raw) == modules["qualify"].FINAL_PRODUCT_SELECTION_PIN,
            "complete retained final-selection verifier differs")
    require(admission["schema"] == ADMISSION_SCHEMA and admission["status"] == "SOURCE_ADMITTED_NOT_QUALIFIED"
            and admission["worktree"] == str(root) and admission["actual_git_parent"] == current_parent(root),
            "current final selection lacks an actual current source admission")
    audit = types.ModuleType("_node_current_final_selection")
    audit.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), audit.__dict__)
    globals_ = dict(audit.__dict__, ACTUAL_PARENT=admission["actual_git_parent"])
    fresh = transformed_function(raw, "_fresh_bundle", (
        ('"trnm.fixed4fa.combined-source-admission.v1"', repr(ADMISSION_SCHEMA)),
        ('"A genuine fixed4fa combined source admission is required; component evidence is insufficient"',
         '"An exact current snapshot admission is required; component evidence is insufficient"'),
    ), globals_)
    globals_["_fresh_bundle"] = fresh
    audit.audit_node_mode = transformed_function(raw, "audit_node_mode", (
        ('"trnm.fixed4fa.final-node-tcp-selection.v1"', '"trnm.node-current-snapshot.final-tcp-selection.v1"'),
    ), globals_)
    audit._fresh_bundle = fresh
    return audit, path, raw


def retained_product_helpers(modules):
    """Extract unchanged full blocks from the byte-pinned retained controller."""
    retained = modules["qualify"]
    raw, _ = read_file(Path(retained.__file__))
    require(identity(raw) == expected_pin(PINNED_CORE["qualify"]), "retained helper source differs")
    _, function = exact_function(raw, "qualify")
    tries = [node for node in function.body if isinstance(node, ast.Try)]
    require(len(tries) == 1, "one complete retained qualification body required")
    body = tries[0].body
    indices = [index for index, node in enumerate(body) if isinstance(node, ast.For)
               and ast.unparse(node.iter) == "report['modes'].values()"]
    require(len(indices) == 1, "retained complete artifact interval block differs")
    start = indices[0]
    selected = body[start:start + 4]
    require(len(selected) == 4 and isinstance(selected[1], ast.For) and isinstance(selected[2], ast.For)
            and ast.unparse(selected[3]) == "commands.reread()", "retained artifact/CLI/command checks differ")
    updates = [node for node in body if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
               and ast.unparse(node.value.func) == "report.update"]
    require(len(updates) == 1, "retained final qualification flags differ")

    def helper(name, args, statements):
        arguments = ast.parse("def " + name + "(" + args + "): pass").body[0].args
        node = ast.FunctionDef(name=name, args=arguments, body=copy.deepcopy(statements),
                               decorator_list=[], returns=None, type_comment=None, type_params=[])
        tree = ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[]))
        namespace = dict(retained.__dict__)
        exec(compile(tree, str(retained.__file__) + "::<unchanged-block>", "exec"), namespace)
        return namespace[name]

    final = helper("verify_retained_products", "report, commands, archive, members, directory_archive, "
                   "directory_members, db_archive, db_members, owner_archive, owner_members, "
                   "path_archive, path_members, existing_archive, existing_members", selected)
    flags = helper("retained_success_flags", "report", updates)
    _, tcp_node = exact_function(raw, "execute_tcp_scope")
    begins = [index for index, node in enumerate(tcp_node.body) if isinstance(node, ast.Assign)
              and any(isinstance(target, ast.Name) and target.id == "extra_output" for target in node.targets)]
    require(len(begins) == 1 and begins[0] == 7, "retained TCP source loader boundary differs")
    tcp_body = copy.deepcopy(tcp_node.body[begins[0]:])
    labels = [node for node in ast.walk(ast.Module(body=tcp_body, type_ignores=[]))
              if isinstance(node, ast.Constant) and node.value == "trnm.fixed4fa.additional-tcp-product-scope.v1"]
    require(len(labels) == 1, "retained TCP result label differs")
    labels[0].value = "trnm.node-current-snapshot.additional-tcp-product-scope.v1"
    tcp = helper("retained_tcp_scope", "root, output, settings, modes, original_commands, fresh_native_refs, "
                 "audit, path, raw", tcp_body)
    return final, flags, tcp


def current_parent(root):
    commit = git_read(root, ["rev-parse", "--verify", "HEAD"]).decode().strip()
    tree = git_read(root, ["rev-parse", "HEAD^{tree}"]).decode().strip()
    require(re.fullmatch(r"[0-9a-f]{40}", commit) and re.fullmatch(r"[0-9a-f]{40}", tree),
            "actual current Git parent is not exact")
    return {"commit": commit, "tree": tree}


def direct_git_snapshot(root):
    return {"head": current_parent(root)["commit"],
            "index": identity(git_read(root, ["ls-files", "--stage", "-z"])),
            "tracked_status": identity(git_read(root, ["status", "--porcelain=v1", "--untracked-files=no"]))}


def initial_source(root, names):
    captured = capture(root, names)
    return {"schema": "trnm.node-current-snapshot.complete-source.v1", "worktree": str(root),
            "files": {name: {key: row[key] for key in ("bytes", "sha256")} for name, row in captured.items()},
            "physical_modes": {name: row["mode"] for name, row in captured.items()}}


def settings_contract(settings):
    require(isinstance(settings, dict) and set(settings) ==
            {"home", "rust_bin", "cargo_home", "hia_toolchain_root", "hia_compiler"},
            "exact original product environment required")
    for name, value in settings.items():
        path = Path(value)
        require(path.is_absolute() and path.resolve(strict=True) == path,
                "canonical existing environment path required: " + name)
        require(path.is_file() if name == "hia_compiler" else path.is_dir(),
                "environment object kind differs: " + name)
    return settings


def current_claims():
    return {"whole_node_qualified": False, "whole_chain_native": False,
            "production_activation": False, "ordinary_arm_execution_claimed": False,
            "historical_regressions_are_current_product_execution": False}


def prepare(root, head, baseline_root, source_parent_root, incoming_root,
            publication_parent_root, subreaper_root, *, bounded_root, arm_child_root,
            subreaper_parent_root, node_parent_root, predecessor_root, output, publication_ref, tcp_result_ref, settings):
    """Admit eleven genuine source roots; this operation never qualifies a product."""
    context = root_context(root, head, baseline_root, source_parent_root, incoming_root,
                           publication_parent_root, subreaper_root, bounded_root=bounded_root,
                           arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root,
                           node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    root = Path(context["root"])
    output = fresh_external_output(output, context, publication_ref, tcp_result_ref)
    settings_contract(settings)
    output.mkdir(mode=0o700)
    admission = {"schema": ADMISSION_SCHEMA, "status": "FAIL", "worktree": str(root), **current_claims()}
    try:
        with product_core(root) as modules:
            retained = modules["qualify"]
            relation = current_reviewed_relation(context)
            consumers = relation["current"]
            publication, _ = validate_publication(root, publication_ref, modules, context)
            names = tuple(sorted(set(publication["sources"]) | set(publication["generated"])
                                 | set(publish.TCP_OUTPUTS) | set(consumer_names(root))))
            held_before = held_snapshot(root, context, publication, tcp_result_ref)
            before = initial_source(root, names)
            before_path = output / "initial-source.json"
            before_path.write_bytes(encoded(before))
            before_ref = reference(before_path)[0]
            held_path = output / "held-physical-interval.json"
            held_path.write_bytes(encoded(held_before))
            held_ref = reference(held_path)[0]
            history_ref = make_retained_view(root, output / "retained-regressions", names)
            admission.update(status="SOURCE_ADMITTED_NOT_QUALIFIED", actual_git_parent=current_parent(root),
                             git=direct_git_snapshot(root), environment=settings, tools=retained.tool_snapshot(settings),
                             publication=publication, initial_source_manifest=before_ref, retained_view=history_ref,
                             reviewed_consumers=consumers, original_command_labels=original_roster(),
                             expected_generated_metadata_paths=sorted(set(publication["generated"]) | set(publish.TCP_OUTPUTS)),
                             tcp_static_result=tcp_result_ref, main_source_context=context,
                             reviewed_source_relation=relation, held_physical_interval=held_ref)
            path = output / "admission.json"
            path.write_bytes(encoded(admission))
            admission_ref = reference(path)[0]
            refs = {"schema": "trnm.final-product-selection.native-inputs.v1", "component": "tcp_frame",
                    "static_result": tcp_result_ref, "source_admission": admission_ref}
            audit, _, _ = selection_auditor(root, admission, modules)
            reader = audit.Reader()
            objects, evidence = audit._fresh_bundle(reader, root, refs, "tcp_frame")
            require(len(objects) == 2, "complete current TCP objects required")
            originals = reader.finish()
            (output / "tcp-admission-verification.json").write_bytes(encoded({
                "schema": "trnm.node-main-snapshot.tcp-admission-check.v1",
                "status": "SOURCE_ADMITTED_NOT_QUALIFIED", "fresh_native": evidence,
                "original_inputs": originals, "product_execution_claimed": False}))
            held_after = held_snapshot(root, context, publication, tcp_result_ref)
            save_observation(output / "held-physical-after-prepare.json", held_after, context)
            require(initial_source(root, names) == before and reviewed_callers(root) == consumers
                    and direct_git_snapshot(root) == admission["git"]
                    and retained.tool_snapshot(settings) == admission["tools"]
                    and encoded(held_binding(held_after)) == encoded(held_binding(held_before)),
                    "current or historical physical admission interval changed")
            verify_retained_view(root, history_ref)
            return admission_ref
    except BaseException as error:
        admission["status"] = "FAIL"
        (output / "admission.json").write_bytes(encoded(admission))
        (output / "failure.json").write_bytes(encoded({"schema": ADMISSION_SCHEMA, "status": "FAIL",
            "error": {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()},
            **current_claims()}))
        raise

def validate_admission(root, admission_ref, modules, context=None, *, observation_path=None):
    admission = exact_json(read_reference(admission_ref))
    keys = {"schema", "status", "worktree", *current_claims(), "actual_git_parent", "git", "environment", "tools",
            "publication", "initial_source_manifest", "retained_view", "reviewed_consumers",
            "original_command_labels", "expected_generated_metadata_paths", "tcp_static_result",
            "main_source_context", "reviewed_source_relation", "held_physical_interval"}
    require(isinstance(admission, dict) and set(admission) == keys and admission["schema"] == ADMISSION_SCHEMA
            and admission["status"] == "SOURCE_ADMITTED_NOT_QUALIFIED" and admission["worktree"] == str(root)
            and all(admission[name] is value for name, value in current_claims().items()),
            "exact current source admission and bounded roles required")
    require(context is not None and context == admission["main_source_context"]
            and context_call(root_context, context) == context,
            "explicit caller-declared eleven-root source context differs")
    require(admission["actual_git_parent"] == current_parent(root) and admission["git"] == direct_git_snapshot(root)
            and admission["original_command_labels"] == original_roster(), "current parent/index or retained command roster changed")
    settings_contract(admission["environment"])
    require(modules["qualify"].tool_snapshot(admission["environment"]) == admission["tools"], "admitted product tools changed")
    publication, groups = validate_publication(root, admission["publication"]["reference"], modules, context)
    require(encoded(publication_binding(publication)) == encoded(publication_binding(admission["publication"])),
            "fresh current publication proof changed")
    names = tuple(sorted(set(publication["sources"]) | set(publication["generated"])
                         | set(publish.TCP_OUTPUTS) | set(consumer_names(root))))
    before = exact_json(read_reference(admission["initial_source_manifest"]))
    require(initial_source(root, names) == before and reviewed_callers(root) == admission["reviewed_consumers"],
            "complete current caller/source interval differs")
    relation = current_reviewed_relation(context)
    require(encoded(relation) == encoded(admission["reviewed_source_relation"]), "finite reviewed caller relation changed")
    require(admission["expected_generated_metadata_paths"] ==
            sorted(set(publication["generated"]) | set(publish.TCP_OUTPUTS)), "current generated metadata admission roster differs")
    history = verify_retained_view(root, admission["retained_view"])
    require(set(names) <= set(history["current_files"]), "historical inverse omitted an admitted current input")
    held = exact_json(read_reference(admission["held_physical_interval"]))
    held_now = held_snapshot(root, context, publication, admission["tcp_static_result"])
    require(encoded(held_binding(held_now)) == encoded(held_binding(held)),
            "current or historical physical identity changed since admission")
    if observation_path is not None:
        save_observation(observation_path, {"current_publication": publication,
                         "held_physical_interval": held_now}, context)
    audit, _, _ = selection_auditor(root, admission, modules)
    reader = audit.Reader()
    refs = {"schema": "trnm.final-product-selection.native-inputs.v1", "component": "tcp_frame",
            "static_result": admission["tcp_static_result"], "source_admission": admission_ref}
    objects, _ = audit._fresh_bundle(reader, root, refs, "tcp_frame")
    require(len(objects) == 2, "complete current TCP objects required before product execution")
    reader.finish()
    return admission, groups, before, history

def run(root, head, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root, *, bounded_root, arm_child_root,
        subreaper_parent_root, node_parent_root, predecessor_root, output, admission_ref):
    """Execute the complete retained 44 + 20 commands against current products."""
    context = root_context(root, head, baseline_root, source_parent_root, incoming_root,
                           publication_parent_root, subreaper_root, bounded_root=bounded_root,
                           arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root,
                           node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    root = Path(context["root"])
    admitted_input = exact_json(read_reference(admission_ref))
    output = fresh_external_output(output, context, admitted_input["publication"]["reference"],
                                   admitted_input["tcp_static_result"])
    require(platform.system() == "Linux" and platform.machine() == "x86_64"
            and struct.calcsize("P") == 8 and sys.byteorder == "little", "unsupported qualification platform")
    output.mkdir(mode=0o700)
    report = {"schema": QUALIFICATION_SCHEMA, "status": "FAIL", "root": str(root), "output": str(output),
              "modes": {}, "source_admission": admission_ref, **current_claims()}
    try:
        with product_core(root) as modules:
            retained, common = modules["qualify"], modules["qualification_common"]
            admission, groups, before, history = validate_admission(
                root, admission_ref, modules, context,
                observation_path=output / "admission-validation-before.json")
            settings = admission["environment"]
            commands = common.Commands(root, output)
            report["commands"] = commands.records
            report["actual_git_parent"] = admission["actual_git_parent"]
            report["complete_current_source_before"] = admission["initial_source_manifest"]
            report["main_source_context"] = context
            report["held_physical_interval"] = admission["held_physical_interval"]
            base_env = common.environment(settings, output, "default")
            Path(base_env["TMPDIR"]).mkdir(parents=True, mode=0o700)
            git_before = retained.git_snapshot(root, commands, base_env, "before")
            require(git_before == admission["git"], "product current Git snapshot differs")
            commands.run("original-project-preflight", ["/usr/bin/bash", "scripts/project-preflight.sh", "--dev"],
                         base_env, timeout=120)
            version = commands.run("rustc-version", [str(Path(settings["rust_bin"]) / "rustc"), "-vV"], base_env, timeout=60)
            require(b"release: 1.95.0\n" in version and b"host: x86_64-unknown-linux-gnu\n" in version,
                    "Rust version or target differs")
            commands.run("versioned-binding-regressions", [sys.executable, "-B", "-m", "unittest", "-v",
                         "hia.tests.test_node_directory_sync_qualification",
                         "hia.tests.test_node_initialization_current_qualification"],
                         base_env, cwd=Path(history["view"]), timeout=600)
            report["binding_regressions"] = retained.require_binding_regressions(commands.records[-1])
            report["binding_regressions"].update(retained_source_only=True, complete_inverse=admission["retained_view"],
                historical_commit=HISTORICAL_COMMIT, current_product_execution=False, historical_view_used_as_current_head=False)
            verify_retained_view(root, admission["retained_view"])
            globals_ = dict(retained.execute_mode.__globals__, metadata_contract=
                            lambda root, data, mode: current_metadata_contract(common, root, data, mode))
            execute_mode = types.FunctionType(retained.execute_mode.__code__, globals_, retained.execute_mode.__name__)
            mode_args = []
            for group in ("initialization", "directory", "database", "owner", "path", "existing"):
                row = groups[group]
                mode_args.extend((row["archive"], row["members"]))
                if group != "initialization":
                    mode_args.append(row["manifest"])
            for mode in ("default", "selected"):
                report["modes"][mode] = execute_mode(root, output, settings, commands, mode, *mode_args)
                (output / "result.json").write_bytes(encoded(report))
            final_products, success_flags, tcp_scope = retained_product_helpers(modules)
            audit, audit_path, audit_raw = selection_auditor(root, admission, modules)
            refs = {"schema": "trnm.final-product-selection.native-inputs.v1", "component": "tcp_frame",
                    "static_result": admission["tcp_static_result"], "source_admission": admission_ref}
            report["additional_tcp_scope"] = tcp_scope(root, output, settings, report["modes"], commands.records,
                                                       refs, audit, audit_path, audit_raw)
            selected = read_file(Path(report["modes"]["selected"]["artifacts"]["ordinary"]["path"]))[0]
            for name, function, group in (
                ("elf_controls", retained.mutation_controls, "initialization"),
                ("directory_elf_controls", retained.directory_mutation_controls, "directory"),
                ("database_metadata_elf_controls", modules["db_metadata_archive"].db_mutation_controls, "database"),
                ("owner_metadata_elf_controls", modules["owner_metadata_archive"].owner_mutation_controls, "owner"),
                ("path_primitives_elf_controls", modules["path_primitives_archive"].path_mutation_controls, "path"),
                ("existing_owner_elf_controls", modules["existing_owner_archive"].existing_owner_mutation_controls, "existing"),
            ):
                report[name] = function(selected, groups[group]["members"])
            commands.run("scoped-rustfmt", [str(Path(settings["rust_bin"]) / "rustfmt"), "--edition", "2021",
                         "--config", "skip_children=true", "--check", *[str(root / name) for name in common.RUSTFMT_PATHS]], base_env)
            report["scoped_rustfmt"] = "PASS"
            report["cli"] = retained.execute_cli(root, output, settings, commands, report["modes"])
            after = initial_source(root, before["files"])
            require(after == before, "complete current source bytes or physical modes changed during qualification")
            require(reviewed_callers(root) == admission["reviewed_consumers"], "current consumers changed")
            require(retained.tool_snapshot(settings) == admission["tools"], "current tools changed")
            verify_retained_view(root, admission["retained_view"])
            git_after = retained.git_snapshot(root, commands, base_env, "after")
            require(git_after == git_before, "actual current HEAD/index/status changed")
            final_args = []
            for group in ("initialization", "directory", "database", "owner", "path", "existing"):
                final_args.extend((groups[group]["archive"], groups[group]["members"]))
            final_products(report, commands, *final_args)
            require_original_records(commands.records)
            require(read_reference(admission_ref) == encoded(admission), "current admission changed")
            validate_admission(root, admission_ref, modules, context,
                               observation_path=output / "admission-validation-after.json")
            success_flags(report)
            report.update(current_claims())
            report["retained_44_command_product_scope_preserved"] = True
            report["retained_52_regressions_are_source_only"] = True
            report["current_source_qualified_only_for_reported_bounded_scopes"] = True
            report["eleven_genuine_root_physical_interval_verified"] = True
            report["genuine_c1_emission_and_current_source_envelope_checked_separately"] = True
    except BaseException as error:
        report["status"] = "FAIL"
        report["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        report.update(current_claims())
        (output / "result.json").write_bytes(encoded(report))
        raise
    (output / "result.json").write_bytes(encoded(report))
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    admission = sub.add_parser("prepare", help="admit actual merged and genuine historical sources")
    execute = sub.add_parser("run", help="execute all original 64 product and refusal commands")
    for command in (admission, execute):
        for name in ("root", "baseline-root", "source-parent-root", "incoming-root",
                     "publication-parent-root", "subreaper-root", "bounded-root", "arm-child-root",
                     "subreaper-parent-root", "node-parent-root", "predecessor-root", "output"):
            command.add_argument("--" + name, type=Path, required=True)
        command.add_argument("--head", required=True)
    admission.add_argument("--publication-result", type=Path, required=True)
    admission.add_argument("--publication-sha256", required=True)
    admission.add_argument("--tcp-result", type=Path, required=True)
    admission.add_argument("--tcp-result-sha256", required=True)
    admission.add_argument("--settings", type=Path, required=True)
    admission.add_argument("--settings-sha256", required=True)
    execute.add_argument("--admission", type=Path, required=True)
    execute.add_argument("--admission-sha256", required=True)
    args = parser.parse_args()
    roots = (args.root, args.head, args.baseline_root, args.source_parent_root, args.incoming_root,
             args.publication_parent_root, args.subreaper_root)
    branches = {"bounded_root": args.bounded_root, "arm_child_root": args.arm_child_root,
                "subreaper_parent_root": args.subreaper_parent_root, "node_parent_root": args.node_parent_root,
                "predecessor_root": args.predecessor_root}
    if args.action == "prepare":
        settings_ref, settings_raw, _ = reference(args.settings, args.settings_sha256)
        result = prepare(*roots, **branches, output=args.output,
                         publication_ref=reference(args.publication_result, args.publication_sha256)[0],
                         tcp_result_ref=reference(args.tcp_result, args.tcp_result_sha256)[0],
                         settings=exact_json(settings_raw))
        require(read_reference(settings_ref) == settings_raw, "original settings input changed")
        print(json.dumps({"status": "SOURCE_ADMITTED_NOT_QUALIFIED", "admission": result,
                          "whole_node_qualified": False}, sort_keys=True))
    else:
        result = run(*roots, **branches, output=args.output,
                     admission_ref=reference(args.admission, args.admission_sha256)[0])
        print(json.dumps({"status": result["status"], "report": str(args.output / "result.json"),
                          "whole_node_qualified": False}, sort_keys=True))

if __name__ == "__main__":
    main()
