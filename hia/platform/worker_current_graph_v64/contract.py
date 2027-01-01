"""Current V64 input/metadata admission for the retained Worker suites.

The V10 and V12 source files and native execution contracts remain unchanged.
This separate namespace binds actual current graph documents and preserves
the genuine donor transform, full original Worker/types gate and test rosters.
Current Worker/types and portability lineage are separate requirements; a
source/metadata route does not establish that either native role has passed.
"""
from __future__ import annotations

import ast
import copy
import json
import stat
from pathlib import Path
import subprocess
import sys

from hia.platform.worker_ingress_graph_v10 import contract as legacy
from scripts.ci import hia_current_graph_compat_current_v48_v64 as compat
from . import graph as cargo_graph
from . import current_lineage as worker_lineage, selection
from . import retained_source_epoch as retained_epoch

ROOT = Path(__file__).resolve().parents[3]
PLATFORM = "hia/platform/worker_current_graph_v64/"
CI_FILES = ('scripts/ci/run_current_profile_v48_v64_worker_current_v12.py',
 'scripts/ci/test_worker_current_graph_v12.py',
 'scripts/ci/run_current_profile_v48_v64_worker_current_v42.py',
 'scripts/ci/hia_current_profiles_current_v48_v64.py',
 'scripts/ci/hia_current_profiles_v42.json',
 'scripts/ci/hia_current_profile_adapters_current_v48_v64.json',
 '.github/workflows/hia-current-profiles-v42.yml',
 '.github/workflows/worker-current-graph-v11.yml',
 '.github/workflow-history/exact-source-v1/worker-current-graph-v11.yml',
 'scripts/ci/test_worker_retained_source_epoch_v64.py')
GRAPH_FILES = tuple("scripts/ci/" + name for name in (
    "hia_current_graph_compat_current_v48_v64.py", "hia_exact_ci_inputs_current_v48_v64.py",
    "hia_current_cargo_graph_v48_v64.py", "hia_exact_ci_graph_v63.py",
    "hia_current_v61_history_v1.py",
    "hia_current_graph_compat_v42.py", "hia_exact_ci_inputs_v42.py",
    "hia_exact_ci_graph_v42.py",
    "hia_exact_ci_graph_v41.py", "hia_exact_ci_graph_v40.py",
    "hia_exact_ci_graph_v39.py", "hia_exact_ci_graph_v37.py",
    "hia_exact_ci_graph_v33.py", "hia_exact_ci_graph_v32.py",
    "hia_exact_ci_python.py",
    "hia_current_source_successor_v64.py",
    "hia_current_cargo_graph_v48_v63.py",
    "hia_exact_ci_inputs_current_v48_v63.py",
    "hia_current_graph_compat_current_v48_v63.py",
)) + ("config/pon/hia-current-source-successor-v64.json",)
RETAINED_CONTEXT_FILES = {'hia/platform/worker_ingress_graph_v11/README.md': {'bytes': 4234,
                                                     'sha256': '4bf42dfdcaec8bf3f6d6b9dcf8d3460841695450e7521539509791fbe245aa77'},
 'hia/platform/worker_ingress_graph_v11/contract.py': {'bytes': 27430,
                                                       'sha256': '7399910d3c058ef284ecd44bd774f33b33560f823f803386c460bb2700f06cd3'},
 'hia/platform/worker_ingress_graph_v11/package.py': {'bytes': 147,
                                                      'sha256': 'fe9e461490712b7e627c4fb392b3f3f39de89321aca25c1318290acab61d7053'},
 'hia/platform/worker_ingress_graph_v11/qualify.py': {'bytes': 147,
                                                      'sha256': 'ee9757790cb42a36877f0b5802dfad10e2a76ee89642edb55f22e5de975def8f'},
 'hia/platform/worker_ingress_graph_v11/worker.py': {'bytes': 145,
                                                     'sha256': '5f602557e257d4c7daa7c46c5fa5d2f9d06c5117672cf99bdd799e55887d206a'},
 'hia/platform/worker_ingress_current_graph_v42/README.md': {'bytes': 2568,
                                                             'sha256': '3ea33c43beca6bba87bedcf0ac431f127017c7ba6e85d64d61e4ca6534dc5f80'},
 'hia/platform/worker_ingress_current_graph_v42/__init__.py': {'bytes': 72,
                                                               'sha256': 'edcb6b4260d25e219c1990b0e81a3241313c398657a29f102f91989c4017d6d8'},
 'hia/platform/worker_ingress_current_graph_v42/contract.py': {'bytes': 9839,
                                                               'sha256': '14c6fdc3e0b31081344ea74752cec0f38f3b96ea2a8d62ac748aba9079694cef'},
 'hia/platform/worker_ingress_current_graph_v42/graph.py': {'bytes': 18718,
                                                            'sha256': 'c509c687dbf6eb3cc132d5b2fed1bbb4b98428e323ef0326855daa543d3f3cfe'},
 'hia/platform/worker_ingress_current_graph_v42/package.py': {'bytes': 10516,
                                                              'sha256': '65b5ebd31316a27dc37e6c9eb677b9d4ea8a856ae2c94ce5f4ab6b65ef4c0509'},
 'hia/platform/worker_ingress_current_graph_v42/qualify.py': {'bytes': 15987,
                                                              'sha256': 'afbf42ffbd02abfe7025b176e0aaae3f36fa40601e65a6bcfa86e94c8315fc69'},
 'hia/platform/worker_ingress_current_graph_v42/relations.py': {'bytes': 4118,
                                                                'sha256': '909cdfb2a9da90922d49c6c09f8b02638605eec30ea61b0bfef9f98c43c57fd1'},
 'hia/platform/worker_ingress_current_graph_v42/worker.py': {'bytes': 14815,
                                                             'sha256': 'c93ec6f8e61c9447c481a3b13e361c337f055c1c84eba0d5bbed7235c526daa8'},
 'scripts/ci/run_worker_current_graph_v11.py': {'bytes': 7343,
                                                'sha256': 'ada369d785eeda25c0e27f5e6372ad7af1d986c4a2de78a137925c01e78df6d4'},
 'scripts/ci/test_worker_current_graph_v11.py': {'bytes': 8221,
                                                 'sha256': '62ac1b9fbd8fc581a686e6b83f3e8405c0ee430e7bf6f3e3bad1386d0e1767cd'},
 'scripts/ci/run_current_profile_v42_worker_current_v42.py': {'bytes': 6054,
                                                              'sha256': '98f31941506bf852da7a80782a6331766a4c5973be189174aec75280521463f7'},
 'scripts/ci/test_hia_worker_current_graph_v42.py': {'bytes': 12299,
                                                     'sha256': '0bc20dce24ff717a48ad1f8c4c763fdf508151c598606276ef1b89388a3e3d40'}}
