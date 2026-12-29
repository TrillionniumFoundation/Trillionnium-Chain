#!/usr/bin/env python3
"""Exact V61 metadata baseline -> ordinary Worker proc-children Cargo successor, metadata only.

V61, V58 and their historical authorities remain immutable. Generation observes eight
real locked Cargo commands on independent source trees. It never qualifies an
uncommitted candidate. Verification repeats those commands on a committed head,
binding manifests, targets, selected imported sources, tools and registry bytes.
Native behavior, process ownership and production activation are separate gates.
"""
from __future__ import annotations

import argparse
import copy
import gzip
import io
import json
import re
import sys
import tomllib
from pathlib import Path

import hia_exact_ci_graph_v58 as core
import hia_exact_ci_graph_v61 as predecessor
import hia_current_v61_history_v1 as historical

SCHEMA = "trnm.current-cargo-graph-observation.v62"
AUTHORITY = "config/pon/hia-current-cargo-graph-v62.json"
# Filled only after the genuine eight-command generation has been reviewed.
AUTHORITY_SHA = '7aeec1842999f5ae32d2836e423884dbdf2b181536a77bdd55b7df676843a467'
GRAPHS = "hia/qualification/current-cargo-graph-v62/normalized-graphs.json.gz"
OLD = '56eb81595334cead1980e5efc7a1370cd2175728'
OLD_TREE = '1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6'
DISPATCHER = ".github/workflows/hia-current-cargo-graph-v56.yml"
HISTORICAL_WORKFLOW = "hia/qualification/current-cargo-graph-v62/historical-v61-dispatcher.yml"
FEATURE = 'worker-proc-children-candidate'
FEATURE_ADDITIONS = {"trnm-worker-agent": []}
CHANGED = frozenset(("trillionnium/crates/trnm-worker-agent/Cargo.toml",))
TARGET_CHANGES = frozenset(("trillionnium/crates/trnm-worker-agent/build.rs",))
# Preserve every V61 imported input and bind the finite ordinary proc inputs.
# These are selected imported sources, not new Cargo targets or every native input.
EXTRA_POLICY = {'.github/workflows/hia-worker-proc-children-v1.yml': 'added',
 '.github/workflows/hia-worker-proc-identity-v1.yml': 'unchanged',
 'config/systemd/trnmponpublic.slice': 'unchanged',
 'hia/components.json': 'unchanged',
 'hia/platform/mempool_durable_batch_v1/batch.hepta': 'unchanged',
 'hia/platform/mempool_durable_batch_v1/consumer.rs': 'unchanged',
 'hia/platform/mempool_durable_node_v1/test_runner.py': 'unchanged',
 'hia/platform/mempool_terminal_gc_v1/bridge.rs': 'unchanged',
 'hia/platform/mempool_terminal_gc_v1/decision.hepta': 'unchanged',
 'hia/platform/worker_proc_children_callable_v1/CONTRACT.md': 'added',
 'hia/platform/worker_proc_children_callable_v1/binding.rs': 'added',
 'hia/platform/worker_proc_children_callable_v1/static_build.py': 'added',
 'hia/platform/worker_proc_children_callable_v1/worker_proc_children.h': 'added',
 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md': 'added',
 'hia/platform/worker_proc_children_consumer_v1/publish.py': 'added',
 'hia/platform/worker_proc_children_consumer_v1/qualify.py': 'added',
 'hia/platform/worker_proc_identity_callable_v1/CONTRACT.md': 'unchanged',
 'hia/platform/worker_proc_identity_callable_v1/binding.rs': 'unchanged',
 'hia/platform/worker_proc_identity_callable_v1/static_build.py': 'unchanged',
 'hia/platform/worker_proc_identity_callable_v1/worker_proc_identity.h': 'unchanged',
 'hia/platform/worker_proc_identity_consumer_v1/CONTRACT.md': 'unchanged',
 'hia/platform/worker_proc_identity_consumer_v1/publish.py': 'unchanged',
 'hia/platform/worker_proc_identity_consumer_v1/qualify.py': 'unchanged',
 'hia/src/codec/json_primitives.hepta': 'unchanged',
 'hia/src/worker_agent/audit_metadata_normalize.hepta': 'unchanged',
 'hia/src/worker_agent/proc_children.hepta': 'unchanged',
 'hia/src/worker_agent/proc_identity.hepta': 'unchanged',
 'hia/tests/c_worker_proc_children_callable.c': 'added',
 'hia/tests/c_worker_proc_identity_callable.c': 'unchanged',
 'hia/tests/native_support.py': 'unchanged',
 'hia/tests/rust_worker_proc_children.rs': 'unchanged',
 'hia/tests/rust_worker_proc_children_callable.rs': 'added',
 'hia/tests/rust_worker_proc_identity.rs': 'unchanged',
 'hia/tests/rust_worker_proc_identity_callable.rs': 'unchanged',
 'hia/tests/test_worker_proc_children.py': 'unchanged',
 'hia/tests/test_worker_proc_children_callable.py': 'added',
 'hia/tests/test_worker_proc_children_consumer.py': 'added',
 'hia/tests/test_worker_proc_identity.py': 'unchanged',
 'hia/tests/test_worker_proc_identity_callable.py': 'unchanged',
 'hia/tests/test_worker_proc_identity_consumer.py': 'unchanged',
 'hia/toolchain.lock.json': 'unchanged',
 'hia/tools/toolchain.py': 'unchanged',
 'rust-toolchain.toml': 'unchanged',
 'scripts/ci/public_host_ci_observation.py': 'unchanged',
 'trillionnium/crates/trnm-mempool/durable_build.rs': 'unchanged',
 'trillionnium/crates/trnm-mempool/native/mempool_durable_batch_selfhost.hex': 'unchanged',
 'trillionnium/crates/trnm-mempool/native/mempool_durable_selfhost.manifest': 'unchanged',
 'trillionnium/crates/trnm-mempool/native/mempool_terminal_gc_selfhost.hex': 'unchanged',
 'trillionnium/crates/trnm-pon-node/src/host_kernel_parent.rs': 'unchanged',
 'trillionnium/crates/trnm-pon-node/src/store/mempool.rs': 'unchanged',
 'trillionnium/crates/trnm-pon-node/src/store/mempool_durable_tests.rs': 'unchanged',
 'trillionnium/crates/trnm-pon-node/tests/support/current_elf_host.rs': 'unchanged',
 'trillionnium/crates/trnm-types/README.md': 'unchanged',
 'trillionnium/crates/trnm-worker-agent/README.md': 'unchanged',
 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs': 'added',
 'trillionnium/crates/trnm-worker-agent/build_worker_proc_identity.rs': 'unchanged',
 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.hex': 'added',
 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.manifest': 'added',
 'trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost.hex': 'unchanged',
 'trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost.manifest': 'changed',
 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs': 'changed',
 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs': 'added',
 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs': 'added',
 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs': 'unchanged',
 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs': 'unchanged',
 'trillionnium/crates/trnm-worker-task-state-boundary/README.md': 'unchanged'}
