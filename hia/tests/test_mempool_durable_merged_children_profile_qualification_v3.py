"""Full original Node commands and strict current-epoch admission controls.

Typed publication fixtures below exercise metadata validation only. They are
not native receipts or ordinary Node execution evidence.
"""
from __future__ import annotations
import ast
import copy
import inspect
import json
from pathlib import Path
import tempfile
import unittest

from hia.platform.mempool_durable_node_v1 import qualify_merged_children_profile_v3 as q
from hia.platform.worker_proc_children_merged_profile_source_v1 import node as current_node

REVERSE_EDITS = [{'before': 'def run(output, *, standalone=True, target=None, extended=False, full_suite_timeout=7200):', 'after': 'def run(output, *, head, baseline_root, standalone=True, target=None, extended=False, full_suite_timeout=7200):'}, {'before': '    before = publish.verify_existing()\n    from hia.platform.node_integrated_source_v2 import publish as integrated\n    integrated_names = integrated.source_names()\n    integrated_sources = publish.capture(ROOT, integrated_names)\n', 'after': '    publish.require(standalone is True and extended is True and type(full_suite_timeout) is int\n                    and full_suite_timeout == 7200,\n                    "this full successor requires standalone, extended and the original 7200-second budget")\n    before = publish.verify_existing()\n    integrated_before = current_node_admission(head, baseline_root)\n    integrated_names = tuple(sorted(integrated_before["physical_sources"]))\n    integrated_sources = publish.capture(ROOT, integrated_names)\n'}, {'before': '    result = {"schema": "trnm.mempool-durable-node.qualification.v1", "status": "FAIL",', 'after': '    result = {"schema": QUALIFICATION_SCHEMA, "status": "FAIL",'}, {'before': '    result["cargo_target_directory"] = env["CARGO_TARGET_DIR"]', 'after': '    admission_raw = publish.encoded(integrated_before)\n    (out / "current-node-admission-before.json").write_bytes(admission_raw)\n    result["current_node_admission"] = {\n        "before": {"path": "current-node-admission-before.json", **publish.identity(admission_raw)},\n        "head": head, "baseline_root": str(baseline_root),\n        "source_count": len(integrated_before["publication"]["sources"]),\n        "output_count": len(integrated_before["publication"]["outputs"]),\n        "consumer_source_count": len(integrated_before["consumer_sources"]),\n        "committed_consumer_sources_verified": True,\n    }\n    result["cargo_target_directory"] = env["CARGO_TARGET_DIR"]'}, {'before': '        publish.require(integrated.source_names() == integrated_names\n                        and publish.capture(ROOT, integrated_names) == integrated_sources,\n                        "integrated source closure changed during ordinary Node qualification")\n', 'after': '        integrated_after = same_admission(integrated_before, current_node_admission(head, baseline_root))\n        after_raw = publish.encoded(integrated_after)\n        (out / "current-node-admission-after.json").write_bytes(after_raw)\n        result["current_node_admission"]["after"] = {\n            "path": "current-node-admission-after.json", **publish.identity(after_raw)}\n        publish.require(tuple(sorted(integrated_after["physical_sources"])) == integrated_names\n                        and publish.capture(ROOT, integrated_names) == integrated_sources,\n                        "integrated source closure changed during ordinary Node qualification")\n'}, {'before': '    parser.add_argument("--output", type=Path, required=True)', 'after': '    parser.add_argument("--head", required=True)\n    parser.add_argument("--baseline-root", type=Path, required=True)\n    parser.add_argument("--output", type=Path, required=True)'}, {'before': '    report = run(args.output, standalone=not args.skip_standalone, target=args.target_dir,', 'after': '    report = run(args.output, head=args.head, baseline_root=args.baseline_root,\n                 standalone=not args.skip_standalone, target=args.target_dir,'}, {'before': 'def rust_observations(raw):', 'after': 'SELF = "hia/platform/mempool_durable_node_v1/qualify_children_profile_v2.py"\nCONTROL = "hia/tests/test_mempool_durable_children_profile_qualification_v2.py"\nORIGINAL = "hia/platform/mempool_durable_node_v1/qualify.py"\nORIGINAL_IDENTITY = {"bytes": 28723, "sha256": "c56e8e834c7e530160b352e42825cba1f4ed7a465490d194f75814d42485cc13"}\nQUALIFICATION_SCHEMA = "trnm.worker-proc-children-profile-full-node-qualification.v2"\nADMISSION_SCHEMA = "trnm.worker-proc-children-profile-full-node-inputs.v2"\nLOADED = Path(__file__).read_bytes()\n\n\ndef validate_current_publication(value):\n    """Validate the exact current public reader interface, including all typed maps."""\n    from hia.platform.worker_proc_children_profile_source_v1 import node as current_node\n    core = current_node.core\n    expected_fields = {\n        "sources", "source_modes", "outputs", "output_modes",\n        "native_archive_count", "native_member_count", "file_count", "source_epoch",\n        "ordinary_node_execution_claimed", "whole_chain_native",\n        "native_execution_repeated_by_this_verifier",\n        "committed_sources_verified", "committed_outputs_verified",\n    }\n    publish.require(type(value) is dict and set(value) == expected_fields,\n                    "complete current Node publication interface required")\n    for field, expected in (("native_archive_count", 6), ("native_member_count", 49), ("file_count", 18)):\n        publish.require(type(value[field]) is int and value[field] == expected,\n                        "complete current Node publication count differs: " + field)\n    for field in ("ordinary_node_execution_claimed", "whole_chain_native",\n                  "native_execution_repeated_by_this_verifier"):\n        publish.require(value[field] is False, "publication cannot claim current ordinary execution")\n    for field in ("committed_sources_verified", "committed_outputs_verified"):\n        publish.require(value[field] is True, "complete current source and output Git binding required")\n    publish.require(core.same_value(value["source_epoch"], core.history.CONTRACT_IDENTITY),\n                    "current Node source epoch differs")\n    for field, mode_field in (("sources", "source_modes"), ("outputs", "output_modes")):\n        entries, modes = value[field], value[mode_field]\n        publish.require(type(entries) is dict and entries and type(modes) is dict\n                        and set(entries) == set(modes), "complete current Node source/output mode map required")\n        for name, row in entries.items():\n            core.relative(name)\n            publish.require(type(row) is dict and set(row) == {"bytes", "sha256"},\n                            "exact current Node whole-file identity required")\n            core.pin_shape({**row, "mode": modes[name]})\n    publish.require(set(value["outputs"]) == set(current_node.OUTPUTS)\n                    and not set(value["sources"]).intersection(value["outputs"]),\n                    "current Node output roster or source direction differs")\n    return value\n\n\ndef current_node_admission(head, baseline_root):\n    """Bind both the full native publication and this downstream consumer to actual Git."""\n    from hia.platform.worker_proc_children_profile_source_v1 import node as current_node\n    core = current_node.core\n    root = core.history.canonical_root(ROOT)\n    baseline_root = core.history.canonical_root(baseline_root)\n    publish.require(Path(__file__).resolve(strict=True) == root / SELF\n                    and core.read(root, SELF)[0] == LOADED,\n                    "full Node successor must execute its actual declared current bytes")\n    publish.require(core.identity(core.read(root, ORIGINAL)[0]) == ORIGINAL_IDENTITY,\n                    "the complete original Node qualifier changed")\n    publication = validate_current_publication(current_node.verify_existing(root, head, baseline_root))\n    consumer_names = core.closed_names(root, {SELF, CONTROL, ORIGINAL}, ())\n    names = set(publication["sources"]) | set(publication["outputs"]) | set(consumer_names)\n    captured = core.capture(root, names)\n    core.committed_files(root, head, captured)\n    physical = core.portable(captured)\n    for field, mode_field in (("sources", "source_modes"), ("outputs", "output_modes")):\n        observed = {name: {key: physical[name][key] for key in ("bytes", "sha256")}\n                    for name in publication[field]}\n        modes = {name: physical[name]["mode"] for name in publication[field]}\n        publish.require(core.same_value(observed, publication[field])\n                        and core.same_value(modes, publication[mode_field]),\n                        "current Node publication changed during downstream admission")\n    core.unchanged(root, captured)\n    return {\n        "schema": ADMISSION_SCHEMA, "root": str(root), "head": head,\n        "baseline_root": str(baseline_root), "publication": publication,\n        "consumer_sources": list(consumer_names),\n        "physical_sources": {name: row for name, (_, row) in sorted(captured.items())},\n        "committed_consumer_sources_verified": True,\n        "ordinary_node_execution_qualified": False,\n    }\n\n\ndef same_admission(before, after):\n    """Use canonical types and full physical identities, never Python bool/int equality."""\n    from hia.platform.worker_proc_children_profile_source_v1 import node as current_node\n    publish.require(current_node.core.encoded(before) == current_node.core.encoded(after),\n                    "complete current Node/consumer admission interval changed")\n    return after\n\n\ndef rust_observations(raw):'}, {'before': '    result = {"schema": QUALIFICATION_SCHEMA, "status": "FAIL",', 'after': '    result = {"schema": QUALIFICATION_SCHEMA, "status": "FAIL",\n              "node_integration_complete": False,\n              "worker_child_selected_node_execution_qualified": False,'}]