RETAINED_V12_FILES = {'hia/platform/worker_ingress_current_graph_v12/README.md': {'bytes': 2007, 'sha256': '34c9ec17915aa3fb24c07e18f381d5771653c50e54a6bc537022c8d700d42127'}, 'hia/platform/worker_ingress_current_graph_v12/contract.py': {'bytes': 33949, 'sha256': '4cfc3d22d62e3de14ee3594c8a8e0bd8f70d868cf2852413787475c38417f166'}, 'hia/platform/worker_ingress_current_graph_v12/graph.py': {'bytes': 22064, 'sha256': '5a8cea67866841a54c56e9b61bfd06261f0786bd1feba8663e710953f19938f5'}, 'hia/platform/worker_ingress_current_graph_v12/package.py': {'bytes': 147, 'sha256': '7d5a56f21fae4146188193cdfb5966f1012a8b71d690c30fb4d8eb586971b7c8'}, 'hia/platform/worker_ingress_current_graph_v12/qualify.py': {'bytes': 147, 'sha256': 'bdb6cd5ccbfe3c9d21e3f073f0462fa0224580e4d6db61e2634702b4d9409092'}, 'hia/platform/worker_ingress_current_graph_v12/worker.py': {'bytes': 145, 'sha256': '29b29581a2c118c7b9b7d9658e3846830e7b7cd4fe8475a50bcb48ac6f5fea9b'}, 'scripts/ci/run_current_profile_v42_worker_current_v12.py': {'bytes': 6048, 'sha256': 'fe62553f5443e2d53b85843b7865359b83d52ad2a80938499af11b40ac019c26'}, 'scripts/ci/run_worker_current_graph_v12.py': {'bytes': 7917, 'sha256': 'cf492d0545d22c2976f2b59b81e7d65efd0affe32ef3e0abe0c9e1464e0432da'}}
RETAINED_FILES = {
    "contract": (27579, "15ddf6ae76dd8183f75c0a5b69bf51ce71677bf1c37940a0e21cdc3506523ad7"),
    "worker": (14585, "3e8674846ed33927117f636bf5c84004b2f09b3390f2e082f3e16efbaf46840c"),
    "package": (10436, "0f2c7f70940905e6002367869c89b436089d7387ea9f75add4248a5eed0aaa6c"),
    "qualify": (15977, "5b961c9fd2881df941f555f534b1dc1169ebdb5429b240fc374895bcd162653c"),
}
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.current-v48-v64"
GRAPH_SCHEMA = "trnm.generation-current-producer-graph.v48-v64"
TRANSFORM_SCHEMA = "trnm.worker-current-v64-donor-transform.v48-v64"
CURRENT_CHECKOUT_PATH = "hia/platform/worker_private_consumer_v3_qualification/checkout.py"
CURRENT_CHECKOUT_IDENTITY = {
    "bytes": 5545,
    "sha256": "402719e5bb89f6f78ca2ea27e166e523c8f63e9925cd6f6a834636a5ce1b1d56",
}
CURRENT_CHECKOUT_OLD_PREDICATE = 'parsed["packages"] == 28'
CURRENT_CHECKOUT_NEW_PREDICATE = (
    "_current_preflight(parsed, mode, proof, destination, commit, branch)")


CURRENT_CHECKOUT_OLD_SPARSE_WRITE = 'sparse.write_text(c.SPARSE)'
CURRENT_CHECKOUT_NEW_SPARSE_WRITE = 'sparse.write_text(_current_sparse)'
CURRENT_CHECKOUT_ARCHIVE_OWNER = "scripts/ci/hia_current_profiles_workflow_current_v48_v64.py"
CURRENT_CHECKOUT_ARCHIVE_OWNER_IDENTITY = {
    "bytes": 32553,
    "sha256": "ffd9a0afac094dc2eee6b1678f92b36b06db7fc11f85e6c555e8076435959647",
}
CURRENT_CHECKOUT_ORIGINAL_SPARSE_IDENTITY = {
    "bytes": 224,
    "sha256": "d9ce8dcf7649fd9017151d02f222ed1e8215ec177c7c56293fcd74f9c3b729bf",
}


def current_checkout_archive_declarations(raw):
    """Read the existing exact archive declaration without executing its module."""
    legacy.require(type(raw) is bytes and legacy.identity(raw) == CURRENT_CHECKOUT_ARCHIVE_OWNER_IDENTITY,
                   "The current route archive declaration owner changed")
    assignments = [node for node in ast.parse(raw).body if isinstance(node, ast.Assign)
                   and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                   and node.targets[0].id == "CURRENT_ROUTE_ARCHIVE_INPUTS"]
    legacy.require(len(assignments) == 1, "The exact current archive declaration is absent")
    declarations = ast.literal_eval(assignments[0].value)
    legacy.require(type(declarations) is dict and len(declarations) == 35,
                   "The current checkout requires exactly the existing 35 archives")
    for name, row in declarations.items():
        legacy.require(type(name) is str and name.startswith("hia/qualification/")
                       and Path(name).as_posix() == name
                       and all(part not in ("", ".", "..") for part in name.split("/"))
                       and not any(char in name for char in "\r\n\\*!?[] ")
                       and not name.endswith("/"), "Unsafe current archive path")
        legacy.require(type(row) is dict and set(row) == {
                           "bytes", "sha256", "git_blob", "git_mode", "physical_mode"}
                       and type(row["bytes"]) is int and row["bytes"] > 0
                       and type(row["sha256"]) is str and len(row["sha256"]) == 64
                       and all(char in "0123456789abcdef" for char in row["sha256"])
                       and type(row["git_blob"]) is str and len(row["git_blob"]) == 40
                       and all(char in "0123456789abcdef" for char in row["git_blob"])
                       and row["git_mode"] == "100644" and row["physical_mode"] == "0644",
                       "Invalid exact current archive declaration: " + name)
    return declarations


def current_checkout_sparse(original_sparse, archive_owner):
    legacy.require(type(original_sparse) is str
                   and legacy.identity(original_sparse.encode()) == CURRENT_CHECKOUT_ORIGINAL_SPARSE_IDENTITY,
                   "The frozen V3 sparse-checkout prefix changed")
    declarations = current_checkout_archive_declarations(archive_owner)
    return original_sparse + "".join("/" + name + "\n" for name in declarations)


CURRENT_CHECKOUT_ARCHIVES = current_checkout_archive_declarations(
    legacy.read(ROOT, CURRENT_CHECKOUT_ARCHIVE_OWNER))
CI_FILES += (CURRENT_CHECKOUT_ARCHIVE_OWNER, *CURRENT_CHECKOUT_ARCHIVES)


INVENTORY = "config/portability-inventory-v1.json"
CURRENT_INVENTORY = {key: value for key, value in
    worker_lineage.load_relation()["portability"]["relation"]["after"].items()
    if key in ("bytes", "sha256")}
LINEAGE_FILES = ("lineage.py", "current_lineage.py", "epoch.py", "selection.py",
    "source-transition-e2ebe.json.gz", "source-transition-current.json.gz",
    "generated-source-successor.json", "selected-source-relation.json.gz",
    "retained_source_epoch.py", "retained-source-epoch-v1.json")
CARGO_DELTAS = frozenset(("trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-pon-node/Cargo.toml",
    "trillionnium/crates/trnm-service-settlement/Cargo.toml"))


