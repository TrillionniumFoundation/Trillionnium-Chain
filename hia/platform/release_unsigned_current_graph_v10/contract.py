"""Fresh V66 source admission retaining every unsigned Release execution obligation.

Eleven real historical checkouts supply four retained graph domains and the
main source/product identities. Native donor/original domains and V1-V9
stay unchanged.
"""
from __future__ import annotations
import hashlib
import importlib
import json
import os
import re
import subprocess
from pathlib import Path
import shutil
import stat
import tomllib
import types

from hia.platform.release_unsigned_full_v3 import contract as retained

DONOR, ORIGINAL = retained.DONOR, retained.ORIGINAL
RUST_TREE, ORIGINAL_CONFIG_TREE = retained.RUST_TREE, retained.ORIGINAL_CONFIG_TREE
PLATFORM = retained.PLATFORM
NEW_PLATFORM = "hia/platform/release_unsigned_current_graph_v10"
SCHEMA = "trnm.release-unsigned-current-graph-domains.v10"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.v12"
GRAPH_SCHEMA = "trnm.current-native-input-source-graph.v66"
CURRENT_INPUTS = "scripts/ci/hia_exact_ci_inputs_v66.py"
CURRENT_BRIDGE = "scripts/ci/hia_exact_current_graph_v66.py"
CURRENT_GRAPH = "scripts/ci/hia_exact_ci_graph_v66.py"
METADATA_SCHEMA = "trnm.current-native-input-default-metadata.v66"
BASELINE_ENV = "TRNM_HIA_CURRENT_GRAPH_BASELINE_ROOT"
BASELINE_COMMIT = "bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48"
BASELINE_TREE = "7dcbaee45bb3e432ceb4c96816874d952a24fba4"

SOURCE_PARENT_ENV = "TRNM_HIA_CURRENT_GRAPH_SOURCE_PARENT_ROOT"
INCOMING_ENV = "TRNM_HIA_CURRENT_GRAPH_INCOMING_ROOT"
PHASE2_ENV = "TRNM_HIA_CURRENT_GRAPH_PHASE2_ROOT"
CURRENT_COMPAT = "scripts/ci/hia_current_graph_compat_v66.py"
ROOT_PARAMETERS = (('baseline', 'baseline_root', 'TRNM_HIA_CURRENT_GRAPH_BASELINE_ROOT'), ('source_parent', 'source_parent_root', 'TRNM_HIA_CURRENT_GRAPH_SOURCE_PARENT_ROOT'), ('incoming', 'incoming_root', 'TRNM_HIA_CURRENT_GRAPH_INCOMING_ROOT'), ('publication_parent', 'publication_parent_root', 'TRNM_HIA_CURRENT_GRAPH_PUBLICATION_PARENT_ROOT'), ('subreaper', 'subreaper_root', 'TRNM_HIA_CURRENT_GRAPH_SUBREAPER_ROOT'), ('T', 'bounded_root', 'TRNM_HIA_CURRENT_GRAPH_BOUNDED_ROOT'), ('S', 'arm_child_root', 'TRNM_HIA_CURRENT_GRAPH_ARM_CHILD_ROOT'), ('D', 'subreaper_parent_root', 'TRNM_HIA_CURRENT_GRAPH_SUBREAPER_PARENT_ROOT'), ('N', 'node_parent_root', 'TRNM_HIA_CURRENT_GRAPH_NODE_PARENT_ROOT'), ('phase2', 'phase2_root', 'TRNM_HIA_CURRENT_GRAPH_PHASE2_ROOT'), ('predecessor', 'predecessor_root', 'TRNM_HIA_CURRENT_GRAPH_PREDECESSOR_ROOT'))
ROOT_ENVS = {role: variable for role, argument, variable in ROOT_PARAMETERS}
HISTORICAL_DOMAINS = {
 "baseline":{"head":"bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48","tree":"7dcbaee45bb3e432ceb4c96816874d952a24fba4","version":62,"baseline":"phase2","metadata_commands":8,
 "artifacts":{
 "scripts/ci/hia_exact_ci_graph_v62.py":(35127,"6f9cc9cefb93d66a488ab0b85ec9864e5b7e46c925270c71b176542c5ef47ba4"),
 "config/pon/hia-current-cargo-graph-v62.json":(540210,"2e07e0f1a2dc3d903864706d768afe8d11b84bc3009f1a2d8919776fac97e046"),
 "hia/qualification/current-cargo-graph-v62/normalized-graphs.json.gz":(522754,"43094c624f023b1cefc2fefa3b6e55946aea1c02b00e8d3d38dd6c72877a58da")}},
 "source_parent":{"head":"b2db49104fc746e3af1fffae045edd2bee45eb9d","tree":"64163625ddc886cb2c3fd95b36838887ec7174d2","version":63,"baseline":"baseline","metadata_commands":12,
 "artifacts":{
 "scripts/ci/hia_exact_ci_graph_v63.py":(97295,"479b24f560272b34e30750ae775189749d2f1c823ec7cea0eb1f0ca307588d8b"),
 "config/pon/hia-current-cargo-graph-v63.json":(984865,"29ea4c4250d9341ce691d5067c05c79775224f345a8cdf5b68452d2125774320"),
 "hia/qualification/current-cargo-graph-v63/normalized-graphs.json.gz":(801186,"cc0ba600c8fc0cae8e7bb6951e7fd0dd834799d83e0061ee560b363e16dea7e6")}},
 "incoming":{"head":"ef8b3d4c758e222b0cc156601f94078e5a90ef65","tree":"bf32eda9cc5a185c8bc6ba7a595b228594a102cf","version":62,"baseline":"phase2","metadata_commands":8,
 "artifacts":{
 "scripts/ci/hia_exact_ci_graph_v62.py":(41643,"e310ce9bf21517408499ee5a11968fed29b095368ef5162cbc1c457bea11937e"),
 "config/pon/hia-current-cargo-graph-v62.json":(516672,"7aeec1842999f5ae32d2836e423884dbdf2b181536a77bdd55b7df676843a467"),
 "hia/qualification/current-cargo-graph-v62/normalized-graphs.json.gz":(522749,"610729f4bd162bbef68fff3e802d3b3699daa1d41e850a6cf50c0516af92e107")}},
}