RUNNERS = ('scripts/ci/hia_exact_ci_graph_v62.py', 'scripts/ci/test_hia_exact_ci_graph_v62.py', 'scripts/ci/hia_current_v61_history_v1.py', 'scripts/ci/test_hia_current_v61_history_v1.py', '.github/workflows/hia-current-cargo-graph-v56.yml', '.github/workflows/hia-current-cargo-graph-v62.yml')
HISTORICAL_AUTHORITIES = {'.github/workflow-history/current-cargo-v62/scripts/ci/hia_current_execution_scope_v48.py': '3622b0996c5bb256e2b5c8864ba3d1ec413ee8411d06701fd3d93aaf914e3396',
 '.github/workflows/hia-current-cargo-graph-v58.yml': 'a6d056db47bd822ab566d617f5076f25c88194501a6ff95c874aef98189451f1',
 '.github/workflows/hia-current-cargo-graph-v60.yml': 'd9346a3b56d638240720b44daec5238b2183fa790d62220ccc90af56e54afdfd',
 '.github/workflows/hia-current-cargo-graph-v61.yml': 'f93ff1e5b1edaf4e97461ba4ab169dc48eb894a4dfdf31b4fb5a3cef0d45a93e',
 'config/pon/hia-current-cargo-graph-v49.json': 'fa6228b5a54eb07d080c44f8ea7e6a731b297d007bfcdf216f652cb020bcb151',
 'config/pon/hia-current-cargo-graph-v50.json': '01841e5a943925fe92a70309176a53388378dd07e04e4a24d5b0490b94d95b89',
 'config/pon/hia-current-cargo-graph-v51.json': 'e476c2bdebdcbb60b415bc67122ce4da504da4dc2422f4f9168076785f4403a2',
 'config/pon/hia-current-cargo-graph-v52.json': 'e1f300fe65fda5ce3a2084791790fd1f9b07e478d290d9164b8463770bda50f1',
 'config/pon/hia-current-cargo-graph-v53.json': '418bec33f79bbb4a66c8084c6bbc2daba2f957038c9ce46602ac786d70156281',
 'config/pon/hia-current-cargo-graph-v54.json': '7c03bf7ed303c774e6ff0991de90e205ed0729f97f9b23e0fb9ab1250885e2ac',
 'config/pon/hia-current-cargo-graph-v55.json': '59599fe9586697d1d432cc052af2fd061fb97a08ae317ac27ba3ae02b53ed4e0',
 'config/pon/hia-current-cargo-graph-v56.json': 'f84c710588adc31ac3e454c3e7ed95ed4a257a7aa672fec6b5a10a82c43eaf1f',
 'config/pon/hia-current-cargo-graph-v58.json': 'a076e3ada4175edc6d6f8ef5d4e51b5b247b257f2c8e8aad115349e88f776b8c',
 'config/pon/hia-current-cargo-graph-v60.json': '5143fe18a081d334d6976e28290deb8b65f2102f0f6257e03768cdcc43fa150d',
 'config/pon/hia-current-cargo-graph-v61.json': '4c47f739a785aa958b0712474666390217b2675ead29ff06d0d5a1db5a4883d5',
 'hia/qualification/current-cargo-graph-v49/historical-workflow.yml': '05452ae418b1a9facd15ac484cd99c905e242bbff8e0d5f71c93df0357189e8c',
 'hia/qualification/current-cargo-graph-v49/normalized-graphs.json.gz': '6f7755bf9879d285ea389349938cf648c17857d6071401f425db25e5402bfbbb',
 'hia/qualification/current-cargo-graph-v50/historical-workflow.yml': '998eee7531d0d070b535dfc251597748795f8cbf6480e3c727abcdba7a03c0f6',
 'hia/qualification/current-cargo-graph-v50/normalized-graphs.json.gz': 'f15cba98281306af74b2eecde180ed4a98cf74396889e245705cdb61eb539eb8',
 'hia/qualification/current-cargo-graph-v50/observation.json': '201d86d9eaa8d78912bf0588d1943ca4aee8af21d0d0c8c925db24a48add0de5',
 'hia/qualification/current-cargo-graph-v51/historical-workflow.yml': '1f9a3056c2009e302befd178b3c3ef79d980d2c0a52a9b1c036a13f9215f34da',
 'hia/qualification/current-cargo-graph-v51/normalized-graphs.json.gz': 'f0e206c96c1c695d1bfddef722773b57bb086f7d1f9bbe288e3f317d5c64fbc1',
 'hia/qualification/current-cargo-graph-v51/observation.json': '38c39ae4ff0d3f2badbcafbea1f6c3899f94aa288d6bdadb0b6cd39ddb7cb35c',
 'hia/qualification/current-cargo-graph-v52/historical-workflow.yml': '72c96d5f0f2348a0f17df5cb9f8e4fa6fb352b8c1f03b7fc22aea57ea4d08854',
 'hia/qualification/current-cargo-graph-v52/normalized-graphs.json.gz': '450a04837e448785639e1cc0a1b349f1678155ec1b1c752dbc6ddc86ada18d29',
 'hia/qualification/current-cargo-graph-v52/observation.json': '1b1e47d8cd8ec455dbf90c39374a675bc4680a319bee0422ffd5115821adc253',
 'hia/qualification/current-cargo-graph-v53/historical-workflow.yml': '4b9498723220451519eb52fba9fec94ea08ba43aa8adb682571708f8aa2b76ed',
 'hia/qualification/current-cargo-graph-v53/normalized-graphs.json.gz': 'dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60',
 'hia/qualification/current-cargo-graph-v53/observation.json': '5ad0c51443446621ebb3f63fab83d30888ba0b4c1a47b2c30b43f7ee5c07d169',
 'hia/qualification/current-cargo-graph-v54/historical-workflow.yml': '01e8bf5951dc4068ae73f5f5770741c7dfe76e8bf8c3eb7e89f571107b2f4289',
 'hia/qualification/current-cargo-graph-v54/normalized-graphs.json.gz': 'dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60',
 'hia/qualification/current-cargo-graph-v54/observation.json': 'ae2c3d35c6a9cbefc0d7cdf2224c32a20be8b86a9b4f8cbc12383cc16e105d1c',
 'hia/qualification/current-cargo-graph-v55/historical-workflow.yml': '78887c6fc443f4acd3aedf0a73633ce25a4bc17a62d988cc59772e2f829d9cae',
 'hia/qualification/current-cargo-graph-v55/normalized-graphs.json.gz': 'dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60',
 'hia/qualification/current-cargo-graph-v55/observation.json': 'c121b122c2a3cc004a3e92690f8883b940768fd5b297b4efcb2e18411ad06c9b',
 'hia/qualification/current-cargo-graph-v56/historical-workflow.yml': 'c4726ff7802e4b90f2b4d24efb133b64d486c067dea6d606d057b307d361f979',
 'hia/qualification/current-cargo-graph-v56/normalized-graphs.json.gz': 'dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60',
 'hia/qualification/current-cargo-graph-v56/observation.json': '11d061dc71d695fa48e3d4e49a64e8f1325461ded7b9d99f5340660f4edd7f67',
 'hia/qualification/current-cargo-graph-v57-bpro-inert-20261224/observation.json': '2037fb6ae6e655555446b94bb3dabf32e4c397dd078762666b38debb73a86fe1',
 'hia/qualification/current-cargo-graph-v58/normalized-graphs.json.gz': '523205e4fa1e17bf9ab62832eebdbf4a4a351bb2c247a5a196adef1b9aea317b',
 'hia/qualification/current-cargo-graph-v60/README.md': '55bd661e25d06cfda098d1082224d34eae11c430512fe80f751ae674d3a3b189',
 'hia/qualification/current-cargo-graph-v60/historical-v58-dispatcher.yml': '7a3eeb6084b69da7ee5fd5e98c46e45b9d4557ed83cb07e28ff526ed8eddb1da',
 'hia/qualification/current-cargo-graph-v61/README.md': '29e21e8cc7990ebf89e9d8e54718075ac935fa0fe35681f20d8dac9c688ba281',
 'hia/qualification/current-cargo-graph-v61/historical-v60-dispatcher.yml': 'd7f7302144ed2bba083dc8534cfb51efdb25fe38b92475e7e3c3ddeddcc38722',
 'hia/qualification/current-cargo-graph-v61/normalized-graphs.json.gz': '6584deaf4db697feeb0d95fa46b7a068be1ab525e4ecbac4d53461ed02bf2abd',
 'hia/qualification/current-cargo-graph-v62/historical-v61-dispatcher.yml': '6f5fc794a19d5c34474f477736df8f48150fbe23a379b5c2134274f510cbb6c5',
 'scripts/ci/hia_current_execution_scope_v48.json': '8b1d8c5ad16e496daecba1289eb369678a6648e04c69b6597ad977edcf437509',
 'scripts/ci/hia_exact_ci_graph_v42.py': '0580067ab340239309ea42b10cf0cb8433bdce6c7f79280c79223b532213396c',
 'scripts/ci/hia_exact_ci_graph_v49.py': 'bb8730be6bf5e0be07abf1970cba246d09704e268c85a3f7d0e4fa52b24ba839',
 'scripts/ci/hia_exact_ci_graph_v50.py': 'f0b7b28ba11206d4cd7a6d4e2f21a6f62f023ea854417d9686d81193994999a1',
 'scripts/ci/hia_exact_ci_graph_v51.py': '234979f80bf67d611aa73ecb47b31ed5ca920810a7860d006fbb6e13dcd78a9e',
 'scripts/ci/hia_exact_ci_graph_v52.py': '4e15cec8d5c3cd9cd0659e9d98a67ae48e35130ab1e9c8e9068fcb49c5ce2c44',
 'scripts/ci/hia_exact_ci_graph_v53.py': '95008c9548627f613472465bf2f020cf8d3e335cdb68a521f72c422e399d9408',
 'scripts/ci/hia_exact_ci_graph_v54.py': '54672d32fdbe8c02a3a18006046dc30c91c0a136943d18d8bb34f0646b9d813a',
 'scripts/ci/hia_exact_ci_graph_v55.py': '3a2408bdb0bb38a31ff84c9fdaf38e25b5191f390b1c793d0a4bea5fec3fe587',
 'scripts/ci/hia_exact_ci_graph_v56.py': 'eda40fcf92cda810fdc84fea4f5cd1bfee06dcc24a07895667f72579afe0651a',
 'scripts/ci/hia_exact_ci_graph_v58.py': '4e3c0876ff2500654ce4da77c02729e4c58e5558541f3118cbb36b3e0a622d9f',
 'scripts/ci/hia_exact_ci_graph_v60.py': 'dd8bae7de7ad010bc2ec0a4a8173a12f1c47c1e06cb6c8f62e3026a72af62d09',
 'scripts/ci/hia_exact_ci_graph_v61.py': 'e1b04c5973f27aff6ea5b325790a22822e1127f2018aed189bf18b635a7368f0',
 'scripts/ci/hia_exact_ci_inputs_v42.py': 'ac111b8b2dfd282d0abb517af51ff3715f3acf8d19201c68805cb9952eb94415',
 '.github/workflow-history/current-cargo-v62/scripts/ci/join_generation_current_consumers_v48.py': '247f278a4af9c282e7deaa2dc43330f7591575dd0d1568752f251503e6ec7e9c',
 'scripts/ci/test_hia_exact_ci_graph_v42.py': 'c0aaed6aa8a3549c88089e55be3f4b8ef075ab0119e1f92a2abd887d9f5265b0',
 'scripts/ci/test_hia_exact_ci_graph_v49.py': 'cf4f879f12481ae054231bee1df4c9fc603321c18885d382b0371770eb73ed08',
 'scripts/ci/test_hia_exact_ci_graph_v50.py': '2f266fd365a950de9036c5859d5caddd43c58f239f34dd6a7e64ed3db6fb5f0e',
 'scripts/ci/test_hia_exact_ci_graph_v51.py': 'b41a6c9cda32ed05e47bea67f08eb451e087154c45f8f4d9a1d36ed518297b8d',
 'scripts/ci/test_hia_exact_ci_graph_v52.py': '10f07453c379dcfdeee52273fbae123250f5e6b90196bb78ddc3f5d93016f4d9',
 'scripts/ci/test_hia_exact_ci_graph_v53.py': '51099d3e3c1f37e22670cee38e0860c896825b5b6bcb82c45c55248c02a2344b',
 'scripts/ci/test_hia_exact_ci_graph_v54.py': '12b61e0dfb483c0682a8d6ba1406fda172374faa138dfa69717ddebf4f1194bc',
 'scripts/ci/test_hia_exact_ci_graph_v55.py': '2588e76036e78d3183f00ddc96bb7abef9f560ff5b7fe8bfaf4a118b4ee0ca5f',
 'scripts/ci/test_hia_exact_ci_graph_v56.py': '719405ae610e4f3a7f7643e5b7231069b9348cf9290088afb08d60c347a6245e',
 'scripts/ci/test_hia_exact_ci_graph_v58.py': '4bd309c3866f2ba3aa7df79d3fc38767fe60c06ea4e53315c86b29665d1bb784',
 'scripts/ci/test_hia_exact_ci_graph_v60.py': '37697b8adddda579a8c81a5feab19a328cca8f34b397738cf883530c8d6b70d9',
 'scripts/ci/test_hia_exact_ci_graph_v61.py': '410f4951dd600e012695f8e3e0bec36545555a6b4ecaefb1a88516718ce8f4a9'}