def retained_bytes(name, root=ROOT):
    legacy.require(name in RETAINED_FILES, "Unknown retained Worker module")
    raw = legacy.read(root, "hia/platform/worker_ingress_graph_v10/" + name + ".py")
    size, digest = RETAINED_FILES[name]
    legacy.require(legacy.identity(raw) == {"bytes": size, "sha256": digest},
                   "The retained complete V10 source changed: " + name)
    return raw


DERIVATIONS = {'contract': (('OWN = "hia/platform/worker_ingress_graph_v10/"',
               'OWN = "hia/platform/worker_current_graph_v64/"'),
              ('("contract.py", "package.py", "worker.py", "qualify.py", "README.md"))',
               '("contract.py", "package.py", "worker.py", "qualify.py", "graph.py", "README.md")) '
               '+ CI_FILES + GRAPH_FILES + tuple(RETAINED_CONTEXT_FILES) + '
               'tuple("hia/platform/worker_ingress_graph_v10/" + name + ".py" for name in '
               'RETAINED_FILES) + tuple(OWN + name for name in LINEAGE_FILES)'),
              ('SCHEMA = "trnm.worker-current-component-graph-source-pair-qualification.v10"',
               'SCHEMA = "trnm.worker-current-v64-source-pair-qualification.v48-v64"'),
              ('PACKAGE_SCHEMA = "trnm.worker-current-component-graph-package.v10"',
               'PACKAGE_SCHEMA = "trnm.worker-current-v64-package.v48-v64"'),
              ('worker = original.bind_original_worker(root)',
               'worker = bind_current_worker(root, donor)'),
              ('                      | {SHARED} | set(core_source_names(data["graph_core"])))',
               '                      | {SHARED} | set(core_source_names(data["graph_core"])))\n'
               '    expected_names |= set(data["current_producer_graph"]["producer_manifests"]) | '
               'set(data["current_producer_graph"]["authority_sources"]) | '
               '{"trillionnium/Cargo.lock"}'),
              ('            "donor_source_catalogue": retained_inputs["donor_source_catalogue"],',
               '            "donor_source_catalogue": retained_inputs["donor_source_catalogue"],\n            "current_retained_source_epoch": retained_inputs["current_retained_source_epoch"],'),
              ('            "current_bytes_are_inverse_projection": False}',
               '            "current_bytes_are_inverse_projection": False,\n            "current_retained_source_epoch": inputs["current_retained_source_epoch"]}'),
              ('restored = transform.inverse(selected, root)',
               'restored = selected_inverse(selected)'),
              ('== historical["sources"][key], "Candidate inverse differs: " + key)',
               '== selection.load_relation()["current_reference"][key], "Candidate current inverse '
               'differs: " + key)')),
 'worker': (('c.original.bind_original_worker(c.ROOT)',
             'c.bind_current_worker(c.ROOT, donor, role=role)'),
            ('    try:\n        data = c.original.manifest(c.ROOT)',
             '    phase_metadata = None\n    try:\n        data = c.original.manifest(c.ROOT)'),
            ('        c.require(metadata["workspace_root"] == str(WORKSPACE)\n'
             '                  and len(metadata["workspace_members"]) == 28,\n'
             '                  "Actual locked workspace graph differs")',
             '        phase_metadata = c.current_metadata(c.ROOT, role, '
             'result["source_admission"],\n'
             '                                            metadata, cargo, env, commands)\n'
             '        result["current_v64_metadata"] = phase_metadata'),
            ('                      workspace_packages=28, locked_graph="PASS")',
             '                      workspace_packages=phase_metadata["workspace_members"], '
             'locked_graph="PASS")'),
            ('            c.require(result["source_admission"] == c.effective_admission(c.ROOT, '
             'role, donor),\n'
             '                      "The effective composed source admission changed during '
             'execution")',
             '            c.require(result["source_admission"] == c.effective_admission(c.ROOT, '
             'role, donor),\n'
             '                      "The effective composed source admission changed during '
             'execution")\n'
             '            if phase_metadata is not None:\n'
             '                result["current_v64_metadata"] = c.close_metadata(c.ROOT, role, '
             'phase_metadata)')),
 'package': (('c.package_sources(admission, core)', 'c.package_sources(admission, core, frozen)'),
             ('transform.preview(c.ROOT).items()',
              'c.preview_from_donor(c.ROOT, donor, output / "donor-transform.json").items()'),
             ('            graph_core=core,\n',
              '            graph_core=core,\n'
              '            current_producer_graph=admission["current_producer_graph"],\n'
              '            '
              'current_portability_relation=admission["current_portability_relation"],\n')),
 'qualify': (('    checkout.clone(commands, reference_root, root, parent,\n', '    c.clone_current_checkout(commands, reference_root, root, parent,\n'),
             ('        checkout.clone(commands, c.ROOT, reference_root, before["context"]["head"])', '        c.clone_current_checkout(commands, c.ROOT, reference_root, before["context"]["head"])'),
             ('def materialize(commands, reference, output, package_directory):',
              'def materialize(commands, reference, output, package_directory, donor):'),
             ('feature/chain-worker-current-graph-v10-qualified',
              'feature/chain-worker-current-graph-v64-qualified'),
             ('transform.materialize(reference_root, root, package_directory)',
              'c.materialize_current(reference_root, root, package_directory, donor)'),
             ('proof["schema"] == transform.SCHEMA', 'proof["schema"] == c.TRANSFORM_SCHEMA'),
             ('transform.admit(reference_root, root)',
              'c.admit_current(reference_root, root, donor, package_directory)'),
             ('c.original.bind_original_worker(c.ROOT)', 'c.bind_current_worker(c.ROOT, donor)'),
             ('hia.platform.worker_ingress_graph_v10.package',
              'hia.platform.worker_current_graph_v64.package'),
             ('hia.platform.worker_ingress_graph_v10.worker',
              'hia.platform.worker_current_graph_v64.worker'),
             ('materialize(commands, reference, output, output / "package")',
              'materialize(commands, reference, output, output / "package", donor)'))}


def derived_source(name, root=ROOT):
    raw = retained_bytes(name, root)
    if name == "worker":
        legacy.require(raw == legacy.phase_source(root),
                       "V10 phase no longer has its original V9 byte derivation")
    text = raw.decode("utf-8")
    for before, after in DERIVATIONS[name]:
        legacy.require(text.count(before) == 1, "Ambiguous V64 derivation: " + repr(before))
        text = text.replace(before, after, 1)
    return text.encode("utf-8")


def launcher(name):
    legacy.require(name in ("worker", "package", "qualify"), "Unknown Worker phase")
    return ('"""Execute the reviewed V64 derivation of the complete retained ' + name + '."""\n'
            'from . import contract\n\n'
            'contract.execute_derived(' + repr(name) + ', globals())\n').encode()


def execute_derived(name, namespace):
    legacy.require(namespace.get("__file__") is not None
                   and Path(namespace["__file__"]).resolve(strict=True) == ROOT / PLATFORM / (name + ".py")
                   and (ROOT / PLATFORM / (name + ".py")).read_bytes() == launcher(name),
                   "V64 phase must execute through its actual committed launcher")
    exec(compile(derived_source(name), str(ROOT / PLATFORM / (name + ".py"))
                 + " [reviewed V10 derivation]", "exec", dont_inherit=True), namespace)


