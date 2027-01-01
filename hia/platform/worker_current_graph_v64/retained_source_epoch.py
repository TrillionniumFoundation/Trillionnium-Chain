"""One explicit source epoch for current retained Worker inputs.

The genuine donor and its 435-input manifest remain unchanged.  This admission
binds twenty-seven already committed current differences, fifty-four named
support files and two genuine historical Git blobs.  It proves finite source
provenance; it does not assert that changed current builders or observers ran,
nor that their behavior equals the historical implementation.
"""
from pathlib import Path
from . import lineage as finite

HERE = Path(__file__).resolve().parent
MODULE = "hia/platform/worker_current_graph_v64/retained_source_epoch.py"
RELATION = "retained-source-epoch-v1.json"
RELATION_PATH = "hia/platform/worker_current_graph_v64/" + RELATION
RELATION_IDENTITY = {'bytes': 83461, 'sha256': 'efa6d55511fdec37009b259ee2c9c1c81f234350f5599135793cef0b3c53f24c'}
CHANGED_FILES = frozenset(['hia/platform/bench/main_build.py', 'hia/platform/worker_clock/README.md', 'hia/platform/worker_clock/build.py', 'hia/platform/worker_journal_ack_append/build.py', 'hia/platform/worker_journal_append/build.py', 'hia/platform/worker_journal_lock/build.py', 'hia/platform/worker_journal_log_append/build.py', 'hia/platform/worker_journal_read/build.py', 'hia/platform/worker_task_lock/build.py', 'hia/tests/test_worker_audit_active_scope.py', 'hia/tests/test_worker_clock.py', 'hia/tests/test_worker_commitment_hash.py', 'hia/tests/test_worker_journal_ingress_encode.py', 'hia/tests/test_worker_persisted_ack_values_v2.py', 'hia/tests/test_worker_workflow_templates.py', 'hia/tests/worker_automatic_submission_record_original.py', 'hia/tests/worker_automatic_submission_replay_original.py', 'trillionnium/crates/trnm-bench/Cargo.toml', 'trillionnium/crates/trnm-crypto-primitives/Cargo.toml', 'trillionnium/crates/trnm-data-availability/Cargo.toml', 'trillionnium/crates/trnm-mempool/Cargo.toml', 'trillionnium/crates/trnm-oracle/Cargo.toml', 'trillionnium/crates/trnm-protocol/Cargo.toml', 'trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml', 'trillionnium/crates/trnm-transport/Cargo.toml', 'trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml', 'trillionnium/crates/trnm-worker-task-state-boundary/src/ingress_flush_update.rs'])
SUPPORT_FILES = frozenset(['hia/platform/worker_clock/preflight.py', 'hia/platform/worker_clock/workspace-roster-v1.json', 'hia/platform/worker_decisions/qualify.py', 'hia/platform/worker_decisions/static_build.py', 'hia/platform/worker_shell_program_v1/integration_source_inverse.json', 'hia/platform/worker_shell_program_v1/source_inverse.json', 'hia/src/worker_agent/audit_index_validation.hepta', 'hia/src/worker_agent/audit_lookup.hepta', 'hia/src/worker_agent/audit_path_format.hepta', 'hia/src/worker_agent/audit_provenance.hepta', 'hia/src/worker_agent/audit_query_layout.hepta', 'hia/src/worker_agent/audit_query_layout_measure.hepta', 'hia/src/worker_agent/audit_query_offsets.hepta', 'hia/src/worker_agent/audit_query_row.hepta', 'hia/src/worker_agent/audit_query_row_measure.hepta', 'hia/src/worker_agent/shell_program_classification.hepta', 'hia/tests/rust_worker_active_error_truncate_observer.rs', 'hia/tests/rust_worker_active_retry_observer.rs', 'hia/tests/rust_worker_numeric_config_reference.rs', 'hia/tests/test_worker_shell_program.py', 'hia/tests/worker_active_error_truncate_original.py', 'hia/tests/worker_active_retry_original.py', 'hia/tests/worker_audit_fourteenth_parent_original.py', 'hia/tests/worker_audit_original.py', 'hia/tests/worker_audit_shell_projection.py', 'hia/tests/worker_audit_shell_projection_before_byte_extent.py', 'hia/tests/worker_audit_shell_projection_before_journal.py', 'hia/tests/worker_audit_shell_projection_before_line_break_and_blank.py', 'hia/tests/worker_audit_shell_projection_before_read_framing.py', 'hia/tests/worker_clock_main_original.py', 'hia/tests/worker_error_truncate_main_original.py', 'hia/tests/worker_numeric_config_main_original.py', 'hia/tests/worker_numeric_config_original.py', 'hia/tests/worker_original_lock.py', 'hia/tests/worker_retry_main_fourteenth_parent_original.py', 'hia/tests/worker_retry_main_original.py', 'hia/tests/worker_shell_integration_inverse.json', 'hia/tests/worker_shell_integration_inverse.py', 'hia/tests/worker_shell_program_integrated_original.py', 'hia/tests/worker_shell_program_original.py', 'hia/tests/worker_workflow_original.py', 'trillionnium/crates/trnm-generation-prepare-boundary/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/src/audit.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_parse.rs', 'trillionnium/crates/trnm-worker-agent/src/llm_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/tests_numeric_config.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_index_validation.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_lookup.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_path_format.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_provenance.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query_offsets.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/shell_program.rs'])
CARGO_FILES = frozenset(['trillionnium/crates/trnm-bench/Cargo.toml', 'trillionnium/crates/trnm-crypto-primitives/Cargo.toml', 'trillionnium/crates/trnm-data-availability/Cargo.toml', 'trillionnium/crates/trnm-mempool/Cargo.toml', 'trillionnium/crates/trnm-oracle/Cargo.toml', 'trillionnium/crates/trnm-protocol/Cargo.toml', 'trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml', 'trillionnium/crates/trnm-transport/Cargo.toml', 'trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml'])
CATEGORIES = {'hia/platform/bench/main_build.py': 'bench_image_acceptance_capacity', 'hia/platform/worker_clock/README.md': 'named_audit_protocol_documentation', 'hia/platform/worker_clock/build.py': 'named_audit_protocol', 'hia/platform/worker_journal_ack_append/build.py': 'named_audit_protocol', 'hia/platform/worker_journal_append/build.py': 'named_audit_protocol', 'hia/platform/worker_journal_lock/build.py': 'named_audit_protocol', 'hia/platform/worker_journal_log_append/build.py': 'named_audit_protocol', 'hia/platform/worker_journal_read/build.py': 'named_audit_protocol', 'hia/platform/worker_task_lock/build.py': 'named_audit_protocol', 'hia/tests/test_worker_audit_active_scope.py': 'retained_observer_source_binding', 'hia/tests/test_worker_clock.py': 'retained_observer_source_binding', 'hia/tests/test_worker_commitment_hash.py': 'retained_observer_source_binding', 'hia/tests/test_worker_journal_ingress_encode.py': 'retained_observer_source_binding', 'hia/tests/test_worker_persisted_ack_values_v2.py': 'retained_observer_source_binding', 'hia/tests/test_worker_workflow_templates.py': 'retained_observer_source_binding', 'hia/tests/worker_automatic_submission_record_original.py': 'retained_observer_source_binding', 'hia/tests/worker_automatic_submission_replay_original.py': 'retained_observer_source_binding', 'trillionnium/crates/trnm-bench/Cargo.toml': 'exact_current_cargo_graph', 'trillionnium/crates/trnm-crypto-primitives/Cargo.toml': 'exact_current_cargo_graph', 'trillionnium/crates/trnm-data-availability/Cargo.toml': 'exact_current_cargo_graph', 'trillionnium/crates/trnm-mempool/Cargo.toml': 'exact_current_cargo_graph', 'trillionnium/crates/trnm-oracle/Cargo.toml': 'exact_current_cargo_graph', 'trillionnium/crates/trnm-protocol/Cargo.toml': 'exact_current_cargo_graph', 'trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml': 'exact_current_cargo_graph', 'trillionnium/crates/trnm-transport/Cargo.toml': 'exact_current_cargo_graph', 'trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml': 'exact_current_cargo_graph', 'trillionnium/crates/trnm-worker-task-state-boundary/src/ingress_flush_update.rs': 'comment_only'}
_LOADED_SOURCE = Path(__file__).read_bytes()