WORKSPACE, LOCK = core.WORKSPACE, core.LOCK
FUZZ_MANIFEST, FUZZ_LOCK = core.FUZZ_MANIFEST, core.FUZZ_LOCK
GRAPH_KEYS = core.GRAPH_KEYS
README_PATHS = core.BASE_README_PATHS
ident, blob, canonical, read_regular, strict_json, git, bind = (
    core.ident, core.blob, core.canonical,
    core.read_regular, core.strict_json, core.git, core.bind,
)
docs, summary, archive_union = core.docs, core.summary, core.archive_union


def need(condition, message):
    if not condition:
        raise ValueError("V62 graph: " + message)


def source_identity(raw):
    return ident(raw) | {"git_blob": blob(raw)}


def manifest_transition(old, current):
    need(set(old) == set(current), "manifest document roster differs")
    need({path for path in old if old[path] != current[path]} == CHANGED,
         "only the reviewed Worker feature manifest may differ")
    path = next(iter(CHANGED))
    before, after = tomllib.loads(old[path].decode()), tomllib.loads(current[path].decode())
    need("default" not in before["features"] and FEATURE not in before["features"],
         "baseline Worker default/feature declaration differs")
    expected = copy.deepcopy(before)
    expected["features"][FEATURE] = []
    need(expected == after, "unreviewed Worker manifest/default/dependency transition")
    return {path: {"old": source_identity(old[path]), "current": source_identity(current[path]),
                   "added_features": {FEATURE: []}, "default_route_changed": False,
                   "dependency_declarations_changed": False}}