# Definitions below execute only in this new module. Legacy module globals,
# ROOT, schemas, phase source and refusal predicates are left untouched.
exec(compile(derived_source("contract"), __file__ + " [reviewed V10 derivation]",
             "exec", dont_inherit=True), globals())
_retained_capture = capture
_retained_reference_admission = reference_admission
_retained_candidate_admission = candidate_admission
_retained_compare = compare


def phase_source(root):
    derived_source("worker", root)
    return launcher("worker")


def retained_context(root=ROOT):
    for name, expected in {**RETAINED_CONTEXT_FILES, **RETAINED_V12_FILES}.items():
        require(cargo_graph.same_json(identity(read(root, name)), expected),
                "A retained V11/V42 source changed: " + name)
    return {**RETAINED_CONTEXT_FILES, **RETAINED_V12_FILES}


def capture(root, role):
    retained_context(root)
    result = _retained_capture(root, role)
    for name in ("worker", "package", "qualify"):
        require(read(root, PLATFORM + name + ".py") == launcher(name), "V64 launcher drift: " + name)
    result["v64_derived_sources"] = {name: identity(derived_source(name, root)) for name in RETAINED_FILES}
    return result


def current_graph(root):
    root = Path(root).resolve(strict=True)
    admitted, command = cargo_graph.admit_reference_observation(root, module_root=ROOT)
    require(admitted["schema"] == GRAPH_SCHEMA, "Worker V64 requires its exact current graph")
    return admitted, command


def current_checkout_clone_source(raw):
    """Derive the current admission and its exact additional archive paths."""
    require(type(raw) is bytes and identity(raw) == CURRENT_CHECKOUT_IDENTITY,
            "The complete frozen V3 checkout source changed")
    text = raw.decode("utf-8")
    functions = [node for node in ast.parse(text).body
                 if isinstance(node, ast.FunctionDef) and node.name == "clone"]
    require(len(functions) == 1, "The frozen checkout clone definition changed")
    original_source = ast.get_source_segment(text, functions[0])
    require(original_source.count(CURRENT_CHECKOUT_OLD_PREDICATE) == 1
            and CURRENT_CHECKOUT_NEW_PREDICATE not in original_source,
            "The frozen checkout preflight predicate changed")
    require(original_source.count(CURRENT_CHECKOUT_OLD_SPARSE_WRITE) == 1
            and CURRENT_CHECKOUT_NEW_SPARSE_WRITE not in original_source,
            "The frozen checkout sparse-file write changed")
    current_source = original_source.replace(
        CURRENT_CHECKOUT_OLD_PREDICATE, CURRENT_CHECKOUT_NEW_PREDICATE, 1).replace(
        CURRENT_CHECKOUT_OLD_SPARSE_WRITE, CURRENT_CHECKOUT_NEW_SPARSE_WRITE, 1)
    restored = current_source.replace(CURRENT_CHECKOUT_NEW_SPARSE_WRITE,
                                      CURRENT_CHECKOUT_OLD_SPARSE_WRITE, 1).replace(
        CURRENT_CHECKOUT_NEW_PREDICATE, CURRENT_CHECKOUT_OLD_PREDICATE, 1)
    require(restored == original_source, "The complete checkout clone inverse changed")
    def calls(source):
        return [ast.dump(node, include_attributes=False)
                for node in ast.walk(ast.parse(source))
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "commands" and node.func.attr == "run"]
    require(calls(current_source) == calls(original_source),
            "An original checkout command or deadline changed")
    return current_source.encode("utf-8")


def validate_current_checkout_preflight(parsed, mode, proof, admitted, expected_head, branch):
    """Check the original report against an already replayed complete V64 graph."""
    require(type(expected_head) is str and len(expected_head) == 40
            and all(char in "0123456789abcdef" for char in expected_head),
            "The checkout needs an exact genuine producer head")
    require(type(admitted) is dict and admitted.get("schema") == GRAPH_SCHEMA
            and admitted.get("producer_head") == expected_head
            and type(admitted.get("workspace_members")) is int
            and admitted["workspace_members"] == 30
            and type(admitted.get("registry_packages")) is int
            and admitted["registry_packages"] == 162
            and all(admitted.get(name) is False for name in (
                "production_activation", "native_execution_qualified", "runtime_equivalence_claimed")),
            "The checkout has no exact current source authority")
    summary = admitted.get("current_graph_summaries", {}).get("workspace_default", {})
    fields = ("workspace_members", "packages", "active_registry_packages", "local_targets")
    require(type(summary) is dict and all(type(summary.get(name)) is int for name in fields)
            and tuple(summary[name] for name in fields) == (30, 187, 157, 481),
            "The complete checkout graph denominators changed")
    require(mode == ("--dev" if branch else "--audit")
            and (branch is None or type(branch) is str and bool(branch))
            and type(parsed) is dict and parsed.get("result") == "PASS"
            and parsed.get("mode") == mode and parsed.get("project") == "trillionnium-chain"
            and parsed.get("branch") == (branch or "")
            and type(parsed.get("packages")) is int
            and parsed["packages"] == admitted["workspace_members"]
            and parsed.get("remote_policy_mutated") is False
            and type(proof.returncode) is int and proof.returncode == 0 and proof.stderr == b"",
            "Actual V64 checkout preflight differs from its complete current graph")
    return True


def capture_current_checkout_archives(root, head):
    """Bind every added physical archive to the same genuine checkout HEAD."""
    root = Path(root).resolve(strict=True)
    require(cargo_graph.git(root, "rev-parse", "HEAD").decode().strip() == head,
            "The archive capture belongs to another actual HEAD")
    def observed(name):
        path = root / name
        def state(value):
            return {"device": value.st_dev, "inode": value.st_ino,
                    "mode": stat.S_IMODE(value.st_mode), "nlink": value.st_nlink,
                    "uid": value.st_uid, "gid": value.st_gid, "bytes": value.st_size,
                    "mtime_ns": value.st_mtime_ns, "ctime_ns": value.st_ctime_ns}
        before = state(path.lstat())
        raw, _ = retained_epoch.finite.read_exact(root, name, 0o644)
        require(state(path.lstat()) == before, "An archive physical identity changed: " + name)
        record = cargo_graph.source_identity(raw)
        expected_entry = ("100644 blob " + record["git_blob"] + "\t" + name + "\0").encode()
        require(cargo_graph.git(root, "ls-tree", "-z", head, "--", name) == expected_entry,
                "An archive differs from the real tracked HEAD blob or mode: " + name)
        return raw, record, before
    owner, owner_pin, owner_state = observed(CURRENT_CHECKOUT_ARCHIVE_OWNER)
    declarations = current_checkout_archive_declarations(owner)
    sources, physical = {}, {}
    for name, expected in declarations.items():
        _, actual, physical[name] = observed(name)
        require(actual == {key: expected[key] for key in ("bytes", "sha256", "git_blob")},
                "A current archive differs from its exact fixed source: " + name)
        sources[name] = {**actual, "git_mode": "100644", "physical_mode": "0644"}
    require(cargo_graph.git(root, "rev-parse", "HEAD").decode().strip() == head
            and observed(CURRENT_CHECKOUT_ARCHIVE_OWNER) == (owner, owner_pin, owner_state),
            "The current archive source interval changed")
    return {"schema": "trnm.worker-current-checkout-archive-capture.v1", "head": head,
            "source_count": 35, "sources": sources, "physical": physical,
            "declaration_owner": {"path": CURRENT_CHECKOUT_ARCHIVE_OWNER,
                                  **owner_pin, "physical": owner_state},
            "native_execution_qualified": False}