HISTORICAL_DOMAINS['node_parent'] = {'head': '825a83e79108ec509cdd21e20d318c9f91711945', 'tree': 'ee389c1f8c3e0580cb474b3f5a94e75fe34ebf03', 'artifacts': {'scripts/ci/hia_exact_ci_graph_v64.py': (31848, '0280e58f538e8285808039f765bd6fc3c0c613f56754f63931c80d1574d3c22c'), 'config/pon/hia-current-cargo-graph-v64.json': (1225453, 'b592c2f5cd87d3d43d248d69e676860f99f29ce3bcc45820d3427d2004feee51'), 'hia/qualification/current-cargo-graph-v64/normalized-graphs.json.gz': (801186, 'cc0ba600c8fc0cae8e7bb6951e7fd0dd834799d83e0061ee560b363e16dea7e6')}, 'version': 64, 'baseline': 'baseline', 'metadata_commands': 12, 'nested_metadata_commands': 28}

PHASE2_COMMIT = "56eb81595334cead1980e5efc7a1370cd2175728"
PHASE2_TREE = "1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6"
HISTORICAL_COMMITS = {'baseline': ('bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48', '7dcbaee45bb3e432ceb4c96816874d952a24fba4'), 'incoming': ('ef8b3d4c758e222b0cc156601f94078e5a90ef65', 'bf32eda9cc5a185c8bc6ba7a595b228594a102cf'), 'publication_parent': ('c25420bb252970e1b00b7637c73fe3459746e36a', '612397b7d267e180d8980b560047fbdf7ee34fe2'), 'source_parent': ('b2db49104fc746e3af1fffae045edd2bee45eb9d', '64163625ddc886cb2c3fd95b36838887ec7174d2'), 'subreaper': ('44e57314582ce9f48838fcda498a0435b8bb89e2', '35055da034968d267bc13e8ae982acd47c8640e5'), 'D': ('73dd84052af66917fa35d9e193fc95a748272200', '38c23052dad9aa621c67b777946bfa5b6c8c141f'), 'N': ('825a83e79108ec509cdd21e20d318c9f91711945', 'ee389c1f8c3e0580cb474b3f5a94e75fe34ebf03'), 'S': ('346c5b06f8ed9e6ca99beb10f70a17a974268c18', 'e8d6626edb10940d4a28f12824003cfbc33da4f8'), 'T': ('2f608a091f3bdb7b4354d57871c59dd819b4c89c', '4328e20c9108d8fac38ab3d3b4ba92fcd3f745d8'), 'phase2': ('56eb81595334cead1980e5efc7a1370cd2175728', '1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6'), 'predecessor': ('059d803645cc4d5c5c185d654ce031dcdb662e48', '487a13061c8cecfd96cdad5b86c4937c5debf906')}

SELECTED_GRAPHS = {
    "current_executor_profile_only": ("executor-profile-only", "trnm-executor", False),
    "current_executor_native_both": ("executor-native-both", "trnm-executor", True),
    "current_bench_profile_only": ("bench-profile-only", "trnm-bench", False),
    "current_bench_native_both": ("bench-native-both", "trnm-bench", True),
}
GRAPH_KEYS = frozenset(period + "_" + family + "_" + mode
    for period in ("old", "current") for family in ("workspace", "fuzz") for mode in ("default", "all")) | frozenset(SELECTED_GRAPHS)