def graph_transition(graphs):
    need(set(graphs) == GRAPH_KEYS, "eight-graph roster differs")
    result = {}
    worker = "local:crates/trnm-worker-agent@0.1.0"
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            old, current = graphs["old_" + key], graphs["current_" + key]
            core._denominator(old, family, mode)
            core._denominator(current, family, mode)
            expected = copy.deepcopy(old)
            owners = [package for package in expected["packages"] if package["name"] == "trnm-worker-agent"]
            if family == "fuzz":
                need(not owners, "the actual fuzz dependency graph must not gain Worker")
            else:
                need(len(owners) == 1 and owners[0]["id"] == worker and owners[0]["source"] is None
                     and FEATURE not in owners[0]["features"], "baseline Worker feature owner differs")
                owners[0]["features"][FEATURE] = []
                nodes = [node for node in expected["resolve"]["nodes"] if node["id"] == worker]
                need(len(nodes) == 1 and FEATURE not in nodes[0]["features"], "baseline Worker node differs")
                if mode == "all":
                    nodes[0]["features"] = sorted(nodes[0]["features"] + [FEATURE])
            need(expected == current, "unreviewed package/resolve/target/feature transition: " + key)
            result[key] = core._row_changes(old, current)
    return result


def baseline_binding(graphs, maps, retained_doc, retained_graphs):
    need(set(graphs) == GRAPH_KEYS, "baseline graph roster differs")
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            need(graphs["old_" + key] == retained_graphs["current_" + key],
                 "genuine V61 baseline differs from retained V61 current graph: " + key)
    retained = retained_doc["source_maps"]["current"]
    for field in ("documents", "targets", "readmes"):
        need(maps["old"][field] == retained[field],
             "genuine V61 baseline differs from retained V61 source binding: " + field)
    need(set(predecessor.EXTRA_POLICY) == set(retained["extra"])
         and all(maps["old"]["extra"].get(path) == retained["extra"][path]
                 for path in predecessor.EXTRA_POLICY),
         "genuine V61 supplemental inputs differ from retained V61 current")
    return {"commit": OLD, "tree": OLD_TREE, "v61_authority_sha256": predecessor.AUTHORITY_SHA,
            "old_graphs_equal_v61_current": True, "old_bound_sources_equal_v61_current": True,
            "old_supplemental_inputs_equal_v61_current": True,
            "historical_v61_qualifies_current": False, "v59_authority_used": False}