def clone_current_checkout(commands, source, destination, commit, *, branch=None):
    """Keep V3 Git operations while binding both real checkouts to current V64."""
    from hia.platform.worker_private_consumer_v3_qualification import checkout as frozen_checkout

    source, destination = Path(source).resolve(strict=True), Path(destination).resolve()
    require(Path(frozen_checkout.__file__).resolve(strict=True) == ROOT / CURRENT_CHECKOUT_PATH,
            "The retained checkout implementation belongs to another module root")
    raw = read(ROOT, CURRENT_CHECKOUT_PATH)
    clone_source = current_checkout_clone_source(raw)
    require(read(source, CURRENT_CHECKOUT_PATH) == raw,
            "The actual checkout source has another retained V3 implementation")

    def live_graph(root):
        admitted, observed = current_graph(root)
        context = observed.get("context", {})
        require(type(context) is dict and context.get("root") == str(root)
                and context.get("head") == commit and admitted.get("producer_head") == commit
                and type(context.get("tree")) is str and len(context["tree"]) == 40
                and all(char in "0123456789abcdef" for char in context["tree"])
                and observed.get("action") == "admit" and observed.get("exit_code") == 0
                and observed.get("timed_out") is False and observed.get("timeout_seconds") == 60,
                "The current checkout authority belongs to another actual Git context")
        return admitted, observed

    before_archives = capture_current_checkout_archives(source, commit)
    current_sparse = current_checkout_sparse(frozen_checkout.c.SPARSE,
                                            read(source, CURRENT_CHECKOUT_ARCHIVE_OWNER))
    before_graph, before_command = live_graph(source)
    save(commands.output / (destination.name + "-current-v64-checkout-before.json"), {
        "schema": "trnm.worker-current-v64-checkout-source-admission.v1",
        "status": "OBSERVED_BEFORE_CHECKOUT", "source": str(source),
        "destination": str(destination), "head": commit, "branch": branch,
        "retained_checkout": CURRENT_CHECKOUT_IDENTITY,
        "complete_producer_graph": before_graph, "source_authority_command": before_command,
        "complete_archive_capture": before_archives,
        "original_sparse_prefix": CURRENT_CHECKOUT_ORIGINAL_SPARSE_IDENTITY,
        "current_sparse_file": identity(current_sparse.encode()),
        "native_execution_qualified": False,
    })
    preflights = []

    def checked_preflight(parsed, mode, proof, actual_destination, actual_commit, actual_branch):
        require(not preflights and actual_destination == destination and actual_commit == commit
                and actual_branch == branch,
                "The current preflight belongs to another checkout invocation")
        checkout_archives = capture_current_checkout_archives(destination, commit)
        require(checkout_archives["sources"] == before_archives["sources"]
                and (destination / ".git/info/sparse-checkout").read_bytes() == current_sparse.encode(),
                "The cloned archive scope or exact sparse file changed")
        checkout_graph, checkout_command = live_graph(destination)
        require(cargo_graph.same_json(checkout_graph, before_graph)
                and checkout_command["context"]["tree"] == before_command["context"]["tree"],
                "The complete cloned source graph or genuine tree changed")
        validate_current_checkout_preflight(parsed, mode, proof, checkout_graph, commit, branch)
        preflights.append({"complete_checkout_graph": checkout_graph,
                           "complete_checkout_archives": checkout_archives,
                           "checkout_authority_command": checkout_command,
                           "preflight": parsed, "preflight_stdout": identity(proof.stdout),
                           "preflight_stderr": identity(proof.stderr)})
        return True

    namespace = {"Path": Path, "c": frozen_checkout.c,
                 "alternate_bytes": frozen_checkout.alternate_bytes,
                 "object_stores": frozen_checkout.object_stores,
                 "_current_preflight": checked_preflight, "_current_sparse": current_sparse}
    exec(compile(clone_source, str(ROOT / PLATFORM / "contract.py")
                 + " [reviewed frozen V3 clone derivation]", "exec", dont_inherit=True), namespace)
    namespace["clone"](commands, source, destination, commit, branch=branch)
    after_graph, after_command = live_graph(source)
    require(capture_current_checkout_archives(source, commit) == before_archives
            and capture_current_checkout_archives(destination, commit)
                == preflights[0]["complete_checkout_archives"]
            and (destination / ".git/info/sparse-checkout").read_bytes() == current_sparse.encode(),
            "The complete current archive interval changed")
    require(len(preflights) == 1 and cargo_graph.same_json(after_graph, before_graph)
            and after_command["context"] == before_command["context"]
            and read(ROOT, CURRENT_CHECKOUT_PATH) == read(source, CURRENT_CHECKOUT_PATH)
                == read(destination, CURRENT_CHECKOUT_PATH) == raw,
            "The complete actual checkout source interval changed")
    save(commands.output / (destination.name + "-current-v64-checkout-after.json"), {
        "schema": "trnm.worker-current-v64-checkout-source-admission.v1", "status": "PASS",
        "source": str(source), "destination": str(destination), "head": commit,
        "tree": before_command["context"]["tree"], "branch": branch,
        "retained_checkout": CURRENT_CHECKOUT_IDENTITY,
        "derived_clone": identity(clone_source),
        "original_sparse_prefix": CURRENT_CHECKOUT_ORIGINAL_SPARSE_IDENTITY,
        "current_sparse_file": identity(current_sparse.encode()),
        "added_exact_archive_paths": list(CURRENT_CHECKOUT_ARCHIVES),
        "source_authority_after": after_command, **preflights[0],
        "complete_source_graphs_equal": True, "source_interval_unchanged": True,
        "original_checkout_commands_and_deadlines_unchanged": True,
        "frozen_v3_source_modified": False, "native_execution_qualified": False,
    })


def require_current_inputs(prepared):
    selected = compat.input_profile(prepared)
    require(selected["input_schema"] == INPUT_SCHEMA
            and prepared["producer_graph"]["schema"] == GRAPH_SCHEMA,
            "Worker V64 requires its exact current V48/V64 input pair")
    compat.metadata_profile(prepared["producer_graph"], prepared["producer_metadata"])
    return selected