MERGED_REVERSE_EDITS = json.loads("[{\"before\":\"SELF = \\\"hia/platform/mempool_durable_node_v1/qualify_children_profile_v2.py\\\"\\nCONTROL = \\\"hia/tests/test_mempool_durable_children_profile_qualification_v2.py\\\"\",\"after\":\"SELF = \\\"hia/platform/mempool_durable_node_v1/qualify_merged_children_profile_v3.py\\\"\\nCONTROL = \\\"hia/tests/test_mempool_durable_merged_children_profile_qualification_v3.py\\\"\"},{\"before\":\"QUALIFICATION_SCHEMA = \\\"trnm.worker-proc-children-profile-full-node-qualification.v2\\\"\\nADMISSION_SCHEMA = \\\"trnm.worker-proc-children-profile-full-node-inputs.v2\\\"\",\"after\":\"QUALIFICATION_SCHEMA = \\\"trnm.worker-proc-children-merged-profile-full-node-qualification.v3\\\"\\nADMISSION_SCHEMA = \\\"trnm.worker-proc-children-merged-profile-full-node-inputs.v3\\\"\"},{\"before\":\"def validate_current_publication(value):\\n    \\\"\\\"\\\"Validate the exact current public reader interface, including all typed maps.\\\"\\\"\\\"\\n    from hia.platform.worker_proc_children_profile_source_v1 import node as current_node\\n    core = current_node.core\\n    expected_fields = {\\n        \\\"sources\\\", \\\"source_modes\\\", \\\"outputs\\\", \\\"output_modes\\\",\\n        \\\"native_archive_count\\\", \\\"native_member_count\\\", \\\"file_count\\\", \\\"source_epoch\\\",\\n        \\\"ordinary_node_execution_claimed\\\", \\\"whole_chain_native\\\",\\n        \\\"native_execution_repeated_by_this_verifier\\\",\\n        \\\"committed_sources_verified\\\", \\\"committed_outputs_verified\\\",\\n    }\\n    publish.require(type(value) is dict and set(value) == expected_fields,\\n                    \\\"complete current Node publication interface required\\\")\\n    for field, expected in ((\\\"native_archive_count\\\", 6), (\\\"native_member_count\\\", 49), (\\\"file_count\\\", 18)):\\n        publish.require(type(value[field]) is int and value[field] == expected,\\n                        \\\"complete current Node publication count differs: \\\" + field)\\n    for field in (\\\"ordinary_node_execution_claimed\\\", \\\"whole_chain_native\\\",\\n                  \\\"native_execution_repeated_by_this_verifier\\\"):\\n        publish.require(value[field] is False, \\\"publication cannot claim current ordinary execution\\\")\\n    for field in (\\\"committed_sources_verified\\\", \\\"committed_outputs_verified\\\"):\\n        publish.require(value[field] is True, \\\"complete current source and output Git binding required\\\")\\n    publish.require(core.same_value(value[\\\"source_epoch\\\"], core.history.CONTRACT_IDENTITY),\\n                    \\\"current Node source epoch differs\\\")\\n    for field, mode_field in ((\\\"sources\\\", \\\"source_modes\\\"), (\\\"outputs\\\", \\\"output_modes\\\")):\\n        entries, modes = value[field], value[mode_field]\\n        publish.require(type(entries) is dict and entries and type(modes) is dict\\n                        and set(entries) == set(modes), \\\"complete current Node source/output mode map required\\\")\\n        for name, row in entries.items():\\n            core.relative(name)\\n            publish.require(type(row) is dict and set(row) == {\\\"bytes\\\", \\\"sha256\\\"},\\n                            \\\"exact current Node whole-file identity required\\\")\\n            core.pin_shape({**row, \\\"mode\\\": modes[name]})\\n    publish.require(set(value[\\\"outputs\\\"]) == set(current_node.OUTPUTS)\\n                    and not set(value[\\\"sources\\\"]).intersection(value[\\\"outputs\\\"]),\\n                    \\\"current Node output roster or source direction differs\\\")\\n    return value\\n\\n\",\"after\":\"def validate_current_publication(value):\\n    \\\"\\\"\\\"Validate the exact current public reader interface, including all typed maps.\\\"\\\"\\\"\\n    from hia.platform.worker_proc_children_merged_profile_source_v1 import node as current_node\\n    core = current_node.core\\n    expected_fields = {\\n        \\\"sources\\\", \\\"source_modes\\\", \\\"outputs\\\", \\\"output_modes\\\",\\n        \\\"native_archive_count\\\", \\\"native_member_count\\\", \\\"file_count\\\", \\\"source_epoch\\\",\\n        \\\"ordinary_node_execution_claimed\\\", \\\"whole_chain_native\\\",\\n        \\\"native_execution_repeated_by_this_verifier\\\",\\n        \\\"committed_sources_verified\\\", \\\"committed_outputs_verified\\\",\\n    }\\n    publish.require(type(value) is dict and set(value) == expected_fields,\\n                    \\\"complete current Node publication interface required\\\")\\n    for field, expected in ((\\\"native_archive_count\\\", 6), (\\\"native_member_count\\\", 49), (\\\"file_count\\\", 18)):\\n        publish.require(type(value[field]) is int and value[field] == expected,\\n                        \\\"complete current Node publication count differs: \\\" + field)\\n    for field in (\\\"ordinary_node_execution_claimed\\\", \\\"whole_chain_native\\\",\\n                  \\\"native_execution_repeated_by_this_verifier\\\"):\\n        publish.require(value[field] is False, \\\"publication cannot claim current ordinary execution\\\")\\n    for field in (\\\"committed_sources_verified\\\", \\\"committed_outputs_verified\\\"):\\n        publish.require(value[field] is True, \\\"complete current source and output Git binding required\\\")\\n    publish.require(core.same_value(value[\\\"source_epoch\\\"], core.history.CONTRACT_IDENTITY),\\n                    \\\"current Node source epoch differs\\\")\\n    for field, mode_field in ((\\\"sources\\\", \\\"source_modes\\\"), (\\\"outputs\\\", \\\"output_modes\\\")):\\n        entries, modes = value[field], value[mode_field]\\n        publish.require(type(entries) is dict and entries and type(modes) is dict\\n                        and set(entries) == set(modes), \\\"complete current Node source/output mode map required\\\")\\n        for name, row in entries.items():\\n            core.relative(name)\\n            publish.require(type(row) is dict and set(row) == {\\\"bytes\\\", \\\"sha256\\\"},\\n                            \\\"exact current Node whole-file identity required\\\")\\n            core.pin_shape({**row, \\\"mode\\\": modes[name]})\\n    publish.require(set(value[\\\"outputs\\\"]) == set(current_node.OUTPUTS)\\n                    and not set(value[\\\"sources\\\"]).intersection(value[\\\"outputs\\\"]),\\n                    \\\"current Node output roster or source direction differs\\\")\\n    return value\\n\\n\"},{\"before\":\"def same_admission(before, after):\\n    \\\"\\\"\\\"Use canonical types and full physical identities, never Python bool/int equality.\\\"\\\"\\\"\\n    from hia.platform.worker_proc_children_profile_source_v1 import node as current_node\\n    publish.require(current_node.core.encoded(before) == current_node.core.encoded(after),\\n                    \\\"complete current Node/consumer admission interval changed\\\")\\n    return after\\n\\n\",\"after\":\"def same_admission(before, after):\\n    \\\"\\\"\\\"Use canonical types and full physical identities, never Python bool/int equality.\\\"\\\"\\\"\\n    from hia.platform.worker_proc_children_merged_profile_source_v1 import node as current_node\\n    publish.require(current_node.core.encoded(before) == current_node.core.encoded(after),\\n                    \\\"complete current Node/consumer admission interval changed\\\")\\n    return after\\n\\n\"},{\"before\":\"def current_node_admission(head, baseline_root):\\n    \\\"\\\"\\\"Bind both the full native publication and this downstream consumer to actual Git.\\\"\\\"\\\"\\n    from hia.platform.worker_proc_children_profile_source_v1 import node as current_node\\n    core = current_node.core\\n    root = core.history.canonical_root(ROOT)\\n    baseline_root = core.history.canonical_root(baseline_root)\\n    publish.require(Path(__file__).resolve(strict=True) == root / SELF\\n                    and core.read(root, SELF)[0] == LOADED,\\n                    \\\"full Node successor must execute its actual declared current bytes\\\")\\n    publish.require(core.identity(core.read(root, ORIGINAL)[0]) == ORIGINAL_IDENTITY,\\n                    \\\"the complete original Node qualifier changed\\\")\\n    publication = validate_current_publication(current_node.verify_existing(root, head, baseline_root))\\n    consumer_names = core.closed_names(root, {SELF, CONTROL, ORIGINAL}, ())\\n    names = set(publication[\\\"sources\\\"]) | set(publication[\\\"outputs\\\"]) | set(consumer_names)\\n    captured = core.capture(root, names)\\n    core.committed_files(root, head, captured)\\n    physical = core.portable(captured)\\n    for field, mode_field in ((\\\"sources\\\", \\\"source_modes\\\"), (\\\"outputs\\\", \\\"output_modes\\\")):\\n        observed = {name: {key: physical[name][key] for key in (\\\"bytes\\\", \\\"sha256\\\")}\\n                    for name in publication[field]}\\n        modes = {name: physical[name][\\\"mode\\\"] for name in publication[field]}\\n        publish.require(core.same_value(observed, publication[field])\\n                        and core.same_value(modes, publication[mode_field]),\\n                        \\\"current Node publication changed during downstream admission\\\")\\n    core.unchanged(root, captured)\\n    return {\\n        \\\"schema\\\": ADMISSION_SCHEMA, \\\"root\\\": str(root), \\\"head\\\": head,\\n        \\\"baseline_root\\\": str(baseline_root), \\\"publication\\\": publication,\\n        \\\"consumer_sources\\\": list(consumer_names),\\n        \\\"physical_sources\\\": {name: row for name, (_, row) in sorted(captured.items())},\\n        \\\"committed_consumer_sources_verified\\\": True,\\n        \\\"ordinary_node_execution_qualified\\\": False,\\n    }\\n\\n\",\"after\":\"\\ndef current_node_admission(root, head, baseline_root, source_parent_root, incoming_root):\\n    \\\"\\\"\\\"Bind the current publication and every consumed historical source domain.\\\"\\\"\\\"\\n    from hia.platform.worker_proc_children_merged_profile_source_v1 import node as current_node\\n    core = current_node.core\\n    root, baseline_root, source_parent_root, incoming_root = core.history.independent_roots(\\n        root, baseline_root, source_parent_root, incoming_root)\\n    publish.require(root == ROOT and Path(__file__).resolve(strict=True) == root / SELF\\n                    and core.read(root, SELF)[0] == LOADED,\\n                    \\\"full Node successor must execute its actual declared current bytes\\\")\\n    publish.require(core.identity(core.read(root, ORIGINAL)[0]) == ORIGINAL_IDENTITY,\\n                    \\\"the complete original Node qualifier changed\\\")\\n    view = core.history.prepare_view(root, head, baseline_root, source_parent_root, incoming_root)\\n    publication = validate_current_publication(current_node.verify_existing(\\n        root, head, baseline_root, source_parent_root, incoming_root))\\n    consumer_names = core.closed_names(root, {SELF, CONTROL, ORIGINAL}, ())\\n    names = set(publication[\\\"sources\\\"]) | set(publication[\\\"outputs\\\"]) | set(consumer_names)\\n    captured = core.capture(root, names)\\n    core.committed_files(root, head, captured)\\n    physical = core.portable(captured)\\n    for field, mode_field in ((\\\"sources\\\", \\\"source_modes\\\"), (\\\"outputs\\\", \\\"output_modes\\\")):\\n        observed = {name: {key: physical[name][key] for key in (\\\"bytes\\\", \\\"sha256\\\")}\\n                    for name in publication[field]}\\n        modes = {name: physical[name][\\\"mode\\\"] for name in publication[field]}\\n        publish.require(core.same_value(observed, publication[field])\\n                        and core.same_value(modes, publication[mode_field]),\\n                        \\\"current Node publication changed during downstream admission\\\")\\n    baseline = core.baseline_snapshot(\\\"node\\\", baseline_root)\\n    domains = {}\\n    for role, path, commit, source_names in (\\n        (\\\"baseline\\\", baseline_root, core.history.BASELINE_COMMIT,\\n         set(baseline[\\\"captured\\\"]) | set(view[\\\"source_contract\\\"][\\\"interval\\\"][\\\"baseline\\\"])),\\n        (\\\"source_parent\\\", source_parent_root, core.history.SOURCE_PARENT,\\n         set(view[\\\"source_contract\\\"][\\\"interval\\\"][\\\"source_parent\\\"])),\\n        (\\\"incoming\\\", incoming_root, core.history.INCOMING_PARENT,\\n         set(view[\\\"source_contract\\\"][\\\"interval\\\"][\\\"incoming\\\"])),\\n    ):\\n        tree = core.history.commit(path, commit)\\n        status = core.history.git(path, \\\"status\\\", \\\"--porcelain=v1\\\", \\\"-z\\\", \\\"--untracked-files=all\\\")\\n        publish.require(not status, \\\"complete historical worktree must be clean: \\\" + role)\\n        rows = core.capture(path, source_names)\\n        core.committed_files(path, commit, rows)\\n        core.unchanged(path, rows)\\n        domains[role] = {\\n            \\\"root\\\": str(path), \\\"head\\\": commit, \\\"tree\\\": tree,\\n            \\\"status\\\": core.identity(status),\\n            \\\"physical_sources\\\": {name: row for name, (_, row) in sorted(rows.items())},\\n        }\\n    current_tree = core.history.commit(root, head)\\n    current_status = core.history.git(root, \\\"status\\\", \\\"--porcelain=v1\\\", \\\"-z\\\", \\\"--untracked-files=all\\\")\\n    publish.require(not current_status, \\\"complete current Node worktree must be clean\\\")\\n    core.baseline_unchanged(baseline)\\n    core.unchanged(root, captured)\\n    core.history.verify_view(root, head, baseline_root, source_parent_root, incoming_root, view)\\n    return {\\n        \\\"schema\\\": ADMISSION_SCHEMA, \\\"root\\\": str(root), \\\"head\\\": head, \\\"tree\\\": current_tree,\\n        \\\"status\\\": core.identity(current_status),\\n        \\\"baseline_root\\\": str(baseline_root), \\\"source_parent_root\\\": str(source_parent_root),\\n        \\\"incoming_root\\\": str(incoming_root), \\\"publication\\\": publication,\\n        \\\"source_view\\\": view, \\\"historical_domains\\\": domains,\\n        \\\"consumer_sources\\\": list(consumer_names),\\n        \\\"physical_sources\\\": {name: row for name, (_, row) in sorted(captured.items())},\\n        \\\"committed_consumer_sources_verified\\\": True,\\n        \\\"ordinary_node_execution_qualified\\\": False,\\n    }\\n\\n\\ndef current_paths(root, baseline_root, source_parent_root, incoming_root, output, target):\\n    from hia.platform.worker_proc_children_merged_profile_source_v1 import node as current_node\\n    roots = current_node.core.history.independent_roots(\\n        root, baseline_root, source_parent_root, incoming_root)\\n    publish.require(roots[0] == ROOT, \\\"qualifier must execute the supplied actual current root\\\")\\n    output = Path(output).absolute()\\n    publish.require(output.resolve(strict=False) == output and not output.exists()\\n                    and not output.is_symlink()\\n                    and all(not output.is_relative_to(source) and not source.is_relative_to(output)\\n                            for source in roots),\\n                    \\\"fresh Node output must be outside all four source worktrees\\\")\\n    if target is not None:\\n        target = Path(target).absolute()\\n        publish.require(target.resolve(strict=False) == target and not target.is_symlink()\\n                        and (not target.exists() or target.is_dir())\\n                        and all(not target.is_relative_to(source) and not source.is_relative_to(target)\\n                                for source in roots)\\n                        and not output.is_relative_to(target) and not target.is_relative_to(output),\\n                        \\\"independent external Node Cargo target required\\\")\\n    return roots, output, target\\n\"},{\"before\":\"def run(output, *, head, baseline_root, standalone=True, target=None, extended=False, full_suite_timeout=7200):\",\"after\":\"def run(root, head, baseline_root, source_parent_root, incoming_root, *, output,\\n        standalone=True, target=None, extended=False, full_suite_timeout=7200):\"},{\"before\":\"    before = publish.verify_existing()\\n    integrated_before = current_node_admission(head, baseline_root)\",\"after\":\"    roots, out, target = current_paths(\\n        root, baseline_root, source_parent_root, incoming_root, out, target)\\n    root, baseline_root, source_parent_root, incoming_root = roots\\n    before = publish.verify_existing()\\n    integrated_before = current_node_admission(root, head, baseline_root, source_parent_root, incoming_root)\"},{\"before\":\"        \\\"head\\\": head, \\\"baseline_root\\\": str(baseline_root),\\n        \\\"source_count\\\":\",\"after\":\"        \\\"head\\\": head, \\\"baseline_root\\\": str(baseline_root),\\n        \\\"source_parent_root\\\": str(source_parent_root), \\\"incoming_root\\\": str(incoming_root),\\n        \\\"source_count\\\":\"},{\"before\":\"        integrated_after = same_admission(integrated_before, current_node_admission(head, baseline_root))\",\"after\":\"        integrated_after = same_admission(integrated_before, current_node_admission(\\n            root, head, baseline_root, source_parent_root, incoming_root))\"},{\"before\":\"def main():\\n    parser = argparse.ArgumentParser(description=__doc__)\\n    parser.add_argument(\\\"--head\\\", required=True)\\n    parser.add_argument(\\\"--baseline-root\\\", type=Path, required=True)\\n    parser.add_argument(\\\"--output\\\", type=Path, required=True)\\n    parser.add_argument(\\\"--skip-standalone\\\", action=\\\"store_true\\\")\\n    parser.add_argument(\\\"--target-dir\\\", type=Path)\\n    parser.add_argument(\\\"--extended\\\", action=\\\"store_true\\\")\\n    parser.add_argument(\\\"--full-suite-timeout-seconds\\\", type=int, default=7200,\\n                        help=\\\"total all-targets Cargo test interval; each test ELF remains limited to 2400 seconds\\\")\\n    args = parser.parse_args()\\n    report = run(args.output, head=args.head, baseline_root=args.baseline_root,\\n                 standalone=not args.skip_standalone, target=args.target_dir,\\n                 extended=args.extended, full_suite_timeout=args.full_suite_timeout_seconds)\\n    print(json.dumps({\\\"status\\\": report[\\\"status\\\"], \\\"commands\\\": len(report[\\\"commands\\\"]),\\n                      \\\"elapsed_seconds\\\": report[\\\"elapsed_seconds\\\"]}))\\n\\n\",\"after\":\"\\ndef main():\\n    parser = argparse.ArgumentParser(description=__doc__)\\n    parser.add_argument(\\\"--root\\\", type=Path, required=True)\\n    parser.add_argument(\\\"--head\\\", required=True)\\n    parser.add_argument(\\\"--baseline-root\\\", type=Path, required=True)\\n    parser.add_argument(\\\"--source-parent-root\\\", type=Path, required=True)\\n    parser.add_argument(\\\"--incoming-root\\\", type=Path, required=True)\\n    parser.add_argument(\\\"--output\\\", type=Path, required=True)\\n    parser.add_argument(\\\"--skip-standalone\\\", action=\\\"store_true\\\")\\n    parser.add_argument(\\\"--target-dir\\\", type=Path)\\n    parser.add_argument(\\\"--extended\\\", action=\\\"store_true\\\")\\n    parser.add_argument(\\\"--full-suite-timeout-seconds\\\", type=int, default=7200,\\n                        help=\\\"total all-targets Cargo test interval; each test ELF remains limited to 2400 seconds\\\")\\n    args = parser.parse_args()\\n    report = run(args.root, args.head, args.baseline_root, args.source_parent_root,\\n                 args.incoming_root, output=args.output,\\n                 standalone=not args.skip_standalone, target=args.target_dir,\\n                 extended=args.extended, full_suite_timeout=args.full_suite_timeout_seconds)\\n    print(json.dumps({\\\"status\\\": report[\\\"status\\\"], \\\"commands\\\": len(report[\\\"commands\\\"]),\\n                      \\\"elapsed_seconds\\\": report[\\\"elapsed_seconds\\\"]}))\\n\"}]")


