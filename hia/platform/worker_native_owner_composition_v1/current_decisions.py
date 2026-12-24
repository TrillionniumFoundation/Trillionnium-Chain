"""Build and independently inspect the selected ordinary Worker HIA objects."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

from hia.tools.toolchain import build_native, compose_source, pinned_toolchain
from hia.platform.worker_profiles_successor_v6.closure import additional_sources

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
BOUNDARY = ROOT / "trillionnium/crates/trnm-worker-task-state-boundary"
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
TOOLCHAIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
ENTRIES = (('model_output', 'hia/src/worker_agent/model_output_verify.hepta', 'trnm_worker_model_output_hia_v1'), ('assigned_eligibility', 'hia/src/worker_agent/assigned_eligibility.hepta', 'trnm_worker_assigned_eligibility_hia_v1'), ('adapter_retry_policy', 'hia/src/worker_agent/adapter_retry_policy.hepta', 'trnm_worker_adapter_retry_policy_hia_v1'), ('workflow_templates', 'hia/src/worker_agent/workflow_templates.hepta', 'trnm_worker_workflow_templates_hia_v1'), ('adapter_error_truncate_v2', 'hia/src/worker_agent/adapter_error_truncate_v2.hepta', 'trnm_worker_adapter_error_truncate_hia_v2'), ('ack_flush_verdict', 'hia/src/worker_agent/ack_flush_verdict.hepta', 'trnm_worker_ack_flush_verdict_hia_v1'), ('adapter_terminal_strip', 'hia/src/worker_agent/adapter_terminal_strip.hepta', 'trnm_worker_adapter_terminal_strip_hia_v1'), ('adapter_retry_config_v2', 'hia/src/worker_agent/adapter_retry_config_v2.hepta', 'trnm_worker_adapter_retry_config_hia_v2'), ('adapter_attempt_transition', 'hia/src/worker_agent/adapter_attempt_transition.hepta', 'trnm_worker_adapter_attempt_transition_hia_v1'), ('audit_reputation_projection', 'hia/src/worker_agent/audit_reputation_projection.hepta', 'trnm_worker_audit_reputation_hia_v1'), ('llm_attempt_transition', 'hia/src/worker_agent/llm_attempt_transition.hepta', 'trnm_worker_llm_attempt_transition_hia_v1'), ('audit_active_table_tokens', 'hia/src/worker_agent/audit_active_table_tokens.hepta', 'trnm_worker_audit_table_tokens_hia_v1'), ('audit_cell_fragment', 'hia/src/worker_agent/audit_cell_fragment.hepta', 'trnm_worker_audit_cell_fragment_hia_v1'), ('audit_reputation_fragment', 'hia/src/worker_agent/audit_reputation_fragment.hepta', 'trnm_worker_audit_reputation_fragment_hia_v1'), ('audit_select', 'hia/src/worker_agent/audit_select.hepta', 'trnm_worker_audit_select_hia_v1'), ('audit_display_labels', 'hia/src/worker_agent/audit_display_labels.hepta', 'trnm_worker_audit_display_labels_hia_v1'), ('audit_index_group_wig2', 'hia/src/worker_agent/audit_index_group_wig2.hepta', 'trnm_worker_audit_index_group_wig2_hia_v1'), ('audit_index_wire_measure', 'hia/src/worker_agent/audit_index_wire_measure.hepta', 'trnm_worker_audit_index_wire_measure_hia_v1'), ('audit_index_wire', 'hia/src/worker_agent/audit_index_wire.hepta', 'trnm_worker_audit_index_wire_hia_v1'), ('audit_jsonl_line_measure', 'hia/src/worker_agent/audit_jsonl_line_measure.hepta', 'trnm_worker_audit_jsonl_line_measure_hia_v1'), ('audit_jsonl_line', 'hia/src/worker_agent/audit_jsonl_line.hepta', 'trnm_worker_audit_jsonl_line_hia_v1'), ('audit_provenance', 'hia/src/worker_agent/audit_provenance.hepta', 'trnm_worker_audit_provenance_hia_v1'), ('audit_query_row_measure', 'hia/src/worker_agent/audit_query_row_measure.hepta', 'trnm_worker_audit_query_row_measure_hia_v1'), ('audit_query_row', 'hia/src/worker_agent/audit_query_row.hepta', 'trnm_worker_audit_query_row_hia_v1'), ('audit_query_layout_measure', 'hia/src/worker_agent/audit_query_layout_measure.hepta', 'trnm_worker_audit_query_layout_measure_hia_v1'), ('audit_query_layout', 'hia/src/worker_agent/audit_query_layout.hepta', 'trnm_worker_audit_query_layout_hia_v1'), ('audit_index_validation', 'hia/src/worker_agent/audit_index_validation.hepta', 'trnm_worker_audit_index_validate_hia_v1'), ('audit_lookup', 'hia/src/worker_agent/audit_lookup.hepta', 'trnm_worker_audit_lookup_hia_v1'), ('audit_query_offsets', 'hia/src/worker_agent/audit_query_offsets.hepta', 'trnm_worker_audit_query_offsets_hia_v1'), ('audit_path_format', 'hia/src/worker_agent/audit_path_format.hepta', 'trnm_worker_audit_path_format_hia_v1'), ('shell_program', 'hia/src/worker_agent/shell_program.hepta', 'trnm_worker_shell_program_hia_v1'))
TEST_ONLY_POLICY = "trnm_worker_adapter_retry_policy_hia_v1"
ARTIFACT_ROLES = ("ordinary", "unit-test")
PUBLICATION = (
    "worker_decisions_source.json", "worker_decisions_binding.rs",
    "worker_decisions_selfhost.hex",
)
CALLERS = ('hia/platform/worker_native_owner_composition_v1/current_decisions.py', 'hia/platform/worker_runtime_activation/CONTRACT.md', 'hia/platform/worker_shell_program/canonical_merge_source_inverse.json', 'hia/platform/worker_shell_program/runtime_activation_parent_inverse.json', 'hia/platform/worker_shell_program/source_inverse.json', 'hia/platform/worker_shell_program_v1/integration_source_inverse.json', 'hia/platform/worker_shell_program_v1/source_inverse.json', 'hia/src/worker_agent/shell_program.md', 'hia/tests/rust_worker_runtime_activation.rs', 'hia/tests/rust_worker_shell_program_boundary.rs', 'hia/tests/rust_worker_shell_program_native.rs', 'hia/tests/worker_retry_main_original.py', 'hia/tests/worker_retry_main_original_before_shell_v1.py', 'hia/tests/worker_shell_canonical_merge_original.py', 'hia/tests/worker_shell_path_merge_original.py', 'hia/tests/worker_shell_program_integrated_original.py', 'hia/tests/worker_shell_program_original.py', 'hia/tests/worker_shell_program_selected.rs', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/src/assigned.rs', 'trillionnium/crates/trnm-worker-agent/src/audit.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_parse.rs', 'trillionnium/crates/trnm-worker-agent/src/flush_submission.rs', 'trillionnium/crates/trnm-worker-agent/src/llm_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/main.rs', 'trillionnium/crates/trnm-worker-agent/src/proof_adapter.rs', 'trillionnium/crates/trnm-worker-agent/src/tests.rs', 'trillionnium/crates/trnm-worker-agent/src/workflow_ops.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml', 'trillionnium/crates/trnm-worker-task-state-boundary/build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/clock_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/decisions_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/ack_flush_verdict.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/adapter_retry.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_display.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_index.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_index_validation.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_jsonl.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_lookup.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_markdown.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_path_format.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_provenance.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query_offsets.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_reputation.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_selection.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/clock.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/decisions.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/error_truncate.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/numeric_config.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/shell_program.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/terminal_control.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/workflow_templates.rs')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def source_map():
    from hia.tests import worker_shell_canonical_merge_original as audit_reference
    shell_binding = audit_reference.original_audit_binding(ROOT)
    require(shell_binding.get("raw_path_merge_source_inverse", {}).get("complete_roundtrip") is True
            and shell_binding.get("canonical_library_source_inverse", {}).get("complete_roundtrip") is True,
            "Current successor complete shell provider inverses required")
    from hia.tests import worker_journal_original_v7 as journal_reference
    require(Path(journal_reference.__file__).resolve() == ROOT / journal_reference.READER_PATH,
            "Journal projection reader belongs to another checkout")
    binding = journal_reference.original_journal_binding(ROOT)
    require(binding["input"] == {"path": journal_reference.JOURNAL_PATH, **journal_reference.CANDIDATE}
            and binding["projection_applied"] is True
            and binding["ordinary_consumer_code_modified"] is True
            and binding["complete_new_to_previous_to_original_source_inverses"] is True,
            "Current decisions publication requires the exact task identity lock repair revision")
    paths = {ROOT / name for name in CALLERS}
    paths.update((Path(audit_reference.__file__),
                  ROOT / "hia/tests/test_worker_audit_original.py",
                  ROOT / "hia/tests/test_worker_audit_export_preselection.py",
                  ROOT / "hia/tests/test_worker_audit_active_scope.py",
                  ROOT / "hia/tests/test_worker_audit_active_composition.py",
                  ROOT / "hia/tests/test_worker_audit_active_table_tokens.py",
                  ROOT / "hia/tests/test_worker_audit_cell_fragment.py",
                  ROOT / "hia/tests/test_worker_audit_reputation_fragment.py",
                  ROOT / "hia/tests/test_worker_audit_select.py",
                  ROOT / "hia/tests/test_worker_audit_selection_cli.py",
                  ROOT / "hia/platform/worker_decisions/audit_selection_cli.py",
                  ROOT / "hia/tests/test_worker_audit_display_labels.py",
                  ROOT / "hia/tests/rust_worker_audit_display_boundary.rs",
                  ROOT / "hia/tests/test_worker_audit_display_cli.py",
                  ROOT / "hia/platform/worker_decisions/audit_display_cli.py",
                  ROOT / "hia/tests/worker_audit_sixth_parent_original.py",
                  ROOT / "hia/tests/worker_audit_verified_sixth_parent.py",
                  ROOT / "hia/tests/test_worker_audit_index_original.py",
                  ROOT / "hia/tests/test_worker_audit_index_group.py",
                  ROOT / "hia/tests/test_worker_audit_index_wire.py",
                  ROOT / "hia/tests/test_worker_audit_index_group_wig2.py",
                  ROOT / "hia/tests/test_worker_audit_index_wire_measure.py",
                  ROOT / "hia/tests/worker_audit_index_wig2_large.py",
                  ROOT / "hia/tests/rust_worker_audit_index_boundary.rs",
                  ROOT / "hia/tests/test_worker_audit_index_cli.py",
                  ROOT / "hia/platform/worker_decisions/audit_index_cli.py",
                  ROOT / "hia/src/worker_agent/audit_index_group_wig2.md",
                  ROOT / "hia/src/worker_agent/audit_index_wire_measure.md",
                  ROOT / "hia/tests/worker_audit_seventh_parent_original.py",
                  ROOT / "hia/tests/worker_audit_verified_seventh_parent.py",
                  ROOT / "hia/tests/test_worker_audit_jsonl_original.py",
                  ROOT / "hia/tests/test_worker_audit_jsonl_row.py",
                  ROOT / "hia/tests/test_worker_audit_jsonl_line.py",
                  ROOT / "hia/tests/worker_audit_jsonl_line_large.py",
                  ROOT / "hia/tests/rust_worker_audit_jsonl_boundary.rs",
                  ROOT / "hia/tests/test_worker_audit_jsonl_cli.py",
                  ROOT / "hia/platform/worker_decisions/audit_jsonl_cli.py",
                  ROOT / "hia/src/worker_agent/audit_jsonl_line.md",
                  ROOT / "hia/src/worker_agent/audit_jsonl_line_measure.md",
                  ROOT / "hia/tests/worker_audit_eighth_parent_original.py",
                  ROOT / "hia/tests/worker_audit_verified_eighth_parent.py",
                  ROOT / "hia/tests/test_worker_audit_provenance_original.py",
                  ROOT / "hia/tests/test_worker_audit_provenance.py",
                  ROOT / "hia/tests/rust_worker_audit_provenance_boundary.rs",
                  ROOT / "hia/tests/test_worker_audit_provenance_cli.py",
                  ROOT / "hia/platform/worker_decisions/audit_provenance_cli.py",
                  ROOT / "hia/src/worker_agent/audit_provenance.md",
                  ROOT / "hia/tests/worker_audit_ninth_parent_original.py",
                  ROOT / "hia/tests/worker_audit_verified_ninth_parent.py",
                  ROOT / "hia/tests/test_worker_audit_query_original.py",
                  ROOT / "hia/tests/test_worker_audit_query_native.py",
                  ROOT / "hia/tests/rust_worker_audit_query_boundary.rs",
                  ROOT / "hia/tests/test_worker_audit_query_cli.py",
                  ROOT / "hia/platform/worker_decisions/audit_query_cli.py",
                  ROOT / "hia/src/worker_agent/audit_query_native.md",
                  ROOT / "hia/tests/worker_audit_tenth_parent_original.py",
                  ROOT / "hia/tests/worker_audit_verified_tenth_parent.py",
                  ROOT / "hia/tests/test_worker_audit_index_validation_original.py",
                  ROOT / "hia/tests/test_worker_audit_index_validation.py",
                  ROOT / "hia/tests/rust_worker_audit_index_validation_boundary.rs",
                  ROOT / "hia/tests/test_worker_audit_index_validation_cli.py",
                  ROOT / "hia/platform/worker_decisions/audit_index_validation_cli.py",
                  ROOT / "hia/src/worker_agent/audit_index_validation.md",
                  ROOT / "hia/tests/worker_audit_eleventh_parent_original.py",
                  ROOT / "hia/tests/worker_audit_verified_eleventh_parent.py",
                  ROOT / "hia/tests/test_worker_audit_lookup_original.py",
                  ROOT / "hia/tests/test_worker_audit_lookup.py",
                  ROOT / "hia/tests/rust_worker_audit_lookup_boundary.rs",
                  ROOT / "hia/tests/test_worker_audit_lookup_cli.py",
                  ROOT / "hia/platform/worker_decisions/audit_lookup_cli.py",
                  ROOT / "hia/src/worker_agent/audit_lookup.md",
                  ROOT / "hia/tests/worker_audit_twelfth_parent_original.py",
                  ROOT / "hia/tests/worker_audit_verified_twelfth_parent.py",
                  ROOT / "hia/tests/test_worker_audit_query_offsets_original.py",
                  ROOT / "hia/tests/test_worker_audit_query_offsets.py",
                  ROOT / "hia/tests/rust_worker_audit_query_offsets_boundary.rs",
                  ROOT / "hia/tests/test_worker_audit_query_offsets_cli.py",
                  ROOT / "hia/platform/worker_decisions/audit_query_offsets_cli.py",
                  ROOT / "hia/src/worker_agent/audit_query_offsets.md",
                  ROOT / "hia/tests/worker_audit_thirteenth_parent_original.py",
                  ROOT / "hia/tests/worker_audit_verified_thirteenth_parent.py",
                  ROOT / "hia/tests/test_worker_audit_path_format_original.py",
                  ROOT / "hia/tests/test_worker_audit_path_format.py",
                  ROOT / "hia/tests/test_worker_audit_path_format_boundary.py",
                  ROOT / "hia/tests/rust_worker_audit_path_format_boundary.rs",
                  ROOT / "hia/src/worker_agent/audit_path_format.md",
                  ROOT / "hia/tests/test_worker_llm_attempt_transition.py",
                  ROOT / "hia/tests/test_worker_retry_main_original.py",
                  ROOT / "hia/src/worker_agent/llm_attempt_transition.md"))
    paths.update((ROOT / journal_reference.JOURNAL_PATH, ROOT / journal_reference.READER_PATH,
                  ROOT / journal_reference.RETAINED_READER_PATH))
    paths.update((Path(__file__), ROOT / "hia/toolchain.lock.json",
                  ROOT / "hia/tools/toolchain.py",
                  ROOT / "hia/platform/worker_journal_write/contract.py"))
    for _, name, _ in ENTRIES:
        _, inputs = compose_source(ROOT / name)
        paths.update(path for path, _ in inputs)
    result = {}
    for path in sorted(paths):
        require(path.is_file() and path.stat().st_nlink == 1
                and not any(part.is_symlink() for part in (path, *path.parents)),
                "Missing or aliased Worker decisions source: " + str(path))
        result[path.relative_to(ROOT).as_posix()] = identity(path.read_bytes())
    for name, row in additional_sources(ROOT).items():
        require(name not in result or result[name]==row, "successor decision source disagrees")
        result[name]=row
    retained_producer = ROOT / "hia/platform/worker_decisions/static_build.py"
    result[retained_producer.relative_to(ROOT).as_posix()] = identity(retained_producer.read_bytes())
    return dict(sorted(result.items()))


def command(argv, prefix):
    result = subprocess.run(list(map(str, argv)), cwd=ROOT, capture_output=True, timeout=60)
    Path(str(prefix) + ".stdout").write_bytes(result.stdout)
    Path(str(prefix) + ".stderr").write_bytes(result.stderr)
    save(Path(str(prefix) + ".command.json"),
         {"argv": list(map(str, argv)), "returncode": result.returncode})
    require(result.returncode == 0, "Worker decisions command failed: " + str(prefix))
    return result.stdout


def build(output):
    output = Path(output).resolve()
    require(not output.is_relative_to(ROOT), "Native build output must be outside source")
    output.mkdir(parents=True, exist_ok=False)
    pinned_toolchain()
    command(["bash", ROOT / "scripts/project-preflight.sh", "--dev"], output / "preflight")
    before = source_map()
    save(output / "source-before.json", before)
    objects = []
    records = []
    for role, source, symbol in ENTRIES:
        original = output / (role + "-original.o")
        final = output / (role + ".o")
        receipt, core = build_native(
            ROOT / source, original, kind="object", byte_exports=("f0",),
            backend="selfhost", compiler=os.environ.get("HIA_NATIVE_COMPILER"),
            compiler_sha256=COMPILER,
        )
        require(receipt["compiler_sha256"] == COMPILER
                and receipt["claims"]["self_hosted"]
                and not receipt["claims"]["fallback_used"],
                "Worker decisions object is not the pinned Selfhost output")
        save(output / (role + "-emission.json"), receipt)
        save(output / (role + "-core.json"), core)
        command(["objcopy", "--redefine-sym", "f0=" + symbol, original, final],
                output / (role + "-rename"))
        texts = []
        for label, obj in (("original", original), ("renamed", final)):
            target = output / (role + "-" + label + ".text")
            command(["objcopy", "--dump-section", ".text=" + str(target), obj,
                     output / (role + "-" + label + "-probe.o")],
                    output / (role + "-" + label + "-text"))
            texts.append(target.read_bytes())
        require(texts[0] == texts[1], "Symbol naming changed Worker HIA instructions")
        undefined = command(["nm", "--undefined-only", final], output / (role + "-imports"))
        defined = command(["nm", "-g", "--defined-only", final], output / (role + "-exports"))
        require(not undefined.strip()
                and [line.split()[-1].decode() for line in defined.splitlines()] == [symbol],
                "Worker decisions imports or public symbol roster differ")
        objects.append(final)
        records.append({"role": role, "source": source, "symbol": symbol,
                        "object_name": final.name, "object": identity(final.read_bytes()),
                        "original_object": identity(original.read_bytes()),
                        "code": identity(texts[0]), "imports": []})
    archive = output / "libtrnm_worker_decisions_hia.a"
    command(["ar", "crsD", archive, *objects], output / "archive")
    expected_members = "".join(path.name + "\n" for path in objects).encode()
    require(command(["ar", "t", archive], output / "archive-members") == expected_members,
            "Worker decisions archive member roster differs")
    raw = archive.read_bytes()
    compact = raw.hex()
    encoded = ("\n".join(compact[at:at + 96] for at in range(0, len(compact), 96)) + "\n").encode()
    (output / PUBLICATION[2]).write_bytes(encoded)
    after = source_map()
    save(output / "source-after.json", after)
    require(before == after, "Worker decisions source changed during emission")
    manifest = {"schema": "trnm.worker-decisions-static.v1", "backend": "selfhost",
                "compiler_sha256": COMPILER, "toolchain_commit": TOOLCHAIN,
                "target": "x86_64-unknown-linux-gnu", "sources": before,
                "objects": records, "archive": identity(raw),
                "self_hosted": True, "fallback_used": False}
    save(output / PUBLICATION[0], manifest)
    manifest_raw = (output / PUBLICATION[0]).read_bytes()
    constants = [
        "// Generated from the pinned Selfhost build; reproduce before changing.",
        'pub const MANIFEST_SHA256: &str = "' + sha256(manifest_raw).hexdigest() + '";',
        "pub const MANIFEST_BYTES: usize = " + str(len(manifest_raw)) + ";",
        'pub const COMPILER_SHA256: &str = "' + COMPILER + '";',
        'pub const TOOLCHAIN_COMMIT: &str = "' + TOOLCHAIN + '";',
        "pub const ARCHIVE_BYTES: usize = " + str(len(raw)) + ";",
        "pub const ARCHIVE_HEX_BYTES: usize = " + str(len(encoded)) + ";",
        'pub const ARCHIVE_SHA256: &str = "' + sha256(raw).hexdigest() + '";',
        "pub const SOURCES: &[(&str, usize, &str)] = &[",
    ]
    constants += ['    (' + json.dumps(name) + ", " + str(info["bytes"]) + ', "'
                  + info["sha256"] + '"),' for name, info in before.items()]
    constants.append("];")
    (output / PUBLICATION[1]).write_text("\n".join(constants) + "\n")
    save(output / "result.json", {"status": "EMITTED_NOT_EXECUTED", "source_unchanged": True,
                                  "manifest": manifest, "whole_worker_native": False})
    return output


def required_symbols(artifact_role):
    require(artifact_role in ARTIFACT_ROLES, "Unknown Worker artifact role")
    symbols = frozenset(row[2] for row in ENTRIES)
    require(TEST_ONLY_POLICY in symbols, "Retained policy archive entry is missing")
    return symbols - {TEST_ONLY_POLICY} if artifact_role == "ordinary" else symbols


def inspect_linked_text(raw, native_directory, *, artifact_role="unit-test"):
    """Compare complete emitted .text, including helpers, with the actual ELF."""
    from hia.platform.worker_journal_write.contract import elf

    required = required_symbols(artifact_role)
    native = Path(native_directory)
    manifest = json.loads((native / PUBLICATION[0]).read_bytes())
    require(manifest["schema"] == "trnm.worker-decisions-static.v1"
            and manifest["compiler_sha256"] == COMPILER
            and manifest["toolchain_commit"] == TOOLCHAIN
            and manifest["backend"] == "selfhost"
            and manifest["self_hosted"] and not manifest["fallback_used"],
            "Worker decisions native identity differs")
    require(identity((native / "libtrnm_worker_decisions_hia.a").read_bytes()) == manifest["archive"],
            "Worker decisions archive identity differs")
    head, linked_sections, linked_symbols, _ = elf(raw)
    require(head[1] in (2, 3), "Worker consumer is not an executable/shared ELF")
    linked = linked_symbols(".symtab")
    require([(row["role"], row["source"], row["symbol"]) for row in manifest["objects"]]
            == list(ENTRIES), "Worker decisions object identity roster differs")
    observations = []
    for row in manifest["objects"]:
        obj = (native / row["object_name"]).read_bytes()
        require(identity(obj) == row["object"], "Worker decisions object bytes differ")
        object_head, sections, symbols, _ = elf(obj)
        require(object_head[1] == 1, "Worker decisions object is not relocatable")
        table = symbols(".symtab")
        require(not any(entry["name"] and not entry["section"] for entry in table)
                and not any(section["bytes"] for section in sections.values()
                            if section["type"] in (4, 9)),
                "Worker decisions object contains imports or relocations")
        exported = [entry for entry in table if entry["section"] and entry["info"] >> 4 == 1]
        require(len(exported) == 1 and exported[0]["name"] == row["symbol"],
                "Worker decisions public object symbols differ")
        text = sections[".text"]
        require(text["flags"] == 6 and exported[0]["section"] == text["index"]
                and identity(text["data"]) == row["code"], "Worker decisions object text differs")
        entries = [entry for entry in linked if entry["name"] == row["symbol"] and entry["section"]]
        if not entries and row["symbol"] not in required:
            # The complete LLM and transaction transitions replace the scalar
            # policy in ordinary execution. Its archive object is still checked
            # above, and its original tests must retain it in the unit-test ELF.
            require(row["symbol"] == TEST_ONLY_POLICY and artifact_role == "ordinary",
                    "Unexpected optional Worker native entry")
            if ".dynsym" in linked_sections:
                require(not any(entry["name"] == row["symbol"]
                                for entry in linked_symbols(".dynsym")),
                        "Absent Worker decision entry is dynamically referenced")
            continue
        require(len(entries) == 1, "Worker decisions entry is absent or duplicated")
        entry = entries[0]
        candidates = [section for section in linked_sections.values()
                      if section["index"] == entry["section"]]
        require(len(candidates) == 1 and candidates[0]["flags"] == 6,
                "Worker decisions entry is outside read-only executable text")
        destination = candidates[0]
        base = entry["value"] - exported[0]["value"]
        start = base - destination["address"]
        code = text["data"]
        require(start >= 0 and start + len(code) <= destination["bytes"]
                and destination["data"][start:start + len(code)] == code,
                "Worker consumer changed the complete native decision text")
        if ".dynsym" in linked_sections:
            require(not any(entry["name"] == row["symbol"]
                            for entry in linked_symbols(".dynsym")),
                    "Worker decision entry is dynamically exported")
        observations.append({"symbol": row["symbol"], "code": row["code"],
                             "text_address": base, "complete_native_object": True,
                             "required_for_artifact_role": row["symbol"] in required})
    return observations


def install(output):
    targets = [(Path(output) / name, BOUNDARY / "native/current_profiles_v6" / name) for name in PUBLICATION]
    for source, target in targets:
        require(source.is_file() and not target.exists(), "Worker decisions publication already exists")
    for source, target in targets:
        with target.open("xb") as stream:
            stream.write(source.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    result = build(args.output)
    if args.install:
        install(result)
    print(json.dumps({"status": "EMITTED_NOT_EXECUTED", "output": str(result)}))