def portability_relation(root, donor):
    actual, historical = read(root, INVENTORY), read(donor, INVENTORY)
    lineage = worker_lineage.load_relation()
    relation = lineage["portability"]["relation"]
    expected = original.manifest(donor)["sources"][INVENTORY]
    require(identity(historical) == expected and identity(actual) == CURRENT_INVENTORY,
            "Actual or original portability identity changed")
    require(worker_lineage.apply_modified(historical, relation) == actual
            and worker_lineage.apply_modified(actual, relation, reverse=True) == historical,
            "The complete finite portability relation changed")
    before, after = worker_lineage.unique_json(historical), worker_lineage.unique_json(actual)
    require(set(before) == set(after)
            and all(before[key] == after[key] for key in before if key != "packages"),
            "A non-package portability field changed")
    added = [row for row in after["packages"] if row not in before["packages"]]
    require([row["package"] for row in added] == lineage["portability"]["added_packages"]
            and [row for row in after["packages"] if row not in added] == before["packages"]
            and all(row["migration_auxiliary"] is True
                    and row["consensus_authority"] is False
                    and row["production_activation"] is False for row in added),
            "The two exact auxiliary portability additions changed")
    return {"original": expected, "current": identity(actual), "added": added,
            "all_original_entries_unchanged": True, "complete_finite_inverse_verified": True,
            "production_activation": False}


def worker_entry_binding(historical, current):
    """Admit the entire real Git maps through the retained finite source relation."""
    return worker_lineage.bind_entry_maps(historical, current)


def bind_current_worker(root, donor, role="reference"):
    root, donor = Path(root).resolve(strict=True), Path(donor).resolve(strict=True)
    require(role in ("reference", "candidate"), "Unknown actual Worker source role")
    current = {"context": original.snapshot.context(root, role)}
    producer = producer_for(root, current)
    old = original.bind_original_worker(donor)
    entries = original.snapshot.tree_entries(producer)
    proof = worker_lineage.admit_files(donor, producer, old["git_entries"], entries)
    candidate = bind_selected_worker(root, producer, entries) if role == "candidate" else None
    admitted, command = current_graph(producer)
    return {"schema": "trnm.worker-current-v64-finite-source-binding.v48-v64",
            "role": role, "actual_context": current["context"],
            "current_authority_command": command, "original_donor_binding": old,
            "complete_worker_and_types_lineage": proof, "candidate_source_binding": candidate,
            "current_cargo_graph": admitted, "current_graph_relabelled_as_historical": False,
            "native_execution_qualified": False}


def bind_selected_worker(root, producer, producer_entries):
    """Keep the complete selected source and all original twenty artifact paths."""
    selected = selection.from_reference(producer)
    expected = worker_lineage.worker_entries(producer_entries)
    artifacts = set(transform.ARTIFACT_NAMES)
    require(not artifacts & (set(expected) | set(selected)),
            "Selected Worker artifact collides with a real source")
    for name, raw in selected.items():
        expected[name] = {"mode": "100644", "blob": worker_lineage.identity(raw)["git_blob"]}
    artifact_states = {}
    for name in sorted(artifacts):
        raw, artifact_states[name] = worker_lineage.read_exact(root, name, 0o644)
        expected[name] = {"mode": "100644", "blob": worker_lineage.identity(raw)["git_blob"]}
    actual = worker_lineage.worker_entries(original.snapshot.tree_entries(root))
    require(cargo_graph.same_json(actual, expected),
            "Complete actual candidate Worker/types/source/artifact Git map differs")
    states, sources = {}, {}
    for name, row in expected.items():
        raw, states[name] = worker_lineage.read_exact(root, name, int(row["mode"], 8) & 0o777)
        sources[name] = worker_lineage.identity(raw)
        require(sources[name]["git_blob"] == row["blob"],
                "Actual candidate Worker source differs from its Git blob: " + name)
        if name in selected:
            require(raw == selected[name], "Actual selected Worker bytes differ: " + name)
    for name, state in states.items():
        require(worker_lineage.file_state((root / name).lstat()) == state,
                "Actual candidate Worker source interval changed: " + name)
    require(all(states[name] == state for name, state in artifact_states.items()),
            "Actual artifact interval changed")
    require(selection.inverse(selected)
            == {name: read(producer, name) for name in selection.ORIGINALS},
            "Actual selected Worker inverse differs from its genuine producer")
    return {"entry_count": len(expected), "sources": sources,
            "selected_source_count": len(selected), "artifact_count": len(artifacts),
            "complete_selected_inverse_verified": True, "source_interval_unchanged": True,
            "native_execution_qualified": False}

def selected_inverse(payload):
    """Recover the exact current seven preimages; keep historical proof separately."""
    return selection.inverse(payload)


def producer_for(root, current):
    if current["context"]["role"] == "reference":
        return Path(root).resolve(strict=True)
    package = graph.read(Path(root) / transform.ARTIFACT_ROOT / "manifest.json")
    producer = Path(package["producer"]["root"]).resolve(strict=True)
    require(original.snapshot.context(producer, "reference") == package["producer"],
            "Candidate's actual V42 producer changed")
    require(original.snapshot.git(root, "show", "-s", "--format=%P", "HEAD").decode().strip()
            == package["producer"]["head"], "Worker candidate is not a genuine direct child")
    return producer


def frozen_inputs(root, donor, current, historical, *, restored=None):
    root, donor = Path(root), Path(donor)
    frozen = original.manifest(donor)
    require(original.manifest(root) == frozen, "The original private manifest/archive/binding changed")
    restored = {} if restored is None else restored
    producer = producer_for(root, current)
    admitted, _ = current_graph(producer)
    lineage = worker_lineage.load_relation()
    source_proof = worker_lineage.admit_files(
        donor, producer, original.snapshot.tree_entries(donor),
        original.snapshot.tree_entries(producer), lineage)
    portability_relation(root, donor)
    actual, recovered, historical_inputs = {}, {}, {}
    names, catalogue = source_names(root, donor, historical)
    epoch_proof = retained_epoch.admit(root, producer, donor, current, historical, admitted,
        git=original.snapshot.git, cargo_identity=cargo_graph.source_identity,
        same_json=cargo_graph.same_json, restored=restored)
    for name in names:
        graph.canonical(name)
        require(name in current["sources"] and name in historical["sources"], "Missing retained input: " + name)
        actual[name], expected = current["sources"][name], historical["sources"][name]
        observed = identity(restored[name]) if name in restored else actual[name]
        if name in frozen["sources"]:
            require(expected == frozen["sources"][name], "The donor changed a fixed private input: " + name)
        if name in CARGO_DELTAS or name in retained_epoch.CARGO_FILES:
            wanted = admitted["producer_lock"] if name.endswith("Cargo.lock") else admitted["producer_manifests"][name]
            actual_raw = restored[name] if name in restored else read(root, name)
            require(cargo_graph.same_json(cargo_graph.source_identity(actual_raw), wanted)
                    and observed == identity(actual_raw),
                    "Current Cargo bytes/Git blob differ from exact V64 admission: " + name)
        elif name == INVENTORY:
            require(observed == CURRENT_INVENTORY, "Current portability bytes differ")
        elif name in lineage["current_entries"]:
            wanted = source_proof["current_sources"][name]
            require(observed == {key: wanted[key] for key in ("bytes", "sha256")},
                    "Current retained Worker source differs from its complete lineage: " + name)
        elif name in retained_epoch.CHANGED_FILES:
            require(observed == epoch_proof["current_sources"][name]
                    and expected == epoch_proof["historical_sources"][name],
                    "Current retained source differs from its complete finite epoch: " + name)
        elif name != GRAPH:
            require(observed == expected, "A retained Worker input changed: " + name)
            if name not in restored:
                require(current["git_bindings"][name] == historical["git_bindings"][name],
                        "An unchanged Worker input has another Git identity: " + name)
        recovered[name], historical_inputs[name] = observed, expected
    for name, wanted in epoch_proof["support_sources"].items():
        require(current["sources"].get(name) == wanted,
                "Current support input differs from its actual captured HEAD: " + name)
        actual[name] = wanted
        recovered[name] = identity(restored[name]) if name in restored else wanted
    for name, wanted in source_proof["current_sources"].items():
        require(name in current["sources"], "Complete current Worker source is absent: " + name)
        actual[name] = current["sources"][name]
        observed = identity(restored[name]) if name in restored else actual[name]
        require(observed == {key: wanted[key] for key in ("bytes", "sha256")},
                "Current Worker source/inverse differs from its genuine producer: " + name)
        recovered[name] = observed
    for name, wanted in source_proof["historical_sources"].items():
        expected = {key: wanted[key] for key in ("bytes", "sha256")}
        require(historical["sources"].get(name) == expected,
                "Complete historical Worker source is absent or changed: " + name)
        historical_inputs[name] = expected
    require(set(restored) <= set(actual), "An inverse is outside the retained closure")
    return {"actual_sources": actual, "observed_current_or_inverse_identities": recovered,
            "historical_sources": historical_inputs, "frozen_manifest": original.MANIFEST_IDENTITY,
            "donor_source_catalogue": catalogue, "complete_worker_lineage": source_proof,
            "current_retained_source_epoch": epoch_proof,
            "current_bytes_relabelled_as_original": False}


