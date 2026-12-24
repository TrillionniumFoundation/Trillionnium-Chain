"""Execute complete default/selected Worker suites and retain actual evidence.

Run after static_build --install, with TRNM_HIA_RUSTC and the pinned HIA
environment configured. No Rust source, native publication or lock is changed.
Existing caller-selected Cargo targets can be reused; their freshness is
recorded, and actual linked/executed artifacts are independently inspected.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import sys
import time
import traceback

from hia.platform.worker_journal_write.contract import elf
from hia.tests import check_worker_task_lock_consumer as retained
from hia.tests import worker_active_retry_original as retry_reference
from hia.tests import worker_active_error_truncate_original as truncate_reference
from hia.tests import worker_retry_main_original as main_reference
from hia.tests import worker_ack_flush_original as ack_reference
from hia.tests import worker_terminal_control_original as terminal_reference
from hia.tests import worker_numeric_config_original as numeric_reference
from hia.tests import worker_journal_original_v2 as journal_reference
from hia.tests import worker_audit_original as audit_reference
from . import static_build as native
from . import audit_cli
from hia.platform.worker_clock import static_build as clock_native
from hia.platform.worker_clock import ordinary_qualify as clock_observer

ROOT = native.ROOT
WORKSPACE = ROOT / "trillionnium"
AGENT = WORKSPACE / "crates/trnm-worker-agent"
SCHEMA = "trnm.worker-decisions-complete-retry-markdown-selection-display-index-jsonl-provenance-query-index-validation-lookup-query-offsets-path-format-selfhost-u32-audit-consumer-qualification.v16"
PROFILE = "TRNM_WORKER_DECISIONS_PROFILE"
FEATURE = "worker-decisions-candidate"
MODES = ("default", "selfhost")
SUITES = ("trnm-worker-agent", "flush_bounded_runtime", "private_submit_stdio")
PACKAGES = ("trnm-worker-agent", "trnm-worker-task-state-boundary", "trnm-types")
ADDED_TESTS = frozenset({
    "audit::native_audit_path_format_tests::selected_audit_path_format_preserves_raw_unix_extension_semantics",
    "audit::native_audit_path_format_tests::selected_audit_path_format_preserves_wide_paths_without_a_transport_cap",
    "audit::native_audit_path_format_tests::selected_audit_path_format_reaches_actual_export_before_index_publication",
    "assigned::tests::native_assigned_decision_matches_original_precedence_and_exact_workers",
    "proof_adapter::native_worker_decision_tests::native_model_output_matches_unchanged_original_and_receipt_adapters",
    "proof_adapter::native_worker_decision_tests::native_model_output_borrows_more_than_one_mebibyte",
    "workflow_ops::native_workflow_template_tests::selected_templates_match_retained_original",
    "workflow_ops::native_workflow_template_tests::selected_run_once_output_preserves_original_fields",
    "workflow_ops::native_workflow_template_tests::selected_templates_preserve_inputs_beyond_one_mebibyte",
    "flush_submission::native_ack_verdict_tests::selected_ack_verdict_matches_all_original_fact_patterns",
    "flush_submission::native_ack_verdict_tests::selected_ack_verdict_preserves_receipts_reasons_and_full_width_codes",
    "flush_submission::native_ack_verdict_tests::selected_ack_verdict_keeps_original_journal_error_before_native",
    "audit::native_audit_reputation_tests::selected_audit_reputation_matches_original_optional_signed_domain",
    "audit::native_audit_reputation_tests::selected_audit_reputation_preserves_complete_provenance_and_export_bytes",
    "audit::native_audit_markdown_tests::selected_markdown_matches_original_typed_rows_and_single_header",
    "audit::native_audit_markdown_tests::selected_markdown_preserves_large_cells_and_utf8_fragment_seams",
    "audit::native_audit_selection_tests::selected_audit_selection_preserves_literal_order_and_conversion_attendance",
    "audit::native_audit_selection_tests::selected_audit_selection_accepts_empty_and_full_journal_count",
    "audit::native_audit_selection_tests::selected_audit_selection_preserves_statuses_beyond_fixture_extents",
    "audit::native_audit_selection_tests::selected_audit_export_preserves_io_order_and_actual_artifact_bytes",
    "audit::native_audit_display_tests::selected_audit_display_optional_aliases_and_ascii_labels_match_complete_exports",
    "audit::native_audit_display_tests::selected_audit_display_unicode_whitespace_and_invalid_characters_match_complete_exports",
    "audit::native_audit_display_tests::selected_audit_display_trimmed_length_boundaries_match_complete_exports",
    "audit::native_audit_display_tests::selected_audit_display_wide_original_values_match_complete_exports",
    "audit::native_audit_index_tests::selected_audit_index_canonical_maps_and_leaf_boundaries_match_original",
    "audit::native_audit_index_tests::selected_audit_index_full_100000_row_domain_matches_complete_original",
    "audit::native_audit_index_tests::selected_audit_index_actual_handler_keeps_complete_files_and_query_order",
    "audit::native_audit_index_tests::selected_audit_index_empty_and_write_failure_keep_original_phase_order",
    "audit::native_audit_jsonl_consumer_tests::selected_audit_jsonl_matches_all_fields_options_and_integer_domains",
    "audit::native_audit_jsonl_consumer_tests::selected_audit_jsonl_preserves_utf8_escaping_and_large_typed_fields",
    "audit::native_audit_jsonl_consumer_tests::selected_audit_jsonl_handler_preserves_order_duplicates_formats_and_index",
    "audit::native_audit_jsonl_consumer_tests::selected_audit_jsonl_handler_retains_input_and_write_failure_order",
    "audit::native_audit_provenance_tests::selected_audit_provenance_options_limits_aliases_and_v2_gating_match_original",
    "audit::native_audit_provenance_tests::selected_audit_provenance_unicode_controls_and_fillers_match_original",
    "audit::native_audit_provenance_tests::selected_audit_provenance_complete_raw_fields_over_seventeen_mib_match_original",
    "audit::native_audit_provenance_tests::selected_audit_provenance_real_export_preserves_full_rows_index_and_fingerprint_inputs",
    "audit::native_audit_query_output_tests::selected_query_output_preserves_generic_fields_options_and_fixed_decorators",
    "audit::native_audit_query_output_tests::selected_query_output_keeps_duplicate_unsorted_hits_and_noncovering_generic_maps",
    "audit::native_audit_query_output_tests::selected_query_output_duplicate_rows_expand_beyond_artifact_and_old_native_caps",
    "audit::native_audit_query_output_tests::selected_query_output_actual_handler_preserves_read_validation_lookup_and_print_order",
    "audit::native_audit_index_validation_tests::selected_audit_index_validation_preserves_priority_and_full_usize",
    "audit::native_audit_index_validation_tests::selected_audit_index_validation_preserves_all_map_and_raw_key_error_order",
    "audit::native_audit_index_validation_tests::selected_audit_index_validation_covers_100001_rows_and_late_generic_map_errors",
    "audit::native_audit_index_validation_tests::selected_audit_index_validation_actual_query_keeps_parse_and_filter_error_order",
    "audit::native_audit_lookup_tests::selected_audit_lookup_preserves_complete_original_scalar_domain",
    "audit::native_audit_lookup_tests::selected_audit_lookup_preserves_two_stage_generic_query_semantics",
    "audit::native_audit_lookup_tests::selected_audit_lookup_retains_wide_input_domain_and_final_admission",
    "audit::native_audit_lookup_tests::selected_audit_lookup_preserves_large_generic_duplicate_and_unordered_hits",
    "audit::native_audit_query_offsets_tests::selected_audit_query_offsets_preserve_generic_task_rows_and_pointer_identity",
    "audit::native_audit_query_offsets_tests::selected_audit_query_offsets_preserve_generic_fingerprint_normalization_and_order",
    "audit::native_audit_query_offsets_tests::selected_audit_query_offsets_keep_100001_duplicate_unordered_hits",
    "audit::native_audit_query_offsets_tests::selected_audit_query_offsets_preserve_constructed_query_rows_and_independent_hits",
})
RETRY_TESTS = frozenset({
    "tests_adapter_retry::selected_backoff_matches_original_full_width_policy",
    "tests_adapter_retry::selected_llm_retry_matches_original_result_and_sleep_order",
    "tests_adapter_retry::selected_transaction_retry_matches_original_result_and_sleep_order",
    "tests_adapter_retry::selected_transaction_transition_matches_original_receipt_priority",
})
TRUNCATION_TESTS = frozenset({
    "tests_error_truncate::selected_diagnostic_text_matches_original_scalars_and_large_inputs",
    "tests_error_truncate::selected_failed_adapter_stderr_matches_original_diagnostic",
    "tests_error_truncate::selected_invalid_adapter_stdout_matches_original_diagnostic",
})
TERMINAL_TESTS = frozenset({
    "proof_adapter::terminal_control_tests::selected_terminal_cleanup_matches_original_unicode_and_states",
    "proof_adapter::terminal_control_tests::selected_standard_response_parser_preserves_original_fields_and_errors",
    "proof_adapter::terminal_control_tests::selected_auditable_values_preserve_original_none_empty_and_controls",
})
CLOCK_TESTS = frozenset({clock_observer.TEST})
NUMERIC_TESTS = frozenset({
    "tests_numeric_config::selected_numeric_resolvers_match_original_full_width_precedence",
    "tests_numeric_config::selected_numeric_config_borrows_large_utf8_and_preserves_cli_short_circuit",
    "tests_numeric_config::selected_numeric_config_preserves_actual_transaction_policy_caller",
})
JOURNAL_TESTS = frozenset({
    "worker_journal::task_identity_directory_sync_tests::later_identity_finishes_while_prior_directory_sync_is_pending",
    "worker_journal::task_identity_directory_sync_tests::prior_directory_sync_error_propagates_after_later_success",
    "worker_journal::task_identity_directory_sync_tests::rename_error_keeps_the_original_target_and_releases_the_guard",
})
require, identity, save = native.require, native.identity, native.save


def file_identity(path, *, source=False):
    path = Path(path)
    require(path.is_file() and not any(part.is_symlink() for part in (path, *path.parents))
            and (not source or path.stat().st_nlink == 1),
            "Missing or aliased qualification input: " + str(path))
    return identity(path.read_bytes())


def sources():
    """Bind kernels, complete local Worker inputs, and the executing helpers."""
    result = native.source_map()
    for name, expected in clock_native.source_map().items():
        require(name not in result or result[name] == expected,
                "Shared clock/decision source changed while acquiring the interval")
        result[name] = expected
    paths = {ROOT / "rust-toolchain.toml", WORKSPACE / "Cargo.toml",
             WORKSPACE / "Cargo.lock", Path(__file__), Path(audit_cli.__file__),
             ROOT / "scripts/project-preflight.sh", ROOT / "scripts/ci/project_boundary.py"}
    paths.update((WORKSPACE / "crates").glob("*/Cargo.toml"))
    for package in PACKAGES:
        directory = WORKSPACE / "crates" / package
        paths.add(directory / "Cargo.toml")
        paths.update(directory.glob("*.rs"))
        for child in ("src", "tests", "examples", "native"):
            paths.update(path for path in (directory / child).rglob("*") if path.is_file())
    paths.update(path for path in (ROOT / "config/pon").rglob("*") if path.is_file())
    for name, module in tuple(sys.modules.items()):
        filename = getattr(module, "__file__", None)
        if name.startswith("hia.") and filename and filename.endswith(".py"):
            path = Path(filename).absolute()
            require(path.is_relative_to(ROOT), "Qualifier imported another Chain checkout")
            paths.add(path)
    for path in sorted(paths):
        result[path.relative_to(ROOT).as_posix()] = file_identity(path, source=True)
    return dict(sorted(result.items()))


class Commands:
    """Keep complete streams, including failed launches and deadline expiry."""

    def __init__(self, output):
        self.output = Path(output)
        self.output.mkdir(parents=True, exist_ok=False)
        self.records = []

    def run(self, name, argv, *, env=None, cwd=ROOT, timeout=240,
            succeeds=True, keep_timeout=False):
        require(name and all(ch.isalnum() or ch in "-_" for ch in name),
                "Noncanonical command evidence name")
        folder = self.output / (f"{len(self.records):03}-" + name)
        folder.mkdir()
        environment = dict(os.environ if env is None else env)
        environment.update(PYTHONDONTWRITEBYTECODE="1", GIT_OPTIONAL_LOCKS="0",
                           GIT_NO_REPLACE_OBJECTS="1")
        args = list(map(str, argv))
        tool = Path(shutil.which(args[0], path=environment.get("PATH")) or args[0]).resolve(strict=True)
        args[0] = str(tool)
        row = {"name": name, "directory": folder.name, "argv": args,
               "cwd": str(cwd), "timeout_seconds": timeout, "state": "STARTED",
               "exit_code": None, "timed_out": False, "launch_error": None,
               "tool_before": file_identity(tool)}
        save(folder / "command.json", row)
        started = time.monotonic()
        process = None
        with (folder / "stdout.raw").open("xb") as stdout, (folder / "stderr.raw").open("xb") as stderr:
            try:
                process = subprocess.Popen(args, cwd=cwd, env=environment, stdin=subprocess.DEVNULL,
                                           stdout=stdout, stderr=stderr, start_new_session=True)
                row["exit_code"] = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                row["timed_out"] = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                row["exit_code"] = process.wait()
            except OSError as error:
                row["launch_error"] = repr(error)
        out, err = (folder / "stdout.raw").read_bytes(), (folder / "stderr.raw").read_bytes()
        row.update(state="FINISHED", seconds=time.monotonic() - started,
                   stdout=identity(out), stderr=identity(err), tool_after=file_identity(tool))
        self.records.append(row)
        save(folder / "command.json", row)
        save(self.output / "commands.json", self.records)
        require(row["tool_before"] == row["tool_after"], "Actual command executable changed")
        require(row["launch_error"] is None, "Command could not start: " + str(folder))
        if succeeds:
            require(row["exit_code"] == 0 and not row["timed_out"], "Command failed: " + str(folder))
        else:
            require(keep_timeout or not row["timed_out"], "Command timed out: " + str(folder))
        return subprocess.CompletedProcess(args, row["exit_code"], out, err)


def native_inputs(directory):
    directory = Path(directory)
    manifest = json.loads((directory / native.PUBLICATION[0]).read_bytes())
    require(manifest["sources"] == native.source_map(), "Installed native source binding is stale")
    names = (*native.PUBLICATION, "libtrnm_worker_decisions_hia.a",
             *(row["object_name"] for row in manifest["objects"]))
    observed = {name: file_identity(directory / name) for name in names}
    for name in native.PUBLICATION:
        require(observed[name] == file_identity(native.BOUNDARY / "native" / name),
                "Installed Worker native publication differs: " + name)
    require(observed["libtrnm_worker_decisions_hia.a"] == manifest["archive"],
            "Native archive differs from the source-bound manifest")
    return observed


def clock_inputs(directory):
    directory = Path(directory)
    manifest = json.loads((directory / clock_native.PUBLICATION[0]).read_bytes())
    require(manifest["sources"] == clock_native.source_map(), "Installed clock source binding is stale")
    names = (*clock_native.PUBLICATION, clock_native.ARCHIVE_NAME, "owner/build.json",
             *(row["object_name"] for row in manifest["objects"]))
    observed = {name: file_identity(directory / name) for name in names}
    for name in clock_native.PUBLICATION:
        require(observed[name] == file_identity(native.BOUNDARY / "native" / name),
                "Installed Worker clock publication differs: " + name)
    encoded = (directory / clock_native.PUBLICATION[2]).read_bytes()
    require(observed[clock_native.ARCHIVE_NAME] == manifest["archive"]
            and identity(encoded) == manifest["archive_hex"]
            and identity(bytes.fromhex(encoded.decode("ascii"))) == manifest["archive"],
            "Clock archive differs from its source-bound manifest")
    return observed


def inspect_image_bytes(raw, native_directory, selected, clock_directory, *, artifact_role="unit-test"):
    required = native.required_symbols(artifact_role)
    header, _, symbols, _ = elf(raw)
    require(header[1] in (2, 3), "Ordinary Worker artifact is not an executable ELF")
    expected = {row[2] for row in native.ENTRIES}
    defined = {row["name"] for row in symbols(".symtab") if row["section"]}
    result = {"artifact": identity(raw), "selected": selected, "objects": [],
              "artifact_role": artifact_role, "required_symbols": sorted(required)}
    if not selected:
        require(not (expected | set(clock_native.SYMBOLS)) & defined,
                "Default Worker contains a selected decision or clock owner")
        return result
    observations = native.inspect_linked_text(raw, native_directory, artifact_role=artifact_role)
    observed = {row["symbol"] for row in observations}
    require(required <= observed <= expected and len(observed) == len(observations)
            and observed - required <= ({native.TEST_ONLY_POLICY} if artifact_role == "ordinary" else set()),
            "Ordinary Worker does not contain every exact native decision")
    result["retained_test_only_symbols"] = sorted(observed - required)
    phoff, phentsize, phnum = header[5], header[9], header[10]
    require(phentsize == 56 and phnum > 0 and phoff + phnum * phentsize <= len(raw),
            "Worker ELF program headers are incomplete")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, phoff + index * phentsize)
                for index in range(phnum)]
    for row in observations:
        start, extent = row["text_address"], row["code"]["bytes"]
        covering = [segment for segment in segments if segment[0] == 1
                    and segment[3] <= start and start + extent <= segment[3] + segment[5]]
        require(len(covering) == 1 and covering[0][1] == 5,
                "Native decision text is not in one read-only executable load segment")
        segment = covering[0]
        require(segment[2] + segment[5] <= len(raw) and segment[5] <= segment[6],
                "Native decision load segment is outside the ELF")
        file_at = segment[2] + start - segment[3]
        require(identity(raw[file_at:file_at + extent]) == row["code"],
                "Native decision text differs from the actual executable segment mapping")
        row["load_segment"] = {"address": segment[3], "file_offset": segment[2],
                               "file_bytes": segment[5], "memory_bytes": segment[6], "flags": "R-X"}
    result["objects"] = observations
    result["clock"] = clock_native.inspect_linked_text(raw, clock_directory)
    return result


def inspect_image(binary, native_directory, selected, clock_directory, *, artifact_role="unit-test"):
    return inspect_image_bytes(Path(binary).read_bytes(), native_directory, selected,
                               clock_directory, artifact_role=artifact_role)


def entry_role_controls(output, native_directory, clock_directory):
    """Check fixed artifact rosters against actual ELF files and exact byte edits."""
    paths = {
        "default": output / "default/artifacts/worker-dev",
        "ordinary": output / "selfhost/artifacts/worker-dev",
        "unit-test": output / "selfhost/artifacts/trnm-worker-agent",
    }
    images = {name: path.read_bytes() for name, path in paths.items()}
    before = {name: identity(raw) for name, raw in images.items()}
    baselines = {}
    for name, selected, role in (("default", False, "ordinary"),
                                 ("ordinary", True, "ordinary"),
                                 ("unit-test", True, "unit-test")):
        baselines[name] = inspect_image_bytes(images[name], native_directory, selected,
                                              clock_directory, artifact_role=role)
    # A retained test-only object is permitted in an ordinary-role image only
    # after the same complete byte and R-X checks. Use the real test ELF to
    # exercise that case without making the production binary retain an anchor.
    retained = inspect_image_bytes(images["unit-test"], native_directory, True,
                                    clock_directory, artifact_role="ordinary")
    require(retained["retained_test_only_symbols"] == [native.TEST_ONLY_POLICY],
            "Retained policy is not classified independently from ordinary consumption")
    baselines["retained-policy-fixture"] = retained
    observations = []

    def patch(raw, offset, replacement):
        prior = raw[offset:offset + len(replacement)]
        require(len(prior) == len(replacement) and prior != replacement,
                "Entry-role control has no exact byte change")
        changed = raw[:offset] + replacement + raw[offset + len(replacement):]
        return changed, {"offset": offset, "before_hex": prior.hex(),
                         "after_hex": replacement.hex()}

    def hide(raw, symbol):
        _, sections, symbols, _ = elf(raw)
        indexes = [i for i, row in enumerate(symbols(".symtab"))
                   if row["name"] == symbol and row["section"]]
        require(len(indexes) == 1, "Entry-role control lacks one actual symbol")
        return patch(raw, sections[".symtab"]["offset"] + 24 * indexes[0], bytes(4))

    def corrupt_complete_text(raw, symbol, observation):
        rows = [row for row in observation["objects"] if row["symbol"] == symbol]
        require(len(rows) == 1, "Entry-role text control lacks a checked object")
        row = rows[0]
        _, sections, _, _ = elf(raw)
        address = row["text_address"] + row["code"]["bytes"] - 1
        owners = [section for section in sections.values()
                  if section["flags"] == 6 and section["address"] <= address
                  < section["address"] + section["bytes"]]
        require(len(owners) == 1, "Entry-role text control has no unique executable section")
        offset = owners[0]["offset"] + address - owners[0]["address"]
        return patch(raw, offset, bytes([raw[offset] ^ 1]))

    def inject_default_name(raw, symbol):
        _, sections, symbols, _ = elf(raw)
        table = sections[".symtab"]
        strings = [section for section in sections.values() if section["index"] == table["link"]]
        require(len(strings) == 1, "Entry-role default control has no symbol strings")
        replacement = symbol.encode("ascii") + b"\0"
        entries = symbols(".symtab")
        require(not any(row["name"] == symbol for row in entries),
                "Default fixture already declares the injected native entry")
        candidates = [(i, row) for i, row in enumerate(entries)
                      if row["section"] and len(row["name"]) >= len(symbol)]
        require(candidates, "Default fixture has no bounded symbol-name control")
        index, _ = candidates[0]
        name_offset = struct.unpack_from("<I", table["data"], 24 * index)[0]
        require(name_offset + len(replacement) <= strings[0]["bytes"],
                "Default symbol-name control exceeds its string table")
        return patch(raw, strings[0]["offset"] + name_offset, replacement)

    def refuse(label, original_name, changed, change, selected, role, diagnostic):
        try:
            inspect_image_bytes(changed, native_directory, selected, clock_directory,
                                artifact_role=role)
        except ValueError as error:
            message = str(error)
            require(message == diagnostic, "Entry-role control refused for another reason: " + label)
        else:
            raise ValueError("Entry-role control unexpectedly accepted: " + label)
        observations.append({"case": label, "original": original_name,
                             "original_identity": before[original_name], "patch": change,
                             "mutated_identity": identity(changed), "diagnostic": message,
                             "artifact_role": role, "status": "PASS"})

    for symbol in sorted(native.required_symbols("ordinary")):
        changed, change = hide(images["ordinary"], symbol)
        refuse("ordinary-missing-" + symbol, "ordinary", changed, change, True, "ordinary",
               "Worker decisions entry is absent or duplicated")
    changed, change = hide(images["unit-test"], native.TEST_ONLY_POLICY)
    refuse("unit-test-missing-retained-policy", "unit-test", changed, change, True, "unit-test",
           "Worker decisions entry is absent or duplicated")
    llm_symbol = "trnm_worker_llm_attempt_transition_hia_v1"
    changed, change = corrupt_complete_text(images["ordinary"], llm_symbol, baselines["ordinary"])
    refuse("ordinary-complete-llm-text-drift", "ordinary", changed, change, True, "ordinary",
           "Worker consumer changed the complete native decision text")
    for symbol in ("trnm_worker_audit_table_tokens_hia_v1",
                   "trnm_worker_audit_cell_fragment_hia_v1",
                   "trnm_worker_audit_reputation_fragment_hia_v1"):
        changed, change = corrupt_complete_text(images["ordinary"], symbol, baselines["ordinary"])
        refuse("ordinary-complete-markdown-text-drift-" + symbol, "ordinary", changed,
               change, True, "ordinary", "Worker consumer changed the complete native decision text")
    selection_symbol = "trnm_worker_audit_select_hia_v1"
    changed, change = corrupt_complete_text(images["ordinary"], selection_symbol, baselines["ordinary"])
    refuse("ordinary-complete-selection-text-drift", "ordinary", changed, change, True, "ordinary",
           "Worker consumer changed the complete native decision text")
    display_symbol = "trnm_worker_audit_display_labels_hia_v1"
    changed, change = corrupt_complete_text(images["ordinary"], display_symbol, baselines["ordinary"])
    refuse("ordinary-complete-display-text-drift", "ordinary", changed, change, True, "ordinary",
           "Worker consumer changed the complete native decision text")
    index_symbols = ("trnm_worker_audit_index_group_wig2_hia_v1",
                     "trnm_worker_audit_index_wire_measure_hia_v1",
                     "trnm_worker_audit_index_wire_hia_v1")
    for symbol in index_symbols:
        changed, change = corrupt_complete_text(images["ordinary"], symbol, baselines["ordinary"])
        refuse("ordinary-complete-index-text-drift-" + symbol, "ordinary", changed, change, True,
               "ordinary", "Worker consumer changed the complete native decision text")
    jsonl_symbols = ("trnm_worker_audit_jsonl_line_measure_hia_v1",
                     "trnm_worker_audit_jsonl_line_hia_v1")
    for symbol in jsonl_symbols:
        changed, change = corrupt_complete_text(images["ordinary"], symbol, baselines["ordinary"])
        refuse("ordinary-complete-jsonl-text-drift-" + symbol, "ordinary", changed, change, True,
               "ordinary", "Worker consumer changed the complete native decision text")
    provenance_symbol = "trnm_worker_audit_provenance_hia_v1"
    changed, change = corrupt_complete_text(images["ordinary"], provenance_symbol, baselines["ordinary"])
    refuse("ordinary-complete-provenance-text-drift", "ordinary", changed, change, True,
           "ordinary", "Worker consumer changed the complete native decision text")
    query_symbols = ("trnm_worker_audit_query_row_measure_hia_v1",
                     "trnm_worker_audit_query_row_hia_v1",
                     "trnm_worker_audit_query_layout_measure_hia_v1",
                     "trnm_worker_audit_query_layout_hia_v1")
    for symbol in query_symbols:
        changed, change = corrupt_complete_text(images["ordinary"], symbol, baselines["ordinary"])
        refuse("ordinary-complete-query-text-drift-" + symbol, "ordinary", changed, change, True,
               "ordinary", "Worker consumer changed the complete native decision text")
    validation_symbol = "trnm_worker_audit_index_validate_hia_v1"
    changed, change = corrupt_complete_text(images["ordinary"], validation_symbol, baselines["ordinary"])
    refuse("ordinary-complete-index-validation-text-drift", "ordinary", changed, change, True,
           "ordinary", "Worker consumer changed the complete native decision text")
    lookup_symbol = "trnm_worker_audit_lookup_hia_v1"
    changed, change = corrupt_complete_text(images["ordinary"], lookup_symbol, baselines["ordinary"])
    refuse("ordinary-complete-lookup-text-drift", "ordinary", changed, change, True,
           "ordinary", "Worker consumer changed the complete native decision text")
    query_offsets_symbol = "trnm_worker_audit_query_offsets_hia_v1"
    changed, change = corrupt_complete_text(images["ordinary"], query_offsets_symbol, baselines["ordinary"])
    refuse("ordinary-complete-query-offsets-text-drift", "ordinary", changed, change, True,
           "ordinary", "Worker consumer changed the complete native decision text")
    shell_program_symbol = "trnm_worker_shell_program_hia_v1"
    changed, change = corrupt_complete_text(images["ordinary"], shell_program_symbol, baselines["ordinary"])
    refuse("ordinary-complete-shell-program-text-drift", "ordinary", changed, change, True,
           "ordinary", "Worker consumer changed the complete native decision text")
    changed, change = corrupt_complete_text(images["unit-test"], native.TEST_ONLY_POLICY, retained)
    refuse("optional-retained-policy-text-drift", "unit-test", changed, change, True, "ordinary",
           "Worker consumer changed the complete native decision text")
    raw = images["ordinary"]
    header, _, _, _ = elf(raw)
    first = baselines["ordinary"]["objects"][0]
    start, extent = first["text_address"], first["code"]["bytes"]
    covering = []
    for index in range(header[10]):
        segment = struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * header[9])
        if segment[0] == 1 and segment[3] <= start and start + extent <= segment[3] + segment[5]:
            covering.append((index, segment))
    require(len(covering) == 1, "Mapping control has no unique executable segment")
    index, segment = covering[0]
    new_offset = segment[2] + segment[7]
    require(segment[7] > 0 and new_offset + segment[5] <= len(raw)
            and new_offset % segment[7] == segment[3] % segment[7],
            "Mapping control has no admitted aligned offset")
    file_at = new_offset + start - segment[3]
    require(identity(raw[file_at:file_at + extent]) != first["code"],
            "Mapping control does not change actual loaded bytes")
    changed, change = patch(raw, header[5] + index * header[9] + 8,
                            struct.pack("<Q", new_offset))
    refuse("ordinary-executable-mapping-drift", "ordinary", changed, change, True, "ordinary",
           "Native decision text differs from the actual executable segment mapping")
    for symbol in (native.TEST_ONLY_POLICY, llm_symbol, selection_symbol, display_symbol,
                   *index_symbols, *jsonl_symbols, provenance_symbol, *query_symbols, validation_symbol, lookup_symbol, query_offsets_symbol, shell_program_symbol):
        changed, change = inject_default_name(images["default"], symbol)
        refuse("default-forbids-" + symbol, "default", changed, change, False, "ordinary",
               "Default Worker contains a selected decision or clock owner")
    refuse("unknown-artifact-role", "ordinary", images["ordinary"], None, True, "unknown",
           "Unknown Worker artifact role")
    require(len(observations) == len(native.required_symbols("ordinary")) + 42,
            "Entry-role refusal roster differs")
    after = {name: file_identity(path) for name, path in paths.items()}
    require(before == after, "Actual Worker artifacts changed during entry-role controls")
    result = {"schema": "trnm.worker-decisions-entry-roles.v12", "status": "PASS",
              "baselines": baselines, "refusals": observations, "inputs_unchanged": True,
              "mutated_images_executed": False}
    save(output / "entry-role-controls.json", result)
    return result


def cargo_args(cargo, target, mode, *, tests=False):
    args = [cargo, "test" if tests else "build", "--locked", "--offline",
            "--manifest-path", WORKSPACE / "Cargo.toml", "-p", "trnm-worker-agent",
            "--target-dir", target, "--message-format=json"]
    args += ["--no-run"] if tests else ["--bin", "trnm-worker-agent"]
    if mode == "selfhost":
        args += ["--features", FEATURE]
    return args


def build_artifacts(commands, cargo, target, env, mode, *, tests=False):
    retained.rust_tools.check_cargo_context(WORKSPACE, env)
    label = mode + ("-complete-tests-build" if tests else "-ordinary-worker-build")
    process = commands.run(label, cargo_args(cargo, target, mode, tests=tests),
                           env=env, cwd=WORKSPACE)
    retained.rust_tools.check_cargo_context(WORKSPACE, env)
    events = [json.loads(line) for line in process.stdout.splitlines()]
    require(events and events[-1] == {"reason": "build-finished", "success": True},
            "Actual Cargo build did not finish successfully")
    outputs, observations = {}, {}
    for event in events:
        if event.get("reason") != "compiler-artifact" or not event.get("executable"):
            continue
        if event["manifest_path"] != str(AGENT / "Cargo.toml") or event["profile"]["test"] != tests:
            continue
        name = event["target"]["name"]
        binary = Path(event["executable"])
        source = AGENT / ("src/main.rs" if name == "trnm-worker-agent" else "tests/" + name + ".rs")
        require(name in SUITES and name not in outputs
                and event["target"]["src_path"] == str(source)
                and event["target"]["kind"] == (["bin"] if name == "trnm-worker-agent" else ["test"])
                and event["features"] == ([FEATURE] if mode == "selfhost" else [])
                and binary.resolve(strict=True).is_relative_to(target),
                "Unexpected or misselected ordinary Worker artifact")
        outputs[name], observations[name] = binary, event
    require(set(outputs) == (set(SUITES) if tests else {"trnm-worker-agent"}),
            "Complete ordinary Worker executable/test roster differs")
    save(commands.output / (label + "-artifacts.json"), observations)
    return outputs


def command_gate(commands, name, argv, env, timeout=240):
    retained.rust_tools.check_cargo_context(WORKSPACE, env)
    process = commands.run(name, argv, env=env, cwd=WORKSPACE, timeout=timeout,
                           succeeds=False, keep_timeout=True)
    row = commands.records[-1]
    return {"status": "PASS" if process.returncode == 0 and not row["timed_out"] else "FAIL",
            "exit_code": process.returncode, "timed_out": row["timed_out"],
            "command_directory": row["directory"]}


def local_dependency_roster(metadata):
    packages = {row["id"]: row for row in metadata["packages"]}
    nodes = {row["id"]: row for row in metadata["resolve"]["nodes"]}
    roots = [key for key, row in packages.items() if row["manifest_path"] == str(AGENT / "Cargo.toml")]
    require(len(roots) == 1, "Locked metadata has no unique ordinary Worker")
    pending, visited = list(roots), set()
    while pending:
        current = pending.pop()
        if current in visited:
            continue
        visited.add(current)
        pending.extend(nodes[current]["dependencies"])
    local = sorted(packages[key]["name"] for key in visited if packages[key]["source"] is None)
    require(set(local) <= set(PACKAGES) and "trnm-worker-agent" in local,
            "Actual Worker acquired a local dependency outside the captured source domain")
    for key in visited:
        package = packages[key]
        if package["source"] is None:
            require(package["manifest_path"] == str(WORKSPACE / "crates" / package["name"] / "Cargo.toml"),
                    "Local Worker dependency points outside its captured package")
    return local


def run_mode(commands, output, cargo, target, base_env, runtime, mode, native_directory,
             clock_directory, clock_fixture):
    env = {key: value for key, value in base_env.items()
           if not (key.startswith("TRNM_") and key.endswith("_PROFILE"))}
    env.update(CARGO_TARGET_DIR=str(target), CARGO_NET_OFFLINE="true",
               RUSTDOC=str(cargo.parent / "rustdoc"), PATH=str(cargo.parent) + ":/usr/bin:/bin")
    if mode == "selfhost":
        env[PROFILE] = "selfhost"
    profiles = {key: value for key, value in env.items()
                if key.startswith("TRNM_") and key.endswith("_PROFILE")}
    require(profiles == ({PROFILE: "selfhost"} if mode == "selfhost" else {}),
            "Ordinary Worker selected an unrelated profile")
    directory = output / mode
    directory.mkdir()
    artifacts = directory / "artifacts"
    artifacts.mkdir()
    keys = ("PATH", "CARGO_HOME", "CARGO_NET_OFFLINE", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL",
            "CARGO_PROFILE_DEV_DEBUG", "CARGO_TARGET_DIR", "RUSTC", "RUSTDOC", "LD_LIBRARY_PATH", PROFILE)
    save(directory / "build-environment.json", {key: env[key] for key in keys if key in env})
    result = {"mode": mode, "selected_profiles": profiles, "suites": {}}
    metadata_args = [cargo, "metadata", "--locked", "--offline", "--format-version=1",
                     "--manifest-path", WORKSPACE / "Cargo.toml"]
    if mode == "selfhost":
        metadata_args += ["--features", "trnm-worker-agent/" + FEATURE]
    retained.rust_tools.check_cargo_context(WORKSPACE, env)
    metadata = json.loads(commands.run(mode + "-locked-metadata", metadata_args,
                                      env=env, cwd=WORKSPACE, timeout=60).stdout)
    require(metadata["workspace_root"] == str(WORKSPACE) and metadata.get("resolve"),
            "Locked metadata does not describe the actual workspace")
    result["locked_workspace_members"] = len(metadata["workspace_members"])
    result["local_dependency_roster"] = local_dependency_roster(metadata)
    worker = build_artifacts(commands, cargo, target, env, mode)["trnm-worker-agent"]
    result["worker_dev"] = inspect_image(worker, native_directory, mode == "selfhost", clock_directory,
                                         artifact_role="ordinary")
    shutil.copyfile(worker, artifacts / "worker-dev")
    tests = build_artifacts(commands, cargo, target, env, mode, tests=True)
    result["worker_test_profile"] = inspect_image(worker, native_directory, mode == "selfhost", clock_directory,
                                                  artifact_role="ordinary")
    shutil.copyfile(worker, artifacts / "worker-test-profile")
    worker_before = file_identity(worker)
    for name in SUITES:
        binary = tests[name]
        binary_before = file_identity(binary)
        shutil.copyfile(binary, artifacts / name)
        inspected = (inspect_image(binary, native_directory, mode == "selfhost", clock_directory,
                                   artifact_role="unit-test")
                     if name == "trnm-worker-agent" else
                     {"artifact": binary_before, "role": "ordinary integration harness"})
        roster = retained.test_roster(commands, mode + "-" + name, binary, runtime)
        observed = commands.run(mode + "-" + name + "-full-suite",
                                [binary, "--test-threads=1", "--format=pretty", "--show-output"],
                                env=runtime, cwd=AGENT, timeout=240, succeeds=False, keep_timeout=True)
        execution = retained.suite_observation(observed.stdout, roster, observed.returncode,
                                               commands.records[-1]["timed_out"])
        require(file_identity(binary) == binary_before and file_identity(worker) == worker_before,
                "Actual Worker or test executable changed during its full suite")
        result["suites"][name] = {"roster": roster, "execution": execution,
                                  "inspection": inspected, "filtered": False}
        save(directory / "suites.json", result["suites"])
    result["clock_observations"] = clock_observer.observe(
        commands, directory / "clock", tests["trnm-worker-agent"], runtime, mode, clock_fixture)
    result["audit_cli_observations"] = audit_cli.observe(
        commands, directory / "audit-cli", worker, runtime, mode)
    require(file_identity(worker) == worker_before,
            "Actual Worker executable changed during audit CLI observations")
    clippy = [cargo, "clippy", "--locked", "--offline", "--manifest-path", WORKSPACE / "Cargo.toml",
              "-p", "trnm-worker-agent", "--target-dir", target, "--all-targets"]
    if mode == "selfhost":
        clippy += ["--features", FEATURE]
    result["strict_clippy"] = command_gate(commands, mode + "-strict-clippy", [*clippy, "--", "-D", "warnings"], env)
    result["status"] = "PASS" if (result["strict_clippy"]["status"] == "PASS" and
        all(row["execution"]["status"] == "PASS" for row in result["suites"].values())) else "FAIL"
    save(directory / "result.json", result)
    return result, env


def journal_binding():
    binding = journal_reference.original_journal_binding(ROOT)
    require(binding["input"] == {"path": journal_reference.JOURNAL_PATH, **journal_reference.CANDIDATE}
            and binding["original"] == {"path": journal_reference.JOURNAL_PATH, **journal_reference.ORIGINAL}
            and binding["projection_applied"] is True,
            "Current qualification requires the exact task identity directory sync revision")
    return binding


def compare_rosters(modes):
    comparisons = {}
    for suite in SUITES:
        default = modes["default"]["suites"][suite]["roster"]
        selected = modes["selfhost"]["suites"][suite]["roster"]
        added = ADDED_TESTS if suite == "trnm-worker-agent" else frozenset()
        require(not set(default) & added and set(selected) - set(default) == added
                and set(default) - set(selected) == set(),
                "Default/selected exact full test roster differs: " + suite)
        if suite == "trnm-worker-agent":
            require(RETRY_TESTS <= set(default) & set(selected),
                    "Complete retry comparisons are missing from an ordinary Worker profile")
            require(TRUNCATION_TESTS <= set(default) & set(selected),
                    "Actual diagnostic comparisons are missing from an ordinary Worker profile")
            require(TERMINAL_TESTS <= set(default) & set(selected),
                    "Actual terminal-cleanup comparisons are missing from an ordinary Worker profile")
            require(CLOCK_TESTS <= set(default) & set(selected),
                    "Actual clock observation is missing from an ordinary Worker profile")
            require(NUMERIC_TESTS <= set(default) & set(selected),
                    "Actual numeric configuration comparisons are missing from an ordinary Worker profile")
            require(JOURNAL_TESTS <= set(default) & set(selected),
                    "Actual task identity directory sync regressions are missing from an ordinary Worker profile")
        comparisons[suite] = {"default_count": len(default), "selected_count": len(selected),
                              "removed": [], "added": sorted(added), "exact_roster_relation": True}
    return comparisons


def qualify(output, target, native_directory, clock_directory, selected_target=None):
    require(Path.cwd().resolve() == ROOT == retained.ROOT, "Run from the actual Chain checkout")
    output, target, native_directory = (Path(value).absolute() for value in (output, target, native_directory))
    clock_directory = Path(clock_directory).absolute()
    selected_target = Path(selected_target).absolute() if selected_target else target
    require(all(path.resolve() == path and not path.is_relative_to(ROOT)
                for path in (output, target, selected_target, native_directory, clock_directory)),
            "Use canonical external qualification paths")
    require(not output.exists() and native_directory.is_dir() and clock_directory.is_dir()
            and output not in (target, selected_target, native_directory)
            and native_directory not in (target, selected_target)
            and clock_directory not in (output, target, selected_target, native_directory),
            "Evidence must be new and distinct from Cargo targets and the native build")
    output.mkdir(parents=True)
    cache_state = {str(path): path.exists() for path in {target, selected_target}}
    for path in {target, selected_target}:
        path.mkdir(parents=True, exist_ok=True)
    commands = Commands(output / "commands")
    result = {"schema": SCHEMA, "status": "FAIL", "source_unchanged": False,
              "cargo_target_preexisting": cache_state, "whole_worker_native": False,
              "production_activation": False, "package_retirement_accepted": False,
              "runtime_failure_relabelled_as_pass": False}
    before = native_before = clock_before = None
    try:
        commands.run("project-preflight", ["bash", ROOT / "scripts/project-preflight.sh", "--dev"], timeout=60)
        native.pinned_toolchain()
        cargo, env, runtime = retained.fixed_toolchain(commands)
        runtime.update(LC_ALL="C.UTF-8", LANG="C.UTF-8", LANGUAGE="C")
        env.update(LC_ALL="C.UTF-8", LANG="C.UTF-8", LANGUAGE="C")
        retry_reference.active_functions((ROOT / retry_reference.WORKER_MAIN).read_bytes())
        result["retained_retry_function_sha256"] = retry_reference.FROZEN_FUNCTIONS
        truncate_reference.original_functions((ROOT / truncate_reference.MAIN).read_bytes())
        result["retained_diagnostic_function_sha256"] = {
            "truncate_for_error": truncate_reference.FORMATTER,
            "run_llm_adapter_once": truncate_reference.CALLER,
        }
        result["complete_original_worker_main"] = main_reference.original_main_binding(ROOT)
        result["complete_original_worker_audit"] = audit_reference.original_audit_binding(ROOT)
        result["complete_original_flush_submission"] = ack_reference.original_ack_binding(ROOT)
        result["complete_original_proof_adapter"] = terminal_reference.original_terminal_binding(ROOT)
        result["retained_numeric_configuration"] = numeric_reference.binding(ROOT)
        result["complete_original_worker_journal"] = journal_binding()
        before, native_before, clock_before = sources(), native_inputs(native_directory), clock_inputs(clock_directory)
        save(output / "source-before.json", before)
        save(output / "native-before.json", native_before)
        save(output / "clock-before.json", clock_before)
        temporary = output / "tmp"
        temporary.mkdir()
        runtime["TMPDIR"] = str(temporary)
        save(output / "runtime-locale.json", {key: runtime[key] for key in ("LC_ALL", "LANG", "LANGUAGE")})
        boundary_check = commands.run(
            "audit-path-format-selfhost-u32-mock",
            [sys.executable, "-B", "-m", "unittest",
             "hia.tests.test_worker_audit_path_format_boundary", "-v"], env=env, timeout=120)
        boundary_output = boundary_check.stdout + boundary_check.stderr
        require(b"Ran 1 test in " in boundary_output and b"\nOK\n" in boundary_output,
                "The Selfhost u32 refusal fixture did not execute its actual nonempty test roster")
        result["audit_path_format_boundary_mock"] = {
            "status": "PASS", "fixture_kind": "mock-native-selfhost-u32-boundary",
            "native_hia_executed": False, "tests": 1, "calls": 10,
            "return_contract": "Selfhost f0(readbuf,mutbuf,mutbuf)->u32",
            "command_directory": commands.records[-1]["directory"],
        }
        clock_fixture = clock_observer.prepare(commands, output / "clock-fixture")
        modes = {}
        for mode in MODES:
            active_target = selected_target if mode == "selfhost" else target
            modes[mode], last_env = run_mode(commands, output, cargo, active_target, env, runtime, mode,
                                              native_directory, clock_directory, clock_fixture)
            result["modes"] = modes
            save(output / "result.json", result)
        result["roster_comparison"] = compare_rosters(modes)
        result["clock_comparison"] = clock_observer.compare(modes)
        result["audit_cli_comparison"] = audit_cli.compare(modes)
        result["entry_role_controls"] = entry_role_controls(output, native_directory, clock_directory)
        result["fmt"] = command_gate(commands, "workspace-rustfmt",
            [cargo, "fmt", "--manifest-path", WORKSPACE / "Cargo.toml", "--all", "--", "--check"], last_env, 60)
        require(all(mode["status"] == "PASS" for mode in modes.values()) and result["fmt"]["status"] == "PASS",
                "A complete ordinary Worker suite or strict gate failed; original failure is retained")
        require(all(row["exit_code"] == 0 and not row["timed_out"] for row in commands.records),
                "Qualification contains an unsuccessful actual command")
        result.update(status="PASS", all_six_full_suites_executed=True,
                      selected_added_tests=sorted(ADDED_TESTS),
                      retry_comparisons_in_both_profiles=sorted(RETRY_TESTS),
                      diagnostic_comparisons_in_both_profiles=sorted(TRUNCATION_TESTS),
                      terminal_comparisons_in_both_profiles=sorted(TERMINAL_TESTS),
                      clock_comparisons_in_both_profiles=sorted(CLOCK_TESTS),
                      numeric_comparisons_in_both_profiles=sorted(NUMERIC_TESTS),
                      journal_directory_sync_tests_in_both_profiles=sorted(JOURNAL_TESTS),
                      locked_cargo_commands=True)
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        if before is not None:
            try:
                after, native_after, clock_after = sources(), native_inputs(native_directory), clock_inputs(clock_directory)
                save(output / "source-after.json", after)
                save(output / "native-after.json", native_after)
                save(output / "clock-after.json", clock_after)
                result["clock_inputs_unchanged"] = clock_before == clock_after
                require(clock_before == clock_after, "Clock publication changed during qualification")
                result["source_unchanged"] = before == after
                result["native_artifacts_unchanged"] = native_before == native_after
                require(before == after and native_before == native_after,
                        "Actual Worker inputs or native artifacts changed during qualification")
            except Exception as error:
                result.update(status="FAIL", source_failure=repr(error))
        result["commands"] = commands.records
        save(output / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-dir", required=True, type=Path)
    parser.add_argument("--selected-target", type=Path)
    parser.add_argument("--native", required=True, type=Path)
    parser.add_argument("--clock-native", required=True, type=Path)
    args = parser.parse_args()
    report = qualify(args.output, args.target_dir, args.native, args.clock_native, args.selected_target)
    print(json.dumps({key: report[key] for key in ("schema", "status", "source_unchanged")}, sort_keys=True))
    raise SystemExit(0 if report["status"] == "PASS" else 1)
