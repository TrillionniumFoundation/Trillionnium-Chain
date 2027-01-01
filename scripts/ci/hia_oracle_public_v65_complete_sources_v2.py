"""Complete final source relation and unchanged native publication readers.

The retained 872-source projection is a structural predecessor, never a current
native receipt. Every actual product is checked by its original complete reader.
"""
from __future__ import annotations
import ast
import copy
import importlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import sys

import hia_oracle_public_v65_relation_v1 as retained
import hia_current_cargo_graph_v48_oracle_observed_v1 as original_current

SELF = "scripts/ci/hia_oracle_public_v65_complete_sources_v2.py"
need, identity, canonical, source_identity = (
    retained.need, retained.identity, retained.canonical, retained.source_identity)
read = original_current.read
STATIC_PACKET = {'added_path_count': 30, 'existing_path_count': 5, 'existing_paths': ['hia/tools/component_partition.py', 'hia/tools/qualify.py', 'trillionnium/crates/trnm-mempool/build.rs', 'trillionnium/crates/trnm-mempool/durable_build.rs', 'trillionnium/crates/trnm-mempool/typed_metadata_build.rs'], 'expected_head': 'f773e779db6a8ba879f12968863244def060a333', 'expected_tree': '184cdd23fd8eb13fdf0d7b7e19469ade46b4fcb1', 'files': {'hia/platform/node_integrated_public577_source_v1/__init__.py': {'after': {'bytes': 81, 'git_blob': '6046e5e6328247145a977cca84ce931baa139828', 'mode': 420, 'sha256': 'fe6ac71bb11042387c63d5e0f983ce86ee02d41edf686ce51ac2183d83d1f21a'}, 'before': None}, 'hia/platform/node_integrated_public577_source_v1/publish.py': {'after': {'bytes': 18632, 'git_blob': 'a9bf99ab4a043d81a6b62f643a1b714890125137', 'mode': 420, 'sha256': '5254220d1d2be3c640655344a3b7edfea5e0680ed5052be413717d30debc4fc2'}, 'before': None}, 'hia/platform/registry_observed_outcome_epoch_v1/CONTRACT.md': {'after': {'bytes': 6679, 'git_blob': '8e902a13b73ea3bfb96def5b48e20b3fad5dd436', 'mode': 420, 'sha256': '77fd148f6bce05dceeed1ec02761660436e40e5b2942aee934764e4d297e2d45'}, 'before': None}, 'hia/platform/registry_observed_outcome_epoch_v1/source-epoch.json': {'after': {'bytes': 3770, 'git_blob': 'eb78ad9dc0d390251d5d3f3f4464e74ffff28b65', 'mode': 420, 'sha256': '0a9f3bbc89f26a4b2bcd27a897bb1ab275b5b942e64c9ee2bc38a61a4636f721'}, 'before': None}, 'hia/platform/registry_observed_outcome_epoch_v1/source_epoch.py': {'after': {'bytes': 21775, 'git_blob': 'f094291d877340ae4c5c5aa659af8e490d237d2f', 'mode': 420, 'sha256': '0d8d4c3f2930bfbb926ed7f9621b7147ec7860f3963232d738d389511cd0e2fb'}, 'before': None}, 'hia/platform/registry_observed_outcome_epoch_v1/source_epoch_controls.py': {'after': {'bytes': 12433, 'git_blob': '5eed5c375e312389792bb47154f0a39ca3e3cdac', 'mode': 420, 'sha256': '82bb9aba1efe22891ae3a576e950d13999ba55498b08f6c56db5c9c3444c06e4'}, 'before': None}, 'hia/platform/worker_proc_arm_public577_source_v1/__init__.py': {'after': {'bytes': 79, 'git_blob': 'c218b1da954ac489f463048c5936f1719aeb6cfc', 'mode': 420, 'sha256': '7fa81cca5c68253a073bf4c17f9bf64b761af74f7680e80099f0b56dd6d3fc27'}, 'before': None}, 'hia/platform/worker_proc_arm_public577_source_v1/publish.py': {'after': {'bytes': 87939, 'git_blob': 'bd505bef171f65cd8baceb229ad2dca6079249b7', 'mode': 420, 'sha256': '30d8954763b71d4de81001488468761921558db21709575f5783b9b6487b7351'}, 'before': None}, 'hia/platform/worker_proc_public577_source_v1/__init__.py': {'after': {'bytes': 86, 'git_blob': '3359c497b8a8f934058a47f68a8ba98040f05c94', 'mode': 420, 'sha256': '2912fa4c8c2f8aaf4ef29419e92f74564ab53b49da74198c6eb39bb65896ba60'}, 'before': None}, 'hia/platform/worker_proc_public577_source_v1/publish.py': {'after': {'bytes': 32168, 'git_blob': '6729df9c00dc8dfe3d9cc40676239fa9ebef725a', 'mode': 420, 'sha256': 'a19ebd3e07f8bda0ef0bfdf1096d7653fc4ca6e2a2eb5d4cd5b63996e44c9ba4'}, 'before': None}, 'hia/platform/worker_proc_public577_source_v1/registry_view.py': {'after': {'bytes': 33248, 'git_blob': '2776e6d23b448a4bbed79e6b66cabd009f797a69', 'mode': 420, 'sha256': '8bbe68b203df15a79e69df0b4b0f15deb87254b9a6b84ae82329288e15da6684'}, 'before': None}, 'hia/platform/worker_proc_public577_source_v1/source-transition.json': {'after': {'bytes': 5547, 'git_blob': '860e27e9229cc3b2cce6c11d9ee5c54883aac490', 'mode': 420, 'sha256': 'ed1366a8c761eaac1300d12601774a3a2c609278146123c429c44a9f4ed75a89'}, 'before': None}, 'hia/platform/worker_proc_public577_source_v1/source_history.py': {'after': {'bytes': 15592, 'git_blob': '26b857ceb57009b9b2ed819c18404768150ade4d', 'mode': 420, 'sha256': '4b31736a6f7b3c72a97e38f62fb23df8e39d124f470ec85e93f9dac8cc8b0e48'}, 'before': None}, 'hia/src/mempool/TYPED_CURRENT_V3.md': {'after': {'bytes': 7909, 'git_blob': '6830721acf19d36759a752c10b39ef56c7cb0297', 'mode': 420, 'sha256': '9b0ad8203e49eb17a56bb83e9c6083a8d2008860039e10cf6cc50b07924a7bd6'}, 'before': None}, 'hia/tests/mempool_current_source_epoch_v3.json': {'after': {'bytes': 25779, 'git_blob': '36671d03cab1fde37f29d4c8580f48cc78948fc3', 'mode': 420, 'sha256': '841c7b3605c75b69853dcee8c321aab27714745d49d5733b0f7fdd71e6e26a2f'}, 'before': None}, 'hia/tests/mempool_current_source_epoch_v3.py': {'after': {'bytes': 10196, 'git_blob': '64075eedb2b3e8d1036e21fa4358a25cdd3a855e', 'mode': 420, 'sha256': '428921c8c38968343923ee073155607ee1e42850194aca83e10d287c3c4e9791'}, 'before': None}, 'hia/tests/mempool_current_source_epoch_v3_controls.py': {'after': {'bytes': 12794, 'git_blob': 'b4eb55f43c9d18ef18ca45b4caa42cacbbefe972', 'mode': 420, 'sha256': 'a41da83dd4f55b33badf22bef5e80de88dc72bec9c6ca6c39c41d98ebd34ce34'}, 'before': None}, 'hia/tests/mempool_current_source_v3_cases.py': {'after': {'bytes': 12479, 'git_blob': 'c242df703eab1dd7371e84d516782e6dc05e7308', 'mode': 420, 'sha256': 'e602371982a9e54b348c00b0176b3d3d7ae56ff04e9c6a9282f11a9bb609a0ad'}, 'before': None}, 'hia/tests/mempool_typed_phases_current_route_v3_cases.py': {'after': {'bytes': 12690, 'git_blob': '21d958c59f88ce96d302621f19d7b96179368977', 'mode': 420, 'sha256': '8b68fabd05385756c2396cf67f374ce0a5c066e141de0baf773d0d73e84861ac'}, 'before': None}, 'hia/tests/mempool_typed_phases_current_scope_v3.py': {'after': {'bytes': 10343, 'git_blob': '1c81c8a169491587de8c90f7a2dc3f7a6061b370', 'mode': 420, 'sha256': '65211ba4f75a891ae92ee4f2a341213e5bcf9fe89fd57660f8d2dd6eb80d88ec'}, 'before': None}, 'hia/tests/mempool_typed_phases_current_scope_v3_cases.py': {'after': {'bytes': 6623, 'git_blob': '7b68157f0355a039295664db9773d2b9795402d1', 'mode': 420, 'sha256': '01fc0c6d140a480594b090d556812f1171dc9929b59a117af21210c46d725b2b'}, 'before': None}, 'hia/tests/mempool_typed_phases_current_v3_cases.py': {'after': {'bytes': 10742, 'git_blob': '363b8dcad386647357bc16954d6631a85a96e191', 'mode': 420, 'sha256': '17f9ea7c0a9d662fbf9a3653390cb9e9a5355101ab3e23111898e0e4a9aef9f7'}, 'before': None}, 'hia/tests/node_integrated_public577_source_scope_v1.py': {'after': {'bytes': 12980, 'git_blob': '40847375c1ad92e6ff6d46477c6015aab213561f', 'mode': 420, 'sha256': 'b50e8e68a4aea2d005061ba95d7a850c3e2ae39646dc8bb6e575fbfb72b84860'}, 'before': None}, 'hia/tests/worker_proc_arm_public577_source_scope_v1.py': {'after': {'bytes': 29090, 'git_blob': 'abacaaca7fdb7644c3b19f26f418906b3745032c', 'mode': 420, 'sha256': '655fd71b18d705b9362ead768ee8013d7a3f0cdd64802d796b3b57abb3e9ca3e'}, 'before': None}, 'hia/tests/worker_proc_public577_source_scope_v1.py': {'after': {'bytes': 8193, 'git_blob': '90f91555f9951a51a45b102a1c3de5e2edc13c13', 'mode': 420, 'sha256': '75dc535cee2f2d503c1fcfa0c92cb87826c63587d886fc39824a416cdc60c5e8'}, 'before': None}, 'hia/tools/component_partition.py': {'after': {'bytes': 41798, 'git_blob': '0f9c5937907d84a364b18a6404cc31db2a488f75', 'mode': 420, 'sha256': '8835a3d86fa63160af412565f2e2bcdc711e258f4d1506ed76bc8df1cc1900f5'}, 'before': {'bytes': 41354, 'git_blob': 'dd9a44318003a3e21357545c2590885972d9bede', 'mode': 420, 'sha256': '5c4a39cc602f9d457136181e10f1d9cefa73f68fe855709ec4dcca648447b549'}}, 'hia/tools/mempool_typed_phases_current_route_v3.py': {'after': {'bytes': 15447, 'git_blob': '622aa0416040facfe8aae6971094cd6cd2d4a16c', 'mode': 420, 'sha256': '95018f72795d372c0e60fcbe2fdb764dbc6e3ef7baa15255d565e020e0835103'}, 'before': None}, 'hia/tools/qualify.py': {'after': {'bytes': 64040, 'git_blob': 'c06dceea3242ff8b22bfdfea7c4967e50223897f', 'mode': 420, 'sha256': '765dcac4b8a9d19de9e81efc6e1f757cb615606194795dac155fa47c4645d920'}, 'before': {'bytes': 63886, 'git_blob': 'c86d2df2d47af265bf1d3568aa1ee5367fbb6fed', 'mode': 420, 'sha256': 'bfacf62bb37004186965ea42b52d8f0705b76ea9116f6633d794a30a28e7f910'}}, 'hia/tools/worker_node_public577_source_route_v1.py': {'after': {'bytes': 14786, 'git_blob': '51fe53a1c616194e723dabc800e131da90a81a1a', 'mode': 420, 'sha256': '44634639430aaf4e890564b922ce6ef4ade6c5cd2136cfd36e6843385897a39a'}, 'before': None}, 'trillionnium/crates/trnm-mempool/build.rs': {'after': {'bytes': 5194, 'git_blob': 'd2fa091ebced78ee3e3a6e5535c99ef3a76017d2', 'mode': 420, 'sha256': 'bdb6a3ba445139456502ab01761845996b876b1c682b0d322844d65c0f129640'}, 'before': {'bytes': 5130, 'git_blob': 'de7730264686cf49ae95b749f44992762e9b498e', 'mode': 420, 'sha256': '7f457b0ffd67867ab72eb95830b34af1233fc87f667ddc6e126a71e6429839a2'}}, 'trillionnium/crates/trnm-mempool/current_source_build_v3.rs': {'after': {'bytes': 35913, 'git_blob': '59f0c7d493453af6caee29bc462b73f4b4968305', 'mode': 420, 'sha256': 'b04ec09aaaa64f37b01d4aa7a6eaeba4a8542d780112353938b6ef0feaa765f0'}, 'before': None}, 'trillionnium/crates/trnm-mempool/current_source_route_v3.rs': {'after': {'bytes': 792, 'git_blob': 'e55113222993ca3c91f3bc728d0fcacb246f13b1', 'mode': 420, 'sha256': '1fb74949c1aa035192ac03957e4acda35b3db8827227c1f069038a233f07918b'}, 'before': None}, 'trillionnium/crates/trnm-mempool/durable_build.rs': {'after': {'bytes': 11069, 'git_blob': 'd90134c6aa8503be4d4142e5c2ea1b496008f0d6', 'mode': 420, 'sha256': 'a6c0d0c84da514249d3f539d83b46e8ab306d1f685ebc71ccc3f1782381fb1d3'}, 'before': {'bytes': 11066, 'git_blob': '2668d114461d6befbae3f7acffe85e1ec8ab94a8', 'mode': 420, 'sha256': 'c3da241fd7bced110690bd9277652182758d83325d5f719ddc2ae15a1193a69c'}}, 'trillionnium/crates/trnm-mempool/native/current_source_v3_publish.py': {'after': {'bytes': 11402, 'git_blob': 'c992607c1e1f5fbb54c282d4ddb663ea16cfbf5f', 'mode': 420, 'sha256': '90f43e15c40f7043caf9d7851052f1490605e5cb129bb413a22aa3447ce97524'}, 'before': None}, 'trillionnium/crates/trnm-mempool/typed_metadata_build.rs': {'after': {'bytes': 7640, 'git_blob': '745d902bb81fdfdea6de20b87cc3db9308f60032', 'mode': 420, 'sha256': '9f8e3ee9fe3df1a2735fd185950b3492e6af83a0dd497d33da953bef01192be6'}, 'before': {'bytes': 7637, 'git_blob': '1ffb55de40a92316aaddf96f7e65c7e0dddb09f4', 'mode': 420, 'sha256': '5c92044d5a969ff851de12ed617f5ead573438abc12c1eabdc7fa702add46e3c'}}}, 'finite_operation_count': 9, 'full_existing_source_inverse_verified': True, 'hook_operations': {'hia/tools/component_partition.py': [{'count': 1, 'new': '         "Noncanonical component test identity")\n    from hia.tools.mempool_typed_phases_current_route_v3 import historical_partition_identity as m05_v3_identity\n    prior = m05_v3_identity(identifier)\n    if prior is not None:\n        return group_for(prior, plan)\n', 'old': '         "Noncanonical component test identity")\n'}, {'count': 1, 'new': '    from hia.tools.worker_node_public577_source_route_v1 import historical_partition_identity as worker_node_identity\n    prior = worker_node_identity(identifier)\n    if prior is not None:\n        return group_for(prior, plan)\n    from hia.tools.node_history_binding_current_route_v2 import historical_partition_identity\n', 'old': '    from hia.tools.node_history_binding_current_route_v2 import historical_partition_identity\n'}], 'hia/tools/qualify.py': [{'count': 1, 'new': 'from hia.tools.mempool_typed_phases_current_route_v3 import route as route_typed_mempool', 'old': 'from hia.tools.mempool_typed_phases_current_route_v2 import route as route_typed_mempool'}, {'count': 1, 'new': '    from hia.tools.worker_node_public577_source_route_v1 import route as route_worker_node_public577\n    suite = route_worker_node_public577(suite, ROOT)\n    return suite\n\n\ndef main():', 'old': '    return suite\n\n\ndef main():'}], 'trillionnium/crates/trnm-mempool/build.rs': [{'count': 1, 'new': 'mod current_source_build;\nmod current_source_build_v3;\nmod current_source_route_v3;\n', 'old': 'mod current_source_build;\n'}, {'count': 1, 'new': '    current_source_route_v3::profile();', 'old': '    current_source_build::profile();'}, {'count': 1, 'new': 'crate::current_source_route_v3::select("qos")', 'old': 'crate::current_source_build::select("qos")'}], 'trillionnium/crates/trnm-mempool/durable_build.rs': [{'count': 1, 'new': 'crate::current_source_route_v3::select("durable")', 'old': 'crate::current_source_build::select("durable")'}], 'trillionnium/crates/trnm-mempool/typed_metadata_build.rs': [{'count': 1, 'new': 'crate::current_source_route_v3::select("typed")', 'old': 'crate::current_source_build::select("typed")'}]}, 'new_parent_directories': ['hia/platform/node_integrated_public577_source_v1', 'hia/platform/registry_observed_outcome_epoch_v1', 'hia/platform/worker_proc_arm_public577_source_v1', 'hia/platform/worker_proc_public577_source_v1'], 'new_paths': ['hia/platform/node_integrated_public577_source_v1/__init__.py', 'hia/platform/node_integrated_public577_source_v1/publish.py', 'hia/platform/registry_observed_outcome_epoch_v1/CONTRACT.md', 'hia/platform/registry_observed_outcome_epoch_v1/source-epoch.json', 'hia/platform/registry_observed_outcome_epoch_v1/source_epoch.py', 'hia/platform/registry_observed_outcome_epoch_v1/source_epoch_controls.py', 'hia/platform/worker_proc_arm_public577_source_v1/__init__.py', 'hia/platform/worker_proc_arm_public577_source_v1/publish.py', 'hia/platform/worker_proc_public577_source_v1/__init__.py', 'hia/platform/worker_proc_public577_source_v1/publish.py', 'hia/platform/worker_proc_public577_source_v1/registry_view.py', 'hia/platform/worker_proc_public577_source_v1/source-transition.json', 'hia/platform/worker_proc_public577_source_v1/source_history.py', 'hia/src/mempool/TYPED_CURRENT_V3.md', 'hia/tests/mempool_current_source_epoch_v3.json', 'hia/tests/mempool_current_source_epoch_v3.py', 'hia/tests/mempool_current_source_epoch_v3_controls.py', 'hia/tests/mempool_current_source_v3_cases.py', 'hia/tests/mempool_typed_phases_current_route_v3_cases.py', 'hia/tests/mempool_typed_phases_current_scope_v3.py', 'hia/tests/mempool_typed_phases_current_scope_v3_cases.py', 'hia/tests/mempool_typed_phases_current_v3_cases.py', 'hia/tests/node_integrated_public577_source_scope_v1.py', 'hia/tests/worker_proc_arm_public577_source_scope_v1.py', 'hia/tests/worker_proc_public577_source_scope_v1.py', 'hia/tools/mempool_typed_phases_current_route_v3.py', 'hia/tools/worker_node_public577_source_route_v1.py', 'trillionnium/crates/trnm-mempool/current_source_build_v3.rs', 'trillionnium/crates/trnm-mempool/current_source_route_v3.rs', 'trillionnium/crates/trnm-mempool/native/current_source_v3_publish.py'], 'original_m05_manifest': {'bytes': 5538, 'sha256': 'ff601c2e091cb431c3cb6761c77af665eea87f94e5db1571713c14f10f3a41e1'}, 'original_public577_installer': {'bytes': 49547, 'sha256': '4a023fd8c3b87a9f807e8c5871fef7e55b2c8e07775fdf6f367b4a0545d6c354'}, 'qualification_claimed': False, 'schema': 'trnm.m05-public577-registry.combined-source-candidate.v1', 'source_count_origin': 'The actual installed predecessor and after maps are required; no predicted final count is evidence.', 'source_path_count': 35, 'status': 'CANDIDATE_NOT_INSTALLED'}
X64_OUTPUTS = ('trillionnium/crates/trnm-worker-agent/native/worker_collector_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_collector_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_collector_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_group_signal_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_group_signal_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_group_signal_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_pidfd_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_pidfd_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_pidfd_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_waitid_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_waitid_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_waitid_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ingress_flush_update_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ingress_flush_update_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ingress_flush_update_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_append_line_break_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_append_line_break_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_append_line_break_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_blank_record_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_blank_record_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_blank_record_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_byte_extent_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_byte_extent_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_byte_extent_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_record_capacity_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_record_capacity_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_record_capacity_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/log_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/log_append_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/log_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/shell_program_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/shell_program_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/shell_program_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_clock_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_clock_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_clock_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_decisions_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_decisions_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_decisions_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_v1/shell_leaf_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_v1/shell_leaf_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_v1/shell_leaf_manifest.json')
ARM_OUTPUTS = ('trillionnium/crates/trnm-worker-agent/native/worker_process_aarch64_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_process_aarch64_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_process_aarch64_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_aarch64_v1/shell_leaf_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_aarch64_v1/shell_leaf_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_aarch64_v1/shell_leaf_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_direct.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_clock_aarch64_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_clock_aarch64_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_clock_aarch64_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_aarch64_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_aarch64_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_aarch64_manifest.json')
NODE_OUTPUTS = ('trillionnium/crates/trnm-sqlite-io-boundary/native/node_db_metadata_statx_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_db_metadata_statx_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_db_metadata_statx_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_existing_owner_lock_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_existing_owner_lock_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_existing_owner_lock_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_owner_metadata_statx_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_owner_metadata_statx_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_owner_metadata_statx_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_path_primitives_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_path_primitives_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_path_primitives_selfhost.manifest.json')
NODE_GROUPS = (('initialization', 'node_directory_names29_v1', 'node_init_io', 'node_init_elf'), ('directory', 'node_directory_sync_v1', 'node_directory_sync', 'directory_archive'), ('database', 'node_db_metadata_statx_v1', 'node_db_metadata_statx', 'db_metadata_archive'), ('owner', 'node_owner_metadata_statx_v1', 'node_owner_metadata_statx', 'owner_metadata_archive'), ('path', 'node_path_primitives_v1', 'node_path_primitives', 'path_primitives_archive'), ('existing', 'node_existing_owner_lock_v1', 'node_existing_owner_lock', 'existing_owner_archive'))
SUBREAPER_OUTPUTS = ('trillionnium/crates/trnm-worker-agent/native/worker_subreaper_selfhost.manifest', 'trillionnium/crates/trnm-worker-agent/native/worker_subreaper_selfhost.hex')
PIDFD_OUTPUTS = ('trillionnium/crates/trnm-worker-agent/native/worker_pidfd_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_pidfd_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_pidfd_binding.rs')
M05_OUTPUTS = tuple("trillionnium/crates/trnm-mempool/native/" + name
                   for name in ("current_source_v3_delta.manifest", "current_source_v3.manifest"))
