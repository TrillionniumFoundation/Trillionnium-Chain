"""Static-only packager: reads bytes and AST; never imports scientific packages."""
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import shutil
import zipfile
import zlib

BASE = Path("/tmp/pft_current_05110")
REVIEW = Path("/tmp/pft_alltime_static_review_05110")
OUT = Path("/tmp/pft_alltime_once_05110")
RUN_ID = "pft-alltime-field-colab-20270102-05110-v1"
ARTIFACT = "pft_alltime_field_v1_05110_artifacts.zip"
WORK = "pft_alltime_field_v1_05110_once"
PREFIX = "_pft_alltime_field_once_05110_v1"
OBSERVER_SHA = "6bebfde3f5c782f78eacf69c925feeb0bbe425da16a62906f68bd6853e34f12d"
OLD_TEMPLATE_SHA = "35e4ad9baec7dfa110789d906d57add003b0265c89397c41a50ba135ac5ab3a0"
TEST_SHA = "8a174b8005ca86826bf3862bc423e8b9c8e6be6bce50155a0b9de2ccb56d9c38"
CAPSULE_NAME = "pft_alltime_field_v1_source_05110.zip"
TEMPLATE_NAME = "run_alltime_field_once.template.py"
RENDERED_NAME = "run_alltime_field_once.py"
STANDARD = {"dataclasses", "fractions", "hashlib", "json", "os", "pathlib",
            "unittest", "enum", "math", "re", "typing", "functools", "copy", "time"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()


def row(path, raw):
    return {"path": path, "bytes": len(raw), "lines": len(raw.splitlines()), "sha256": sha(raw)}


def exact_replace(source, old, new, count=1):
    if source.count(old) != count:
        raise RuntimeError("unexpected template replacement occurrence: " + old)
    return source.replace(old, new)


def topology(content, families):
    files = {name: raw for name, raw in content.items() if name.endswith(".py")}
    if len(files) != 48:
        raise RuntimeError("exactly forty-eight original Python modules required")
    by_module = {}
    trees = {}
    for path, raw in files.items():
        family, filename = path.split("/")
        key = family if filename == "__init__.py" else family + "." + filename[:-3]
        by_module[key] = path
        trees[path] = ast.parse(raw, filename=path)
    dependencies = {}
    for path, tree in trees.items():
        family, filename = path.split("/")
        deps = set() if filename == "__init__.py" else {family + "/__init__.py"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] not in STANDARD:
                        raise RuntimeError("unfrozen whole-module import: " + alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    if node.level != 1 or not node.module or "." in node.module:
                        raise RuntimeError("unsupported relative import")
                    key = family + "." + node.module
                elif node.module.split(".")[0] in families:
                    key = node.module
                else:
                    if node.module.split(".")[0] not in STANDARD:
                        raise RuntimeError("unfrozen standard import")
                    continue
                deps.add(by_module[key])
        deps.discard(path)
        dependencies[path] = deps
    order, pending = [], set(files)
    while pending:
        ready = sorted(path for path in pending if dependencies[path] <= set(order))
        if not ready:
            raise RuntimeError("cyclic or unresolved frozen module dependency")
        order.extend(ready)
        pending.difference_update(ready)
    return order, trees


def copy_science():
    current = BASE / "source"
    original = {p.relative_to(current).as_posix(): p.read_bytes()
                for p in current.rglob("*") if p.is_file()}
    if len(original) != 74:
        raise RuntimeError("fixed 45+29 original source member count")
    old_freeze = original["SOURCE_FREEZE.json"]
    old_manifest = json.loads(old_freeze)
    old_expected = {item["path"]: item for item in old_manifest["files"]}
    if len(old_expected) != 44:
        raise RuntimeError("old dense-v1 source manifest shape")
    for name, item in old_expected.items():
        raw = original[name]
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise RuntimeError("old source was modified: " + name)
    test_path = "direct_probability_alltime_v1/test_alltime_query.py"
    if sha(original[test_path]) != TEST_SHA:
        raise RuntimeError("latest authorized UTF8 test bytes required")
    prior = json.loads((BASE / "ALLTIME_LOCAL_STATIC_SNAPSHOT.json").read_bytes())
    prior_differences = []
    for item in prior["files"]:
        name = "direct_probability_alltime_v1/" + item["path"]
        if sha(original[name]) != item["sha256"]:
            prior_differences.append({"path": name, "old_sha256": item["sha256"],
                                      "actual_sha256": sha(original[name])})
    if [x["path"] for x in prior_differences] != [test_path]:
        raise RuntimeError("unexpected alltime snapshot changes")
    content = dict(original)
    content["provenance/direct_v1_SOURCE_FREEZE.json"] = old_freeze
    content["provenance/alltime_pre_utf8_snapshot.json"] = (BASE / "ALLTIME_LOCAL_STATIC_SNAPSHOT.json").read_bytes()
    for name in ("PFT_ALLTIME_QUERY_STATIC_REVIEW_ZH.md", "READ_RECEIPT.json",
                 "FINAL_SOURCE_IDENTITY.json", "TEST_UTF8_FIX.diff"):
        content["provenance/alltime_review/" + name] = (REVIEW / name).read_bytes()
    if sha(content["provenance/alltime_review/PFT_ALLTIME_QUERY_STATIC_REVIEW_ZH.md"]) != "f11bbd9653b98909f8cf2789fc343f7c91b11d4e9b5b64588da21003c36bcd24":
        raise RuntimeError("final independent review identity")
    del content["SOURCE_FREEZE.json"]
    manifest = {"schema": "pft.alltime-combined-source-freeze.v1",
                "scientific_imports": 0, "scientific_executions": 0,
                "old_source_freeze_sha256": sha(old_freeze),
                "authorized_test_sha256": TEST_SHA,
                "historical_snapshot_differences": prior_differences,
                "files": [row(name, raw) for name, raw in sorted(content.items())]}
    content["SOURCE_FREEZE.json"] = json_bytes(manifest)
    source = OUT / "source"
    source.mkdir()
    for name, raw in content.items():
        destination = source / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
    return content, manifest


def capsule_bytes(content):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(content.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, raw)
    return stream.getvalue()

def prepare_plan(content, capsule):
    old = json.loads((BASE / "FIRST_EXECUTION_PLAN.json").read_bytes())
    families = old["families"] + ["direct_probability_alltime_v1"]
    order, trees = topology(content, families)
    test_path = "direct_probability_alltime_v1/test_alltime_query.py"
    cls = next(node for node in trees[test_path].body
               if isinstance(node, ast.ClassDef) and node.name == "AllTimeFieldTests")
    methods = [node.name for node in cls.body if isinstance(node, ast.FunctionDef)
               and node.name.startswith("test_")]
    expected_methods = [
        "test_01_one_state_all_time_nonzero_control_Z",
        "test_02_moving_midpoint_exact_covariance",
        "test_03_time_zero_matches_saved_original_results",
        "test_04_asymmetric_nonzero_time_independent_bernoulli_bounds",
        "test_05_two_dimensions_signed_coupling_rational_physics",
        "test_06_closed_time_identity_and_coupling_refusals",
        "test_07_numeric_budget_and_nonbudget_refusals",
        "test_08_late_output_refusal_retains_completed_fields",
        "test_09_actual_saved_alltime_Y_Z_consumption"]
    if methods != expected_methods:
        raise RuntimeError("nine fixed alltime method names and order")
    suites = [{"module": "direct_probability_alltime_v1.test_alltime_query",
               "class": "AllTimeFieldTests", "methods": methods}]
    boundaries = dict(old["observed_boundaries"])
    for module, names in {
        "alltime_api": ["query_alltime_field_bytes"],
        "alltime_contract": ["decode_alltime_query"],
        "alltime_geometry": ["alltime_gate"],
        "alltime_fields": ["field_values"],
        "alltime_coupling": ["coupled_values"],
        "alltime_wire": ["alltime_wire"],
        "alltime_fixtures": ["load_case", "read_fixture_bytes", "save_query_pair"],
        "test_alltime_query": ["run_actual_saved_queries"],
    }.items():
        boundaries["direct_probability_alltime_v1." + module] = names
    counted = {
        "direct_probability_alltime_v1.alltime_api.query_alltime_field_bytes": (40, 15, 25),
        "direct_probability_alltime_v1.alltime_contract.decode_alltime_query": (40, 20, 20),
        "direct_probability_alltime_v1.alltime_geometry.alltime_gate": (18, 16, 2),
        "direct_probability_alltime_v1.alltime_fields.field_values": (16, 16, 0),
        "direct_probability_alltime_v1.alltime_coupling.coupled_values": (16, 16, 0),
        "direct_probability_alltime_v1.alltime_wire.alltime_wire": (16, 16, 0),
        "direct_probability_alltime_v1.alltime_fixtures.load_case": (10, 10, 0),
        "direct_probability_alltime_v1.alltime_fixtures.read_fixture_bytes": (34, 34, 0),
        "direct_probability_alltime_v1.alltime_fixtures.save_query_pair": (3, 3, 0),
        "direct_probability_alltime_v1.test_alltime_query.run_actual_saved_queries": (1, 1, 0),
        "direct_probability_inference_v1.inference_load.prepare_field_bytes": (10, 10, 0),
        "direct_probability_inference_v1.inference_kernel.shifted_gate": (17, 16, 1),
        "heat_gate_origin_v1.origin_rational_exp.stable_exp_bounds": (53, 52, 1),
        "direct_probability_field_v1.direct_arithmetic.largest_remainder": (16, 16, 0),
        "direct_probability_field_v1.direct_contract.encode_canonical": (16, 15, 1),
        "direct_probability_field_v1.direct_producer.produce_field_bytes": (0, 0, 0),
        "direct_probability_inference_v1.inference_api.query_field_bytes": (0, 0, 0),
    }
    limits = dict(old["limits"], source_member_count=len(content), python_source_count=48)
    return {
        "schema": "hepta.alltime-field-first-execution-plan.v1",
        "run_id": RUN_ID, "artifact_name": ARTIFACT, "work_name": WORK,
        "private_prefix": PREFIX, "source_capsule_sha256": sha(capsule),
        "combined_source_freeze_sha256": sha(content["SOURCE_FREEZE.json"]),
        "legacy_source_freeze_sha256": sha(content["provenance/direct_v1_SOURCE_FREEZE.json"]),
        "observer_sha256": OBSERVER_SHA, "families": families, "load_order": order,
        "observed_boundaries": boundaries, "budget_constructors": old["budget_constructors"],
        "opaque_bindings": old["opaque_bindings"], "test_suites": suites, "test_group_count": 9,
        "expected_boundary_counts": {
            name: dict(zip(("attempts", "original_returns", "original_raises"), values))
            for name, values in counted.items()},
        "limits": limits, "status": "source_static_preparation_only",
        "fixture_mutations_by_packager": 0, "old_test_groups_selected": 0,
        "new_test_groups_selected": 9, "scientific_retry_count": 0,
        "quality_experiment": False, "native_pon_eligibility": False, "economic_credit": 0,
        "counter_prediction_scope": "hand-derived static predictions; actual ledger is execution authority",
        "scientific_io_scope": "34 original fixture reads; 3 query/result pairs each create-flush-fsync-readback",
        "no_external_module_aliases": True,
        "outer_text_embedding": "zlib-compressed base64; bounded decode; original raw SHA256",
        "provenance": {"original_template_sha256": OLD_TEMPLATE_SHA,
                       "authorized_test_sha256": TEST_SHA,
                       "alltime_static_review_sha256": sha(content["provenance/alltime_review/PFT_ALLTIME_QUERY_STATIC_REVIEW_ZH.md"])},
        "capture_feasibility": {
            "unchanged_limits": True, "new_scientific_measurement_performed": False,
            "historical_dense_capture_bytes": 11602587, "historical_dense_calls": 1005,
            "fixed_dimensions": {"centers_max": 2, "state_dim_max": 2, "classes_max": 3},
            "reasoned_headroom_only": True, "rigorous_total_capture_byte_bound_proved": False,
            "overflow_policy": "retain originals; unqualified result; no retry or limit increase"}}


def adapt_template(plan):
    raw = (BASE / "run_direct_probability_once.template.py").read_bytes()
    if sha(raw) != OLD_TEMPLATE_SHA:
        raise RuntimeError("old template identity")
    source = raw.decode()
    source = exact_replace(source, "Direct probability field first execution.",
                           "All-time direct field first execution.")
    changes = {
        "pft-direct-probability-colab-20270102-05110-v1": RUN_ID,
        "pft_direct_probability_v1_05110_artifacts.zip": ARTIFACT,
        "_pft_direct_probability_once_05110_v1": PREFIX,
        "pft_direct_probability_v1_05110_once": WORK,
        "pft_direct_probability_v1_source_05110.zip": CAPSULE_NAME,
        "run_direct_probability_once.template.py": TEMPLATE_NAME,
    }
    for old, new in changes.items():
        source = exact_replace(source, old, new)
    source = source.replace("ORIGINAL_FREEZE_SHA256", "COMBINED_FREEZE_SHA256")
    source = source.replace("original_source_freeze_sha256", "combined_source_freeze_sha256")
    lines = source.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("FAMILIES = "):
            lines[index] = "FAMILIES = " + repr(tuple(plan["families"]))
        elif line.startswith("EXACT_TEST_SUITES = "):
            lines[index] = "EXACT_TEST_SUITES = " + repr(plan["test_suites"])
        elif line.startswith("EXPECTED_TEST_GROUPS = "):
            lines[index] = "EXPECTED_TEST_GROUPS = 9"
    source = "\n".join(lines) + "\n"
    source = exact_replace(source, 'len(plan["load_order"]) != 38', 'len(plan["load_order"]) != 48')
    source = exact_replace(source, 'len(set(plan["load_order"])) != 38', 'len(set(plan["load_order"])) != 48')
    source = exact_replace(source, 'limits["python_source_count"] != 38', 'limits["python_source_count"] != 48')
    source = exact_replace(source, "all thirty-eight scientific source files must load once",
                           "all forty-eight frozen scientific modules must load once")
    source = exact_replace(source, '        os.environ["PFT_DIRECT_INTEGRATION_OUTPUT"] = str(root / "actual_field_io")',
                           '        actual_output = root / "actual_alltime_io"\n'
                           '        actual_output.mkdir(mode=0o700, exist_ok=False)\n'
                           '        os.environ["PFT_ALLTIME_ACTUAL_OUTPUT"] = str(actual_output)')
    source = exact_replace(source, "fixed twenty-four test groups required", "fixed nine alltime test groups required")
    source = exact_replace(source, "all_twenty_four_test_groups_completed", "all_nine_test_groups_completed")
    source = exact_replace(source, "35 selected function boundaries", "45 selected function boundaries")
    start = source.index('        "candidate_disk_readback_case_executed":')
    end = source.index('        "opaque_named_bindings":', start)
    source = source[:start] + (
        '        "actual_alltime_query_result_pairs_saved": bool(result is not None and any(\n'
        '            row["qualified_id"].endswith(".test_09_actual_saved_alltime_Y_Z_consumption")\n'
        '            and row["status"] == "passed" for row in result.records)),\n'
        '        "original_saved_t0_results_compared": bool(result is not None and any(\n'
        '            row["qualified_id"].endswith(".test_03_time_zero_matches_saved_original_results")\n'
        '            and row["status"] == "passed" for row in result.records)),\n'
        '        "old_training_and_query_test_suites_selected": False,\n'
        '        "io_scope": "34 reads of frozen original fixtures; three alltime query/result pairs are written, fsynced, and read back",\n'
    ) + source[end:]
    source = exact_replace(source, "import zipfile\n", "import zipfile\nimport zlib\n")
    source = exact_replace(source, "def embedded(text, expected, cap):",
                           "def embedded(text, expected, cap, compressed=False):")
    source = exact_replace(source, "    data = base64.b64decode(text, validate=True)\n",
                           "    data = base64.b64decode(text, validate=True)\n"
                           "    if compressed:\n"
                           "        decoder = zlib.decompressobj()\n"
                           "        data = decoder.decompress(data, cap + 1)\n"
                           "        if (len(data) > cap or not decoder.eof or\n"
                           "                decoder.unused_data or decoder.unconsumed_tail):\n"
                           "            raise RuntimeError(\"bounded compressed input admission\")\n")
    for name, cap in (("OBSERVER", 131072), ("PLAN", 65536),
                      ("TEMPLATE", 131072), ("ROOT_FREEZE", 65536)):
        old = "embedded(" + name + "_B64, " + name + "_SHA256, " + str(cap) + ")"
        new = old[:-1] + ", compressed=True)"
        source = exact_replace(source, old, new)
    return source.encode()

def write_outer(content, plan, capsule, template):
    observer = (BASE / "heat_once_observer.py").read_bytes()
    if sha(observer) != OBSERVER_SHA:
        raise RuntimeError("unchanged observer identity")
    original_inputs = {
        CAPSULE_NAME: capsule, "heat_once_observer.py": observer,
        "FIRST_EXECUTION_PLAN.json": json_bytes(plan), TEMPLATE_NAME: template}
    freeze = {"schema": "pft.alltime-once-source-freeze.v1",
              "status": "source_static_only_no_scientific_execution",
              "run_id": RUN_ID, "files": [row(name, raw) for name, raw in original_inputs.items()]}
    freeze_bytes = json_bytes(freeze)
    fields = {
        "CAPSULE_B64": base64.b64encode(capsule).decode(),
        "CAPSULE_SHA256": sha(capsule),
        "COMBINED_FREEZE_SHA256": sha(content["SOURCE_FREEZE.json"]),
        "OBSERVER_B64": base64.b64encode(zlib.compress(observer, 9)).decode(), "OBSERVER_SHA256": sha(observer),
        "PLAN_B64": base64.b64encode(zlib.compress(original_inputs["FIRST_EXECUTION_PLAN.json"], 9)).decode(),
        "PLAN_SHA256": sha(original_inputs["FIRST_EXECUTION_PLAN.json"]),
        "TEMPLATE_B64": base64.b64encode(zlib.compress(template, 9)).decode(), "TEMPLATE_SHA256": sha(template),
        "ROOT_FREEZE_B64": base64.b64encode(zlib.compress(freeze_bytes, 9)).decode(),
        "ROOT_FREEZE_SHA256": sha(freeze_bytes)}
    rendered = template.decode()
    for key, value in fields.items():
        rendered = exact_replace(rendered, "__" + key + "__", value)
    rendered_bytes = rendered.encode()
    if len(rendered_bytes) > 262144:
        raise RuntimeError("rendered source exceeds provider 256-KiB source cap")
    for name, raw in dict(original_inputs, **{"ROOT_ONCE_SOURCE_FREEZE.json": freeze_bytes,
                                           RENDERED_NAME: rendered_bytes}).items():
        (OUT / name).write_bytes(raw)
    return rendered_bytes, freeze_bytes


def static_receipt(content, plan, template, rendered):
    parsed = []
    for name, raw in sorted(content.items()):
        if name.endswith(".py"):
            ast.parse(raw, filename=name)
            if len(raw.splitlines()) >= 500:
                raise RuntimeError("original Python member is not below 500 lines: " + name)
            parsed.append(row("source/" + name, raw))
    for name, raw in ((TEMPLATE_NAME, template), (RENDERED_NAME, rendered),
                      ("heat_once_observer.py", (OUT / "heat_once_observer.py").read_bytes())):
        tree = ast.parse(raw, filename=name)
        if len(raw.splitlines()) >= 500:
            raise RuntimeError("outer source exceeds line limit")
        parsed.append(row(name, raw))
        if name in (TEMPLATE_NAME, RENDERED_NAME):
            assignments = {node.targets[0].id: ast.literal_eval(node.value)
                           for node in tree.body if isinstance(node, ast.Assign)
                           and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)}
            if (assignments["RUN_ID"] != RUN_ID or assignments["EXPECTED_TEST_GROUPS"] != 9
                    or assignments["EXACT_TEST_SUITES"] != plan["test_suites"]):
                raise RuntimeError("rendered test or run identities")
    unknown = ["EXACT_TEST_SUITES[3]", "all_twenty_four_test_groups_completed",
               "PFT_DIRECT_INTEGRATION_OUTPUT", "test_04_actual_saved_field_to_unseen_queries"]
    if any(token in template.decode() for token in unknown):
        raise RuntimeError("old suite-specific control logic remains")
    return {"schema": "pft.alltime-static-assembly-receipt.v1",
            "status": "AST_and_byte_identity_only",
            "scientific_imports": 0, "scientific_API_calls": 0,
            "scientific_tests_run": 0, "git_ref_mutations": 0,
            "files_parsed": parsed, "all_science_modules": 48,
            "source_capsule_members": len(content), "selected_new_test_groups": 9,
            "selected_old_test_groups": 0, "observed_function_boundaries": sum(
                len(v) for v in plan["observed_boundaries"].values()),
            "budget_constructor_boundaries": len(plan["budget_constructors"]),
            "dependency_order_verified_by_AST": True,
            "fixture_and_science_bytes_modified": False,
            "old_observer_sha256_unchanged": OBSERVER_SHA,
            "rendered_source_bytes": len(rendered), "rendered_source_cap": 262144,
            "rendered_source_sha256": sha(rendered),
            "source_capsule_sha256": plan["source_capsule_sha256"],
            "counter_expectations_are_static_only": True,
            "capture_budget_fits_not_proved_by_execution": True,
            "actual_scientific_outcome": None}


def main():
    OUT.mkdir(exist_ok=False)
    content, combined = copy_science()
    capsule = capsule_bytes(content)
    plan = prepare_plan(content, capsule)
    template = adapt_template(plan)
    rendered, freeze = write_outer(content, plan, capsule, template)
    receipt = static_receipt(content, plan, template, rendered)
    (OUT / "STATIC_ASSEMBLY_RECEIPT.json").write_bytes(json_bytes(receipt))
    # Freshly written metadata and source identities only; no target import/call.
    for name, raw in content.items():
        if (OUT / "source" / name).read_bytes() != raw:
            raise RuntimeError("source disk readback differs")
    print(json.dumps({"directory": str(OUT), "capsule_bytes": len(capsule),
                      "capsule_sha256": sha(capsule), "template": row(TEMPLATE_NAME, template),
                      "rendered": row(RENDERED_NAME, rendered),
                      "root_freeze_sha256": sha(freeze), "static_receipt": receipt},
                     sort_keys=True, ensure_ascii=False))


if __name__ == "__main__":
    main()