def reference_admission(root, donor):
    result = _retained_reference_admission(root, donor)
    result["current_producer_graph"], result["current_v64_authority_command"] = current_graph(root)
    result["current_v64_producer_graph"] = result["current_producer_graph"]
    result["current_portability_relation"] = portability_relation(root, donor)
    return result


def candidate_admission(root, donor):
    result = _retained_candidate_admission(root, donor)
    package = graph.read(Path(root) / transform.ARTIFACT_ROOT / "manifest.json")
    producer = Path(package["producer"]["root"])
    require(package["current_producer_graph"] == current_graph(producer)[0]
            and package["current_portability_relation"] == portability_relation(root, donor),
            "Candidate's V42 graph or portability relation changed")
    result["current_producer_graph"] = package["current_producer_graph"]
    result["current_v64_producer_graph"] = result["current_producer_graph"]
    result["current_v64_producer"] = package["producer"]
    cargo_graph.document_pair(producer, root, result["current_producer_graph"],
                              selected_worker_manifest(root, producer))
    return result


def package_sources(admission, core, frozen):
    snapshot = admission["current_snapshot"]
    names = (set(admission["sources"]) | set(OWN_FILES) | {SHARED} | set(core_source_names(core))
             | set(admission["current_producer_graph"]["producer_manifests"])
             | set(admission["current_producer_graph"]["authority_sources"])
             | {"trillionnium/Cargo.lock"})
    require(435 <= len(names) <= 8192 and all(name in snapshot["sources"] for name in names),
            "Actual committed selected build-input roster differs")
    for name in names:
        graph.canonical(name)
    relation = selection.load_relation()
    require(frozen["schema"] == retained.PACKAGE_SCHEMA
            and frozen["candidate_sources"] == relation["historical_selected"],
            "Fresh original package differs from the actual historical selection")
    require(set(names) & set(relation["changes"]) == set(selection.ORIGINALS),
            "Current package overlap differs from the seven actual current originals")
    return {name: snapshot["sources"][name] for name in sorted(names)}


DONOR_TRANSFORM_PROGRAM = '''from pathlib import Path
import json
from hia.platform.worker_ingress_consumer_v9 import transform
root = Path.cwd().resolve(strict=True)
if transform.ROOT != root or Path(transform.__file__).resolve(strict=True) != root / "hia/platform/worker_ingress_consumer_v9/transform.py":
    raise ValueError("The original transform must run in its genuine donor")
selected = transform.preview(root)
restored = transform.inverse(selected, root)
print(json.dumps({"schema": transform.SCHEMA, "root": str(root), "sources": transform.sources(root),
    "payload_hex": {name: raw.hex() for name, raw in selected.items()},
    "originals": {name: transform.identity(raw) for name, raw in restored.items()}}, sort_keys=True))
'''


def decode_donor_payload(root, donor, historical, raw):
    data = original.original.unique_json(raw)
    require(set(data) == {"schema", "root", "sources", "payload_hex", "originals"}
            and data["schema"] == transform.SCHEMA and data["root"] == str(donor)
            and type(data["sources"]) is dict and data["sources"]
            and set(transform.ORIGINALS) <= set(data["sources"])
            and type(data["payload_hex"]) is dict
            and len(data["payload_hex"]) == transform.SOURCE_COUNT
            and set(data["originals"]) == set(transform.ORIGINALS), "Original transform domain differs")
    for name, wanted in data["sources"].items():
        graph.canonical(name)
        require(cargo_graph.same_json(historical["sources"].get(name), wanted)
                and cargo_graph.same_json(identity(read(donor, name)), wanted),
                "Original transform consumed an unbound donor input: " + name)
    payload = {}
    for name, encoded in data["payload_hex"].items():
        graph.canonical(name)
        require(type(encoded) is str, "Selected source payload is not canonical hexadecimal text")
        raw = bytes.fromhex(encoded)
        require(raw.hex() == encoded and name.startswith(transform.WORKER), "Noncanonical selected payload")
        payload[name] = raw
    inverse = transform.inverse(payload, donor)
    require(set(inverse) == set(transform.ORIGINALS) and all(
        identity(raw) == data["originals"][name] == historical["sources"][name]
        and read(donor, name) == raw for name, raw in inverse.items()),
        "The actual historical transform does not recover its seven originals")
    selected = selection.from_historical(payload, root)
    require(selection.historical_inverse(selected) == payload,
            "Current selection does not recover the actual complete historical transform")
    return selected, data


