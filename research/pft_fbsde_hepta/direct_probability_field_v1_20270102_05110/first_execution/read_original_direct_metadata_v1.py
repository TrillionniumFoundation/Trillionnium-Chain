"""Read original retained evidence only; do not import or execute its science."""
from pathlib import Path, PurePosixPath
from fractions import Fraction
from collections import Counter, defaultdict
import base64, hashlib, json, math, re, sys, time, zipfile

ROOT = Path(__file__).parent
ARCHIVE = Path("/home/qian-qi/.local/state/hepta-compute/jobs/8756adf61d58f52a7ecb0b16704bbef93af16e37caec7e5354cf5a1c45b6b652/outputs/artifacts/pft_direct_probability_v1_05110_artifacts.zip")
EXPECTED_ZIP = "9f06c1f83739db270855cf689b8e9a872246b0a1d54a5955a5a4d4c3cf600c14"
EXPECTED_FREEZE = "496b478d5d48a12058fb9df341dfbb5ad8fd0783eb571aceeee929562fdf2178"
EXPECTED_OBSERVER = "6bebfde3f5c782f78eacf69c925feeb0bbe425da16a62906f68bd6853e34f12d"
START = time.perf_counter()
checks = Counter()
failures = []
tags = Counter()
seen_budget_ids = set()
seen_opaque_ids = set()
result = {"schema": "pft.original-direct-probability.metadata-review.v1", "scope": "Retained archive identities, serialization, ledger, saved-byte joins and recorded acceptance bounds", "science_executions": 0, "science_imports": 0, "model_evaluations": 0, "scientific_rerun": False}
def ck(ok, name, detail=None):
    checks[name] += 1
    if not ok:
        failures.append({"check": name, "detail": detail})
        raise ValueError(name + ": " + str(detail))
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def unique(items):
    d = {}
    for k, v in items:
        if k in d:
            raise ValueError("duplicate JSON key")
        d[k] = v
    return d
def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
def hx(s):
    ck(type(s) is str and re.fullmatch(r"0|-?[1-9a-f][0-9a-f]*", s) is not None,
       "canonical_hex_integer")
    n = int(s, 16)
    ck(format(n, "x") == s, "hex_roundtrip")
    return n
def dec(x):
    if not isinstance(x, dict):
        ck(x is None or type(x) in (str, bool, int, float), "typed_scalar")
        if type(x) is float:
            ck(math.isfinite(x), "finite_float_metadata")
        return x
    typ = x.get("$")
    tags[typ] += 1
    if typ == "int":
        ck(set(x) == {"$", "hex"}, "int_keys")
        return hx(x["hex"])
    if typ == "Fraction":
        ck(set(x) == {"$", "n_hex", "d_hex"}, "fraction_keys")
        n, d = hx(x["n_hex"]), hx(x["d_hex"])
        ck(d > 0 and math.gcd(n, d) == 1, "canonical_fraction")
        return Fraction(n, d)
    if typ == "bytes":
        ck(set(x) == {"$", "base64", "length"}, "bytes_keys")
        b = base64.b64decode(x["base64"], validate=True)
        ck(type(x["length"]) is int and len(b) == x["length"], "byte_length")
        ck(base64.b64encode(b).decode() == x["base64"], "base64_roundtrip")
        return b
    if typ in ("tuple", "list"):
        ck(set(x) == {"$", "items"} and type(x["items"]) is list, "sequence_keys")
        a = [dec(v) for v in x["items"]]
        return tuple(a) if typ == "tuple" else a
    if typ == "dict":
        ck(set(x) == {"$", "items"} and type(x["items"]) is list, "dict_keys")
        d = {}
        for pair in x["items"]:
            ck(type(pair) is list and len(pair) == 2, "dict_pair")
            k, v = dec(pair[0]), dec(pair[1])
            ck(k not in d, "typed_dict_unique_key")
            d[k] = v
        return d
    if typ in ("dataclass", "enum", "Budget"):
        ck(type(x.get("module")) is str and type(x.get("class")) is str, "record_identity")
        if typ == "dataclass":
            ck(set(x) == {"$", "module", "class", "fields"} and type(x["fields"]) is dict,
               "dataclass_keys")
            return {"_record_class": x["class"], "_module": x["module"],
                    "fields": {k: dec(v) for k, v in x["fields"].items()}}
        if typ == "enum":
            ck(set(x) == {"$", "module", "class", "name", "value"}, "enum_keys")
            return {"_enum_class": x["class"], "_module": x["module"],
                    "name": x["name"], "value": dec(x["value"])}
        ck(set(x) == {"$", "module", "class", "id", "attributes"}, "budget_keys")
        ck(x["class"] in ("WordBudget", "IntegerBudget", "OracleBudget")
           and re.fullmatch(r"budget_[0-9]{4}", x["id"]) is not None, "budget_identity")
        seen_budget_ids.add(x["id"])
        return {"_budget_id": x["id"], "_budget_class": x["class"],
                "_module": x["module"], "attributes": dec(x["attributes"])}
    if typ == "float":
        ck(set(x) == {"$", "hex"} and type(x["hex"]) is str, "float_keys")
        v = float.fromhex(x["hex"])
        ck(math.isfinite(v) and v.hex() == x["hex"], "canonical_finite_float")
        return v
    if typ == "opaque_identity":
        ck(set(x) == {"$", "class", "id"} and x["class"] == "builtins.object"
           and re.fullmatch(r"opaque_[0-9]{4}", x["id"]) is not None, "opaque_identity_contract")
        seen_opaque_ids.add(x["id"])
        return {"_opaque_identity": x["id"], "_opaque_class": x["class"]}
    raise ValueError("unsupported retained serialization tag: " + str(typ))