def require(value, message):
    if not value:
        raise ValueError("Worker retained source epoch: " + message)


def content(raw):
    return finite.content_identity(raw)


def binding(pin):
    return {"mode": format(0o100000 | pin["mode"], "o"), "blob": pin["git_blob"]}


def validate_relation(data):
    require(type(data) is dict and set(data) == {
        "schema", "historical_head", "historical_tree", "current_head", "current_tree",
        "original_fixed_input_count", "original_catalogue_union_count", "changes",
        "current_support", "original_git_objects", "named_audit_protocol_workspace_count",
        "actual_current_graph_workspace_count", "bench_image_capacity",
        "original_native_commands_changed", "current_build_observer_execution_claimed",
        "source_epoch_qualifies_native"}, "complete relation fields differ")
    require(data["schema"] == "trnm.worker-current-retained-source-epoch.v1"
        and data["historical_head"] == "d7624f818394c5d365f5d610dbd125396aa3cf7d"
        and data["historical_tree"] == "b21a7b4984c743c12e86e3e56e97cae988480f73"
        and data["current_head"] == "a37ccf1f9c9f4201af97665835a7ccfbdb365cfd"
        and data["current_tree"] == "3e5b3b891b3742d635493099b8ec7e856e754ecf",
        "genuine historical/current source anchors differ")
    for key, expected in (("original_fixed_input_count", 435),
                          ("original_catalogue_union_count", 838),
                          ("named_audit_protocol_workspace_count", 29),
                          ("actual_current_graph_workspace_count", 30)):
        require(type(data[key]) is int and data[key] == expected, "exact source/protocol count differs")
    require(all(data[key] is False for key in ("original_native_commands_changed",
        "current_build_observer_execution_claimed", "source_epoch_qualifies_native")),
        "source provenance was relabelled as execution or equivalence")
    require(data["bench_image_capacity"] == {
        "original_payload_limit": 950272, "current_payload_limit": 1043920,
        "image_capacity": 1048576, "prefix_bytes": 4656, "original_timeout_seconds": 30}
        and all(type(v) is int for v in data["bench_image_capacity"].values()),
        "the explicit Bench acceptance-domain change differs")
    require(type(data["changes"]) is dict and set(data["changes"]) == CHANGED_FILES
        and len(CHANGED_FILES) == 27 and len(CARGO_FILES) == 9
        and type(data["current_support"]) is dict
        and set(data["current_support"]) == SUPPORT_FILES and len(SUPPORT_FILES) == 54
        and not CHANGED_FILES & SUPPORT_FILES, "finite source roster differs")
    for name, row in data["changes"].items():
        finite.canonical(name)
        require(type(row) is dict and set(row) == {"category", "relation"}
            and row["category"] == CATEGORIES[name], "finite source category differs")
        relation = row["relation"]
        require(type(relation) is dict and set(relation) == {
            "kind", "before", "after", "edits"} and relation["kind"] == "modified"
            and type(relation["edits"]) is list and bool(relation["edits"]),
            "complete finite source edit differs")
        finite.verify_pin(relation["before"])
        finite.verify_pin(relation["after"])
        require(relation["before"] != relation["after"], "unchanged source masquerades as an epoch")
    for name, pin in data["current_support"].items():
        finite.canonical(name)
        finite.verify_pin(pin)
    require(type(data["original_git_objects"]) is dict and set(data["original_git_objects"]) == {
        "Cargo.lock", "crates/trnm-worker-agent/src/main.rs"}, "historical lock/main object roster differs")
    for name, pin in data["original_git_objects"].items():
        require(type(pin) is dict and set(pin) == {
            "tree", "bytes", "sha256", "git_blob", "mode"}
            and pin["tree"] == "738781c06b435f19267409b39bbda6eefcc90ca3",
            "historical Rust tree object differs")
        finite.verify_pin({k: pin[k] for k in ("bytes", "sha256", "git_blob", "mode")})
    return data