def target_paths(graphs, period):
    # The feature addition introduces no new Cargo target; preserve the complete
    # original roster and the existing workspace/fuzz normalization rules.
    return core.target_paths(graphs, period)


def _bind_records(root, commit, records):
    names = sorted(records)
    tree = {}
    for row in git(root, "ls-tree", "-rz", commit, "--", *names, raw=True).split(b"\0"):
        if row:
            metadata, path = row.split(b"\t", 1)
            tree[path.decode()] = tuple(metadata.decode().split())
    for path, record in records.items():
        if record is None:
            need(path not in tree and not (root / path).exists(), "expected absent baseline source exists: " + path)
            continue
        mode = format((root / path).stat().st_mode & 0o7777, "o")
        need(mode in ("644", "755") and tree.get(path) == ("100" + mode, "blob", record["git_blob"]),
             "actual committed bytes/mode differ: " + path)


def supplemental_transition(maps):
    need(set(maps["old"]["extra"]) == set(maps["current"]["extra"]) == set(EXTRA_POLICY),
         "supplemental source roster differs")
    result = {}
    for path, policy in EXTRA_POLICY.items():
        old, current = maps["old"]["extra"][path], maps["current"]["extra"][path]
        need(current is not None, "current imported source is missing: " + path)
        if policy == "added":
            need(old is None, "new imported source existed in baseline: " + path)
        elif policy == "changed":
            need(old is not None and current != old, "reviewed imported source did not change: " + path)
        elif policy == "unchanged":
            need(old == current, "retained supplemental source changed: " + path)
        else:
            raise ValueError("unreviewed supplemental source policy")
        result[path] = {"policy": policy, "old": old, "current": current}
    return result


def target_transition(maps):
    old, current = maps["old"]["targets"], maps["current"]["targets"]
    need(set(old) == set(current), "Cargo target source roster changed")
    changed = {path: {"old": old[path], "current": current[path]}
               for path in old if old[path] != current[path]}
    need(set(changed) == TARGET_CHANGES, "unreviewed target source byte transition")
    return changed