def fixed(x):
    if isinstance(x, dict):
        if "_budget_id" in x:
            return {k: v for k, v in x.items() if k != "attributes"}
        return {k: fixed(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return type(x)(fixed(v) for v in x)
    return x
def plain(x):
    if isinstance(x, Fraction):
        return {"numerator": str(x.numerator), "denominator": str(x.denominator)}
    if isinstance(x, bytes):
        return {"bytes": len(x), "sha256": sha(x)}
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    return x

def rational(obj):
    ck(type(obj) is dict and set(obj) == {"n", "d"}, "wire_rational_keys")
    n, d = int(obj["n"]), int(obj["d"])
    ck(d > 0 and math.gcd(n, d) == 1, "wire_rational_normalized")
    return Fraction(n, d)
def descendants(calls, parent):
    found = []
    for c in calls:
        current = c["parent"]
        while current is not None:
            if current == parent:
                found.append(c); break
            current = calls[current]["parent"]
    return found
try:
    raw_zip = ARCHIVE.read_bytes()
    ck(len(raw_zip) == 3278712 and sha(raw_zip) == EXPECTED_ZIP, "original_zip_identity")
    with zipfile.ZipFile(ARCHIVE) as z:
        names = z.namelist()
        ck(len(names) == len(set(names)) == 2080, "zip_unique_members")
        for info in z.infolist():
            p = PurePosixPath(info.filename)
            ck(not p.is_absolute() and ".." not in p.parts and not info.is_dir(), "safe_member_path")
            ck((info.external_attr >> 16) & 0o170000 != 0o120000, "not_symlink_member")
        ck(z.testzip() is None, "all_zip_crc")
        blobs = {n: z.read(n) for n in names}
    manifest = parse(blobs["MANIFEST.json"]); listed = manifest["files"]
    ck(len(listed) == 2079, "manifest_count")
    ck({x["path"] for x in listed} == set(names) - {"MANIFEST.json"}, "manifest_completeness")
    ck(sum(x["bytes"] for x in listed) == manifest["bytes_without_manifest"] == 14106526, "manifest_total_bytes")
    ck(sum(len(b) for b in blobs.values()) == 14372936, "archive_input_total")
    for item in listed:
        b = blobs[item["path"]]
        ck(len(b) == item["bytes"] and sha(b) == item["sha256"], "manifest_member_identity", item["path"])
    res, cp, started, ledger, plan, root_freeze = [parse(blobs[n]) for n in
        ("RESULT.json", "CHECKPOINT.json", "STARTED.json", "CALL_LEDGER.json", "FIRST_EXECUTION_PLAN.json", "ROOT_ONCE_SOURCE_FREEZE.json")]
    identities = {
        "original_source_freeze_sha256": ("sources/SOURCE_FREEZE.json", EXPECTED_FREEZE),
        "observer_sha256": ("heat_once_observer.py", EXPECTED_OBSERVER),
        "source_capsule_sha256": ("pft_direct_probability_v1_source_05110.zip", "3c80f543fdece2c447557781bc36d832720b627efa7f17fb63d41631624db84c"),
        "execution_plan_sha256": ("FIRST_EXECUTION_PLAN.json", "2c4cb91e54d90ba3fee93240e7b6fc783b7b414a6c24273d1bf444bbdbf47887"),
        "root_source_freeze_sha256": ("ROOT_ONCE_SOURCE_FREEZE.json", "bd7408b7923669929782c7c01514b1d70cb27fcc088e65cd3ea7e779b3cec358"),
        "template_sha256": ("run_direct_probability_once.template.py", "35e4ad9baec7dfa110789d906d57add003b0265c89397c41a50ba135ac5ab3a0"),
    }
    for key, (path, digest) in identities.items():
        ck(sha(blobs[path]) == digest == started[key] == res[key], "frozen_input_binding", key)
    for record in root_freeze["files"] + res["source_before"] + res["source_after"]:
        b = blobs[record["path"]]
        ck(len(b) == record["bytes"] and sha(b) == record["sha256"], "source_byte_identity", record["path"])
        if "after_sha256" in record:
            ck(record["after_sha256"] == record["sha256"] and record["after_bytes"] == record["bytes"]
               and record["unchanged"] is True, "source_after_unchanged")
    ck(len(root_freeze["files"]) == 4 and len(res["source_before"]) == len(res["source_after"]) == 50,
       "fifty_bound_source_records")
    from io import BytesIO
    with zipfile.ZipFile(BytesIO(blobs["pft_direct_probability_v1_source_05110.zip"])) as capsule:
        members = capsule.namelist()
        ck(len(members) == len(set(members)) == 45 and capsule.testzip() is None, "capsule_complete_crc")
        for n in members:
            ck(capsule.read(n) == blobs["sources/" + n], "capsule_to_executed_source", n)

    expected_tests = [(s["module"], s["class"], method) for s in plan["test_suites"] for method in s["methods"]]
    ck(len(expected_tests) == len(res["tests"]) == 24, "twenty_four_tests")
    ck(cp["tests"] == res["tests"], "checkpoint_tests_match")
    for actual, expected in zip(res["tests"], expected_tests):
        ck(actual["qualified_id"] == plan["private_prefix"] + "." + ".".join(expected), "predeclared_test_order")
        ck(actual["status"] == "passed", "actual_test_passed")
        ck(actual["inclusive_cpu_seconds"] >= 0 and actual["inclusive_wall_seconds"] >= 0, "test_nonnegative_time")
    for field in ("all_twenty_four_test_groups_completed", "all_tests_passed", "source_unchanged", "observer_quiescent"):
        ck(res[field] is True and cp[field] is True, "terminal_flag_" + field)
    ck(res["fatal"] is None and res["evidence_failure"] is None and cp["fatal"] is None, "no_fatal")
    ck(res["unknown_uncheckpointed_suffix"] is False and cp["unknown_uncheckpointed_suffix"] is False, "no_unknown_suffix")
    ck(res["qualified_functional_result"] is True, "qualified_functional_result")
    ck(res["scientific_retry_count"] == 0 and res["native_pon_eligibility"] is False
       and res["model_quality_experiment"] is False and res["economic_credit"] == 0, "no_retry_native_quality_or_credit_claim")
    ck(ledger["quiescent"] is True and ledger["active_call_ids"] == [], "quiescent_ledger")
    ck(ledger["evidence_failure"] is None and all(ledger["counter_relations_at_quiescence"].values()), "ledger_evidence_complete")
    calls, events, caps = ledger["calls"], ledger["events"], ledger["captures"]
    ck(len(calls) == 1005 and len(events) == 4020 and len(caps) == 2010, "ledger_counts")
    ck(sum(c["bytes"] for c in caps) == ledger["capture_bytes"] == res["capture_bytes"] == 11602587, "capture_total_bytes")
    ck({c["path"] for c in caps} == {n for n in names if n.startswith("captures/")}, "capture_completeness")
    for c in caps:
        b = blobs[c["path"]]
        ck(len(b) == c["bytes"] and sha(b) == c["sha256"], "capture_identity")
    decoded = {n: dec(parse(blobs[n])) for n in names if n.startswith("captures/")}
    stack, phases = [], defaultdict(list)
    for seq, event in enumerate(events):
        ck(event["sequence"] == seq, "event_sequence")
        cid, kind = event["call_id"], event["kind"]
        ck(type(cid) is int and 0 <= cid < len(calls), "event_call_reference")
        phases[cid].append(kind)
        if kind == "attempt":
            ck(calls[cid]["parent"] == (stack[-1] if stack else None), "call_parent_stack")
            stack.append(cid)
        else:
            ck(bool(stack) and stack[-1] == cid, "event_stack_top")
            if kind.startswith("delivered_"):
                stack.pop()
    ck(not stack, "event_stack_empty")
    outcome_counts = Counter()
    for cid, c in enumerate(calls):
        ck(c["id"] == cid and c["attempt_sequence"] == cid, "call_order")
        ck(c["invoked"] is True and c["blocked_before_original"] is False, "original_invocation")
        ck(c["delivered"] is True and c["delivered_origin"] == "original"
           and c["evidence_complete"] is True, "original_delivery")
        ck(c["delivered_outcome"] == c["original_outcome"], "outcome_preserved")
        ck(phases[cid] == ["attempt", "invoked", "original_" + c["original_outcome"],
                           "delivered_" + c["original_outcome"]], "four_event_call_lifecycle")
        for key in ("before", "after"):
            ck(c[key]["path"] == f"captures/{cid:06d}_{key}.json", "call_capture_name")
            b = blobs[c[key]["path"]]
            ck(len(b) == c[key]["bytes"] and sha(b) == c[key]["sha256"], "call_capture_binding")
        before, after = decoded[c["before"]["path"]], decoded[c["after"]["path"]]
        ck(fixed(before["args"]) == fixed(after["args"])
           and fixed(before["kwargs"]) == fixed(after["kwargs"]), "arguments_preserved_except_budget_state")
        ck(("return" in after) == (c["original_outcome"] == "return"), "return_capture_outcome")
        outcome_counts[c["original_outcome"]] += 1
    ck(dict(outcome_counts) == {"return": 899, "raise": 106}, "reconstructed_outcomes")
    expected_totals = {"attempts": 1005, "invocations": 1005, "original_returns": 899,
                       "original_raises": 106, "delivered_returns": 899, "delivered_raises": 106,
                       "blocked_before_original": 0, "observer_generated_raises": 0,
                       "observer_replaced_returns": 0, "evidence_failures": 0}
    ck(ledger["totals"] == res["observer_totals"] == expected_totals, "reconstructed_totals")
    budgets = [dec(b) for b in ledger["budgets"]]
    ck(len(budgets) == 167 and len({b["_budget_id"] for b in budgets}) == 167, "distinct_final_budgets")
    ck(seen_budget_ids == {b["_budget_id"] for b in budgets}, "all_budget_ids_retained")
    budget_summary = {}
    for b in budgets:
        cls, attrs = b["_budget_class"], b["attributes"]
        dst = budget_summary.setdefault(cls, {"objects": 0, "final_counter_sums": {}, "final_peak_maxima": {}})
        dst["objects"] += 1
        for key in ("attempted", "charged", "admitted", "computed", "returned", "refused"):
            if key in attrs:
                ck(type(attrs[key]) is int and attrs[key] >= 0, "nonnegative_final_budget_counter")
                dst["final_counter_sums"][key] = dst["final_counter_sums"].get(key, 0) + attrs[key]
        for key, val in attrs.items():
            if key.startswith("peak_") and type(val) is int:
                dst["final_peak_maxima"][key] = max(dst["final_peak_maxima"].get(key, 0), val)

    observed = {}
    for c in calls:
        d = observed.setdefault(c["name"], {"attempts": 0, "invocations": 0,
            "original_returns": 0, "original_raises": 0, "delivered_returns": 0,
            "delivered_raises": 0, "blocked_before_original": 0})
        d["attempts"] += 1
        d["invocations"] += int(c["invoked"])
        for prefix_name in ("original", "delivered"):
            d[prefix_name + "_" + c[prefix_name + "_outcome"] + "s"] += 1
        d["blocked_before_original"] += int(c["blocked_before_original"])
    ck(observed == res["observed_boundary_counts"], "all_boundary_counts_reconstructed")
    ck(len(observed) == 36, "thirty_five_functions_plus_budget_constructor")
    for name, expected in plan["expected_boundary_counts"].items():
        ck(all(observed[name][k] == v for k, v in expected.items()), "static_boundary_count_match", name)
        ck(res["static_count_checks"][name] is True, "static_check_report_match", name)
    opaque = [dec(v) for v in ledger["opaque_identity_registry"]]
    ck(len(opaque) == res["opaque_identity_objects"] == 2, "two_exact_opaque_objects")
    ck({v["_opaque_identity"] for v in opaque} == seen_opaque_ids == {"opaque_0000", "opaque_0001"},
       "all_opaque_identity_references_bound")
    ck(ledger["opaque_named_bindings"] == res["opaque_named_bindings"] ==
       {"direct_probability_inference_v1.inference_types._CONTEXT_SEAL": "opaque_0000"}, "actual_context_seal_binding")
    prepared_seals, negative_budget_opaque = [], []
    def scan_seals(value):
        if isinstance(value, dict):
            if value.get("_record_class") == "PreparedField":
                prepared_seals.append(value["fields"]["_seal"]["_opaque_identity"])
            for v in value.values(): scan_seals(v)
        elif isinstance(value, (tuple, list)):
            for v in value: scan_seals(v)
    for value in decoded.values(): scan_seals(value)
    ck(prepared_seals and set(prepared_seals) == {"opaque_0000"}, "all_prepared_context_seals")
    for c in calls:
        before = decoded[c["before"]["path"]]; kw_budget = before["kwargs"].get("budget")
        if isinstance(kw_budget, dict) and "_opaque_identity" in kw_budget:
            ck(kw_budget["_opaque_identity"] == "opaque_0001" and c["original_outcome"] == "raise",
               "negative_nonbudget_object_original_raise")
            negative_budget_opaque.append(c["id"])
    ck(bool(negative_budget_opaque), "negative_opaque_budget_case_present")
    save_calls = [c for c in calls if c["name"] ==
                  "direct_probability_root_v1.test_root_direct_integration.save_read_bytes"]
    ck(len(save_calls) == 15, "fifteen_actual_save_read_calls")
    io_records = []
    for c in save_calls:
        before, after = decoded[c["before"]["path"]], decoded[c["after"]["path"]]
        directory, name, written = before["args"]; actual, info = after["return"]
        ck(actual == written == blobs["actual_field_io/" + name], "saved_readback_actual_bytes")
        ck(directory.endswith("/actual_field_io") and info["name"] == name and
           info["bytes"] == len(actual) and info["sha256"] == sha(actual), "saved_readback_io_identity")
        ck(all(info[k] is True for k in ("create_only", "flushed", "fsync", "actual_readback")), "saved_readback_io_flags")
        io_records.append(info)
    ck({v["name"] for v in io_records} ==
       {n[len("actual_field_io/"):] for n in names if n.startswith("actual_field_io/")}, "saved_io_complete")

    integrations = []
    roots = [c for c in calls if c["name"] ==
             "direct_probability_root_v1.test_root_direct_integration.run_fixed_case"]
    ck(len(roots) == 3, "three_actual_root_cases")
    for c, name in zip(roots, ("three-class-tie", "tight-two-hard", "tight-collision")):
        r = decoded[c["after"]["path"]]["return"]
        ck(r["case"] == name and r["actual_create_fsync_readback"] is True, "root_case_identity")
        for key, suffix in (("original_task", "task"), ("original_dataset", "dataset"), ("actual_candidate", "candidate")):
            ck(r[key] == blobs[f"actual_field_io/{name}.{suffix}.json"], "root_actual_saved_bytes")
        producer, reader = r["producer"], r["reader"]
        ck(producer["candidate_bytes"] == r["actual_candidate"] and
           producer["original_task_bytes"] == r["original_task"] and
           producer["original_dataset_bytes"] == r["original_dataset"], "producer_actual_inputs_output")
        for key, payload in (("task_sha256", r["original_task"]), ("dataset_sha256", r["original_dataset"]),
                             ("candidate_sha256", r["actual_candidate"])):
            ck(producer[key] == reader[key] == sha(payload), "producer_reader_actual_identity")
        risk = reader["risk"]
        ck(reader["accepted"] is True and risk["accepted"] is True and
           risk["original_label_nll_excess_upper"] <= risk["epsilon"], "recorded_original_risk_accepted")
        ck(risk["prediction_error_upper"] == risk["residual_bound"] + risk["e_phi"], "recorded_error_terms_join")
        ck(risk["original_label_nll_excess_upper"] ==
           risk["smoothing_excess_upper"] + risk["original_label_transfer_upper"], "recorded_risk_terms_join")
        ck(risk["e_phi"] == reader["gaussian_origin"]["e_phi"], "actual_origin_error_used")
        ck(producer["gradient_steps"] == r["gradient_steps"] == 0 and
           producer["matrix_inverse_used"] is False and r["matrix_inverse_used"] is False, "direct_finite_algebra_execution_scope")
        ck(reader["native_execution"] is False and r["native_execution"] is False
           and r["economic_credit"] == 0 and r["quality_experiment"] is False, "root_no_native_credit_quality")
        if name == "three-class-tie":
            ck(reader["targets"]["target_denominator"] == 384 and
               reader["targets"]["target_numerators"] == ((163, 163, 58),), "nonbinary_target_retained")
            ck(risk["residual_bound"] == Fraction(1, 1536) and
               risk["original_label_nll_excess_upper"] == Fraction(49, 192), "three_class_exact_risk")
        else:
            ck(producer["readout_report"]["completed_neumann_levels"] == 12 and
               producer["readout_report"]["completed_dense_products"] == 96, "twelve_levels_actually_completed")
            ck(reader["gaussian_origin"]["exp_branches"] ==
               {"zero_anchor": 2, "proved_tail": 0, "finite_taylor": 2}, "nonzero_gaussian_taylor_source")
            ck(risk["epsilon"] == Fraction(1, 1024), "tight_original_objective_epsilon")
            if name == "tight-collision":
                ck(reader["targets"]["raw_to_group"] == (0, 0, 1, None)
                   and reader["targets"]["group_weights"] == (Fraction(4), Fraction(1)), "collision_and_zero_weight_original_mapping")
        integrations.append({"call_id": c["id"], "case": name, "candidate": plain(r["actual_candidate"]),
            "reader_risk": plain(risk), "gaussian_origin": plain(reader["gaussian_origin"]), "io": r["io"],
            "producer_numeric_accounting": plain(producer["numeric_accounting"]),
            "producer_codec_accounting": plain(producer["codec_accounting"]), "reader_numeric_after": plain(reader["numeric_after"])})
    query_root = [c for c in calls if c["name"] ==
                  "direct_probability_root_v1.test_root_saved_field_query.run_saved_field_queries"]
    ck(len(query_root) == 1, "one_saved_field_query_root")
    qr = query_root[0]; qr_value = decoded[qr["after"]["path"]]["return"]
    desc = descendants(calls, qr["id"])
    load_calls = [c for c in desc if c["name"].endswith(".prepare_field_bytes")]
    query_calls = [c for c in desc if c["name"].endswith(".query_field_bytes")]
    training_reads = [c for c in desc if c["name"].endswith(".read_saved_training")]
    ck(len(load_calls) == 1 and len(query_calls) == 3 and len(training_reads) == 1,
       "one_actual_load_three_queries_one_training_read")
    ck(not any(c["name"].endswith(".produce_field_bytes") for c in desc), "no_training_replay_in_queries")
    originals, entries = decoded[training_reads[0]["after"]["path"]]["return"]
    for original, entry, suffix in zip(originals, entries, ("task", "dataset", "candidate")):
        name = "tight-two-hard." + suffix + ".json"
        ck(original == blobs["actual_field_io/" + name] and entry["name"] == name
           and entry["actual_read"] is True and entry["bytes"] == len(original)
           and entry["sha256"] == sha(original), "actual_saved_training_reconsumed")
    load_before = decoded[load_calls[0]["before"]["path"]]
    loaded_context, loaded_report = decoded[load_calls[0]["after"]["path"]]["return"]
    ck(load_before["args"] == originals, "loader_used_actual_originals")
    ck(loaded_report == qr_value["load_report"] and loaded_report["prepared"] is True, "actual_load_report_join")
    ck(loaded_report["reader_new_numeric_admitted_operations"] > 0 and
       loaded_report["load_cost_reported_separately_from_queries"] is True, "load_cost_not_free")

    query_reports = []
    for c, q, label in zip(query_calls, qr_value["queries"], ("midpoint", "quarter", "right")):
        before, after = decoded[c["before"]["path"]], decoded[c["after"]["path"]]; r = after["return"]
        ck(q["label"] == label and q["query_bytes"] == blobs[f"actual_field_io/{label}.query.json"]
           and q["result_bytes"] == blobs[f"actual_field_io/{label}.query-result.json"], "actual_query_bytes_join")
        ck(before["args"][0] == loaded_context and before["args"][1] == q["query_bytes"], "same_prepared_context_and_actual_query")
        ck(r["result_bytes"] == q["result_bytes"] and r["execution"] == q["execution"], "actual_query_result_join")
        wire = parse(q["result_bytes"])
        ck(wire["candidate_sha256"] == loaded_report["candidate_sha256"] == sha(originals[2]), "saved_field_query_binding")
        semantic, kernel, argmax = (wire[k] for k in ("semantic", "kernel", "argmax"))
        denominator = int(semantic["probability_denominator"])
        probabilities = tuple(Fraction(int(v), denominator) for v in semantic["probability_numerators"])
        ck(sum(probabilities) == 1 and all(Fraction(1, 8) <= v <= Fraction(7, 8) for v in probabilities),
           "actual_query_probability_simplex_floor")
        for v, bounds in zip(probabilities, semantic["ideal_probability_enclosures"]):
            ck(rational(bounds["lower"]) <= v <= rational(bounds["upper"]), "saved_probability_in_recorded_ideal_enclosure")
        ck(r["execution"]["load_repeated"] is False and r["execution"]["load_cost_included_in_query_totals"] is False,
           "query_cost_separate")
        ck(wire["scope"]["time_integration_used"] is False and wire["scope"]["gradient_used"] is False, "direct_query_scope")
        if label == "midpoint":
            ck(probabilities == (Fraction(1, 2), Fraction(1, 2)) and argmax["status"] == "proved_tie"
               and rational(kernel["gate_row_l1_error_upper"]) == 0, "exact_midpoint_tie")
        elif label == "quarter":
            ck(argmax["status"] == "unique" and argmax["unique_index"] == 0 and
               kernel["exp_branches"] == {"zero_anchor": 1, "proved_tail": 0, "finite_taylor": 1}, "quarter_nontraining_taylor_query")
        else:
            ck(argmax["status"] == "unique" and argmax["unique_index"] == 1 and
               kernel["exp_branches"] == {"zero_anchor": 1, "proved_tail": 1, "finite_taylor": 0}, "far_nontraining_tail_query")
        query_reports.append({"call_id": c["id"], "label": label, "query": plain(q["query_bytes"]),
            "result": plain(q["result_bytes"]), "semantic": semantic, "kernel": kernel,
            "argmax": argmax, "execution": plain(q["execution"])})
    result.update({
        "archive": {"bytes": len(raw_zip), "sha256": sha(raw_zip), "members": len(names)},
        "manifest_members": len(listed), "source_files": 50, "test_groups": 24,
        "calls": len(calls), "captures": len(caps), "events": len(events),
        "original_outcomes": dict(outcome_counts), "budgets": budget_summary,
        "observed_boundary_counts": observed, "opaque_object_count": len(opaque),
        "opaque_negative_budget_calls": negative_budget_opaque,
        "budget_accounting_scope": "Each distinct final budget once; heterogeneous units remain separate",
        "boundary_timing_scope": "Nested boundary durations are not summed",
        "saved_readback_records": io_records, "root_integrations": integrations,
        "actual_saved_field_load": plain(loaded_report), "unseen_saved_field_queries": query_reports,
        "original_costs": {k: res[k] for k in (
            "wall_run_entry_through_terminal_checkpoint_seconds", "cpu_run_entry_through_terminal_checkpoint_seconds",
            "setup_wall_seconds", "process_max_rss_kib_linux", "timing_scope")},
        "original_science_result_sha256": sha(blobs["RESULT.json"]), "original_science_not_reexecuted": True,
    })
except BaseException as exc:
    import traceback
    result["metadata_review_exception"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
finally:
    result["check_counts"] = dict(sorted(checks.items())); result["checks"] = sum(checks.values())
    result["typed_value_counts"] = dict(tags); result["failures"] = failures
    result["qualified_metadata_review"] = not failures and "metadata_review_exception" not in result
    result["metadata_wall_seconds"] = time.perf_counter() - START
    result["review_source_sha256"] = sha(Path(__file__).read_bytes())
    with (ROOT / "ROOT_DIRECT_METADATA_REVIEW_V1.json").open("x", encoding="utf-8") as output:
        output.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("qualified_metadata_review", "checks", "failures", "metadata_wall_seconds")}))
    if "metadata_review_exception" in result: print(json.dumps(result["metadata_review_exception"]))
    sys.exit(0 if result["qualified_metadata_review"] else 1)