ORACLE_COUNTS = {"id": 31, "policy": 23, "snapshot_guards": 32, "deviation": 37, "observed_outcome": 51}
ORACLE_OUTPUTS = tuple("trillionnium/crates/trnm-oracle/native/oracle_" + family + "_selfhost." + suffix
                      for family in ORACLE_COUNTS for suffix in ("manifest", "hex"))
MODULE_PINS = {'hia/platform/node_integrated_public577_source_v1/__init__.py': {'bytes': 81, 'sha256': 'fe6ac71bb11042387c63d5e0f983ce86ee02d41edf686ce51ac2183d83d1f21a'}, 'hia/platform/node_integrated_public577_source_v1/publish.py': {'bytes': 18632, 'sha256': '5254220d1d2be3c640655344a3b7edfea5e0680ed5052be413717d30debc4fc2'}, 'hia/platform/registry_observed_outcome_epoch_v1/source_epoch.py': {'bytes': 21775, 'sha256': '0d8d4c3f2930bfbb926ed7f9621b7147ec7860f3963232d738d389511cd0e2fb'}, 'hia/platform/registry_observed_outcome_epoch_v1/source_epoch_controls.py': {'bytes': 12433, 'sha256': '82bb9aba1efe22891ae3a576e950d13999ba55498b08f6c56db5c9c3444c06e4'}, 'hia/platform/worker_proc_arm_public577_source_v1/__init__.py': {'bytes': 79, 'sha256': '7fa81cca5c68253a073bf4c17f9bf64b761af74f7680e80099f0b56dd6d3fc27'}, 'hia/platform/worker_proc_arm_public577_source_v1/publish.py': {'bytes': 87939, 'sha256': '30d8954763b71d4de81001488468761921558db21709575f5783b9b6487b7351'}, 'hia/platform/worker_proc_public577_source_v1/__init__.py': {'bytes': 86, 'sha256': '2912fa4c8c2f8aaf4ef29419e92f74564ab53b49da74198c6eb39bb65896ba60'}, 'hia/platform/worker_proc_public577_source_v1/publish.py': {'bytes': 32168, 'sha256': 'a19ebd3e07f8bda0ef0bfdf1096d7653fc4ca6e2a2eb5d4cd5b63996e44c9ba4'}, 'hia/platform/worker_proc_public577_source_v1/registry_view.py': {'bytes': 33248, 'sha256': '8bbe68b203df15a79e69df0b4b0f15deb87254b9a6b84ae82329288e15da6684'}, 'hia/platform/worker_proc_public577_source_v1/source_history.py': {'bytes': 15592, 'sha256': '4b31736a6f7b3c72a97e38f62fb23df8e39d124f470ec85e93f9dac8cc8b0e48'}, 'hia/tests/mempool_current_source_epoch_v3.py': {'bytes': 10196, 'sha256': '428921c8c38968343923ee073155607ee1e42850194aca83e10d287c3c4e9791'}, 'hia/tests/mempool_current_source_epoch_v3_controls.py': {'bytes': 12794, 'sha256': 'a41da83dd4f55b33badf22bef5e80de88dc72bec9c6ca6c39c41d98ebd34ce34'}, 'hia/tests/mempool_current_source_v3_cases.py': {'bytes': 12479, 'sha256': 'e602371982a9e54b348c00b0176b3d3d7ae56ff04e9c6a9282f11a9bb609a0ad'}, 'hia/tests/mempool_typed_phases_current_route_v3_cases.py': {'bytes': 12690, 'sha256': '8b68fabd05385756c2396cf67f374ce0a5c066e141de0baf773d0d73e84861ac'}, 'hia/tests/mempool_typed_phases_current_scope_v3.py': {'bytes': 10343, 'sha256': '65211ba4f75a891ae92ee4f2a341213e5bcf9fe89fd57660f8d2dd6eb80d88ec'}, 'hia/tests/mempool_typed_phases_current_scope_v3_cases.py': {'bytes': 6623, 'sha256': '01fc0c6d140a480594b090d556812f1171dc9929b59a117af21210c46d725b2b'}, 'hia/tests/mempool_typed_phases_current_v3_cases.py': {'bytes': 10742, 'sha256': '17f9ea7c0a9d662fbf9a3653390cb9e9a5355101ab3e23111898e0e4a9aef9f7'}, 'hia/tests/node_integrated_public577_source_scope_v1.py': {'bytes': 12980, 'sha256': 'b50e8e68a4aea2d005061ba95d7a850c3e2ae39646dc8bb6e575fbfb72b84860'}, 'hia/tests/worker_proc_arm_public577_source_scope_v1.py': {'bytes': 29090, 'sha256': '655fd71b18d705b9362ead768ee8013d7a3f0cdd64802d796b3b57abb3e9ca3e'}, 'hia/tests/worker_proc_public577_source_scope_v1.py': {'bytes': 8193, 'sha256': '75dc535cee2f2d503c1fcfa0c92cb87826c63587d886fc39824a416cdc60c5e8'}, 'hia/tools/component_partition.py': {'bytes': 41798, 'sha256': '8835a3d86fa63160af412565f2e2bcdc711e258f4d1506ed76bc8df1cc1900f5'}, 'hia/tools/mempool_typed_phases_current_route_v3.py': {'bytes': 15447, 'sha256': '95018f72795d372c0e60fcbe2fdb764dbc6e3ef7baa15255d565e020e0835103'}, 'hia/tools/qualify.py': {'bytes': 64040, 'sha256': '765dcac4b8a9d19de9e81efc6e1f757cb615606194795dac155fa47c4645d920'}, 'hia/tools/worker_node_public577_source_route_v1.py': {'bytes': 14786, 'sha256': '44634639430aaf4e890564b922ce6ef4ade6c5cd2136cfd36e6843385897a39a'}, 'trillionnium/crates/trnm-mempool/native/current_source_v3_publish.py': {'bytes': 11402, 'sha256': '90f43e15c40f7043caf9d7851052f1490605e5cb129bb413a22aa3447ce97524'}, 'hia/platform/worker_proc_identity_consumer_v1/publish.py': {'bytes': 15006, 'sha256': '20711ed70413a11d22cc09bc51690fd60ef886eee481c2ff34828ffa3d8ed60c'}, 'hia/platform/worker_proc_children_consumer_v1/publish.py': {'bytes': 17099, 'sha256': '558e394c6fee0e5233d88bb709ff50f93596d512744faf20023c4899f2fcea33'}, 'hia/platform/worker_proc_children_consumer_v1/coexist.py': {'bytes': 23175, 'sha256': 'a5c31f36e2ecd07c15d550e321e8431d23384cec57bfc84a6a586a9b51317c96'}, 'hia/platform/worker_subreaper_current_v3/publish.py': {'bytes': 6344, 'sha256': '74e18fb34dc16cdb646f1897ed8ee3d66baa7eb4a6858d30573956ddf0963b41'}, 'hia/platform/worker_subreaper_current_v3/source_contract.py': {'bytes': 11685, 'sha256': 'c8157244072eaee3b9c9512c9e8628adbd11db52cccb8d0222fa212bda6681d4'}}
SCOPE = dict(retained.SCOPE)
STATIC_FILES = STATIC_PACKET["files"]
STATIC_EXISTING = frozenset(STATIC_PACKET["existing_paths"])
STATIC_ADDITIONS = frozenset(STATIC_PACKET["new_paths"])