def source_maps(root, old_root, graphs, committed_head=None):
    old, old_members = docs(old_root)
    current, current_members = docs(root)
    need(len(old_members) == len(current_members) == 30 and old_members == current_members
         and set(old) == set(current) and len(old) == 34, "workspace/fuzz document roster differs")
    manifest_transition(old, current)
    need(target_paths(graphs, "old") == target_paths(graphs, "current"), "Cargo target roster differs")
    maps = {}
    for period, base, documents in (("old", old_root, old), ("current", root, current)):
        targets = {path: source_identity(read_regular(base / path, 16 << 20))
                   for path in target_paths(graphs, period)}
        readmes = {path: source_identity(read_regular(base / path, 4 << 20)) for path in README_PATHS}
        extra = {}
        for path, policy in EXTRA_POLICY.items():
            if period == "old" and policy == "added":
                need(not (base / path).exists(), "new imported input present in baseline: " + path)
                extra[path] = None
            else:
                extra[path] = source_identity(read_regular(base / path, 16 << 20))
        maps[period] = {"documents": {path: source_identity(raw) for path, raw in sorted(documents.items())},
                        "targets": targets, "readmes": readmes, "extra": extra}
        commit = OLD if period == "old" else committed_head
        if commit is not None:
            _bind_records(base, commit, maps[period]["documents"] | targets | readmes | extra)
    need(maps["old"]["readmes"] == maps["current"]["readmes"], "README source bytes changed")
    target_transition(maps)
    supplemental_transition(maps)
    return old, current, maps


def historical_evidence(root, old_root=None, head=None):
    result = {}
    retained_doc, _ = historical.authority(root)
    expected = HISTORICAL_AUTHORITIES | {predecessor.GRAPHS: retained_doc["normalized_graph_archive"]["sha256"]}
    for path, digest in sorted(expected.items()):
        raw = read_regular(root / path, 8 << 20)
        need(ident(raw)["sha256"] == digest, "historical evidence changed: " + path)
        if head is not None:
            bind(root, head, path, raw)
        result[path] = source_identity(raw)
    if old_root is not None:
        originals = {DISPATCHER if path == HISTORICAL_WORKFLOW else
                     next((original for original, alias in historical.ALIASES.items() if path == alias), path): record
                     for path, record in result.items()}
        tree = {}
        for row in git(old_root, "ls-tree", "-rz", OLD, "--", *sorted(originals), raw=True).split(b"\0"):
            if row:
                metadata, path = row.split(b"\t", 1)
                tree[path.decode()] = tuple(metadata.decode().split())
        for path, record in originals.items():
            entry = tree.get(path)
            need(entry is not None and entry[0] in ("100644", "100755")
                 and entry[1:] == ("blob", record["git_blob"]),
                 "historical evidence is not the original qualified phase2 Git blob: " + path)
    return result


def _read_graphs(root, doc):
    compressed = read_regular(root / GRAPHS, 8 << 20)
    need(ident(compressed) == doc["normalized_graph_archive"], "graph archive differs")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as stream:
        payload = stream.read((32 << 20) + 1)
    need(len(payload) <= 32 << 20 and ident(payload) == doc["normalized_graph_payload"],
         "graph payload differs")
    graphs = strict_json(payload)
    need(set(graphs) == GRAPH_KEYS, "normalized graph roster differs")
    return graphs


def authority(root):
    raw = read_regular(root / AUTHORITY, 8 << 20)
    need(re.fullmatch("[0-9a-f]{64}", AUTHORITY_SHA) is not None
         and ident(raw)["sha256"] == AUTHORITY_SHA, "unreviewed V62 authority")
    doc = strict_json(raw)
    need(doc["schema"] == "trnm.current-cargo-graph-authority.v62"
         and doc["historical_commit"] == OLD and doc["historical_tree"] == OLD_TREE
         and doc["historical_v61_qualifies_current"] is False and doc["v59_authority_used"] is False
         and doc["native_execution_qualified"] is False, "historical/current qualification scope differs")
    graphs = _read_graphs(root, doc)
    retained_doc, retained_graphs = historical.authority(root)
    need(baseline_binding(graphs, doc["source_maps"], retained_doc, retained_graphs) == doc["baseline_binding"],
         "baseline authority differs")
    need(graph_transition(graphs) == doc["graph_transition"], "graph transition authority differs")
    need(target_transition(doc["source_maps"]) == doc["target_transition"], "target transition authority differs")
    need(supplemental_transition(doc["source_maps"]) == doc["supplemental_transition"],
         "supplemental transition authority differs")
    for period in ("old", "current"):
        need(set(doc["source_maps"][period]["targets"]) == set(target_paths(graphs, period))
             and set(doc["source_maps"][period]["readmes"]) == set(README_PATHS),
             "source identity roster differs")
    need({key: summary(graph) for key, graph in graphs.items()} == doc["graph_summaries"],
         "graph summaries differ")
    need(historical_evidence(root) == doc["historical_evidence"], "historical evidence roster differs")
    return doc, graphs


def _source_tree_admission(root, old_root):
    need(root != old_root and root not in old_root.parents and old_root not in root.parents,
         "independent source roots required")
    for base in (root, old_root):
        need(git(base, "rev-parse", "--show-toplevel") == str(base), "source root is not the actual Git root")
    need(git(old_root, "rev-parse", "HEAD") == OLD
         and git(old_root, "rev-parse", "HEAD^{tree}") == OLD_TREE
         and not git(old_root, "status", "--porcelain=v1", "--untracked-files=no"),
         "genuine pristine qualified phase2 baseline required")
    head = git(root, "rev-parse", "HEAD")
    need(re.fullmatch("[0-9a-f]{40}", head) is not None, "current Git head required")
    return head


