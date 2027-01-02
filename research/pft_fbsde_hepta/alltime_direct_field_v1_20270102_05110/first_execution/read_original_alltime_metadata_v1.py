"""Read original retained evidence only; do not import or execute its science."""
from pathlib import Path, PurePosixPath
from fractions import Fraction
from collections import Counter, defaultdict
import base64, hashlib, json, math, re, sys, time, zipfile

ROOT = Path(__file__).parent
ARCHIVE = ROOT / "pft_alltime_field_v1_05110_artifacts.zip"
EXPECTED_ZIP = "ac1d50a094bb46f261d2860f3dc5d327601eb83eece3ee48dd0d322a0ebe4184"
EXPECTED_FREEZE = "49731614375d8c06e1d260bf98e69813632218ac446167a0cf8e738c80f09a51"
EXPECTED_OBSERVER = "6bebfde3f5c782f78eacf69c925feeb0bbe425da16a62906f68bd6853e34f12d"
START = time.perf_counter()
checks = Counter()
failures = []
tags = Counter()
seen_budget_ids = set()
seen_opaque_ids = set()
result = {"schema": "pft.original-alltime-field.metadata-review.v1", "scope": "Retained archive identities, serialization, ledger, saved-byte joins and recorded acceptance bounds", "science_executions": 0, "science_imports": 0, "model_evaluations": 0, "scientific_rerun": False}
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
    ck(len(raw_zip) == 2858522 and sha(raw_zip) == EXPECTED_ZIP, "original_zip_identity")
    with zipfile.ZipFile(ARCHIVE) as z:
        names = z.namelist()
        ck(len(names) == len(set(names)) == 1208, "zip_unique_members")
        for info in z.infolist():
            p = PurePosixPath(info.filename)
            ck(not p.is_absolute() and ".." not in p.parts and not info.is_dir(), "safe_member_path")
            ck((info.external_attr >> 16) & 0o170000 != 0o120000, "not_symlink_member")
        ck(z.testzip() is None, "all_zip_crc")
        blobs = {n: z.read(n) for n in names}
    manifest = parse(blobs["MANIFEST.json"]); listed = manifest["files"]
    ck(len(listed) == 1207, "manifest_count")
    ck({x["path"] for x in listed} == set(names) - {"MANIFEST.json"}, "manifest_completeness")
    ck(sum(x["bytes"] for x in listed) == manifest["bytes_without_manifest"] == 9563021, "manifest_total_bytes")
    ck(sum(len(b) for b in blobs.values()) == 9719621, "archive_input_total")
    for item in listed:
        b = blobs[item["path"]]
        ck(len(b) == item["bytes"] and sha(b) == item["sha256"], "manifest_member_identity", item["path"])
    res, cp, started, ledger, plan, root_freeze = [parse(blobs[n]) for n in
        ("RESULT.json", "CHECKPOINT.json", "STARTED.json", "CALL_LEDGER.json", "FIRST_EXECUTION_PLAN.json", "ROOT_ONCE_SOURCE_FREEZE.json")]
    identities = {
        "combined_source_freeze_sha256": ("sources/SOURCE_FREEZE.json", EXPECTED_FREEZE),
        "observer_sha256": ("heat_once_observer.py", EXPECTED_OBSERVER),
        "source_capsule_sha256": ("pft_alltime_field_v1_source_05110.zip", "8d84f9f4218fdeffd6b54272d55466fc5eabc9586522edec38f551b2ba92715c"),
        "execution_plan_sha256": ("FIRST_EXECUTION_PLAN.json", "e23fb14654be574924c6b82e33b7afec775303fb3d8e90dd10258453d6335a64"),
        "root_source_freeze_sha256": ("ROOT_ONCE_SOURCE_FREEZE.json", "1edde48b3095bb23816fbc78abbc7a13db8299ed9b8efc9a6df9ca7595b2cd58"),
        "template_sha256": ("run_alltime_field_once.template.py", "3fb7896aa9d244f446b76e419252c2b2f63a99edec16695d5a3236e1fbdc135d"),
    }
    for key, (path, digest) in identities.items():
        ck(sha(blobs[path]) == digest == started[key] == res[key], "frozen_input_binding", key)
    for record in root_freeze["files"] + res["source_before"] + res["source_after"]:
        b = blobs[record["path"]]
        ck(len(b) == record["bytes"] and sha(b) == record["sha256"], "source_byte_identity", record["path"])
        if "after_sha256" in record:
            ck(record["after_sha256"] == record["sha256"] and record["after_bytes"] == record["bytes"]
               and record["unchanged"] is True, "source_after_unchanged")
    ck(len(root_freeze["files"]) == 4 and len(res["source_before"]) == len(res["source_after"]) == 85,
       "eighty_five_bound_source_records")
    from io import BytesIO
    with zipfile.ZipFile(BytesIO(blobs["pft_alltime_field_v1_source_05110.zip"])) as capsule:
        members = capsule.namelist()
        ck(len(members) == len(set(members)) == 80 and capsule.testzip() is None, "capsule_complete_crc")
        for n in members:
            ck(capsule.read(n) == blobs["sources/" + n], "capsule_to_executed_source", n)

    expected_tests = [(s["module"], s["class"], method) for s in plan["test_suites"] for method in s["methods"]]
    ck(len(expected_tests) == len(res["tests"]) == 9, "nine_tests")
    ck(cp["tests"] == res["tests"], "checkpoint_tests_match")
    for actual, expected in zip(res["tests"], expected_tests):
        ck(actual["qualified_id"] == plan["private_prefix"] + "." + ".".join(expected), "predeclared_test_order")
        ck(actual["status"] == "passed", "actual_test_passed")
        ck(actual["inclusive_cpu_seconds"] >= 0 and actual["inclusive_wall_seconds"] >= 0, "test_nonnegative_time")
    for field in ("all_nine_test_groups_completed", "all_tests_passed", "source_unchanged", "observer_quiescent"):
        ck(res[field] is True and cp[field] is True, "terminal_flag_" + field)
    ck(res["fatal"] is None and res["evidence_failure"] is None and cp["fatal"] is None, "no_fatal")
    ck(res["unknown_uncheckpointed_suffix"] is False and cp["unknown_uncheckpointed_suffix"] is False, "no_unknown_suffix")
    ck(res["qualified_functional_result"] is True, "qualified_functional_result")
    ck(res["scientific_retry_count"] == 0 and res["native_pon_eligibility"] is False
       and res["model_quality_experiment"] is False and res["economic_credit"] == 0, "no_retry_native_quality_or_credit_claim")
    ck(ledger["quiescent"] is True and ledger["active_call_ids"] == [], "quiescent_ledger")
    ck(ledger["evidence_failure"] is None and all(ledger["counter_relations_at_quiescence"].values()), "ledger_evidence_complete")
    calls, events, caps = ledger["calls"], ledger["events"], ledger["captures"]
    ck(len(calls) == 556 and len(events) == 2224 and len(caps) == 1112, "ledger_counts")
    ck(sum(c["bytes"] for c in caps) == ledger["capture_bytes"] == res["capture_bytes"] == 7748727, "capture_total_bytes")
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
    ck(dict(outcome_counts) == {"return": 506, "raise": 50}, "reconstructed_outcomes")
    expected_totals = {"attempts": 556, "invocations": 556, "original_returns": 506,
                       "original_raises": 50, "delivered_returns": 506, "delivered_raises": 50,
                       "blocked_before_original": 0, "observer_generated_raises": 0,
                       "observer_replaced_returns": 0, "evidence_failures": 0}
    ck(ledger["totals"] == res["observer_totals"] == expected_totals, "reconstructed_totals")
    budgets = [dec(b) for b in ledger["budgets"]]
    ck(len(budgets) == 89 and len({b["_budget_id"] for b in budgets}) == 89, "distinct_final_budgets")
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

    observed = {name: {"attempts": 0, "invocations": 0, "original_returns": 0, "original_raises": 0, "delivered_returns": 0, "delivered_raises": 0, "blocked_before_original": 0} for name in ([module+"."+fn for module,fns in plan["observed_boundaries"].items() for fn in fns]+[module+"."+cls+".__init__" for module,cls in plan["budget_constructors"].items()])}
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
    ck(len(observed) == 46, "forty_five_functions_plus_budget_constructor")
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
    def before(c): return decoded[c['before']['path']]
    def returned(c): return decoded[c['after']['path']]['return']
    def selected(suffix, original=None):
        return [c for c in calls if c['name'].endswith(suffix) and
                (original is None or c['original_outcome'] == original)]
    def vec(values): return tuple(rational(v) for v in values)
    def mat(rows): return tuple(vec(row) for row in rows)
    def box(value):
        ck(set(value) == {'lower', 'upper'}, 'box_keys')
        lo, hi = rational(value['lower']), rational(value['upper'])
        ck(lo <= hi, 'ordered_rational_bounds')
        return lo, hi
    def boxexact(value, exact, name):
        ck(box(value) == (exact, exact), name, plain(exact))
    def boxes_including(values, approximations, name):
        ck(len(values) == len(approximations), 'box_shape_' + name)
        for bounds, approx in zip(values, approximations):
            lo, hi = box(bounds); ck(lo <= approx <= hi, 'approximation_enclosed_' + name)
    def matrix_including(values, approximations, name):
        ck(len(values) == len(approximations), 'matrix_box_shape_' + name)
        for bounds, approx in zip(values, approximations): boxes_including(bounds, approx, name)

    fixture_calls = selected('.read_fixture_bytes')
    ck(len(fixture_calls) == 34, 'thirty_four_original_fixture_reads')
    fixture_records = []
    for c in fixture_calls:
        requested, = before(c)['args']; raw, record = returned(c)
        path = 'sources/direct_probability_alltime_v1/testdata/' + requested
        ck(raw == blobs[path], 'fixture_original_byte_join', requested)
        ck(record == {'name': requested, 'bytes': len(raw), 'sha256': sha(raw), 'actual_read': True},
           'fixture_read_record_identity')
        fixture_records.append(record)
    loads = selected('.prepare_field_bytes')
    ck(len(loads) == 10, 'ten_actual_preparations')
    for c in loads:
        originals = before(c)['args']; context, report = returned(c); fields = context['fields']
        ck(len(originals) == 3 and report['prepared'] is True, 'prepared_original_triplet')
        for key, raw in zip(('task', 'dataset', 'candidate'), originals):
            ck(fields[key + '_bytes'] == raw and fields[key + '_sha256'] == report[key + '_sha256'] == sha(raw),
               'load_original_context_report_binding')
        ck(report['load_cost_reported_separately_from_queries'] is True and
           report['reader_new_numeric_admitted_operations'] > 0, 'positive_separate_load_cost')
    save_calls = selected('.save_query_pair')
    ck(len(save_calls) == 3, 'three_actual_save_pairs')
    io_records = []
    for c in save_calls:
        label, query_raw, result_raw = before(c)['args']; actuals, records = returned(c)
        ck(actuals == (query_raw, result_raw) and len(records) == 2, 'actual_saved_pair_bytes')
        for raw, record, suffix in zip(actuals, records, ('query', 'result')):
            name = label + '.' + suffix + '.json'
            ck(raw == blobs['actual_alltime_io/' + name], 'saved_disk_archive_byte_join')
            ck(record == {'name': name, 'bytes': len(raw), 'sha256': sha(raw),
                          'create_only': True, 'flushed': True, 'fsync': True, 'actual_readback': True},
               'saved_io_record_exact')
            io_records.append(record)
    ck({v['name'] for v in io_records} ==
       {n.split('/', 1)[1] for n in names if n.startswith('actual_alltime_io/')}, 'all_saved_files_accounted')

    queries = selected('.query_alltime_field_bytes', 'return')
    ck(len(queries) == 15, 'fifteen_original_alltime_query_returns')
    query_records = []
    for c in queries:
        context, raw_request = before(c)['args']; cf = context['fields']
        value = returned(c); wire = parse(value['result_bytes']); request = parse(raw_request)
        ck(wire['query_sha256'] == sha(raw_request) and wire['query_id'] == request['query_id'], 'query_wire_identity')
        for key in ('task_sha256', 'dataset_sha256', 'candidate_sha256', 'encoder_sha256'):
            ck(wire[key] == request[key] == cf[key], 'query_original_field_binding')
        execution = value['execution']
        ck(execution['result_sha256'] == sha(value['result_bytes']) and
           execution['result_bytes'] == len(value['result_bytes']), 'actual_result_bytes_identity')
        ck(execution['load_repeated'] is False and execution['load_cost_included_in_query_totals'] is False
           and execution['context_reused_explicitly'] is True and execution['source_context_mutated'] is False,
           'query_reuses_actual_context')
        ck(execution['new_numeric_admitted_operations'] ==
           execution['numeric_after']['admitted'] - execution['numeric_before']['admitted'] > 0,
           'query_actual_numeric_cost')
        ck(wire['Z']['meaning'] == 'sigma_times_ideal_field_spatial_Jacobian' and
           wire['Z']['derivative_of_rounded_query_program'] is False, 'ideal_field_derivative_scope')
        for key in ('floating_exp_used', 'time_integration_used', 'gradient_used',
                    'full_fbsde_trajectory_computed', 'arbitrary_prescribed_terminal_problem_solved',
                    'native_execution', 'economic_credit_authorized'):
            ck(wire['scope'][key] is False, 'query_scope_' + key)
        ck(wire['coupled_system']['bsde_sign_convention'] == 'dY=-f_H*dt+Z*dW' and
           mat(wire['coupled_system']['H']) == mat(request['coupling']), 'actual_coupling_request_binding')
        sem, gate = wire['semantic'], wire['kernel']
        probabilities = tuple(Fraction(int(v), int(sem['probability_denominator'])) for v in sem['probability_numerators'])
        ck(sum(probabilities) == 1 and all(v >= cf['delta'] for v in probabilities), 'exact_simplex_and_floor')
        boxes_including(sem['ideal_probability_enclosures'], probabilities, 'semantic')
        boxes_including(wire['control']['ideal_enclosures'], vec(wire['control']['approximation']), 'control')
        matrix_including(wire['Z']['ideal_control_enclosures'], mat(wire['Z']['control_approximation']), 'Z_control')
        matrix_including(wire['Z']['ideal_semantic_enclosures'], mat(wire['Z']['semantic_approximation']), 'Z_semantic')
        for key in ('H_semantic', 'forward_drift', 'backward_driver'):
            boxes_including(wire['coupled_system']['ideal_' + key + '_enclosures'],
                            vec(wire['coupled_system'][key + '_approximation']), key)
        desc = descendants(calls, c['id'])
        for suffix in ('.alltime_gate', '.field_values', '.coupled_values', '.alltime_wire'):
            ck(sum(d['name'].endswith(suffix) and d['original_outcome'] == 'return' for d in desc) == 1,
               'one_actual_query_component_' + suffix)
        wc = next(d for d in desc if d['name'].endswith('.alltime_wire'))
        encoded = returned(wc)
        ck(json.loads(json.dumps(plain(encoded))) == wire, 'original_wire_to_actual_json_join')
        query_records.append({'call_id': c['id'], 'request': request, 'wire': wire,
                              'result_identity': plain(value['result_bytes']), 'execution': plain(execution)})
    golden_counts = Counter()
    for record, c in zip(query_records, queries):
        w, req = record['wire'], record['request']; cf = before(c)['args'][0]['fields']
        t, x = rational(req['t']), vec(req['x']); width = rational(w['geometry']['w'])
        centers = cf['states']; system = w['coupled_system']
        if cf['dimension'] == 1 and len(centers) == 1:
            ck(t in (Fraction(0), Fraction(1,2), Fraction(1)) and x == (Fraction(3),), 'one_center_fixed_points')
            boxexact(w['control']['ideal_enclosures'][0], 3 / width, 'one_center_control_golden')
            boxexact(w['Z']['ideal_control_enclosures'][0][0], 1 / width, 'one_center_Z_golden')
            boxexact(system['ideal_H_semantic_enclosures'][0], Fraction(435,1024), 'one_center_H_golden')
            boxexact(system['ideal_forward_drift_enclosures'][0], -3 / width + Fraction(435,1024), 'one_center_b_golden')
            boxexact(system['ideal_backward_driver_enclosures'][0], -Fraction(435,1024) / width, 'one_center_f_golden')
            for row in w['Z']['ideal_semantic_enclosures']: boxexact(row[0], Fraction(0), 'one_center_semantic_Z_zero')
            golden_counts['one_center'] += 1
        elif cf['dimension'] == 2:
            ck(t == Fraction(3,2) and x == (0,0), 'd2_terminal_input')
            ck(rational(w['geometry']['w0']) == Fraction(29,8) and width == Fraction(1,4), 'd2_rational_widths')
            for bound, exact in zip(w['control']['ideal_enclosures'], (Fraction(-261,8), Fraction(261,4))):
                boxexact(bound, exact, 'd2_control_golden')
            for k, row in enumerate(w['Z']['ideal_control_enclosures']):
                for j, bound in enumerate(row): boxexact(bound, Fraction(27,4) if k == j else Fraction(0), 'd2_Z_golden')
            for row in w['Z']['ideal_semantic_enclosures']:
                for bound in row: boxexact(bound, Fraction(0), 'd2_semantic_Z_zero')
            for key, exacts in (
                    ('H_semantic', (Fraction(27,1024), Fraction(997,1024))),
                    ('forward_drift', (Fraction(66843,1024), Fraction(-132635,1024))),
                    ('backward_driver', (Fraction(-243,2048), Fraction(-8973,2048), 0, 0, 0))):
                ck(len(system['ideal_' + key + '_enclosures']) == len(exacts), 'd2_' + key + '_length')
                for bound, exact in zip(system['ideal_' + key + '_enclosures'], exacts): boxexact(bound, exact, 'd2_' + key + '_golden')
            golden_counts['d2'] += 1
        elif (t,x[0]) in ((0,Fraction(1,2)),(Fraction(1,2),Fraction(67,8)),(1,Fraction(65,4))):
            golden_counts['moving_midpoint'] += 1
            zexact = {Fraction(0): Fraction(-511,2), Fraction(1,2): Fraction(-4090,9), Fraction(1): Fraction(-1023)}[t]
            ck(rational(w['kernel']['gate_row_l1_error_upper']) == 0 and w['argmax']['status'] == 'proved_tie', 'exact_moving_midpoint_gate')
            boxexact(w['control']['ideal_enclosures'][0], Fraction(-63,4), 'moving_midpoint_control')
            boxexact(w['Z']['ideal_control_enclosures'][0][0], zexact, 'moving_midpoint_Z')
            delta = Fraction(24573,32768)
            for bound, exact in zip(w['Z']['ideal_semantic_enclosures'], (-16*delta/width,16*delta/width)):
                boxexact(bound[0], exact, 'moving_midpoint_semantic_Z')
            boxexact(system['ideal_forward_drift_enclosures'][0], Fraction(63,4), 'moving_midpoint_b')
            for bound in system['ideal_backward_driver_enclosures']: boxexact(bound, Fraction(0), 'moving_midpoint_f')
        elif t != 0:
            golden_counts['asymmetric'] += 1
            ck((t,x[0]) in ((Fraction(1,2),Fraction(131,16)),(1,Fraction(65,2))), 'asymmetric_fixed_inputs')
            p0,p1=box(w['kernel']['ideal_gate_enclosures'][1]); endpoints=(p0*(1-p0),p1*(1-p1))
            vmin=min(endpoints);vmax=Fraction(1,4) if p0<=Fraction(1,2)<=p1 else max(endpoints)
            independent=((w['control']['ideal_enclosures'][0],((x[0]-64*p1)/width,(x[0]-64*p0)/width)),
                         (w['Z']['ideal_control_enclosures'][0][0],(1/width-4096*vmax/width**2,1/width-4096*vmin/width**2)),
                         (w['Z']['ideal_semantic_enclosures'][0][0],(-64*Fraction(24573,32768)*vmax/width,-64*Fraction(24573,32768)*vmin/width)))
            for bound, ref in independent:
                lo,hi=box(bound);ck(lo<=ref[0]<=ref[1]<=hi,'independent_Bernoulli_interval_contained')
            if t==Fraction(1,2):
                ck(vec(w['kernel']['shifted_arguments'])==(0,8),'nonzero_time_Taylor_argument')
                ck(w['semantic']==parse(blobs['sources/direct_probability_alltime_v1/testdata/quarter.query-result.json'])['semantic'],
                   'half_time_original_semantic_join')
            else:
                ck(w['kernel']['exp_branches']=={'zero_anchor':1,'finite_taylor':0,'proved_tail':1} and
                   w['argmax']['unique_index']==1,'terminal_tail_and_unique_class')
        else:
            ck(x[0] in (Fraction(1,4),2),'other_time_zero_input')
            golden_counts['other_t0'] += 1
        if t==0 and cf['vocabulary']==2:
            label={Fraction(1,2):'midpoint',Fraction(1,4):'quarter',Fraction(2):'right'}[x[0]]
            old=parse(blobs['sources/direct_probability_alltime_v1/testdata/'+label+'.query-result.json'])
            for key in ('semantic','kernel','argmax'):ck(w[key]==old[key],'retained_original_t0_join_'+key)
    ck(dict(golden_counts)=={'one_center':3,'moving_midpoint':5,'other_t0':2,'asymmetric':3,'d2':2},'all_query_goldens_classified')

    rejected = selected('.query_alltime_field_bytes','raise'); refusal_records=[]
    ck(len(rejected)==25,'twenty_five_actual_rejections')
    for c in rejected:
        error=decoded[c['after']['path']]['exception']; attrs=error['attributes']
        ck(type(error['traceback']) is str and error['traceback'],'original_exception_traceback_preserved')
        ck(error['type'] in ('OracleRefusal','UnicodeDecodeError'),'original_rejection_types')
        if error['type']=='UnicodeDecodeError':
            ck(before(c)['args'][1]==b'\xff' and error['args'][1]==b'\xff','invalid_UTF8_original_bytes_preserved')
        done=attrs['alltime_fields_completed_before_raise']; coupled=attrs['alltime_coupling_completed_before_raise']
        if done:
            ck(coupled is True and attrs['alltime_query_stage']=='alltime_result_serialization' and
               attrs['alltime_numeric_accounting_at_raise']['admitted']>0,'late_refusal_retains_completed_work')
            desc=descendants(calls,c['id'])
            ck(any(d['name'].endswith('.field_values') and d['original_outcome']=='return' for d in desc) and
               any(d['name'].endswith('.coupled_values') and d['original_outcome']=='return' for d in desc),
               'late_refusal_has_actual_field_and_coupling_returns')
        refusal_records.append({'call_id':c['id'],'type':error['type'],'code':attrs.get('code'),
                                'stage':attrs['alltime_query_stage'],'fields_completed':done,'coupling_completed':coupled})
    ck(sum(v['fields_completed'] for v in refusal_records)==1,'one_late_output_refusal')
    ck(Counter(v['type'] for v in refusal_records)=={'OracleRefusal':24,'UnicodeDecodeError':1},'original_exception_type_counts')
    root_calls=selected('.run_actual_saved_queries');ck(len(root_calls)==1,'one_actual_saved_query_root')
    qr=root_calls[0]; rootvalue=returned(qr);desc=descendants(calls,qr['id'])
    rootloads=[c for c in desc if c['name'].endswith('.prepare_field_bytes')]
    rootqueries=[c for c in desc if c['name'].endswith('.query_alltime_field_bytes')]
    rootreads=[c for c in desc if c['name'].endswith('.read_fixture_bytes')]
    ck(len(rootloads)==2 and len(rootqueries)==3 and len(rootreads)==6,'actual_root_two_loads_three_queries_six_reads')
    ck(rootvalue['context_count']==2 and rootvalue['query_count']==3 and rootvalue['producer_called'] is False,
       'saved_root_counts_match_calls')
    ck(not any(c['name'].endswith(('.produce_field_bytes','.query_field_bytes')) for c in calls),
       'no_old_producer_or_old_query_executed')
    contexts={}
    load_costs=[]
    for c, report in zip(rootloads,rootvalue['loads']):
        context, actual=returned(c);ck(actual==report,'actual_saved_load_report_join')
        contexts[report['candidate_sha256']]=context
        load_costs.append({k:plain(report[k]) for k in ('candidate_sha256','reader_new_numeric_admitted_operations',
                           'reader_codec_accounting','context_extraction_codec_accounting','timing')})
    saved_query_records=[]
    for c,row,label in zip(rootqueries,rootvalue['queries'],('terminal-midpoint','half-time-asymmetric','terminal-d2')):
        ck(row['label']==label,'saved_query_order');context,raw=before(c)['args'];v=returned(c)
        ck(context==contexts[row['candidate_sha256']] and raw==row['actual_query_bytes'],'actual_loaded_context_consumed')
        ck(v['result_bytes']==row['actual_result_bytes'] and v['execution']==row['execution'],'actual_result_consumed')
        for key,suffix in (('actual_query_bytes','query'),('actual_result_bytes','result')):
            ck(row[key]==blobs['actual_alltime_io/'+label+'.'+suffix+'.json'],'root_actual_saved_byte_join')
        records=next(returned(s)[1] for s in save_calls if before(s)['args'][0]==label)
        ck(records==row['io'],'root_actual_saved_io_join')
        saved_query_records.append({'call_id':c['id'],'label':label,'candidate_sha256':row['candidate_sha256'],
                                   'query':plain(raw),'result':plain(v['result_bytes']),'io':row['io'],
                                   'numeric_admitted':v['execution']['new_numeric_admitted_operations'],
                                   'timing':v['execution']['timing']})
    for b in budgets:
        attrs=b['attributes']
        if all(k in attrs for k in ('attempted','admitted','computed','returned')):
            ck(attrs['attempted']>=attrs['admitted']>=attrs['computed']>=attrs['returned']>=0,'final_budget_counter_order')
            for key in ('attempted','admitted','computed','returned'):
                ck(sum(v.get(key,0) for v in attrs['categories'].values())==attrs[key],'final_budget_categories_'+key)
    ck(res['declared_limits']==plan['limits'],'original_frozen_limits_unchanged')
    ck(sum(len(b) for b in blobs.values())<=plan['limits']['archive_input_bytes'] and
       len(raw_zip)<=plan['limits']['artifact_bytes'] and ledger['capture_bytes']<=plan['limits']['capture_bytes'],
       'original_actual_sizes_within_frozen_limits')
    result.update({
        'archive':{'bytes':len(raw_zip),'sha256':sha(raw_zip),'members':len(names),'uncompressed_bytes':sum(map(len,blobs.values()))},
        'manifest_members':len(listed),'source_files':85,'test_groups':9,
        'calls':len(calls),'captures':len(caps),'events':len(events),'capture_bytes':ledger['capture_bytes'],
        'original_outcomes':dict(outcome_counts),'budgets':budget_summary,'observed_boundary_counts':observed,
        'opaque_object_count':len(opaque),'opaque_negative_budget_calls':negative_budget_opaque,
        'budget_accounting_scope':'Each distinct final budget once; helper-level operations are not native instruction counts',
        'boundary_timing_scope':'Nested boundary durations are not summed',
        'original_fixture_read_records':fixture_records,'saved_readback_records':io_records,
        'query_originals_and_goldens':query_records,'golden_counts':dict(golden_counts),
        'original_refusals':refusal_records,'actual_saved_field_load_costs':load_costs,
        'actual_saved_field_queries':saved_query_records,
        'original_costs':{k:res[k] for k in ('start_utc','terminal_utc','wall_run_entry_through_terminal_checkpoint_seconds',
             'cpu_run_entry_through_terminal_checkpoint_seconds','setup_wall_seconds','process_max_rss_kib_linux','timing_scope')},
        'original_science_result_sha256':sha(blobs['RESULT.json']),'original_science_not_reexecuted':True,
        'no_scientific_module_import':True,'native_pon_eligibility':False,'model_quality_experiment':False,'economic_credit':0,
    })
except BaseException as exc:
    import traceback
    result['metadata_review_exception']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
finally:
    result['check_counts']=dict(sorted(checks.items())); result['checks']=sum(checks.values())
    result['typed_value_counts']=dict(tags);result['failures']=failures
    result['qualified_metadata_review']=not failures and 'metadata_review_exception' not in result
    result['metadata_wall_seconds']=time.perf_counter()-START
    result['review_source_sha256']=sha(Path(__file__).read_bytes())
    with (ROOT/'ROOT_ALLTIME_METADATA_REVIEW_V1.json').open('x',encoding='utf-8') as output:
        output.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ('qualified_metadata_review','checks','failures','metadata_wall_seconds')}))
    if 'metadata_review_exception' in result: print(json.dumps(result['metadata_review_exception']))
    sys.exit(0 if result['qualified_metadata_review'] else 1)