RETAINED_V3 = {
    "hia/platform/release_unsigned_full_v3/contract.py": {
        "bytes": 5166, "sha256": "530aba7902112d1d2ce8e541246de761008895580dff19b3411985a3df27f1d0"},
    "hia/platform/release_unsigned_full_v3/current.py": {
        "bytes": 18778, "sha256": "0d866cef2171d7021ec0e6f80e3b49c5b6b1ec14d416e80a816716f12007621d"},
    "scripts/ci/hia_release_unsigned_full_v3.py": {
        "bytes": 20982, "sha256": "ff855f8a9039e85364228e63bb4ba7888e508143df9aac03070caa5047c20f62"},
}
RETAINED_V4 = {'hia/platform/release_unsigned_current_graph_v4/__init__.py': {'bytes': 80, 'sha256': '12b5b43d2ada8c982615136a9aac79a8af6cfa36d0d411347bbf95a87da25bee'}, 'hia/platform/release_unsigned_current_graph_v4/contract.py': {'bytes': 10681, 'sha256': '3ecd5a17da417163e20e287cf8110e5221a568cf2141efa26b3817ac9a161bc6'}, 'hia/platform/release_unsigned_current_graph_v4/current.py': {'bytes': 19212, 'sha256': '1307442c4dbee4bd7751ecdf4641fe3ec7143b472a883ad83d99e1d5bae44c2a'}, 'hia/platform/release_unsigned_current_graph_v4/README.md': {'bytes': 5317, 'sha256': 'd70cd1a949b8915a21ab269e954f9b54bcca5a8bab2e85ae54834b3c0c455e1c'}, 'scripts/ci/hia_release_unsigned_full_v4.py': {'bytes': 24441, 'sha256': '40ddc340b1e70a50f9a9047b56cb472b348317dbfa6a6e4d9a3c2dffedbb37be'}, 'scripts/ci/test_hia_release_unsigned_full_v4.py': {'bytes': 18646, 'sha256': '40e81115b8980c54c38760b017e0595c9746359aa0fca413064beafe02ee7d07'}}
RETAINED_PUBLIC_V5 = {'hia/platform/release_unsigned_current_graph_v5/README.md': {'bytes': 3237, 'sha256': '8dd12247c6b1608ff5074d537a6e67e05424bdffaf4273adeed1e59da1ce79b9'}, 'hia/platform/release_unsigned_current_graph_v5/__init__.py': {'bytes': 61, 'sha256': 'a7ae5baece81472dbca765d47207a2bfe1e599dd0688bbd69c8af26511d0e4ca'}, 'hia/platform/release_unsigned_current_graph_v5/contract.py': {'bytes': 9632, 'sha256': '845214f43883891b571de0cb2030b444c0744fec500f1c1aae69eb7232ecb2c7'}, 'hia/platform/release_unsigned_current_graph_v5/current.py': {'bytes': 159, 'sha256': 'b01f13ce53462ce11e65fc2d9ac1ef7fa6734e44d03800b4b718f675ed753f0a'}, 'scripts/ci/hia_release_unsigned_full_v5.py': {'bytes': 366, 'sha256': '31b88cde3846bf23d1581d6dae58e14a5687e9142a62b47a0c117533f41d1b6e'}, 'scripts/ci/test_hia_release_unsigned_full_v5.py': {'bytes': 7958, 'sha256': '1589d113da8c68c521c0a3a0df65bb575cef8fab4a97b6e20a4fa29acdb0b171'}, '.github/workflow-history/exact-source-v1/release-unsigned-current-graph-v5.yml': {'bytes': 8640, 'sha256': 'f7c8e336a29ec496ec8b2bc9224aec199d8ea00a75413c9250a816ba74ab376a'}}
PUBLIC_V5_HEAD = "dca41bf0a11451e7e19f01f49708eae26124713a"
RETAINED_V6 = {
    "hia/platform/release_unsigned_current_graph_v6/__init__.py": {
        "bytes": 73,
        "sha256": "f248f57ac73280d105f015658a8b5cd99bdc34e89ecbde1f0ed0732ce7727a4f"
    },
    "hia/platform/release_unsigned_current_graph_v6/contract.py": {
        "bytes": 14070,
        "sha256": "5c59b6d21efeb469ffaa20251336d00b0dc942f811ee5644604c2c28e119fb62"
    },
    "hia/platform/release_unsigned_current_graph_v6/current.py": {
        "bytes": 19213,
        "sha256": "c03a7a81fb9bdedf638086bfcd7ac110cdcd68746f80d48ec4797ba7586fbe4e"
    },
    "hia/platform/release_unsigned_current_graph_v6/README.md": {
        "bytes": 2498,
        "sha256": "07619205ce2edbb2c1242a068ba48994398e6488868efe6b6921d8c8fc3fbe2b"
    },
    "scripts/ci/run_current_profile_v42_release_unsigned_current_v6.py": {
        "bytes": 24448,
        "sha256": "5cecb04507f9cb01c6c8198b6643614226e19aaa72e602023124b57920e1a085"
    },
    "scripts/ci/test_hia_release_unsigned_current_v6.py": {
        "bytes": 14986,
        "sha256": "22dba92db32f9bbba85ee4da866b04d7ecf600f95e1d7adf7ee9c6407d851f5c"
    }
}
RETAINED_V7 = {
    ".github/workflows/hia-release-unsigned-current-graph-v7.yml": {
        "bytes": 13103,
        "sha256": "31d581b17fd0bd82f484482892a99204f3affc11e6d3d404e74ab062ecb814c7"
    },
    "scripts/ci/run_current_profile_v63_release_unsigned_current_v7.py": {
        "bytes": 24390,
        "sha256": "429c6f5dd1b7865e23b80c8922587b88103c840a75260140dbd9bd4b3c4df556"
    },
    "hia/platform/release_unsigned_current_graph_v7/contract.py": {
        "bytes": 27279,
        "sha256": "325df86238967f82dbc925e0b9895d9dfea140883bff7b1671f8181fde6f5e17"
    },
    "hia/platform/release_unsigned_current_graph_v7/source-transition.json": {
        "bytes": 8053,
        "sha256": "da13f7207172965989194af042aaa36138c3b6e11325168d5844c31dacb2bff1"
    },
    "hia/platform/release_unsigned_current_graph_v7/current.py": {
        "bytes": 19191,
        "sha256": "a8d96aab923851870eebfff36c6b09608ec60d16b1b89ed9eec2be7654e5ea68"
    },
    "hia/platform/release_unsigned_current_graph_v7/README.md": {
        "bytes": 3318,
        "sha256": "bf5aac78ef3ab9e39cd52a386470afcd24b59ff802ab57f0a6b5097f11094b5f"
    },
    "hia/platform/release_unsigned_current_graph_v7/__init__.py": {
        "bytes": 67,
        "sha256": "16813e3f95158705403821b7c8864d62e88372cc8694a5e69c42a904de7f5667"
    },
    "scripts/ci/test_hia_release_unsigned_current_v7.py": {
        "bytes": 17540,
        "sha256": "238b9c82dd00af929b84dd395e92a71fb33d6c20373fa90828d42006287e9f86"
    }
}
RETAINED_V8 = {'.github/workflows/hia-release-unsigned-current-graph-v8.yml': {'bytes': 26813, 'sha256': '8ec05c82a68eb94f0b2de0e03820f7fa6720bd6b500a5912a05b90dea4c294c7'}, 'hia/platform/release_unsigned_current_graph_v8/README.md': {'bytes': 5292, 'sha256': 'ff12cc7791a42d0b78b22ffc8920bc6978b3737315936c0703d12bae379adf1a'}, 'hia/platform/release_unsigned_current_graph_v8/__init__.py': {'bytes': 72, 'sha256': '0c3cb8d5571bfe91707be740efd999550275c08396f5ff43628596ef530035de'}, 'hia/platform/release_unsigned_current_graph_v8/contract.py': {'bytes': 37185, 'sha256': '7e34b0c3a8418455023e7dfc3633f97835ad6d9a68d299d551dc3047905dc6eb'}, 'hia/platform/release_unsigned_current_graph_v8/current.py': {'bytes': 19191, 'sha256': '13863658cf30ab2874946ff0e7b86971786c848d4fcb013aa7fa6c1794564c30'}, 'hia/platform/release_unsigned_current_graph_v8/source-transition.json': {'bytes': 12151, 'sha256': 'a7302d3c3f9880109410ef9e49bdd76fee9a77505b12846cee11ff29431f6a23'}, 'scripts/ci/run_current_profile_v64_release_unsigned_current_v8.py': {'bytes': 28898, 'sha256': 'b53a87774a52971ef457b18c38ce38be6570d1fd5b4203da93450f2f2d79f781'}, 'scripts/ci/test_hia_release_unsigned_current_v8.py': {'bytes': 34843, 'sha256': '0b4e801a708ed17af235d09b7f13bf5ba6576ff27dfafedb03fefd9e2fc639de'}}
RETAINED_V9 = {".github/workflows/hia-release-unsigned-current-graph-v9.yml":{"bytes":30194,"sha256":"10607e5c19d7e4fb75adf72ad7870e69fe9a16885514d40f02d6514582678bfb"},"hia/platform/release_unsigned_current_graph_v9/README.md":{"bytes":6795,"sha256":"ace33f481e1b1c3f36155c4e2f61f6afb5655c7bf599438647248f89bb463262"},"hia/platform/release_unsigned_current_graph_v9/__init__.py":{"bytes":71,"sha256":"5439a290366655036636e800b83ff533548f0e159fa8a51ca42dcaf282de0fc4"},"hia/platform/release_unsigned_current_graph_v9/contract.py":{"bytes":48960,"sha256":"868b71052e24aee3477d137dc2875b13cd5133bc1f54719b3061ae205de76a10"},"hia/platform/release_unsigned_current_graph_v9/current.py":{"bytes":19009,"sha256":"7016f0175237ef93a64543acb3b953102e700646e3c62c383458952bc54d842d"},"hia/platform/release_unsigned_current_graph_v9/source-transition.json":{"bytes":9129,"sha256":"8a45597bdadde347aa3ab1c1b2b7bf8785e3ee6964e6da6058029226426d8b5c"},"scripts/ci/run_current_profile_v65_release_unsigned_current_v9.py":{"bytes":30412,"sha256":"78f29211ebeb050403b6ceaf11a9abb85ba179267b1f2af7006495953a18f8dd"},"scripts/ci/test_hia_release_unsigned_current_v9.py":{"bytes":53729,"sha256":"d83acd95fbfd1f3bf6ddb13108ea11cc19406f3598128e2c2c0a213ff8f765e6"}}
OWN_FILES = (
    NEW_PLATFORM + "/__init__.py", NEW_PLATFORM + "/contract.py",
    NEW_PLATFORM + "/current.py", NEW_PLATFORM + "/README.md",
    "scripts/ci/hia_release_unsigned_full_v4.py",
    "scripts/ci/test_hia_release_unsigned_full_v4.py",
    ".github/workflows/release-unsigned-source-pair-v3.yml",
    CURRENT_INPUTS, "scripts/ci/hia_exact_ci_python.py", "scripts/ci/test_hia_exact_ci_python.py",
    "scripts/ci/hia_exact_ci_graph_v32.py",
    "scripts/ci/hia_exact_ci_graph_v33.py", "scripts/ci/test_hia_exact_ci_graph_v33.py",
    'scripts/ci/hia_current_graph_compat_v37.py',
    'scripts/ci/test_hia_current_graph_compat_v37.py',
    'scripts/ci/hia_exact_ci_graph_v37.py',
    'scripts/ci/test_hia_exact_ci_graph_v37.py',
    'scripts/ci/test_hia_exact_ci_inputs_v37.py',
)
OWN_FILES = (*OWN_FILES, *RETAINED_V4, *RETAINED_PUBLIC_V5,
    "scripts/ci/hia_current_profile_v42.py", "scripts/ci/hia_current_profiles_v42.json",
    "scripts/ci/hia_current_profile_adapters_v42.json",
    "scripts/ci/hia_current_graph_compat_v42.py",
    "scripts/ci/hia_exact_ci_graph_v42.py", "scripts/ci/test_hia_exact_ci_graph_v42.py",
    "scripts/ci/test_hia_release_unsigned_current_v6.py",
    ".github/workflows/hia-current-profiles-v42.yml",
    "scripts/ci/run_current_profile_v42_release_unsigned_current_v6.py")