# The current-M05 four-source owner is separate from combined35.
CURRENT_NODE_M05_FILES = {'hia/platform/node_integrated_current_m05_v1/README.md': {'bytes': 911,
                                                           'git_blob': 'a792a00addfca673de56e31cfc01f36cbfb9dc97',
                                                           'mode': 420,
                                                           'sha256': '9873d276767ce90de09e7e4b84f96d476101138afc006605872bc19f7247553a'},
 'hia/platform/node_integrated_current_m05_v1/__init__.py': {'bytes': 66,
                                                             'git_blob': '131802fe3a2f4f1779cbe0b2b88e7c3ed8590e3f',
                                                             'mode': 420,
                                                             'sha256': '3dd6a228b31cf51fb18c5fe0ec7fdab13696b56c665e4d6287d45b836dae64b9'},
 'hia/platform/node_integrated_current_m05_v1/publish.py': {'bytes': 22562,
                                                            'git_blob': 'be9ae8432d1f7969e6af71fbe4ffabb6233feded',
                                                            'mode': 420,
                                                            'sha256': 'baddc857566b732e1a435a8ec5be4e6b34532294773c9a85d345e6ac60f15080'},
 'hia/tests/node_integrated_current_m05_source_scope_v1.py': {'bytes': 15730,
                                                              'git_blob': 'a30cf25c546cc543a143be4a54b7c7f4333f29d6',
                                                              'mode': 420,
                                                              'sha256': '8c07054d08ac5214bab3886a116d25dc7ecf0d61f003ea805640e7572621a696'}}