def _runner_sources(root, require_runners=False):
    names = set(HISTORICAL_AUTHORITIES)
    names.add(predecessor.GRAPHS)
    for module in tuple(sys.modules.values()):
        path = getattr(module, "__file__", None)
        if path and Path(path).name.startswith("hia_") and Path(path).suffix == ".py":
            actual = Path(path).resolve(strict=True)
            need(actual.is_relative_to(root / "scripts/ci"), "graph import escapes current source root")
            names.add(actual.relative_to(root).as_posix())
    need(Path(__file__).resolve() == root / RUNNERS[0], "executing V62 runner differs")
    for path in RUNNERS:
        if require_runners or (root / path).exists():
            names.add(path)
    return {path: source_identity(read_regular(root / path, 8 << 20)) for path in sorted(names)}


def verify_documents(root, old_root, head, doc):
    need(re.fullmatch("[0-9a-f]{40}", head) is not None
         and _source_tree_admission(root, old_root) == head, "exact current Git head differs")
    need(not git(root, "status", "--porcelain=v1", "--untracked-files=no"), "tracked current source drift")
    graphs = _read_graphs(root, doc)
    old, current, maps = source_maps(root, old_root, graphs, committed_head=head)
    need(maps == doc["source_maps"], "exact historical/current source binding differs")
    need(manifest_transition(old, current) == doc["manifest_transition"], "manifest transition differs")
    locks = {"workspace": core.lock_transition(old[LOCK], current[LOCK], 162),
             "fuzz": core.lock_transition(old[FUZZ_LOCK], current[FUZZ_LOCK], 142)}
    need(locks == doc["registry_transition"], "exact registry locks differ")
    need(historical_evidence(root, old_root, head) == doc["historical_evidence"], "retained evidence differs")
    obsolete = core.predecessor.OLD_WORKFLOW
    need(not (root / obsolete).exists() and not git(root, "ls-tree", head, obsolete),
         "obsolete V55 current-only workflow remains active")
    runners = {path: source_identity(read_regular(root / path, 8 << 20))
               for path in (*RUNNERS, AUTHORITY, GRAPHS)}
    _bind_records(root, head, runners)
    return old, current, {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}"),
                          "historical_commit": OLD, "historical_tree": OLD_TREE,
                          "maps": maps, "runners": runners}


def _new_capture(output, root, old_root, home, mode):
    output.mkdir(parents=True, exist_ok=False)
    (output / "raw").mkdir()
    receipt = {"schema": "trnm.current-cargo-graph-capture.v62", "status": "RUNNING", "mode": mode,
               "root": str(root), "historical_root": str(old_root), "cargo_home": str(home),
               "commands": [], "native_execution_qualified": False, "fuzz_execution_qualified": False,
               "whole_chain_native": False, "production_activation": False}
    core._write_json(output / "capture.json", receipt)
    return receipt


def generate(root, old_root, home, output):
    core._fresh_output(output, root, old_root)
    receipt = _new_capture(output, root, old_root, home, "generate")
    try:
        receipt["input_base_head"] = _source_tree_admission(root, old_root)
        retained_doc, retained_graphs = historical.authority(root)
        evidence = historical_evidence(root, old_root)
        seed = core._seed_graphs(retained_graphs)
        old, current, before = source_maps(root, old_root, seed)
        receipt["source_before"] = before
        receipt["runner_sources_before"] = _runner_sources(root)
        receipt["tools_before"] = core._tool_paths()
        receipt["versions"] = core._versions(output, receipt, root, home)
        archives = archive_union(old, current, home)
        receipt["registry_archives_before"] = archives
        graphs = core._actual_graphs(output, receipt, root, old_root, home)
        baseline = baseline_binding(graphs, before, retained_doc, retained_graphs)
        transition = graph_transition(graphs)
        old_after, current_after, after = source_maps(root, old_root, graphs)
        receipt["source_after"] = after
        need((old_after, current_after, after) == (old, current, before), "source interval changed during metadata")
        receipt["runner_sources_after"] = _runner_sources(root)
        receipt["tools_after"] = core._tool_paths()
        need(receipt["runner_sources_after"] == receipt["runner_sources_before"]
             and receipt["tools_after"] == receipt["tools_before"], "runner/tool interval changed")
        receipt["registry_archives_after"] = archive_union(old, current, home)
        need(receipt["registry_archives_after"] == archives
             and historical_evidence(root, old_root) == evidence
             and historical.authority(root) == (retained_doc, retained_graphs), "historical/archive interval changed")
        need(_source_tree_admission(root, old_root) == receipt["input_base_head"], "Git source interval changed")
        core._readback_commands(output, receipt)
        payload = canonical(graphs)
        buffer = io.BytesIO()
        with gzip.GzipFile(fileobj=buffer, mode="wb", filename="", mtime=0) as stream:
            stream.write(payload)
        compressed = buffer.getvalue()
        (output / "normalized-graphs.json.gz").write_bytes(compressed)
        doc = {"schema": "trnm.current-cargo-graph-authority.v62", "historical_commit": OLD,
               "historical_tree": OLD_TREE, "historical_v61_qualifies_current": False,
               "v59_authority_used": False, "native_execution_qualified": False,
               "source_maps": before, "historical_evidence": evidence,
               "manifest_transition": manifest_transition(old, current),
               "registry_transition": {"workspace": core.lock_transition(old[LOCK], current[LOCK], 162),
                                       "fuzz": core.lock_transition(old[FUZZ_LOCK], current[FUZZ_LOCK], 142)},
               "registry_archives": archives, "normalized_graph_archive": ident(compressed),
               "normalized_graph_payload": ident(payload),
               "graph_summaries": {key: summary(graph) for key, graph in sorted(graphs.items())},
               "baseline_binding": baseline, "graph_transition": transition,
               "target_transition": target_transition(before),
               "supplemental_transition": supplemental_transition(before)}
        authority_identity = core._write_json(output / "authority.json", doc, exclusive=True)
        need(ident(read_regular(output / "authority.json", 8 << 20)) == authority_identity
             and read_regular(output / "normalized-graphs.json.gz", 8 << 20) == compressed,
             "generated authority readback differs")
        receipt.update(status="GENERATED_V62_EIGHT_ACTUAL_METADATA_GRAPHS_NOT_COMMITTED_QUALIFICATION",
                       exact_committed_current_qualified=False, metadata_command_count=8,
                       authority={"path": "authority.json", **authority_identity},
                       normalized_graph_archive={"path": "normalized-graphs.json.gz", **ident(compressed)})
        core._write_json(output / "capture.json", receipt)
        return receipt
    except Exception as error:
        receipt.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        core._write_json(output / "capture.json", receipt)
        raise