OWN_FILES = tuple(dict.fromkeys((*OWN_FILES, *RETAINED_V6, *RETAINED_V7, *RETAINED_V8, *RETAINED_V9, CURRENT_COMPAT,
    CURRENT_BRIDGE, CURRENT_GRAPH,
    "scripts/ci/run_current_profile_v66_release_unsigned_current_v10.py",
    "scripts/ci/test_hia_release_unsigned_current_v10.py",
    NEW_PLATFORM + "/source-transition.json",
    ".github/workflows/hia-release-unsigned-current-graph-v10.yml")))
require, identity, save, read, canonical = (
    retained.require, retained.identity, retained.save, retained.read, retained.canonical)
tooling, tools_snapshot = retained.tooling, retained.tools_snapshot
graph_admission, save_domains = retained.graph_admission, retained.save_domains


def retained_sources(root):
    root = Path(root).resolve(strict=True)
    require(Path(retained.__file__).resolve(strict=True) ==
            root / "hia/platform/release_unsigned_full_v3/contract.py",
            "Retained V3 contract came from another actual producer")
    observed = {}
    for name, expected in {**RETAINED_V3, **RETAINED_V4, **RETAINED_PUBLIC_V5, **RETAINED_V6, **RETAINED_V7, **RETAINED_V8, **RETAINED_V9}.items():
        observed[name] = identity(root / name)
        require(observed[name] == expected, "Unchanged retained Release source differs: " + name)
    return observed


def legacy(root):
    """Keep the complete original helper/reader return pair unchanged."""
    retained_sources(root)
    return retained.legacy(root)


def capture_domains(root, donor, expected_head, helper):
    """Compose a new domain record around the unchanged original V3 admission."""
    preserved = retained.capture_domains(root, donor, expected_head, helper)
    sources = retained_sources(root)
    require(all(preserved["producer"]["sources"].get(name) == expected
                for name, expected in sources.items()), "V3 helper escaped the actual producer interval")
    require(all(name in preserved["producer"]["sources"] for name in OWN_FILES),
            "The complete current-graph qualification source is not committed")
    return {
        "schema": SCHEMA,
        "producer": preserved["producer"], "hia_donor": preserved["hia_donor"],
        "relation": preserved["relation"],
        "retained_v3_admission": {
            key: value for key, value in preserved.items()
            if key not in ("producer", "hia_donor", "relation")},
        "retained_v3_v4_sources": sources,
        "retained_public_v5_sources": {name: sources[name] for name in RETAINED_PUBLIC_V5},
        "public_v5_historical_head": PUBLIC_V5_HEAD,
        "retained_current_v6_sources": {name: sources[name] for name in RETAINED_V6},
        "retained_current_v7_sources": {name: sources[name] for name in RETAINED_V7},
        "retained_current_v8_sources": {name: sources[name] for name in RETAINED_V8},
        "retained_current_v9_sources": {name: sources[name] for name in RETAINED_V9},
        "required_historical_commits": HISTORICAL_COMMITS,
        "required_graph_baseline_commit": BASELINE_COMMIT,
        "required_graph_baseline_tree": BASELINE_TREE,
        "qualifier_sources": {name: preserved["producer"]["sources"][name] for name in OWN_FILES},
        "old_qualification_relabelled": False, "old_module_globals_modified": False,
        "original_reference_commit": ORIGINAL, "hia_donor_commit": DONOR,
    }