def load_relation():
    raw, state = finite.read_exact(HERE, RELATION, 0o644)
    require(content(raw) == RELATION_IDENTITY, "fixed finite relation bytes differ")
    data = validate_relation(finite.unique_json(raw))
    require(finite.file_state((HERE / RELATION).lstat()) == state, "relation read interval changed")
    return data


def verify_pair(name, original, current, data):
    require(name in CHANGED_FILES, "unreviewed source name")
    row = data["changes"][name]["relation"]
    require(finite.apply_modified(original, row) == current
        and finite.apply_modified(current, row, reverse=True) == original,
        "complete genuine/current inverse differs: " + name)
    return row


def admit(root, producer, donor, current, historical, admitted, *, git, cargo_identity, same_json,
          restored=None):
    root, producer, donor = (Path(p).resolve(strict=True) for p in (root, producer, donor))
    restored = {} if restored is None else restored
    data = load_relation()
    own_module, own_module_state = finite.read_exact(HERE, Path(MODULE).name, 0o644)
    own_data, own_data_state = finite.read_exact(HERE, RELATION, 0o644)
    require(own_module == _LOADED_SOURCE and content(own_data) == RELATION_IDENTITY,
            "executing implementation or fixed relation changed")
    require(git(donor, "rev-parse", "HEAD").decode().strip() == data["historical_head"]
        and git(donor, "rev-parse", "HEAD^{tree}").decode().strip() == data["historical_tree"]
        and historical["context"]["head"] == data["historical_head"],
        "historical source is not the actual genuine donor")
    require(git(producer, "rev-parse", data["current_head"] + "^{tree}").decode().strip()
            == data["current_tree"]
        and git(producer, "merge-base", "--is-ancestor", data["current_head"], "HEAD") == b"",
        "current source is not a descendant of the reviewed source epoch")
    require(git(root, "rev-parse", "HEAD").decode().strip() == current["context"]["head"],
        "actual current snapshot has another HEAD")
    states = {(HERE, Path(MODULE).name): own_module_state, (HERE, RELATION): own_data_state}
    actual, reference, old_sources = {}, {}, {}
    for path, expected in ((MODULE, _LOADED_SOURCE),
                           (RELATION_PATH, own_data)):
        raw, state = finite.read_exact(root, path, 0o644)
        states[(root, path)] = state
        require(raw == expected and content(raw) == current["sources"].get(path)
            and current["git_bindings"].get(path) == {
                "mode": "100644", "blob": finite.identity(raw)["git_blob"]},
            "executing epoch implementation is not captured at actual HEAD")
    for name in sorted(CHANGED_FILES | SUPPORT_FILES):
        wanted = (data["changes"][name]["relation"]["after"]
                  if name in CHANGED_FILES else data["current_support"][name])
        new_raw, state = finite.read_exact(producer, name, wanted["mode"])
        states[(producer, name)] = state
        require(finite.matches(new_raw, wanted)
            and git(producer, "show", data["current_head"] + ":" + name) == new_raw,
            "current source differs from its exact genuine Git epoch: " + name)
        raw, state = finite.read_exact(root, name, wanted["mode"])
        states[(root, name)] = state
        require(content(raw) == current["sources"].get(name)
            and current["git_bindings"].get(name) == {
                "mode": format(0o100000 | wanted["mode"], "o"),
                "blob": finite.identity(raw)["git_blob"]},
            "actual current source differs from captured HEAD: " + name)
        observed = restored[name] if name in restored else raw
        require(observed == new_raw, "current inverse differs from genuine producer: " + name)
        if name in CHANGED_FILES:
            old = data["changes"][name]["relation"]["before"]
            old_raw, state = finite.read_exact(donor, name, old["mode"])
            states[(donor, name)] = state
            require(historical["sources"].get(name) == content(old_raw)
                and historical["git_bindings"].get(name) == binding(old)
                and git(donor, "show", data["historical_head"] + ":" + name) == old_raw,
                "genuine historical input or actual Git binding differs: " + name)
            verify_pair(name, old_raw, new_raw, data)
            old_sources[name] = content(old_raw)
        if name in CARGO_FILES or name.endswith("/Cargo.toml"):
            require(same_json(cargo_identity(new_raw), admitted["producer_manifests"].get(name)),
                "current Cargo source is outside the complete actual graph: " + name)
        actual[name], reference[name] = content(raw), content(new_raw)
    objects = {}
    for name, wanted in data["original_git_objects"].items():
        require(git(producer, "cat-file", "-t", wanted["tree"]) == b"tree\n",
                "historical Rust source object is not a tree")
        raw = git(producer, "show", wanted["tree"] + ":" + name)
        require(finite.matches(raw, {k: wanted[k] for k in ("bytes", "sha256", "git_blob", "mode")}),
                "complete original lock/main Git object differs")
        entry = git(producer, "ls-tree", wanted["tree"], "--", name)
        header, path = entry.rstrip(b"\n").split(b"\t", 1)
        require(path.decode() == name and header.decode().split()
            == [format(0o100000 | wanted["mode"], "o"), "blob", wanted["git_blob"]],
            "original Rust tree path/blob/mode differs")
        objects[name] = dict(wanted)
    for (base, name), state in states.items():
        require(finite.file_state((base / name).lstat()) == state,
                "source physical interval changed: " + name)
    return {"schema": data["schema"], "relation": RELATION_IDENTITY,
        "current_sources": reference, "actual_sources": actual,
        "support_sources": {n: actual[n] for n in SUPPORT_FILES},
        "historical_sources": old_sources, "original_git_objects": objects,
        "source_interval_unchanged": True, "complete_finite_inverse_verified": True,
        "named_29_protocol_accepted_as_current_30": False,
        "changed_builder_observer_execution_claimed": False,
        "source_epoch_qualifies_native": False}