def verify(root, old_root, home, head, output, mode="local"):
    need(mode in ("local", "hosted"), "unreviewed verification mode")
    core._fresh_output(output, root, old_root)
    capture_dir = output.with_name(output.name + ".commands")
    core._fresh_output(capture_dir, root, old_root)
    arch, hosting = core.prior.hosted_binding(root, head, mode)
    doc, graphs = authority(root)
    old, current, binding = verify_documents(root, old_root, head, doc)
    archives = archive_union(old, current, home)
    need(archives == doc["registry_archives"], "locked registry archives differ")
    receipt = _new_capture(capture_dir, root, old_root, home, mode)
    try:
        receipt["source_before"] = binding
        receipt["runner_sources_before"] = _runner_sources(root, require_runners=True)
        receipt["tools_before"] = core._tool_paths()
        receipt["versions"] = core._versions(capture_dir, receipt, root, home)
        actual = core._actual_graphs(capture_dir, receipt, root, old_root, home)
        need(actual == graphs, "actual locked eight-graph set differs")
        targets = {}
        for period, base, commit in (("old", old_root, OLD), ("current", root, head)):
            for family in ("workspace", "fuzz"):
                for graph_mode in ("default", "all"):
                    key = period + "_" + family + "_" + graph_mode
                    targets[key] = (core.v49.verify_target_bytes(base, base, commit, actual[key])
                                    if family == "workspace" else
                                    core.verify_fuzz_targets(base, base, commit, actual[key]))
                    need(targets[key] == (479 if family == "workspace" else 416), "bound target count differs")
        need(verify_documents(root, old_root, head, doc) == (old, current, binding), "source interval changed")
        receipt["source_after"] = binding
        need(authority(root) == (doc, graphs) and archive_union(old, current, home) == archives,
             "authority/archive interval changed")
        receipt["runner_sources_after"] = _runner_sources(root, require_runners=True)
        receipt["tools_after"] = core._tool_paths()
        need(receipt["runner_sources_after"] == receipt["runner_sources_before"]
             and receipt["tools_after"] == receipt["tools_before"], "runner/tool interval changed")
        need(_source_tree_admission(root, old_root) == head
             and core.prior.hosted_binding(root, head, mode) == (arch, hosting)
             and not git(root, "status", "--porcelain=v1", "--untracked-files=no"), "Git/hosted interval changed")
        core._readback_commands(capture_dir, receipt)
        receipt.update(status="PASS_EXACT_COMMITTED_V62_METADATA_CAPTURE", metadata_command_count=8,
                       exact_committed_current_qualified=True)
        capture_identity = core._write_json(capture_dir / "capture.json", receipt)
        report = {"schema": SCHEMA, "status": "CURRENT_V62_WORKSPACE_AND_FUZZ_LOCKED_METADATA_PASS_NOT_NATIVE_QUALIFICATION",
                  "mode": mode, "hosted_interval": hosting, "metadata_host_architecture": arch,
                  "historical_v61_qualifies_current": False, "v59_authority_used": False,
                  "native_execution_qualified": False, "physical_arm64_qualified": False,
                  "fuzz_execution_qualified": False, "sqlite_writer_qualified": False,
                  "production_activation": False, "whole_chain_native": False,
                  "source_binding": binding, "graphs": {key: summary(graph) for key, graph in actual.items()},
                  "target_files_bound": targets, "registry_archives": archives,
                  "manifest_transition": doc["manifest_transition"], "target_transition": doc["target_transition"],
                  "supplemental_transition": doc["supplemental_transition"],
                  "baseline_binding": doc["baseline_binding"], "graph_transition": doc["graph_transition"],
                  "capture": {"path": str(capture_dir / "capture.json"), **capture_identity}}
        output.parent.mkdir(parents=True, exist_ok=True)
        core._write_json(output, report, exclusive=True)
        return report
    except Exception as error:
        receipt.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        core._write_json(capture_dir / "capture.json", receipt)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--historical-root", type=Path, required=True)
    parser.add_argument("--cargo-home", type=Path, required=True)
    parser.add_argument("--head")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("generate", "local", "hosted"), default="local")
    args = parser.parse_args()
    root, old_root, home = (path.resolve(strict=True) for path in (args.root, args.historical_root, args.cargo_home))
    if args.mode == "generate":
        need(args.head is None, "generation cannot claim exact committed-current qualification")
        report = generate(root, old_root, home, args.output.absolute())
    else:
        need(args.head is not None, "exact current head required")
        report = verify(root, old_root, home, args.head, args.output.absolute(), args.mode)
    print(report["status"])


if __name__ == "__main__":
    main()