def canonical_value(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()


def data_identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def same_value(left, right):
    return canonical_value(left) == canonical_value(right)


def _pin(value):
    require(type(value) is dict and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and value["bytes"] >= 0
            and type(value["sha256"]) is str
            and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None,
            "Exact byte-count/SHA256 identity required")
    return value



def _canonical_root_value(value):
    require(type(value) is str and Path(value).is_absolute()
            and Path(value).as_posix() == value and ".." not in Path(value).parts,
            "Canonical absolute historical root required")
    return Path(value)


def validate_historical_domains(graph):
    roots = graph["historical_roots"]
    require(type(roots) is dict and set(roots) == set(ROOT_ENVS),
            "All eleven exact historical root roles are required")
    paths = {"current": _canonical_root_value(graph["source_root"]),
             **{role: _canonical_root_value(value) for role, value in roots.items()}}
    for role, path in paths.items():
        for other, second in paths.items():
            if role != other:
                require(path != second and not path.is_relative_to(second)
                        and not second.is_relative_to(path),
                        "Current and historical roots must be physically independent")
    require(graph["historical_root"] == roots["baseline"]
            and graph["phase2_commit"] == PHASE2_COMMIT and graph["phase2_tree"] == PHASE2_TREE,
            "Phase2 or C1 historical identity differs")
    domains = graph["historical_domains"]
    require(type(domains) is dict and set(domains) == set(HISTORICAL_DOMAINS),
            "Exactly four retained historical graph domains are required")
    for role, spec in HISTORICAL_DOMAINS.items():
        record = domains[role]
        require(type(record) is dict and set(record) == {
                    "head", "tree", "artifacts", "source_maps", "normalized_payload"}
                and record["head"] == spec["head"] and record["tree"] == spec["tree"],
                "Frozen historical domain commit/tree or fields differ: " + role)
        _pin(record["source_maps"])
        _pin(record["normalized_payload"])
        artifacts = record["artifacts"]
        require(type(artifacts) is dict and set(artifacts) == set(spec["artifacts"]),
                "Complete historical runner/authority/archive roster required: " + role)
        for name, expected in spec["artifacts"].items():
            canonical(name)
            value = artifacts[name]
            require(type(value) is dict and set(value) == {"bytes", "sha256", "git_blob"}
                    and type(value["git_blob"]) is str
                    and re.fullmatch(r"[0-9a-f]{40}", value["git_blob"]) is not None,
                    "Historical artifact requires its exact Git blob identity")
            _pin({key: value[key] for key in ("bytes", "sha256")})
            require((value["bytes"], value["sha256"]) == expected,
                    "Frozen historical artifact differs: " + role + "/" + name)
    return roots


def validate_graph_descriptor(graph):
    """Validate readback structure; fresh V66 binding supplies actual authority."""
    fields = {"schema", "source_root", "expected_head", "source_tree",
              "historical_commit", "historical_tree", "historical_root",
              "authority", "normalized_graph_archive", "full_source_binding",
              "reader_closure", "default_normalized_graph", "producer_lock",
              "workspace_members", "locked_registry_packages", "resolved_registry_packages",
              "native_execution_qualified", "whole_chain_native", "graph_keys",
              "normalized_graphs", "selected_consumers", "authority_graph_count",
              "metadata_capture_contract", "historical_roots", "historical_domains",
              "phase2_commit", "phase2_tree", "main_source_epoch", "current_product_inputs"}
    require(type(graph) is dict and set(graph) == fields
            and graph["schema"] == GRAPH_SCHEMA
            and graph["historical_commit"] == BASELINE_COMMIT
            and graph["historical_tree"] == BASELINE_TREE,
            "Release V10 requires the exact V66 descriptor and genuine C1 baseline")
    for key in ("expected_head", "source_tree"):
        require(type(graph[key]) is str and re.fullmatch(r"[0-9a-f]{40}", graph[key]) is not None,
                "Exact committed current graph identity required")
    for key in ("source_root", "historical_root"):
        value = graph[key]
        require(type(value) is str and Path(value).is_absolute()
                and Path(value).as_posix() == value and ".." not in Path(value).parts,
                "Canonical actual graph source roots required")
    source, baseline = Path(graph["source_root"]), Path(graph["historical_root"])
    require(source != baseline and not source.is_relative_to(baseline)
            and not baseline.is_relative_to(source), "Independent C1 graph baseline required")
    for key, expected in (("workspace_members", 30), ("locked_registry_packages", 162),
                          ("resolved_registry_packages", 157), ("authority_graph_count", 12)):
        require(type(graph[key]) is int and graph[key] == expected,
                "Current graph integer roster differs: " + key)
    require(graph["native_execution_qualified"] is False and graph["whole_chain_native"] is False,
            "Source graph admission cannot claim native execution")
    require(type(graph["graph_keys"]) is list and graph["graph_keys"] == sorted(GRAPH_KEYS)
            and type(graph["normalized_graphs"]) is dict
            and set(graph["normalized_graphs"]) == GRAPH_KEYS,
            "All twelve graph identities are required")
    for pin in graph["normalized_graphs"].values():
        _pin(pin)
    for key in ("authority", "normalized_graph_archive", "full_source_binding",
                "default_normalized_graph", "producer_lock", "main_source_epoch", "current_product_inputs"):
        _pin(graph[key])
    require(same_value(graph["default_normalized_graph"],
                       graph["normalized_graphs"]["current_workspace_default"]),
            "Default graph identity differs from complete authority")
    require(type(graph["reader_closure"]) is dict and graph["reader_closure"],
            "Complete executed reader closure required")
    for name, pin in graph["reader_closure"].items():
        canonical(name)
        _pin(pin)
    require(type(graph["selected_consumers"]) is dict
            and set(graph["selected_consumers"]) == set(SELECTED_GRAPHS),
            "All four selected consumer graph roles are required")
    for key, (role, consumer, both) in SELECTED_GRAPHS.items():
        wanted = "local:crates/" + consumer + "@0.1.0"
        expected = {"role": role, "consumer": consumer,
                    "normalized_graph": graph["normalized_graphs"][key],
                    "resolve_root": wanted, "workspace_default_members": [wanted],
                    "executor_features": ["hia-profile-native"] + (["hia-schedule-native"] if both else [])}
        require(same_value(graph["selected_consumers"][key], expected),
                "Selected consumer role/feature identity differs: " + key)
    require(same_value(graph["metadata_capture_contract"],
                       {"metadata_commands": 12, "tool_version_commands": 2, "raw_streams": 28}),
            "Complete authority capture scope differs")
    validate_historical_domains(graph)
    canonical_value(graph)
    return {"input_schema": INPUT_SCHEMA, "graph_schema": GRAPH_SCHEMA,
            "metadata_schema": METADATA_SCHEMA, "data_only_readback": True}


def _git(root, *arguments):
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.check_output(["/usr/bin/git", "--no-replace-objects", *arguments],
        cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)


def _committed_source(root, expected_head, name):
    path = root / name
    before = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1 and before.st_size <= 8 << 20,
            "Ordinary committed input admission source required")
    raw = path.read_bytes()
    stamp = lambda value: (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                            value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    require(stamp(path.lstat()) == stamp(before) and len(raw) == before.st_size,
            "Current input source changed during read")
    entries = [row for row in _git(root, "ls-tree", "-z", expected_head, "--", name).split(b"\0") if row]
    require(len(entries) == 1, "Unique committed current input source required")
    header, filename = entries[0].split(b"\t", 1)
    mode, kind, oid = header.decode().split()
    observed = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                            usedforsecurity=False).hexdigest()
    require(filename.decode() == name and kind == "blob" and mode in ("100644", "100755")
            and observed == oid and bool(before.st_mode & 0o111) == (mode == "100755"),
            "Current input source bytes or executable mode differ from actual Git")
    return raw