def exact_pin(value, *, git=False):
    keys = {"bytes", "sha256", "git_blob"} if git else {"bytes", "sha256"}
    need(type(value) is dict and set(value) == keys
         and type(value["bytes"]) is int and value["bytes"] >= 0
         and type(value["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", value["sha256"]),
         "complete byte identity shape differs")
    if git:
        need(type(value["git_blob"]) is str and re.fullmatch("[0-9a-f]{40}", value["git_blob"]),
             "complete Git blob identity differs")
    return value


def pin2(value):
    need(type(value) is dict, "original source/output row is not a mapping")
    return exact_pin({key: value[key] for key in ("bytes", "sha256")})


def static_inverse(name, raw):
    need(name in STATIC_EXISTING and source_identity(raw)
         == {key: STATIC_FILES[name]["after"][key] for key in ("bytes", "sha256", "git_blob")},
         "complete installed finite-source afterimage differs: " + name)
    result = raw
    operations = STATIC_PACKET["hook_operations"][name]
    for op in reversed(operations):
        old, new = op["old"].encode(), op["new"].encode()
        need(result.count(new) == op["count"], "ambiguous finite source inverse: " + name)
        result = result.replace(new, old)
    need(source_identity(result) == {key: STATIC_FILES[name]["before"][key]
                                    for key in ("bytes", "sha256", "git_blob")},
         "complete finite-source preimage differs: " + name)
    restored = result
    for op in operations:
        old, new = op["old"].encode(), op["new"].encode()
        need(restored.count(old) == op["count"], "ambiguous finite source forward: " + name)
        restored = restored.replace(old, new)
    need(restored == raw, "complete finite source round trip differs: " + name)
    return result


def verify_current_node_m05(root):
    """Require all four separately owned current-M05 Node sources."""
    need(len(CURRENT_NODE_M05_FILES) == 4
         and not set(CURRENT_NODE_M05_FILES).intersection(STATIC_FILES),
         "current-M05 source owner must remain separate from combined35")
    observations = {}
    for name, expected in CURRENT_NODE_M05_FILES.items():
        raw, state = read(Path(root) / name)
        need(source_identity(raw) == {key: expected[key] for key in ("bytes", "sha256", "git_blob")}
             and stat.S_IMODE(state["physical"][2]) == expected["mode"] == 0o644,
             "exact current-M05 Node source differs: " + name)
        observations[name] = state
    return observations


def verify_static(root):
    observations = {}
    for name, row in STATIC_FILES.items():
        raw, state = read(Path(root) / name)
        need(source_identity(raw) == {key: row["after"][key] for key in ("bytes", "sha256", "git_blob")}
             and stat.S_IMODE(state["physical"][2]) == row["after"]["mode"] == 0o644,
             "exact combined static source differs: " + name)
        if row["before"] is not None:
            static_inverse(name, raw)
        observations[name] = state
    need(len(STATIC_FILES) == 35 and len(STATIC_EXISTING) == 5 and len(STATIC_ADDITIONS) == 30
         and sum(len(rows) for rows in STATIC_PACKET["hook_operations"].values()) == 9,
         "reviewed combined source domain differs")
    verify_current_node_m05(root)
    return observations


def imported(root, name):
    root = Path(root)
    path = name.replace(".", "/") + ".py"
    before = read(root / path)
    if path in CURRENT_NODE_M05_FILES:
        need(identity(before[0]) == pin2(CURRENT_NODE_M05_FILES[path]),
             "current-M05 reader differs: " + path)
    if path in MODULE_PINS:
        need(identity(before[0]) == MODULE_PINS[path], "original native reader differs: " + path)
    module = importlib.import_module(name)
    need(Path(module.__file__).resolve(strict=True) == root / path,
         "reader module belongs to another checkout: " + name)
    need(read(root / path) == before, "native reader import interval changed: " + name)
    return module


def modules(root):
    need(__debug__ and not os.environ.get("PYTHONOPTIMIZE"), "optimized source admission is unsupported")
    verify_current_node_m05(root)
    names = {
        "identity": "hia.platform.worker_proc_identity_consumer_v1.publish",
        "children": "hia.platform.worker_proc_children_consumer_v1.publish",
        "pidfd": "hia.platform.worker_proc_children_consumer_v1.coexist",
        "x64": "hia.platform.worker_proc_public577_source_v1.publish",
        "arm": "hia.platform.worker_proc_arm_public577_source_v1.publish",
        "node": "hia.platform.node_integrated_current_m05_v1.publish",
        "m05": "hia.tests.mempool_typed_phases_current_scope_v3",
        "worker": "hia.platform.worker_subreaper_current_v3.source_contract",
        "subreaper": "hia.platform.worker_subreaper_current_v3.publish",
    }
    names.update({"oracle_" + family: "hia.platform.oracle_" + family + "_consumer_v1.publish"
                  for family in ORACLE_COUNTS})
    return {key: imported(root, name) for key, name in names.items()}


def output_rosters(modules):
    ordinary = {}
    for key in ("identity", "children"):
        producer = modules[key]
        need(type(producer.NATIVE) is str and len(producer.OUTPUTS) == 2,
             "complete original ordinary publisher roster differs")
        ordinary[key] = tuple(sorted(retained.relative(producer.NATIVE + name)
                                     for name in producer.OUTPUTS))
    need(tuple(sorted(modules["arm"].OUTPUTS)) == ARM_OUTPUTS
         and tuple(sorted(modules["node"].NODE_OUTPUTS)) == NODE_OUTPUTS
         and tuple(modules["node"].prior.GROUPS) == NODE_GROUPS
         and tuple(modules["subreaper"].OUTPUTS) == SUBREAPER_OUTPUTS,
         "original ARM/Node/Subreaper output declaration differs")
    result = {**ordinary, "x64": X64_OUTPUTS, "arm": ARM_OUTPUTS, "node": NODE_OUTPUTS,
              "subreaper": SUBREAPER_OUTPUTS, "m05": M05_OUTPUTS,
              **{"oracle_" + family: tuple(name for name in ORACLE_OUTPUTS
                                          if "/oracle_" + family + "_selfhost." in name)
                 for family in ORACLE_COUNTS}}
    seen = set()
    for key, names in result.items():
        need(names and len(names) == len(set(names)) and not seen.intersection(names),
             "duplicate or overlapping primary publication family: " + key)
        for name in names:
            retained.relative(name)
        seen.update(names)
    need(len(seen) == 122 and len(X64_OUTPUTS) == 56 and len(ARM_OUTPUTS) == 30
         and len(NODE_OUTPUTS) == 18 and set(PIDFD_OUTPUTS) <= set(X64_OUTPUTS),
         "complete explicit production output union differs")
    result["pidfd"] = PIDFD_OUTPUTS
    return {key: tuple(sorted(names)) for key, names in sorted(result.items())}


def reader_paths(families):
    need(type(families) is dict and families, "complete reader families required")
    result = set()
    for family in families.values():
        need(type(family) is dict and set(family) == {"sources", "source_modes", "outputs", "output_modes"},
             "stable native family shape differs")
        for role in ("sources", "outputs"):
            need(type(family[role]) is dict and family[role], "empty original reader domain")
            modes = family["source_modes" if role == "sources" else "output_modes"]
            need(set(modes) == set(family[role]), "full native mode domain differs")
            for name, row in family[role].items():
                retained.relative(name); exact_pin(row, git=True)
                need(type(modes[name]) is int and modes[name] in (0o644, 0o755),
                     "native source full mode differs")
                if role == "outputs":
                    need(modes[name] == 0o644, "original output full mode differs")
                result.add(name)
    return result


def stable_readers(root, observations, captured):
    result = {}
    for label, value in observations.items():
        maps, modes = {}, {}
        for role in ("sources", "outputs"):
            need(type(value.get(role)) is dict and value[role], "original complete reader map missing: " + label)
            maps[role], modes[role] = {}, {}
            for name, row in value[role].items():
                retained.relative(name)
                need(name in captured, "original reader source escaped current capture: " + name)
                observed = captured[name]
                need(pin2(row) == pin2(observed["identity"]), "original reader complete bytes differ: " + name)
                mode = stat.S_IMODE(observed["physical"][2])
                declared_modes = value.get("source_modes" if role == "sources" else "output_modes")
                if declared_modes is not None:
                    need(declared_modes[name] == mode, "original reader complete mode differs: " + name)
                if "mode" in row:
                    need(row["mode"] == mode, "original reader per-file full mode differs: " + name)
                if role == "outputs":
                    need(mode == 0o644, "native output mode differs")
                maps[role][name] = observed["identity"]
                modes[role][name] = mode
        result[label] = {"sources": maps["sources"], "source_modes": modes["sources"],
                         "outputs": maps["outputs"], "output_modes": modes["outputs"]}
    reader_paths(result)
    return result


def verify_reader_domains(families, rosters, public_doc):
    need(set(families) == set(rosters), "complete native family roster differs")
    for key in families:
        need(set(families[key]["outputs"]) == set(rosters[key]),
             "complete original native output set differs: " + key)
    need(len(families["identity"]["sources"]) == 31 and len(families["children"]["sources"]) == 32,
         "complete ordinary 31/32 source rosters differ")
    need(len(families["pidfd"]["sources"]) == 16 and len(families["m05"]["sources"]) == 115,
         "complete pidfd16 or M05 115-source publication differs")
    need(len(families["subreaper"]["sources"]) == 117
         and set(families["subreaper"]["sources"])
             == set(public_doc["native_input_roster"]["worker_subreaper_current_v2"]) | set(retained.WORKER_ADDITIONS),
         "all original 102 and exact fifteen current Worker sources required")
    for family, count in ORACLE_COUNTS.items():
        need(len(families["oracle_" + family]["sources"]) == count,
             "original Oracle complete source count differs: " + family)
    need(set(families["pidfd"]["outputs"]) == set(PIDFD_OUTPUTS),
         "exact three shared pidfd artifacts required")
    for name in PIDFD_OUTPUTS:
        need(families["pidfd"]["outputs"][name] == families["x64"]["outputs"][name]
             and families["pidfd"]["output_modes"][name] == families["x64"]["output_modes"][name],
             "pidfd and x64 original readers disagree on shared complete product: " + name)
    return True


def base_maps(public_doc, oracle_doc):
    maps = copy.deepcopy(public_doc["source_maps"]["current"])
    modes = copy.deepcopy(public_doc["source_modes"]["current"])
    for name, row in oracle_doc["oracle_existing_changes"].items():
        if name == retained.REGISTRY:
            continue
        for field in row["fields"]:
            need(name in maps[field], "original Oracle source field missing")
            maps[field][name] = copy.deepcopy(row["after"])
        modes[name] = 0o644
    maps["oracle_observed_additions"] = copy.deepcopy(oracle_doc["oracle_additions"])
    modes.update({name: 0o644 for name in oracle_doc["oracle_additions"]})
    need(len(retained.flatten(maps)) == 857, "complete 841 plus sixteen source base differs")
    return maps, modes


def projection(public_doc, oracle_doc, actual, actual_modes, expected, explicit):
    maps, modes = base_maps(public_doc, oracle_doc)
    before = retained.flatten(maps)
    old_allowed = {retained.REGISTRY, *retained.BUILDERS, retained.WORKER_ROUTE,
                   *retained.ORACLE_MANIFESTS, *retained.NATIVE_REBINDINGS}
    overrides = {}
    for name in sorted(old_allowed):
        need(name in before and name in actual, "retained finite override input missing")
        after = (dict((k, STATIC_FILES[name]["before"][k]) for k in ("bytes", "sha256", "git_blob"))
                 if name == retained.WORKER_ROUTE else actual[name])
        if after == before[name]:
            continue
        kind = ("registry" if name == retained.REGISTRY else "worker_route"
                if name == retained.WORKER_ROUTE else "builder_migration_pin"
                if name in retained.BUILDERS else "oracle_publication"
                if name in retained.ORACLE_MANIFESTS else "mempool_publication"
                if "trnm-mempool/" in name else "worker_pidfd_publication"
                if "/worker_pidfd_" in name else "subreaper_publication")
        overrides[name] = {"kind": kind, "before": before[name], "after": after}
        for field in maps:
            if name in maps[field]:
                maps[field][name] = after
        need(actual_modes[name] == 0o644, "retained override full mode differs")
        modes[name] = 0o644
    additions = {name: actual[name] for name in sorted(retained.WORKER_ADDITIONS)}
    need(all(actual_modes[name] == 0o644 for name in additions),
         "original Worker successor source mode differs")
    maps["worker_subreaper_current_additions"] = additions
    modes.update({name: 0o644 for name in additions})
    result = {
        "schema": "trnm.oracle-public-v65-source-relation.v1",
        "public_head": retained.PUBLIC_HEAD, "public_tree": retained.PUBLIC_TREE,
        "oracle_head": retained.ORACLE_HEAD,
        "scope": dict(retained.SCOPE), "current_source_maps": maps, "current_source_modes": modes,
        "source_counts": {key: len(value) for key, value in maps.items()},
        "production_source_count": len(retained.flatten(maps)), "overrides": overrides,
        "native_successor": {"module": retained.WORKER_MODULE, "new_sources": additions,
                             "roster": sorted(set(public_doc["native_input_roster"]["worker_subreaper_current_v2"]) | set(additions)),
                             "outputs": public_doc["native_input_roster"]["worker_subreaper_publications"]},
        "current_graph_identities": {key: identity(canonical(value)) for key, value in expected.items()},
        "explicit_graph_identities": {key: identity(canonical(value)) for key, value in explicit.items()},
    }
    retained.validate_source_maps(result, public_doc, oracle_doc)
    retained.validate_expected_graph_identities(result, expected, explicit)
    return result


def final_domain(projection_doc, families, rosters):
    projected = retained.flatten(projection_doc["current_source_maps"])
    names = set(projected) | set(STATIC_FILES) | set(CURRENT_NODE_M05_FILES)
    names |= reader_paths({name: families[name] for name in ("m05", "subreaper")})
    names |= set().union(*(set(paths) for paths in rosters.values()))
    return names


def make_current_maps(projection_doc, actual, modes, families, rosters):
    names = final_domain(projection_doc, families, rosters)
    need(names <= set(actual) and names <= set(modes), "complete final source map is missing inputs")
    maps = copy.deepcopy(projection_doc["current_source_maps"])
    for field in maps:
        maps[field] = {name: actual[name] for name in maps[field]}
    projected = retained.flatten(maps)
    maps["complete_final_additions"] = {name: actual[name] for name in sorted(names - set(projected))}
    return maps, {name: modes[name] for name in sorted(names)}


def validate_current(doc, public_doc, oracle_doc):
    projection_doc = doc["retained_projection"]
    maps, modes = retained.validate_source_maps(projection_doc, public_doc, oracle_doc)
    expected = retained.flatten(maps)
    families, rosters = doc["native_readers"], doc["native_output_rosters"]
    reader_paths(families)
    need(all(type(rows) is list and rows == sorted(set(rows)) for rows in rosters.values()),
         "explicit complete output rosters must be canonical")
    need(set(rosters) == {"identity", "children", "pidfd", "x64", "arm", "node", "m05", "subreaper",
                         *("oracle_" + family for family in ORACLE_COUNTS)},
         "complete original publisher family set differs")
    fixed = {"x64": X64_OUTPUTS, "arm": ARM_OUTPUTS, "node": NODE_OUTPUTS,
             "m05": M05_OUTPUTS, "subreaper": SUBREAPER_OUTPUTS, "pidfd": PIDFD_OUTPUTS,
             "identity": tuple("trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost." + suffix
                               for suffix in ("hex", "manifest")),
             "children": tuple("trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost." + suffix
                               for suffix in ("hex", "manifest")),
             **{"oracle_" + family: tuple("trillionnium/crates/trnm-oracle/native/oracle_" + family + "_selfhost." + suffix
                                         for suffix in ("hex", "manifest"))
                for family in ORACLE_COUNTS}}
    need(rosters == {key: sorted(value) for key, value in sorted(fixed.items())},
         "whole declared original native product roster differs")
    primary = set().union(*(set(paths) for key, paths in rosters.items() if key != "pidfd"))
    need(len(primary) == 122 and set(rosters["pidfd"]) <= set(rosters["x64"]),
         "complete 122 products and shared pidfd relation differ")
    verify_reader_domains(families, rosters, public_doc)
    current = retained.flatten(doc["current_source_maps"])
    current_modes = doc["current_source_modes"]
    need(set(current) == final_domain(projection_doc, families, rosters)
         and set(current_modes) == set(current)
         and doc["source_counts"] == {key: len(value) for key, value in doc["current_source_maps"].items()}
         and doc["production_source_count"] == len(current),
         "complete final union, count or full-mode domain differs")
    need(doc["static_epoch"] == {"schema": STATIC_PACKET["schema"],
                                  "manifest": {'bytes': 17777, 'sha256': '66a089e5f59e4a879647e06dbfd0bf0f5098d56e0e40e7038ee286f799102bb8'},
                                  "complete_finite_operations": 9, "static_sources": 35,
                                  "new_static_sources": 30,
                                  "retained_projection_is_current_native_source": False},
         "explicit actual static epoch is not the reviewed finite source layer")
    actual_changes = {}
    for name in expected:
        now = current[name]
        if now != expected[name] or current_modes[name] != modes[name]:
            need(name in STATIC_EXISTING or name in primary,
                 "unreviewed current leaf differs from retained projection: " + name)
            need(current_modes[name] == modes[name] == 0o644,
                 "current source projection changes a full mode")
            actual_changes[name] = {"before": expected[name], "after": now,
                                   "kind": "finite_static_inverse" if name in STATIC_EXISTING else "original_native_publication"}
    need(doc["current_changes_from_projection"] == actual_changes,
         "exact complete projection difference table differs")
    for name, row in STATIC_FILES.items():
        need(current[name] == {key: row["after"][key] for key in ("bytes", "sha256", "git_blob")}
             and current_modes[name] == row["after"]["mode"] == 0o644,
             "complete fixed static source differs: " + name)
    need(set(CURRENT_NODE_M05_FILES) <= set(families["node"]["sources"]),
         "complete current Node reader omitted one of its four explicit source owners")
    for name, row in CURRENT_NODE_M05_FILES.items():
        need(current[name] == {key: row[key] for key in ("bytes", "sha256", "git_blob")}
             and current_modes[name] == row["mode"] == 0o644,
             "current-M05 source identity or full mode differs: " + name)
    for key, rows in maps.items():
        need(set(doc["current_source_maps"][key]) == set(rows),
             "an original source category changed its complete path domain")
    for label, family in families.items():
        for role in ("sources", "outputs"):
            for name, row in family[role].items():
                if name in current:
                    need(current[name] == row
                         and current_modes[name] == family["source_modes" if role == "sources" else "output_modes"][name],
                         "complete actual native source identity differs: " + label + ":" + name)
    paths = reader_paths(families)
    need(doc["reader_source_paths"] == sorted(paths)
         and type(doc["reader_module_paths"]) is list
         and doc["reader_module_paths"] == sorted(set(doc["reader_module_paths"])),
         "complete native reader source/module closure differs")
    for name in doc["reader_module_paths"]:
        retained.relative(name)
        need(name.endswith(".py"), "non-Python reader module in explicit closure")
    need(doc["retained_projection_is_current_source"] is False
         and doc["current_native_qualification"] is False,
         "retained source projection must not become current native qualification")
    return doc["current_source_maps"], current_modes


def read_with_mode(path):
    raw, state = read(path)
    return raw, {**state, "mode": stat.S_IMODE(state["physical"][2])}


pin = identity

def node_readback(profile, S):
 need(__debug__ and not os.environ.get('PYTHONOPTIMIZE'), 'optimized original Node readback is unsupported')
 context=profile.publication_context(S);names=context['source_names']
 sources=profile.durable.capture(S,names);profile.source_map(sources)
 modes={name:read_with_mode(S/name)[1]['mode']for name in sources}
 outputs,archives,observed={},{},{}
 for group,module_name,stem,validator_name in NODE_GROUPS:
  validator=profile.prior.validator_module(validator_name)
  assert Path(validator.__file__).resolve(strict=True).is_relative_to(S)
  manifest_name=profile.prior.NATIVE+stem+'_selfhost.manifest.json'
  hex_name=profile.prior.NATIVE+stem+'_selfhost.hex'
  binding_name=profile.prior.NATIVE+stem+'_binding.rs'
  for name in(manifest_name,hex_name,binding_name):
   observed[name]=read_with_mode(S/name)
   assert observed[name][1]['mode']==0o644
  manifest_raw=observed[manifest_name][0];manifest=profile.prior.exact_json(manifest_raw)
  assert profile.durable.encoded(manifest)==manifest_raw
  archive,members=profile.prior.validate(group,validator,manifest,observed[hex_name][0],sources)
  assert observed[binding_name][0]==profile.render(group,validator,manifest_raw,sources)
  for name in(manifest_name,hex_name,binding_name):outputs[name]=pin(observed[name][0])
  archives[group]={'archive':pin(archive),'member_count':len(members),'complete_original_archive_validator_passed':True}
 assert set(outputs)==set(profile.NODE_OUTPUTS)==set(NODE_OUTPUTS)and len(outputs)==18
 assert len(archives)==6 and sum(row['member_count']for row in archives.values())==49
 assert profile.publication_context(S)==context and profile.durable.capture(S,names)==sources
 assert {name:read_with_mode(S/name)[1]['mode']for name in sources}==modes
 assert all(read_with_mode(S/name)==old for name,old in observed.items())
 return {'sources':sources,'source_modes':modes,'outputs':outputs,'output_modes':{name:0o644 for name in outputs},
  'archives':archives,'publication_context':context,'reader_kind':'complete-six-original-archive-validators-and-current-renderers',
  'producer_executed':False,'native_execution_qualified':False,'production_activation':False}




def run_original_readers(root, head, loaded, *, committed):
    root = Path(root)
    need(__debug__ and not os.environ.get("PYTHONOPTIMIZE") and type(committed) is bool,
         "explicit original reader admission mode required")
    rosters = output_rosters(loaded)
    result = {}
    for label in ("identity", "children", "x64", "arm"):
        result[label] = loaded[label].verify_existing(root)
    need(result["x64"]["native_archive_count"] == 18
         and result["arm"]["carrier_count"] == 9 and result["arm"]["file_count"] == 30,
         "original eighteen/nine publication counts differ")
    for label in ("x64", "arm"):
        need(result[label]["current_registry_native_qualification"] is False
             and result[label]["registry_observed_outcome_source_binding"]["native_qualified"] is False,
             "a source-only registry view became native qualification")
    need(result["x64"]["registry_observed_outcome_source_binding"]
         == result["arm"]["registry_observed_outcome_source_binding"]
         and result["x64"]["registry_execution_view_binding"]
         == result["arm"]["registry_execution_view_binding"],
         "original x64/ARM complete registry relations disagree")
    coexist = loaded["pidfd"]
    group = next(row for row in coexist.GROUPS if row[0] == "pidfd")
    need(tuple(coexist.output_names(group)) == PIDFD_OUTPUTS,
         "original complete three-file pidfd output declaration differs")
    result["pidfd"] = coexist.verify_carrier(group, root, None)
    result["node"] = node_readback(loaded["node"], root)
    scope = loaded["m05"]
    scope.verify(root)
    publication = scope.publication(root)
    need(len(publication) == 115, "complete current M05 publication roster differs")
    result["m05"] = {"sources": publication,
                     "outputs": {name: identity(read(root / name)[0]) for name in M05_OUTPUTS}}
    source, publisher = loaded["worker"], loaded["subreaper"]
    source.verify(root)
    sources = source.capture(root)
    need(set(sources) == set(source.SOURCES) and len(sources) == 117,
         "complete original Worker117 source capture differs")
    publisher.verify_candidate(root)
    if committed:
        publisher.verify_existing(root, head)
    result["subreaper"] = {"sources": sources,
                           "outputs": {name: identity(read(root / name)[0]) for name in SUBREAPER_OUTPUTS}}
    source.unchanged(root, sources)
    for family, count in ORACLE_COUNTS.items():
        value = loaded["oracle_" + family].verify_existing()
        need(len(value["sources"]) == count and len(value["outputs"]) == 2,
             "original complete Oracle input/output count differs: " + family)
        result["oracle_" + family] = value
    need(set(result) == set(rosters), "original complete family reader coverage differs")
    for key, expected in rosters.items():
        need(set(result[key]["outputs"]) == set(expected),
             "actual original complete output domain differs: " + key)
    return result, rosters


def loaded_paths(root):
    names = set()
    for module in tuple(sys.modules.values()):
        value = getattr(module, "__file__", None)
        if not value:
            continue
        path = Path(value).resolve(strict=True)
        if path.is_relative_to(root):
            need(path.suffix == ".py", "non-Python local reader module")
            names.add(path.relative_to(root).as_posix())
    return names


def observed_reader_paths(observations):
    names = set()
    for value in observations.values():
        for role in ("sources", "outputs"):
            need(type(value.get(role)) is dict and value[role], "incomplete original reader observation")
            for name, row in value[role].items():
                retained.relative(name); pin2(row); names.add(name)
    return names