def preview_from_donor(root, donor, receipt):
    root, donor, receipt = (Path(p).resolve() for p in (root, donor, receipt))
    historical = donor_snapshot(donor)
    argv = [str(Path(sys.executable).resolve(strict=True)), "-B", "-c", DONOR_TRANSFORM_PROGRAM]
    expired = False
    try:
        process = subprocess.run(argv, cwd=donor, env=original.qualification_environment(),
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        code, stdout, stderr = process.returncode, process.stdout, process.stderr
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, expired = None, error.stdout or b"", error.stderr or b"", True
    Path(str(receipt) + ".stdout.raw").write_bytes(stdout)
    Path(str(receipt) + ".stderr.raw").write_bytes(stderr)
    record = {"schema": "trnm.worker-donor-transform-observation.v48-v64", "status": "FAIL",
        "argv": argv, "cwd": str(donor), "exit_code": code, "timed_out": expired, "timeout_seconds": 60,
        "stdout": identity(stdout), "stderr": identity(stderr), "donor": historical["context"],
        "legacy_transform_modified": False, "native_execution_qualified": False}
    save(receipt, record)
    require(code == 0 and not expired and stderr == b"", "Original donor transform failed: " + str(receipt))
    payload, data = decode_donor_payload(root, donor, historical, stdout)
    record.update(status="PASS", sources=data["sources"], originals=data["originals"],
                  selected={name: identity(raw) for name, raw in payload.items()})
    save(receipt, record)
    return payload


def observed_donor_payload(root, donor, package_directory):
    root, donor, directory = (Path(p).resolve(strict=True) for p in (root, donor, package_directory))
    receipt = graph.read(directory / "donor-transform.json")
    stdout = read(directory, "donor-transform.json.stdout.raw")
    stderr = read(directory, "donor-transform.json.stderr.raw")
    historical = donor_snapshot(donor)
    require(receipt["schema"] == "trnm.worker-donor-transform-observation.v48-v64"
            and receipt["status"] == "PASS" and type(receipt["exit_code"]) is int and receipt["exit_code"] == 0
            and receipt["timed_out"] is False and type(receipt["timeout_seconds"]) is int
            and receipt["timeout_seconds"] == 60
            and receipt["argv"] == [str(Path(sys.executable).resolve(strict=True)), "-B", "-c", DONOR_TRANSFORM_PROGRAM]
            and receipt["cwd"] == str(donor) and receipt["donor"] == historical["context"]
            and identity(stdout) == receipt["stdout"] and identity(stderr) == receipt["stderr"]
            and stderr == b"" and receipt["legacy_transform_modified"] is False,
            "Actual donor transform command or retained raw bytes differ")
    payload, data = decode_donor_payload(root, donor, historical, stdout)
    require(receipt["sources"] == data["sources"] and receipt["originals"] == data["originals"]
            and receipt["selected"] == {name: identity(raw) for name, raw in payload.items()},
            "Actual donor transform readback differs")
    package = graph.read(directory / "manifest.json")
    require(package["schema"] == PACKAGE_SCHEMA and package["producer"]["head"] ==
            original.snapshot.git(root, "rev-parse", "HEAD").decode().strip()
            and package["candidate_sources"] == receipt["selected"],
            "Donor transform evidence belongs to another actual current package")
    return payload


def materialize_current(reference, candidate, artifacts, donor):
    reference, candidate, artifacts = (Path(p).resolve(strict=True) for p in (reference, candidate, artifacts))
    require(reference != candidate, "Use distinct real current reference and candidate checkouts")
    before = capture(reference, "reference")
    require(capture(candidate, "reference")["sources"] == before["sources"], "Fresh candidate sources differ")
    effective = observed_donor_payload(reference, donor, artifacts)
    for name in effective:
        if name not in transform.ORIGINALS:
            require(not (candidate / name).exists(), "Generated source already exists: " + name)
    for name in transform.ARTIFACT_NAMES:
        require(not (candidate / name).exists(), "Generated artifact already exists: " + name)
    for name, raw in effective.items():
        path = candidate / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    for name in transform.ARTIFACT_NAMES:
        path = candidate / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(read(artifacts, Path(name).name))
    require({name: read(candidate, name) for name in effective} == effective, "Selected payload readback differs")
    restored = selected_inverse(effective)
    require(restored == {name: read(reference, name) for name in selection.ORIGINALS},
            "Selected inverse differs from the actual current producer")
    require(capture(reference, "reference") == before, "Actual current reference changed during materialization")
    return {"schema": TRANSFORM_SCHEMA, "retained_donor_transform_schema": transform.SCHEMA,
            "candidate_sources": {name: identity(raw) for name, raw in effective.items()},
            "artifacts": {name: identity(read(candidate, name)) for name in transform.ARTIFACT_NAMES},
            "inverse": {name: identity(raw) for name, raw in restored.items()},
            "original_worker_files_changed": False, "runtime_acceptance_by_materialization": False}


def admit_current(reference, candidate, donor, package_directory):
    expected = observed_donor_payload(reference, donor, package_directory)
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "Current Worker candidate differs from the real donor transform")
    require(selected_inverse(actual) == {name: read(reference, name) for name in transform.ORIGINALS},
            "Current Worker candidate inverse differs")
    return {name: identity(raw) for name, raw in actual.items()}


def selected_worker_manifest(candidate, producer):
    """Bind actual selected bytes and their complete inverse to the real producer."""
    candidate, producer = (Path(path).resolve(strict=True) for path in (candidate, producer))
    package = graph.read(candidate / transform.ARTIFACT_ROOT / "manifest.json")
    require(package["schema"] == PACKAGE_SCHEMA and package["profile"] == transform.PROFILE_VALUE
            and package["feature"] == transform.FEATURE
            and cargo_graph.same_json(package["producer"], original.snapshot.context(producer, "reference"))
            and original.snapshot.git(candidate, "show", "-s", "--format=%P", "HEAD").decode().strip()
                == package["producer"]["head"], "Selected manifest has another actual producer")
    require(type(package["candidate_sources"]) is dict
            and len(package["candidate_sources"]) == transform.SOURCE_COUNT,
            "Selected manifest lost its complete source roster")
    payload = {}
    for name, expected in package["candidate_sources"].items():
        graph.canonical(name)
        require(name.startswith(transform.WORKER), "Selected source escaped the Worker directory")
        payload[name] = read(candidate, name)
        require(cargo_graph.same_json(identity(payload[name]), expected),
                "Selected source differs from the actual package: " + name)
    restored = selected_inverse(payload)
    require(set(restored) == set(transform.ORIGINALS) and len(restored) == 7,
            "Selected manifest lost the seven-original inverse")
    for name, raw in restored.items():
        require(raw == read(producer, name)
                and cargo_graph.same_json(identity(raw), package["overwritten_reference_sources"][name])
                and cargo_graph.same_json(identity(raw), package["sources"][name]),
                "Selected source does not recover the actual producer: " + name)
    return payload[cargo_graph.MANIFEST]


def current_metadata(root, role, admission, metadata, cargo, env, commands):
    return cargo_graph.begin(root, role, admission, metadata, cargo, env, commands,
                             sys.modules[__name__])


def close_metadata(root, role, report):
    return cargo_graph.close(root, role, report, sys.modules[__name__])


def compare(reference, candidate, added):
    for role, phase in (("reference", reference), ("candidate", candidate)):
        report = phase.get("current_v64_metadata")
        require(type(report) is dict and report.get("schema") == cargo_graph.SCHEMA
                and report.get("role") == role and report.get("through_end_verified") is True
                and type(report.get("workspace_members")) is int and report["workspace_members"] == 30
                and cargo_graph.same_json(report.get("actual_phase_context"), phase.get("actual_context"))
                and report.get("candidate_metadata_relabelled_as_default") is False,
                "The actual V64 Worker metadata/source interval did not close")
        require((report["selected_comparison"] is None) == (role == "reference"),
                "Actual default and selected Worker roles are mixed")
    observed = _retained_compare(reference, candidate, added)
    observed["current_v64_metadata_intervals_verified"] = True
    return observed