def current_input_reader(root, expected_head):
    """Load committed compat and its fresh V66 input reader; never use repo pyc."""
    root = Path(root).resolve(strict=True)
    require(type(expected_head) is str and re.fullmatch(r"[0-9a-f]{40}", expected_head)
            and _git(root, "rev-parse", "HEAD").decode().strip() == expected_head,
            "Immutable actual current producer head required")
    compat_raw = _committed_source(root, expected_head, CURRENT_COMPAT)
    compat = types.ModuleType("release_unsigned_v10_committed_compat")
    compat.__file__ = str(root / CURRENT_COMPAT)
    compat.__package__ = ""
    exec(compile(compat_raw, compat.__file__, "exec", dont_inherit=True), compat.__dict__)
    module = compat.load_reader(root, expected_head)
    require(module.__file__ == str(root / CURRENT_INPUTS) and module.SCHEMA == INPUT_SCHEMA
            and module.BASELINE_ENV == BASELINE_ENV
            and module.SOURCE_PARENT_ENV == SOURCE_PARENT_ENV
            and module.INCOMING_ENV == INCOMING_ENV and module.PHASE2_ENV == PHASE2_ENV
            and module.ROOT_PARAMETERS == ROOT_PARAMETERS
            and all(callable(getattr(module, name, None)) for name in
                    ("source_snapshot", "producer_graph", "load_inputs", "verified_imports",
                     "revalidate_producer_graph", "validate_producer_metadata"))
            and _committed_source(root, expected_head, CURRENT_COMPAT) == compat_raw,
            "Current V66 input reader source or public contract changed")
    return module

def baseline_checkout(root, baseline_root):
    root, baseline = Path(root).resolve(strict=True), Path(baseline_root).resolve(strict=True)
    require(root != baseline and not root.is_relative_to(baseline)
            and not baseline.is_relative_to(root), "Separate genuine C1 checkout required")
    require(_git(baseline, "rev-parse", "HEAD").decode().strip() == BASELINE_COMMIT
            and _git(baseline, "rev-parse", "HEAD^{tree}").decode().strip() == BASELINE_TREE,
            "Release V10 baseline is not the genuine C1 commit/tree")
    return baseline