def value():
    pin = {"bytes": 1, "sha256": "1" * 64}
    return {
        "sources": {"hia/tests/fixture.py": dict(pin)},
        "source_modes": {"hia/tests/fixture.py": 0o644},
        "outputs": {name: dict(pin) for name in current_node.OUTPUTS},
        "output_modes": {name: 0o644 for name in current_node.OUTPUTS},
        "native_archive_count": 6, "native_member_count": 49, "file_count": 18,
        "source_epoch": copy.deepcopy(current_node.core.history.CONTRACT_IDENTITY),
        "ordinary_node_execution_claimed": False, "whole_chain_native": False,
        "native_execution_repeated_by_this_verifier": False,
        "committed_sources_verified": True, "committed_outputs_verified": True,
    }


class FullNodeCurrentAdmissionControls(unittest.TestCase):
    def test_complete_original_qualifier_is_recovered_by_the_finite_inverse(self):
        original = (q.ROOT / q.ORIGINAL).read_bytes()
        self.assertEqual(q.publish.identity(original), q.ORIGINAL_IDENTITY)
        restored = Path(q.__file__).read_text()
        for edit in reversed(MERGED_REVERSE_EDITS):
            self.assertEqual(restored.count(edit["after"]), 1)
            restored = restored.replace(edit["after"], edit["before"], 1)
        for edit in reversed(REVERSE_EDITS):
            self.assertEqual(restored.count(edit["after"]), 1)
            restored = restored.replace(edit["after"], edit["before"], 1)
        self.assertEqual(restored.encode(), original)

    def test_all_original_helpers_commands_host_and_budgets_keep_their_asts(self):
        old = ast.parse((q.ROOT / q.ORIGINAL).read_bytes())
        new = ast.parse(Path(q.__file__).read_bytes())
        old_functions = {item.name: item for item in old.body if isinstance(item, ast.FunctionDef)}
        new_functions = {item.name: item for item in new.body if isinstance(item, ast.FunctionDef)}
        for name in old_functions:
            if name in ("run", "main"):
                continue
            with self.subTest(helper=name):
                self.assertEqual(ast.dump(old_functions[name], include_attributes=False),
                                 ast.dump(new_functions[name], include_attributes=False))
        commands = lambda node: [ast.dump(item, include_attributes=False)
                                 for item in ast.walk(node) if isinstance(item, ast.Call)
                                 and isinstance(item.func, ast.Name) and item.func.id == "command"]
        self.assertEqual(commands(old_functions["run"]), commands(new_functions["run"]))
        old_command = next(item for item in old_functions["run"].body
                           if isinstance(item, ast.FunctionDef) and item.name == "command")
        new_command = next(item for item in new_functions["run"].body
                           if isinstance(item, ast.FunctionDef) and item.name == "command")
        self.assertEqual(ast.dump(old_command, include_attributes=False),
                         ast.dump(new_command, include_attributes=False))

    def test_typed_complete_publication_fixture_is_accepted_only_as_data(self):
        data = value()
        self.assertEqual(q.validate_current_publication(data), data)
        self.assertFalse(data["ordinary_node_execution_claimed"])

    def test_missing_extra_and_uncommitted_publication_fields_are_refused(self):
        base = value()
        for key in base:
            data = copy.deepcopy(base)
            del data[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                q.validate_current_publication(data)
        data = copy.deepcopy(base); data["unknown"] = False
        with self.assertRaises(ValueError):
            q.validate_current_publication(data)
        for key in ("committed_sources_verified", "committed_outputs_verified"):
            for bad in (False, 0, 1, None):
                data = copy.deepcopy(base); data[key] = bad
                with self.subTest(field=key, bad=bad), self.assertRaises(ValueError):
                    q.validate_current_publication(data)

    def test_boolean_aliases_and_wrong_complete_counts_are_refused(self):
        base = value()
        for key in ("native_archive_count", "native_member_count", "file_count"):
            for bad in (True, False, 0, float(base[key]), base[key] + 1):
                data = copy.deepcopy(base); data[key] = bad
                with self.subTest(field=key, bad=bad), self.assertRaises(ValueError):
                    q.validate_current_publication(data)
        for key in ("ordinary_node_execution_claimed", "whole_chain_native",
                    "native_execution_repeated_by_this_verifier"):
            for bad in (True, 0, None):
                data = copy.deepcopy(base); data[key] = bad
                with self.subTest(field=key, bad=bad), self.assertRaises(ValueError):
                    q.validate_current_publication(data)

    def test_source_output_identity_and_mode_shapes_are_strict(self):
        base = value()
        for field, modes in (("sources", "source_modes"), ("outputs", "output_modes")):
            name = next(iter(base[field]))
            for bad in (True, "0644", None, -1, 0o1000):
                data = copy.deepcopy(base); data[modes][name] = bad
                with self.subTest(field=modes, bad=bad), self.assertRaises(ValueError):
                    q.validate_current_publication(data)
            for bad in (True, -1, 1.0, 33 << 20):
                data = copy.deepcopy(base); data[field][name]["bytes"] = bad
                with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                    q.validate_current_publication(data)
            data = copy.deepcopy(base); del data[modes][name]
            with self.assertRaises(ValueError):
                q.validate_current_publication(data)

    def test_output_omission_foreign_path_and_source_cycle_are_refused(self):
        base = value(); name = next(iter(base["outputs"]))
        data = copy.deepcopy(base); del data["outputs"][name]; del data["output_modes"][name]
        with self.assertRaises(ValueError):
            q.validate_current_publication(data)
        data = copy.deepcopy(base)
        data["outputs"]["foreign.bin"] = data["outputs"].pop(name)
        data["output_modes"]["foreign.bin"] = data["output_modes"].pop(name)
        with self.assertRaises(ValueError):
            q.validate_current_publication(data)
        data = copy.deepcopy(base); data["sources"][name] = data["outputs"][name]
        data["source_modes"][name] = data["output_modes"][name]
        with self.assertRaises(ValueError):
            q.validate_current_publication(data)

    def test_epoch_requires_the_actual_current_identity_and_types(self):
        for epoch in ({}, {"bytes": True, "sha256": "0" * 64},
                      {"bytes": current_node.core.history.CONTRACT_IDENTITY["bytes"],
                       "sha256": "0" * 64}):
            data = value(); data["source_epoch"] = epoch
            with self.subTest(epoch=epoch), self.assertRaises(ValueError):
                q.validate_current_publication(data)

    def test_full_admission_rejects_types_and_physical_identity_drift(self):
        base = {"mode": 0, "bytes": 1, "physical": {"inode": 5}}
        self.assertEqual(q.same_admission(base, copy.deepcopy(base)), base)
        variants = ({"mode": False, "bytes": 1, "physical": {"inode": 5}},
                    {"mode": 0, "bytes": True, "physical": {"inode": 5}},
                    {"mode": 0, "bytes": 1, "physical": {"inode": 6}})
        for changed in variants:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                q.same_admission(base, changed)

    def test_full_successor_cannot_skip_original_scopes_or_raise_the_budget(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for index, keywords in enumerate((
                {"standalone": False, "extended": True},
                {"standalone": True, "extended": False},
                {"standalone": True, "extended": True, "full_suite_timeout": 7201},
                {"standalone": 1, "extended": True},
            )):
                output = root / str(index)
                with self.subTest(keywords=keywords), self.assertRaises(ValueError):
                    q.run(q.ROOT, "0" * 40, root, root, root, output=output, **keywords)
                self.assertFalse(output.exists())

    def test_invalid_current_commit_cannot_admit_native_or_consumer_sources(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ValueError):
                q.current_node_admission(q.ROOT, "0" * 40, Path(temporary), Path(temporary), Path(temporary))



class MergedNodeParameterControls(unittest.TestCase):
    def test_five_parameter_api_and_explicit_root_cli(self):
        expected = ("root", "head", "baseline_root", "source_parent_root", "incoming_root")
        for function in (q.current_node_admission, q.run):
            self.assertEqual(tuple(inspect.signature(function).parameters)[:5], expected)
        main = inspect.getsource(q.main)
        for required in ("--root", "--head", "--baseline-root", "--source-parent-root",
                         "--incoming-root", "--full-suite-timeout-seconds"):
            self.assertIn(required, main)

    def test_new_domains_refuse_aliases_before_publication_execution(self):
        with tempfile.TemporaryDirectory(prefix="trnm-merged-node-domains-") as temporary:
            parent = Path(temporary)
            roots = [parent / str(index) for index in range(4)]
            for root in roots:
                root.mkdir()
            for index in range(1, 4):
                altered = list(roots); altered[index] = roots[0]
                with self.subTest(role=index), self.assertRaises(ValueError):
                    q.current_node_admission(altered[0], "0" * 40, *altered[1:])

    def test_full_historical_physical_state_is_part_of_admission_equality(self):
        original = {"historical_domains": {
            role: {"physical_sources": {"source.py": {
                "bytes": 1, "mode": 0o600, "state": {"inode": 4, "ctime_ns": 9}}}}
            for role in ("baseline", "source_parent", "incoming")}}
        self.assertEqual(q.same_admission(original, copy.deepcopy(original)), original)
        for role in original["historical_domains"]:
            changed = copy.deepcopy(original)
            changed["historical_domains"][role]["physical_sources"]["source.py"]["state"]["ctime_ns"] += 1
            with self.subTest(role=role), self.assertRaises(ValueError):
                q.same_admission(original, changed)

    def test_merged_admission_uses_the_exact_new_reader_without_global_retargeting(self):
        source = inspect.getsource(q.current_node_admission)
        self.assertIn("current_node.verify_existing(", source)
        self.assertIn("source_parent_root, incoming_root", source)
        self.assertIn('core.baseline_snapshot("node", baseline_root)', source)
        self.assertIn('core.history.verify_view(', source)
        tree = ast.parse(Path(q.__file__).read_bytes())
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    self.assertFalse(isinstance(target, ast.Attribute)
                                     and target.attr in ("ROOT", "__file__", "LOADED"))


if __name__ == "__main__":
    unittest.main()