def historical_checkouts(root, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, phase2_root, predecessor_root):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root
            and _git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root),
            "Actual canonical producer top-level required")
    provided = dict(zip(ROOT_ENVS, (baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, phase2_root, predecessor_root)))
    paths = {}
    for role, value in provided.items():
        path = Path(value)
        require(path.is_absolute() and path.resolve(strict=True) == path,
                "Canonical genuine historical checkout required: " + role)
        paths[role] = path
        head, tree = HISTORICAL_COMMITS[role]
        require(_git(path, "rev-parse", "--show-toplevel").decode().strip() == str(path)
                and _git(path, "rev-parse", "HEAD").decode().strip() == head
                and _git(path, "rev-parse", "HEAD^{tree}").decode().strip() == tree
                and not _git(path, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
                "Genuine clean historical commit/tree required: " + role)
    all_paths = {"current": root, **paths}
    for role, path in all_paths.items():
        for other, second in all_paths.items():
            if role != other:
                require(path != second and not path.is_relative_to(second)
                        and not second.is_relative_to(path), "Independent actual historical checkouts required")
    return paths


def graph_checkouts(root, graph):
    validate_graph_descriptor(graph)
    return historical_checkouts(root, *(graph["historical_roots"][role] for role in ROOT_ENVS))


def bind_graph_roots(graph, root, expected_head, paths):
    require(graph["source_root"] == str(Path(root).resolve(strict=True))
            and graph["expected_head"] == expected_head
            and same_value(graph["historical_roots"], {role: str(path) for role, path in paths.items()}),
            "Current Release graph belongs to another actual source or historical root")
    return graph


def producer_graph(root, expected_head, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, phase2_root, predecessor_root):
    paths = historical_checkouts(root, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, phase2_root, predecessor_root)
    reader = current_input_reader(root, expected_head)
    with reader.verified_imports(root, expected_head):
        graph, _ = reader.producer_graph(root, expected_head, *paths.values())
    validate_graph_descriptor(graph)
    return bind_graph_roots(graph, root, expected_head, paths)

def revalidate_current_graph(root, expected_head, graph, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, phase2_root, predecessor_root):
    validate_graph_descriptor(graph)
    paths = historical_checkouts(root, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, phase2_root, predecessor_root)
    bind_graph_roots(graph, root, expected_head, paths)
    reader = current_input_reader(root, expected_head)
    with reader.verified_imports(root, expected_head):
        after = reader.revalidate_producer_graph(root, expected_head, graph, *paths.values())
    require(same_value(after, graph), "Complete current Release graph changed")
    return bind_graph_roots(after, root, expected_head, paths)

def prepared_history_matches(prepared, environment, paths):
    """Compare typed prepared fields using the real reader's argument names."""
    return (type(prepared) is dict and type(environment) is dict and type(paths) is dict
            and set(paths) == set(ROOT_ENVS)
            and all(type(prepared.get("graph_" + argument)) is str
                    and type(environment.get(variable)) is str
                    and prepared["graph_" + argument] == str(paths[role])
                    and environment[variable] == str(paths[role])
                    for role, argument, variable in ROOT_PARAMETERS))


def load_current_inputs(path, root, expected_head, graph):
    paths = graph_checkouts(root, graph)
    bind_graph_roots(graph, root, expected_head, paths)
    reader = current_input_reader(root, expected_head)
    with reader.verified_imports(root, expected_head):
        prepared, env = reader.load_inputs(path, root, expected_head)
    require(type(prepared) is dict and prepared.get("schema") == INPUT_SCHEMA
            and prepared.get("status") == "PASS" and prepared.get("expected_head") == expected_head
            and same_value(prepared.get("producer_graph"), graph)
            and type(prepared.get("workspace_members")) is int
            and prepared["workspace_members"] == graph["workspace_members"]
            and prepared_history_matches(prepared, env, paths),
            "Prepared V12 inputs belong to another complete V66 source graph")
    validate_current_metadata_report(graph, prepared["producer_metadata"])
    return prepared, env

def validate_current_metadata(root, graph, metadata, env):
    paths = graph_checkouts(root, graph)
    bind_graph_roots(graph, root, graph["expected_head"], paths)
    reader = current_input_reader(root, graph["expected_head"])
    with reader.verified_imports(root, graph["expected_head"]):
        observed = reader.validate_producer_metadata(
            root, graph["expected_head"], graph, metadata, env["CARGO_HOME"], *paths.values())
    validate_current_metadata_report(graph, observed)
    return observed

def validate_current_metadata_report(graph, observation):
    """Readback binds exact V66 typed values; actual admission remains fresh."""
    selected = validate_graph_descriptor(graph)
    fields = {"schema", "expected_head", "source_graph", "normalized_graph",
              "workspace_members", "resolved_registry_packages", "locked_registry_packages",
              "locked_archives", "metadata_value_verified", "raw_command_receipt_required",
              "registry_extracted_sources_verified", "native_execution_qualified", "historical_domains",
              "main_source_epoch", "current_product_inputs"}
    require(type(observation) is dict and set(observation) == fields
            and observation["schema"] == METADATA_SCHEMA
            and observation["expected_head"] == graph["expected_head"]
            and same_value(observation["source_graph"], data_identity(canonical_value(graph)))
            and same_value(observation["normalized_graph"], graph["default_normalized_graph"])
            and same_value(observation["historical_domains"],
                           data_identity(canonical_value(graph["historical_domains"])))
            and same_value(observation["main_source_epoch"], graph["main_source_epoch"])
            and same_value(observation["current_product_inputs"], graph["current_product_inputs"]),
            "Exact current graph/default metadata identity pair required")
    for key in ("workspace_members", "resolved_registry_packages", "locked_registry_packages"):
        require(type(observation[key]) is int and observation[key] == graph[key],
                "Current metadata integer roster differs: " + key)
    require(observation["metadata_value_verified"] is True
            and observation["raw_command_receipt_required"] is True
            and observation["registry_extracted_sources_verified"] is False
            and observation["native_execution_qualified"] is False,
            "Metadata receipt scope or qualification flags differ")
    require(type(observation["locked_archives"]) is dict
            and len(observation["locked_archives"]) == graph["locked_registry_packages"],
            "Complete official locked archive identities required")
    for name, pin in observation["locked_archives"].items():
        canonical(name)
        require("/" not in name and name.endswith(".crate"), "Canonical official archive name required")
        _pin(pin)
    return selected


def metadata_command_snapshot(root, output, cargo, metadata):
    """Bind the actual complete metadata to its original command and raw bytes."""
    directory = output / "commands/complete-locked-metadata"
    command = read(directory / "command.json")
    raw = (directory / "stdout.raw").read_bytes()
    stderr = (directory / "stderr.raw").read_bytes()
    executable = Path(cargo).resolve(strict=True)
    require(command["argv"] == [str(executable), "metadata", "--locked", "--offline",
            "--format-version=1", "--manifest-path", str(root / "trillionnium/Cargo.toml")]
            and command["cwd"] == str(root / "trillionnium")
            and type(command["exit_code"]) is int and command["exit_code"] == 0
            and command["timed_out"] is False
            and command["timeout_seconds"] == 60
            and command["tool_before"] == command["tool_after"] == identity(executable)
            and command["stdout"] == {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            and command["stderr"] == {"bytes": len(stderr), "sha256": hashlib.sha256(stderr).hexdigest()},
            "Actual current Cargo metadata command or output changed")
    require(read(directory / "stdout.raw") == metadata,
            "The current graph was not the complete retained actual Cargo output")
    return {leaf: identity(directory / leaf) for leaf in ("command.json", "stdout.raw", "stderr.raw")}


def registry_snapshot(root, metadata, directory, env, graph):
    """Keep complete graph checks plus the original full cached-source/archive reader."""
    current_metadata = validate_current_metadata(root, graph, metadata, env)
    lock = (root / "trillionnium/Cargo.lock").read_bytes()
    require({"bytes": len(lock), "sha256": hashlib.sha256(lock).hexdigest()} == graph["producer_lock"],
            "Current lock differs from the complete admitted graph")
    locked = {(row["name"], row["version"]): row
              for row in tomllib.loads(lock.decode())["package"]}
    packages = {(row["name"], row["version"]): row for row in metadata["packages"]}
    require(set(packages) <= set(locked) and len(packages) == len(metadata["packages"])
            and all(row["source"] == locked[key].get("source") for key, row in packages.items()),
            "Current resolved graph differs from the complete admitted lock")
    home = Path(env["CARGO_HOME"]).resolve(strict=True)
    for row in packages.values():
        if row["source"] is not None:
            require(row["source"] == "registry+https://github.com/rust-lang/crates.io-index"
                    and Path(row["manifest_path"]).resolve(strict=True).is_relative_to(home / "registry/src"),
                    "Resolved dependency has a foreign source")
    gate = importlib.import_module("hia.tests.test_worker_commitment_hash")
    require(Path(gate.__file__).resolve(strict=True) == root / "hia/tests/test_worker_commitment_hash.py",
            "Original dependency source reader came from another producer")
    directory.mkdir(parents=True, exist_ok=True)
    resolved = gate.registry_inputs(metadata, lock, directory)
    archives = {}
    for (name, version), row in locked.items():
        if "source" not in row:
            continue
        require(row["source"] == "registry+https://github.com/rust-lang/crates.io-index",
                "Locked dependency has a foreign source")
        label = name + "-" + version + ".crate"
        paths = list((home / "registry/cache").glob("*/" + label))
        require(len(paths) == 1 and identity(paths[0])["sha256"] == row["checksum"],
                "Actual official locked archive differs: " + label)
        retained_archive = directory / label
        if not retained_archive.exists():
            shutil.copyfile(paths[0], retained_archive)
        require(identity(retained_archive) == identity(paths[0]),
                "Retained official locked archive differs: " + label)
        archives[label] = identity(retained_archive)
    require(len(archives) == 162 and len(resolved) == 157,
            "Complete current locked or active registry roster changed")
    return {"schema": "trnm.release-unsigned-current-registry.v10",
            "all_locked_archives": archives, "resolved_registry_sources": resolved,
            "actual_default_metadata": current_metadata,
            "current_producer_graph": graph,
            "original_registry_source_reader_unchanged": True,
            "original_28_package_admission_modified": False}


RETAINED_OBSERVER_SOURCES = {
    "hia/platform/release_unsigned_full_v1/fixtures.py": {
        "bytes": 9444, "sha256": "b479c26bf114c53f86aa258de900474e825d0032a7b2a1c45c45946def456727"},
    "hia/platform/release_unsigned_full_v1/observe.py": {
        "bytes": 16519, "sha256": "553fe358a522ce821ca82dab7282085ebaff01bbc82108b97dec2ccf673f6fe9"},
}
RETAINED_FIXTURE_MODULE = "release_unsigned_v10_bound_retained_fixtures"
RETAINED_FIXTURE_IMPORTS = ("Case", "OUTPUT_BYTES", "full_cases", "small_cases", "write_fixture")


def retained_observer_sources(root, expected_head):
    """Bind the two unchanged original files to this actual committed checkout."""
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root
            and _git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
            and type(expected_head) is str
            and re.fullmatch(r"[0-9a-f]{40}", expected_head) is not None
            and _git(root, "rev-parse", "HEAD").decode().strip() == expected_head,
            "Retained observer needs its actual canonical source root and full HEAD")
    rows = {}
    for name, pin in RETAINED_OBSERVER_SOURCES.items():
        path = root / name
        before = path.lstat()
        stamp = lambda value: (
            value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_uid, value.st_gid, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
        raw = _committed_source(root, expected_head, name)
        require(stamp(path.lstat()) == stamp(before) and data_identity(raw) == pin,
                "Unchanged complete original observer source required: " + name)
        rows[name] = {"raw": raw, "physical": stamp(before)}
    require(_git(root, "rev-parse", "HEAD").decode().strip() == expected_head,
            "Retained observer source HEAD changed while reading")
    return rows


def retained_observer(root, expected_head=None):
    """Compile the two exact Git sources in isolated, explicitly bound modules.

    Only the original five-name bare fixtures import is routed privately. The
    original import machinery handles every other import. No ambient fixtures
    entry, repository bytecode, old module global or finder policy is changed.
    The temporary private fixture entry is needed by the original dataclass;
    it is removed on every outcome without replacing another owner's module.
    """
    import builtins
    import contextlib
    import sys

    @contextlib.contextmanager
    def held():
        actual_root = Path(root)
        head = expected_head
        if head is None:
            head = _git(actual_root, "rev-parse", "HEAD").decode().strip()
        before = retained_observer_sources(actual_root, head)
        require(RETAINED_FIXTURE_MODULE not in sys.modules,
                "Fresh private retained fixture module required")
        fixture_path = actual_root / PLATFORM / "fixtures.py"
        observer_path = actual_root / PLATFORM / "observe.py"
        fixture = types.ModuleType(RETAINED_FIXTURE_MODULE)
        fixture.__file__ = str(fixture_path)
        fixture.__package__ = ""
        fixture.__builtins__ = dict(vars(builtins))
        observer = types.ModuleType("release_unsigned_v10_bound_retained_observer")
        observer.__file__ = str(observer_path)
        observer.__package__ = ""
        normal_import = builtins.__import__
        original_error = None
        exports = None

        def exact_import(name, globals=None, locals=None, fromlist=(), level=0):
            if name == "fixtures":
                require(type(level) is int and level == 0
                        and type(fromlist) is tuple and fromlist == RETAINED_FIXTURE_IMPORTS
                        and globals is observer.__dict__ and locals is observer.__dict__,
                        "Only the original exact retained fixtures import is admitted")
                require(sys.modules.get(RETAINED_FIXTURE_MODULE) is fixture
                        and fixture.__file__ == str(fixture_path),
                        "Private retained fixture dependency was replaced")
                return fixture
            return normal_import(name, globals, locals, fromlist, level)

        observer.__builtins__ = dict(vars(builtins), __import__=exact_import)
        sys.modules[RETAINED_FIXTURE_MODULE] = fixture
        try:
            exec(compile(before[(Path(PLATFORM) / "fixtures.py").as_posix()]["raw"],
                         str(fixture_path), "exec", dont_inherit=True), fixture.__dict__)
            exports = {name: getattr(fixture, name) for name in RETAINED_FIXTURE_IMPORTS}
            exec(compile(before[(Path(PLATFORM) / "observe.py").as_posix()]["raw"],
                         str(observer_path), "exec", dont_inherit=True), observer.__dict__)
            require(all(getattr(observer, name) is value for name, value in exports.items())
                    and retained_observer_sources(actual_root, head) == before,
                    "Original observer did not bind the exact held fixture exports")
            yield observer, fixture
        except BaseException as error:
            original_error = error
            raise
        finally:
            failures = []
            try:
                require(retained_observer_sources(actual_root, head) == before,
                        "Retained observer full source/Git/physical interval changed")
                require(fixture.__file__ == str(fixture_path)
                        and observer.__file__ == str(observer_path),
                        "Retained observer module source location changed")
                if exports is not None:
                    require(all(getattr(fixture, name) is value
                                and getattr(observer, name, None) is value
                                for name, value in exports.items()),
                            "Retained observer dependency object changed")
            except BaseException as error:
                failures.append(repr(error))
            if sys.modules.get(RETAINED_FIXTURE_MODULE) is fixture:
                del sys.modules[RETAINED_FIXTURE_MODULE]
            else:
                failures.append("private retained fixture module has another owner; preserved")
            if failures:
                message = "Retained observer final binding checks: " + "; ".join(failures)
                if original_error is not None:
                    original_error.add_note(message)
                else:
                    raise ValueError(message)
    return held()
