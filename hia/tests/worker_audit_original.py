"""Recover the exact active audit oracle through its declared native selection.

The path format inverse first recovers the exact final thirteenth parent.
The query offsets inverse then recovers the exact final twelfth parent.
The lookup inverse then recovers the exact final eleventh parent.
The index validation inverse then recovers the exact final tenth parent.
The query inverse first recovers the exact final ninth parent.
The provenance inverse then recovers the exact final eighth parent.
The JSONL inverse then recovers the exact final seventh parent.
The index inverse then recovers the exact display-selected sixth parent.
The display inverse then recovers the exact selection-selected parent.
The selection inverse then recovers the exact Markdown-selected parent.
The Markdown inverse then recovers the exact reputation-selected parent.
The existing conversion inverse then recovers the whole original file. Each
selected region and retained body has an independent fixed identity; changed
callers, helpers, retained tests or extra bytes are rejected as well.
"""
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AUDIT = "trillionnium/crates/trnm-worker-agent/src/audit.rs"
ORIGINAL_BYTES = 21031
ORIGINAL_SHA256 = "9cd6d9b7d1c6484e218398ab5b2450b5e95f8433a3532536a907eacb4075bcc9"
CONVERTER_BYTES = 2434
CONVERTER_SHA256 = "7800edf19858caac141c6f531296da1b8867ea65441c852808222509e3a114c8"
SELECTED_BYTES = 8290
SELECTED_SHA256 = "ba0416c11e2cfba46ad181a2be39cccfa6d90e9ca48ccd02fd233d87227f7a94"
CFG = b"#[cfg(any(not(worker_decisions_hia), test))]\n"
ORIGINAL_DECLARATION = b"pub(crate) fn to_enterprise_audit_export("
RETAINED_DECLARATION = CFG + b"fn to_enterprise_audit_export_original("
ORIGINAL_SIGNATURE = (ORIGINAL_DECLARATION + b"\n    rec: &MessageIngressRecord,\n"
                      b") -> EnterpriseAuditExportRecord {\n")
RETAINED_SIGNATURE = (RETAINED_DECLARATION + b"rec: &MessageIngressRecord)"
                      b" -> EnterpriseAuditExportRecord {\n")
REGION_END = (b"\n#[derive(Debug, Clone, Copy, PartialEq, Eq)]\n"
              b"pub(crate) enum AuditExportFormat {")
ORIGINAL_IMPORTS = b"""use crate::{
    load_ingress_records, normalized_agent_protocol, normalized_compliance_profile,
    normalized_optional_field, normalized_provenance_label, normalized_provider_request_id,
    reputation_gap_bps_from_best, reputation_signal_from_delta, reputation_surface,
    trim_boundary_audit_fillers, MessageIngressRecord,
};
"""
SELECTED_IMPORTS = b"""use crate::{
    load_ingress_records, normalized_agent_protocol, normalized_compliance_profile,
    normalized_optional_field, normalized_provenance_label, normalized_provider_request_id,
    trim_boundary_audit_fillers, MessageIngressRecord,
};
#[cfg(any(not(worker_decisions_hia), test))]
use crate::{reputation_gap_bps_from_best, reputation_signal_from_delta, reputation_surface};
"""

MARKDOWN_PARENT_BYTES = 26941
MARKDOWN_PARENT_SHA256 = "cf060e64a060c087d9822bba5e9ac58e265e07477bdef3bfc33a990a8a059429"
MARKDOWN_ORIGINAL_BYTES = 2352
MARKDOWN_ORIGINAL_SHA256 = "8dd270cc49f38f80aff474c0ba0af93cac8b2f1e5f92f77de3c98558741e39eb"
MARKDOWN_ESCAPE_BYTES = 164
MARKDOWN_ESCAPE_SHA256 = "f23d3682848c8275885ac57732529d958a1a8b4af0f590ac5f672e4cc3b964e7"
MARKDOWN_RENDERER_BYTES = 2186
MARKDOWN_RENDERER_SHA256 = "e6ec7ecd2aab6ffd26473be291c3cb37cb646da2047456be796293783ec4b33a"
MARKDOWN_SELECTED_BYTES = 11343
MARKDOWN_SELECTED_SHA256 = "cfb6ac6be322ffbd807cd017ac7401148e9e89fba1f6bc271f3502f0838e9919"
MARKDOWN_ESCAPE_DECLARATION = b"pub(crate) fn markdown_escape("
MARKDOWN_REGION_START = CFG + MARKDOWN_ESCAPE_DECLARATION
MARKDOWN_REGION_END = b"pub(crate) fn handle_export_audit("
MARKDOWN_DECLARATION = b"pub(crate) fn render_enterprise_audit_markdown("
MARKDOWN_SELECTED_DECLARATION = b"#[cfg(worker_decisions_hia)]\n" + MARKDOWN_DECLARATION
MARKDOWN_RETAINED_DECLARATION = b"pub(crate) fn render_enterprise_audit_markdown_original("
MARKDOWN_ORIGINAL_SIGNATURE = (MARKDOWN_DECLARATION
                               + b"exports: &[EnterpriseAuditExportRecord]) -> String {\n")
MARKDOWN_RETAINED_SIGNATURE = (MARKDOWN_RETAINED_DECLARATION
                               + b"\n    exports: &[EnterpriseAuditExportRecord],\n"
                                 b") -> String {\n")

SELECTION_PARENT_BYTES = 35932
SELECTION_PARENT_SHA256 = "1959962b00a68ad12ff5e40c022c6cfb8e9cc2bda8278cc11b0b29cc759b79ec"
SELECTION_ORIGINAL_BYTES = 1584
SELECTION_ORIGINAL_SHA256 = "19fe2cd67dd0ca678d5aec927249f40eb4d507124ac4e9779f2ae61c03b4ebde"
SELECTION_FILTER_BYTES = 288
SELECTION_FILTER_SHA256 = "63200753f15a339a726313747b48da2677d060be9d90f38f9c99b639dddc3958"
SELECTION_SELECTED_BYTES = 12482
SELECTION_SELECTED_SHA256 = "5af02620bbaf605ad8f28b7fd75ccc2e48bc1fddafbac4eb3af88cd6cce83fb1"
SELECTION_REGION_START = b"pub(crate) fn handle_export_audit("
SELECTION_REGION_END = b"pub(crate) fn handle_query_audit("
SELECTION_RETAINED_DECLARATION = CFG + b"fn collect_audit_exports_original("
SELECTION_RETAINED_SIGNATURE = (SELECTION_RETAINED_DECLARATION
                                + b"\n    records: Vec<MessageIngressRecord>,\n"
                                  b") -> Vec<EnterpriseAuditExportRecord> {\n")
SELECTION_RETAINED_END = b"    exports\n}\n"
SELECTION_CALL = b"    let exports = collect_audit_exports(records)?;\n\n"


DISPLAY_ACTIVE_BYTES = 57890
DISPLAY_ACTIVE_SHA256 = "906f3dfa5508861680739f62cd79825150c622037c0216461d7606064f49c6a3"
DISPLAY_PARENT_BYTES = 46830
DISPLAY_PARENT_SHA256 = "d2c368c98b4d7ce4bf942bc1ab13272d6a86d4bbf7536e789f16140bf47c6c15"
DISPLAY_ORIGINAL_SELECTED_BYTES = 2473
DISPLAY_ORIGINAL_SELECTED_SHA256 = "e8cd37291f832cac241bbb68a0b67bbb54e5d5870d1d99ebbde838b4cd64e9ed"
DISPLAY_SELECTED_BYTES = 3007
DISPLAY_SELECTED_SHA256 = "992465b35d54b240905fca24effdb14e0a5053c998642fb95f25e5f516d67653"
DISPLAY_SCHEMA_BYTES = 452
DISPLAY_SCHEMA_SHA256 = "bf613b023287bf510d5ed2c83da9e1447a44877938c1f99e767857a75e8aa024"
DISPLAY_SCHEMA_CFG_BYTES = 45
DISPLAY_SCHEMA_CFG_SHA256 = "bfc94cbab7a651e0dab82727e0d01a66c56db561cc1eeb577435e43e4ccd3e63"
DISPLAY_TESTS_BYTES = 10481
DISPLAY_TESTS_SHA256 = "044acd6a37bee5381077d1f214a787d5608960397b726cde917293d89ae28687"
DISPLAY_SELECTED_DECLARATION = (
    b"#[cfg(worker_decisions_hia)]\nfn to_enterprise_audit_export_selected(")
DISPLAY_SELECTED_SIGNATURE = (DISPLAY_SELECTED_DECLARATION
                              + b"rec: &MessageIngressRecord) -> EnterpriseAuditExportRecord {\n")
DISPLAY_REGION_END = (b"#[cfg(all(test, worker_decisions_hia))]\nthread_local! {\n"
                      b"    static AUDIT_REPUTATION_NATIVE_CALLS:")
DISPLAY_SHARED_SUFFIX = b"    let agent_protocol = is_v2\n"
DISPLAY_SCHEMA_DECLARATION = b"pub(crate) fn normalized_schema_version("
DISPLAY_SCHEMA_REGION_START = CFG + DISPLAY_SCHEMA_DECLARATION
DISPLAY_TESTS_START = (b"\n#[cfg(all(test, worker_decisions_hia))]\n"
                       b"mod native_audit_display_tests {\n")


INDEX_ACTIVE_BYTES = 71752
INDEX_ACTIVE_SHA256 = "b8e172c40bd31098d6fc7f744531a4cb4342f0d55bfe0aff04675a651b2b6e93"
INDEX_PARENT_BYTES = 57890
INDEX_PARENT_SHA256 = "906f3dfa5508861680739f62cd79825150c622037c0216461d7606064f49c6a3"
INDEX_HANDLER_BYTES = 1350
INDEX_HANDLER_SHA256 = "ed1802cd1588ad667b41d414f652f78b4318d09d477d19e398b33105e34343e0"
INDEX_ORIGINAL_HANDLER_BYTES = 1348
INDEX_ORIGINAL_HANDLER_SHA256 = "da491f3d9860bab5af82458e6562d54f96dc3aef2b56683fc4e210a45f24d7b5"
INDEX_HELPER_BYTES = 3384
INDEX_HELPER_SHA256 = "f8367c3586fcfcbd7e9d04c77e3795b8851ca1235df841af1899c1da3565ad15"
INDEX_PHASE_BYTES = 190
INDEX_PHASE_SHA256 = "3e86e78b540b4609beeffc49a5dff0ef1a4cb4de8ebf0a254b02051f3d95a8bf"
INDEX_BUILDER_BYTES = 2714
INDEX_BUILDER_SHA256 = "cb42f0973e119189ee102cb0551e4592f5ceb0b076d015aec7089d39ff876241"
INDEX_GATE_BYTES = 45
INDEX_GATE_SHA256 = "bfc94cbab7a651e0dab82727e0d01a66c56db561cc1eeb577435e43e4ccd3e63"
INDEX_TESTS_BYTES = 10386
INDEX_TESTS_SHA256 = "3d34b6c03b64ebf4ef954bf13c75ee243e27af78ae2ea04c2d5bf7d808bab544"
INDEX_HANDLER_START = b"pub(crate) fn handle_export_audit("
INDEX_HELPER_START = b"struct PreparedAuditExportIndex {\n"
INDEX_HELPER_END = b"fn collect_audit_exports("
INDEX_PHASE_DECLARATION = b"pub(crate) fn audit_status_phase("
INDEX_BUILDER_DECLARATION = b"pub(crate) fn build_audit_export_index("
INDEX_TESTS_START = (b"\n#[cfg(all(test, worker_decisions_hia))]\n"
                     b"mod native_audit_index_tests {\n")
INDEX_HANDLER_REPLACEMENTS = (
    (b"    let index = prepare_export_audit_index(&exports)?;\n",
     b"    let index = build_audit_export_index(&exports);\n"),
    (b"        let _ = query_audit_export_by_task_id(&exports, index.for_query(), first.task_id);\n",
     b"        let _ = query_audit_export_by_task_id(&exports, &index, first.task_id);\n"),
    (b"    fs::write(&index_file, index.serialize_pretty()?)?;\n",
     b"    fs::write(&index_file, serde_json::to_string_pretty(&index)?)?;\n"),
)


JSONL_ACTIVE_BYTES = 92075
JSONL_ACTIVE_SHA256 = 'ca9dafd7fc357e2cab8e4e49a6080d55bf47c7846eed293b0807f1920d2bf1b8'
JSONL_PARENT_BYTES = 71752
JSONL_PARENT_SHA256 = 'b8e172c40bd31098d6fc7f744531a4cb4342f0d55bfe0aff04675a651b2b6e93'
JSONL_HELPER_START = b'#[cfg(worker_decisions_hia)]\nfn serialize_enterprise_audit_jsonl_selected('
JSONL_HELPER_END = b'pub(crate) fn handle_export_audit('
JSONL_HELPER_BYTES = 1640
JSONL_HELPER_SHA256 = '7e1b0487cb81361f9221e447368ec5d5095d32cde26909af8ab6eda8e5f399de'
JSONL_TESTS_START = b'\n#[cfg(all(test, worker_decisions_hia))]\nmod native_audit_jsonl_consumer_tests {\n'
JSONL_TESTS_BYTES = 18509
JSONL_TESTS_SHA256 = '7b6cf0c6456a4f353459cdf9ac2940d6750c945e02f44150d334fec02cb4534c'
JSONL_SELECTED_SEAM = b'                #[cfg(worker_decisions_hia)]\n                let line = serialize_enterprise_audit_jsonl_selected(export)?;\n                #[cfg(not(worker_decisions_hia))]\n                let line = serde_json::to_string(export)?;\n                file.write_all(line.as_bytes())?;\n                file.write_all(b"\\n")?;\n'
JSONL_ORIGINAL_SEAM = b'                let line = serde_json::to_string(export)?;\n                file.write_all(line.as_bytes())?;\n                file.write_all(b"\\n")?;\n'
JSONL_SEAM_BYTES = 323
JSONL_SEAM_SHA256 = 'ad956cd1e0043bf7747b3594b110c0db39089f64582c186d73f89d59f93ea240'
JSONL_LIB_ACTIVE_BYTES = 5231
JSONL_LIB_ACTIVE_SHA256 = '588df983914d7ea1cf263d26ccfe9a8fcaccecaa318fca2bcb0823b7859fdf2d'
JSONL_LIB_PARENT_BYTES = 5180
JSONL_LIB_PARENT_SHA256 = '733c9e5207ff5a9ea5092483214d064c2637dacaf71be60a832a895c7922b177'
JSONL_LIB_ADDITION = b'#[cfg(worker_decisions_hia)]\npub mod audit_jsonl;\n\n'

JSONL_LIB = "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs"
JSONL_HISTORICAL_FILES = (
    (INDEX_ACTIVE_BYTES, INDEX_ACTIVE_SHA256),
    (DISPLAY_ACTIVE_BYTES, DISPLAY_ACTIVE_SHA256),
    (DISPLAY_PARENT_BYTES, DISPLAY_PARENT_SHA256),
    (SELECTION_PARENT_BYTES, SELECTION_PARENT_SHA256),
    (MARKDOWN_PARENT_BYTES, MARKDOWN_PARENT_SHA256),
    (ORIGINAL_BYTES, ORIGINAL_SHA256),
)


PROVENANCE_ACTIVE_BYTES = 106753
PROVENANCE_ACTIVE_SHA256 = "b285a476bcf2f7d8b39edb8d7db5ddbf9210ffd26e3d018853c56a1f04377ad5"
PROVENANCE_PARENT_BYTES = 92075
PROVENANCE_PARENT_SHA256 = "ca9dafd7fc357e2cab8e4e49a6080d55bf47c7846eed293b0807f1920d2bf1b8"
PROVENANCE_SELECTED_IMPORTS = b"use crate::{\n    load_ingress_records, normalized_optional_field, normalized_provenance_label,\n    trim_boundary_audit_fillers, MessageIngressRecord,\n};\n#[cfg(any(not(worker_decisions_hia), test))]\nuse crate::{\n    normalized_agent_protocol, normalized_compliance_profile, normalized_provider_request_id,\n    reputation_gap_bps_from_best, reputation_signal_from_delta, reputation_surface,\n};\n"
PROVENANCE_ORIGINAL_IMPORTS_BYTES = 385
PROVENANCE_ORIGINAL_IMPORTS_SHA256 = "354ff3ca06cb03f5c7f1ba5aec272765a415951835d5f2d226478e075292ec13"
PROVENANCE_SELECTED_IMPORTS_BYTES = 392
PROVENANCE_SELECTED_IMPORTS_SHA256 = "bc8d7a88bd94285fd3fbfa11884086a62d5065340561c86a1007bdb2d91813ee"
PROVENANCE_SELECTED_DECLARATION = b"fn to_enterprise_audit_export_selected("
PROVENANCE_SELECTED_CFG = b"#[cfg(worker_decisions_hia)]\n"
PROVENANCE_SELECTED_BYTES = 3622
PROVENANCE_SELECTED_SHA256 = "64ab6cd13ea2f76b2bba07f4fe148a2af17e70564012051d6398bb5aea6fff19"
PROVENANCE_ORIGINAL_SELECTED = b"fn to_enterprise_audit_export_selected(rec: &MessageIngressRecord) -> EnterpriseAuditExportRecord {\n    use trnm_worker_task_state_boundary::audit_display::{project, DisplayField};\n\n    let provenance = rec.llm_provenance.as_ref();\n    let schema_version = project(\n        DisplayField::SchemaVersion,\n        rec.provenance_schema_version.as_deref(),\n    )\n    .expect(\"selected native Worker audit schema projection refused its typed request\");\n    let is_v2 = schema_version.as_deref() == Some(\"llm.v2\");\n\n    let provider = project(\n        DisplayField::Provider,\n        provenance.and_then(|p| p.provider.as_deref()),\n    )\n    .expect(\"selected native Worker audit provider projection refused its typed request\");\n    let model = project(\n        DisplayField::Model,\n        provenance.and_then(|p| p.model.as_deref()),\n    )\n    .expect(\"selected native Worker audit model projection refused its typed request\");\n    let adapter = project(\n        DisplayField::Adapter,\n        provenance.and_then(|p| p.adapter.as_deref()),\n    )\n    .expect(\"selected native Worker audit adapter projection refused its typed request\");\n    let agent_protocol = is_v2\n        .then(|| normalized_agent_protocol(provenance.and_then(|p| p.agent_protocol.as_deref())))\n        .flatten();\n    let compliance_profile = is_v2\n        .then(|| {\n            normalized_compliance_profile(provenance.and_then(|p| p.compliance_profile.as_deref()))\n        })\n        .flatten();\n\n    let provenance_fingerprint = build_provenance_fingerprint(\n        schema_version.as_deref(),\n        provider.as_deref(),\n        model.as_deref(),\n        adapter.as_deref(),\n        agent_protocol.as_deref(),\n        compliance_profile.as_deref(),\n    );\n\n    #[cfg(test)]\n    AUDIT_REPUTATION_NATIVE_CALLS.with(|calls| calls.set(calls.get() + 1));\n    let reputation =\n        trnm_worker_task_state_boundary::audit_reputation::project(rec.reputation_delta)\n            .expect(\"selected native Worker audit projection refused its typed request\");\n\n    EnterpriseAuditExportRecord {\n        request_id: rec.request_id.clone(),\n        task_id: rec.task_id,\n        status: rec.status.clone(),\n        provider_request_id: normalized_provider_request_id(rec.provider_request_id.as_deref()),\n        provenance_schema_version: schema_version,\n        provenance_fingerprint,\n        provider,\n        model,\n        adapter,\n        agent_protocol,\n        compliance_profile,\n        reputation_label: reputation.as_ref().map(|value| value.label().to_string()),\n        reputation_delta: reputation.map(|value| value.delta),\n        reputation_tier: reputation.map(|value| value.tier),\n        reputation_weight_bps: reputation.map(|value| value.weight_bps),\n        reputation_score_bps: reputation.map(|value| value.score_bps),\n        reputation_rank_ordinal: reputation.map(|value| value.rank_ordinal),\n        reputation_gap_bps_from_best: reputation.map(|value| value.gap_bps_from_best),\n    }\n}\n"
PROVENANCE_ORIGINAL_SELECTED_BYTES = 2977
PROVENANCE_ORIGINAL_SELECTED_SHA256 = "a8087a78029a31b6919045c4ec50dad9105c74c849e92114d1c02497e85d5b3e"
PROVENANCE_TESTS_START = b"\n#[cfg(all(test, worker_decisions_hia))]\nmod native_audit_provenance_tests {\n"
PROVENANCE_TESTS_BYTES = 14026
PROVENANCE_TESTS_SHA256 = "09fc3b3f71a4aeada35e9460e561f74b7ebbf9f949d3db376fa3ef1b07dda553"
PROVENANCE_LIB_ACTIVE_BYTES = 5287
PROVENANCE_LIB_ACTIVE_SHA256 = "dc1e5a8bd808eba3587989b7a4f52aa5906bc90dafd4c201255e4278972bcaa3"
PROVENANCE_LIB_PARENT_BYTES = 5231
PROVENANCE_LIB_PARENT_SHA256 = "588df983914d7ea1cf263d26ccfe9a8fcaccecaa318fca2bcb0823b7859fdf2d"
PROVENANCE_LIB_ADDITION = b"#[cfg(worker_decisions_hia)]\npub mod audit_provenance;\n\n"
PROVENANCE_BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_provenance.rs"
PROVENANCE_BOUNDARY_BYTES = 5834
PROVENANCE_BOUNDARY_SHA256 = "0a6833998e2523c6eb73c2bf511d7f91b933f9bfc226622bc10c61c7f996ee70"
PROVENANCE_NATIVE = "hia/src/worker_agent/audit_provenance.hepta"
PROVENANCE_NATIVE_BYTES = 263511
PROVENANCE_NATIVE_SHA256 = "07bd99a4eea8f6f3f15342341d26d550d9b395f7f985e05550887f6b6b25785b"
PROVENANCE_HISTORICAL_FILES = (
    (JSONL_ACTIVE_BYTES, JSONL_ACTIVE_SHA256),
    *JSONL_HISTORICAL_FILES,
)


QUERY_ACTIVE_BYTES = 120491
QUERY_ACTIVE_SHA256 = "70a4623bd2be4c6b80f92d6da84a902addc544a4625ed34eda5ff84fdb7dfb99"
QUERY_PARENT_BYTES = 106753
QUERY_PARENT_SHA256 = "b285a476bcf2f7d8b39edb8d7db5ddbf9210ffd26e3d018853c56a1f04377ad5"
QUERY_BRIDGE_START = b"// This helper belongs only to the handler's immediately preceding original\n// QueryAuditRecord::from construction. Its three decorators have fixed values;\n// the generic Rust structs and their Serialize behavior remain available.\n"
QUERY_BRIDGE_DECLARATION = b"fn serialize_constructed_query_audit_output("
QUERY_HANDLER_DECLARATION = b"pub(crate) fn handle_query_audit("
QUERY_TESTS_START = b"\n#[cfg(all(test, worker_decisions_hia))]\nmod native_audit_query_output_tests {\n"
QUERY_ORIGINAL_EXPRESSION = b"println!(\"{}\", serde_json::to_string_pretty(&out)?);"
QUERY_SELECTED_EXPRESSION = b"println!(\"{}\", serialize_constructed_query_audit_output(&out)?);"
QUERY_LIB_ADDITION = b"#[cfg(worker_decisions_hia)]\npub mod audit_query;\n\n"
QUERY_LIB_ACTIVE_BYTES = 5338
QUERY_LIB_ACTIVE_SHA256 = "3e6f3a027bc915d0e9127bb0f93393e862f80459e6b46adfbcecfc53a9cbeabe"
QUERY_LIB_PARENT_BYTES = 5287
QUERY_LIB_PARENT_SHA256 = "dc1e5a8bd808eba3587989b7a4f52aa5906bc90dafd4c201255e4278972bcaa3"
QUERY_BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query.rs"
QUERY_BOUNDARY_BYTES = 14948
QUERY_BOUNDARY_SHA256 = "0b036958ca33489dc33cfa23fd7b15e5a7a7bfec86984c1db83bfc2596816339"
QUERY_BRIDGE_BYTES = 2635
QUERY_BRIDGE_SHA256 = "7aaa05c385354d3e933fc7858e327f9135c2fc023ea9b2ac638a0b5d8f50a6c7"
QUERY_HANDLER_BYTES = 2539
QUERY_HANDLER_SHA256 = "8686a45fb40a4fc146eebce86847f36157c1c677d0450537773c1107982f0810"
QUERY_ORIGINAL_HANDLER_BYTES = 2527
QUERY_ORIGINAL_HANDLER_SHA256 = "972b413507659d65a7550b56438b997865be35dba2569badfec8d7c7a6bce869"
QUERY_TESTS_BYTES = 11091
QUERY_TESTS_SHA256 = "783e9d75bea92a756f5bf7c4352870265d11207d603f466ed77677ff01402cad"
QUERY_HISTORICAL_FILES = ((PROVENANCE_ACTIVE_BYTES, PROVENANCE_ACTIVE_SHA256),
                          *PROVENANCE_HISTORICAL_FILES)
QUERY_NATIVE_SOURCES = (
    ("hia/src/worker_agent/audit_query_layout.hepta", 14847, "2729b4e683385661a07955a8d9e69ddbb64d3230109071200a691de5c34cafae"),
    ("hia/src/worker_agent/audit_query_layout_measure.hepta", 350, "7e45342806f89bf42aa011a92e2f698c0995b36bf8c08349159e556a4c3fc0af"),
    ("hia/src/worker_agent/audit_query_row.hepta", 3640, "ac0110a7711133cf3275cf31a04793f330b7bb9fbe401d10771925bedaa059ac"),
    ("hia/src/worker_agent/audit_query_row_measure.hepta", 2424, "f20c187214f620c4bb3d6eb2efefb61218666f2dc6bbd9fe68b71b641aa821c1"),
)


INDEX_VALIDATION_ACTIVE_BYTES = 132606
INDEX_VALIDATION_ACTIVE_SHA256 = "3367fd51f7bd2e1ee9e401e38ec09bd06d3e0e76976b70b7435ece143d03b4c6"
INDEX_VALIDATION_PARENT_BYTES = 120491
INDEX_VALIDATION_PARENT_SHA256 = "70a4623bd2be4c6b80f92d6da84a902addc544a4625ed34eda5ff84fdb7dfb99"
INDEX_VALIDATION_REGION_START = b"pub(crate) fn validate_audit_export_index("
INDEX_VALIDATION_REGION_END = b"pub(crate) fn build_provenance_fingerprint("
INDEX_VALIDATION_SELECTED_DECLARATION = b"fn validate_audit_export_index_selected("
INDEX_VALIDATION_RETAINED_DECLARATION = b"fn validate_audit_export_index_original("
INDEX_VALIDATION_REGION_BYTES = 2818
INDEX_VALIDATION_REGION_SHA256 = "1e5c1a0394fc2ee5cab27bd204106b913be5b903ceb44e79f1a937c9cd2428f2"
INDEX_VALIDATION_ORIGINAL_REGION_BYTES = 1443
INDEX_VALIDATION_ORIGINAL_REGION_SHA256 = "ba08cfd0cd8fc23e33cd6e1bad8dd179fb4d2c40ff5ba625a686f15f5c1da7c6"
INDEX_VALIDATION_RETAINED_BYTES = 1440
INDEX_VALIDATION_RETAINED_SHA256 = "f371de0339ddb9fe0e3f62acc64aa98b9b5874706ffb89a6a5567c411709c6cd"
INDEX_VALIDATION_ORIGINAL_BYTES = 1442
INDEX_VALIDATION_ORIGINAL_SHA256 = "87f4c67ba745d9a13509ecd42982da1a43aaf05c65a07af878f5e6aefb54a8c3"
INDEX_VALIDATION_TESTS_START = b"\n#[cfg(all(test, worker_decisions_hia))]\nmod native_audit_index_validation_tests {\n"
INDEX_VALIDATION_TESTS_BYTES = 10740
INDEX_VALIDATION_TESTS_SHA256 = "8629e691c23cf064b0d2a76a209175ad87f22c3697e8491a0b4d1148f28df489"
INDEX_VALIDATION_LIB_ADDITION = b"#[cfg(worker_decisions_hia)]\npub mod audit_index_validation;\n\n"
INDEX_VALIDATION_LIB_ACTIVE_BYTES = 5400
INDEX_VALIDATION_LIB_ACTIVE_SHA256 = "2d91d6082775732ca5a11f40ad41b941c766117d12994c6d97d0fb4c6307642c"
INDEX_VALIDATION_LIB_PARENT_BYTES = 5338
INDEX_VALIDATION_LIB_PARENT_SHA256 = "3e6f3a027bc915d0e9127bb0f93393e862f80459e6b46adfbcecfc53a9cbeabe"
INDEX_VALIDATION_BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_index_validation.rs"
INDEX_VALIDATION_BOUNDARY_BYTES = 9418
INDEX_VALIDATION_BOUNDARY_SHA256 = "363f871659d6be61494789b265f2493b1ddb766a73fb0947b0c470b8ee05ac88"
INDEX_VALIDATION_NATIVE = "hia/src/worker_agent/audit_index_validation.hepta"
INDEX_VALIDATION_NATIVE_BYTES = 30017
INDEX_VALIDATION_NATIVE_SHA256 = "572a7a94afd3d0bb2680d49ac6ebdac3a5c76feb77478e12add5a9259d2dc192"
INDEX_VALIDATION_HISTORICAL_FILES = ((QUERY_ACTIVE_BYTES, QUERY_ACTIVE_SHA256),
                                   *QUERY_HISTORICAL_FILES)



LOOKUP_ACTIVE_BYTES = 142392
LOOKUP_ACTIVE_SHA256 = "ed7fedd0a942e743d8a2a37d2bc6b9caa4324c68f7d641fcc8d630763c64ddb9"
LOOKUP_PARENT_BYTES = 132606
LOOKUP_PARENT_SHA256 = "3367fd51f7bd2e1ee9e401e38ec09bd06d3e0e76976b70b7435ece143d03b4c6"
LOOKUP_ORIGINAL_DECLARATION = b"pub(crate) fn normalize_provenance_fingerprint_lookup("
LOOKUP_REGION_START = b"#[cfg(not(worker_decisions_hia))]\n" + LOOKUP_ORIGINAL_DECLARATION
LOOKUP_SELECTED_DECLARATION = b"#[cfg(worker_decisions_hia)]\n" + LOOKUP_ORIGINAL_DECLARATION
LOOKUP_REGION_END = b"pub(crate) fn query_audit_export_by_provenance_fingerprint<'a>("
LOOKUP_RETAINED_DECLARATION = b"fn normalize_provenance_fingerprint_lookup_original("
LOOKUP_REGION_BYTES = 1979
LOOKUP_REGION_SHA256 = "0ef510332f9757ea05218fe37753f7c48263004431d1a07cf74d8c21c206a7e8"
LOOKUP_ORIGINAL_REGION_BYTES = 1473
LOOKUP_ORIGINAL_REGION_SHA256 = "3690bd087f3241048fb2e76bea5ddedc88af0d7a603f80a8d201232da2752543"
LOOKUP_RETAINED_BYTES = 1470
LOOKUP_RETAINED_SHA256 = "09859159a9d65516dc2e1a8cfbaacf923b23baefec42dd00acf1b18a28d11a14"
LOOKUP_ORIGINAL_BYTES = 1472
LOOKUP_ORIGINAL_SHA256 = "e6a0e61a6f38c7c12fd8ad48a4cd475c45d1cea2f0601be8d1cefe236334f049"
LOOKUP_TESTS_START = b"\n#[cfg(all(test, worker_decisions_hia))]\nmod native_audit_lookup_tests {\n"
LOOKUP_TESTS_BYTES = 9287
LOOKUP_TESTS_SHA256 = "13ee47d43592c42a36d5b5fa7fca25aa1de4643c9e6d7ea6e0d6db4b28bb00e9"
LOOKUP_LIB_ADDITION = b"#[cfg(worker_decisions_hia)]\npub mod audit_lookup;\n\n"
LOOKUP_LIB_ACTIVE_BYTES = 5452
LOOKUP_LIB_ACTIVE_SHA256 = "d4fb4d6014a57115aa6535f65a8158b97a91de2a685fe3015c395d7e5f2955b2"
LOOKUP_LIB_PARENT_BYTES = 5400
LOOKUP_LIB_PARENT_SHA256 = "2d91d6082775732ca5a11f40ad41b941c766117d12994c6d97d0fb4c6307642c"
LOOKUP_BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_lookup.rs"
LOOKUP_BOUNDARY_BYTES = 5688
LOOKUP_BOUNDARY_SHA256 = "7a82fcfe730b119fd81ab9b47c165dfcac85aaf3c12e373e30d17b9659637af5"
LOOKUP_NATIVE = "hia/src/worker_agent/audit_lookup.hepta"
LOOKUP_NATIVE_BYTES = 7740
LOOKUP_NATIVE_SHA256 = "1e03702d0b2e03f1014acb7c6c1851fa8e53f8e44348f7114986489988a3c5db"
LOOKUP_HISTORICAL_FILES = ((INDEX_VALIDATION_ACTIVE_BYTES, INDEX_VALIDATION_ACTIVE_SHA256),
                         *INDEX_VALIDATION_HISTORICAL_FILES)
LOOKUP_SELECTED_IMPORTS = b"use crate::{load_ingress_records, MessageIngressRecord};\n#[cfg(any(not(worker_decisions_hia), test))]\nuse crate::{\n    normalized_agent_protocol, normalized_compliance_profile, normalized_optional_field,\n    normalized_provenance_label, normalized_provider_request_id, reputation_gap_bps_from_best,\n    reputation_signal_from_delta, reputation_surface, trim_boundary_audit_fillers,\n};\n\n"
LOOKUP_ORIGINAL_IMPORTS = b"use crate::{\n    load_ingress_records, normalized_optional_field, normalized_provenance_label,\n    trim_boundary_audit_fillers, MessageIngressRecord,\n};\n#[cfg(any(not(worker_decisions_hia), test))]\nuse crate::{\n    normalized_agent_protocol, normalized_compliance_profile, normalized_provider_request_id,\n    reputation_gap_bps_from_best, reputation_signal_from_delta, reputation_surface,\n};\n\n"
LOOKUP_IMPORTS_BYTES = 386
LOOKUP_IMPORTS_SHA256 = "62460ecac84b7e3969a87f58dbf10f39fb77ac8901362afb9d8d3b70bd0e8c0b"
LOOKUP_ORIGINAL_IMPORTS_BYTES = 393
LOOKUP_ORIGINAL_IMPORTS_SHA256 = "66b3d809d1915e92d938ae94cf2ad92a959c91ae50ca5a6deabec10283abfda0"
LOOKUP_GENERIC_QUERY_BYTES = 539
LOOKUP_GENERIC_QUERY_SHA256 = "09ab304007cc0b85afc6609758eec43fa7a5c7c5323a2f274634f91948592f46"


QUERY_OFFSETS_ACTIVE_BYTES = 154511
QUERY_OFFSETS_ACTIVE_SHA256 = "8be5f923075a53d5efaf1f3b28f890fdf471b23341d632f839c7355cc7d225ce"
QUERY_OFFSETS_PARENT_BYTES = 142392
QUERY_OFFSETS_PARENT_SHA256 = "ed7fedd0a942e743d8a2a37d2bc6b9caa4324c68f7d641fcc8d630763c64ddb9"
QUERY_OFFSETS_TASK_DECLARATION = b"pub(crate) fn query_audit_export_by_task_id<'a>("
QUERY_OFFSETS_TASK_RETAINED = b"fn query_audit_export_by_task_id_original<'a>("
QUERY_OFFSETS_TASK_BYTES = 951
QUERY_OFFSETS_TASK_SHA256 = "02d07bb29442748c416969ccb7392ffabec5042373b78b5235120e8691246482"
QUERY_OFFSETS_TASK_RETAINED_BYTES = 368
QUERY_OFFSETS_TASK_RETAINED_SHA256 = "50a7ea662e3ca7ae9eea12c58b402d5e8a8739ded02274fc18cfc582aea50b87"
QUERY_OFFSETS_TASK_ORIGINAL_BYTES = 370
QUERY_OFFSETS_TASK_ORIGINAL_SHA256 = "34d3daf2ffc2dd71f789daf034123a0440f4e40d11281e83864327f718f6cd42"
QUERY_OFFSETS_FINGERPRINT_DECLARATION = b"pub(crate) fn query_audit_export_by_provenance_fingerprint<'a>("
QUERY_OFFSETS_FINGERPRINT_RETAINED = b"fn query_audit_export_by_provenance_fingerprint_original<'a>("
QUERY_OFFSETS_HELPER_DECLARATION = b"fn selected_audit_query_offset_rows<'a>("
QUERY_OFFSETS_FINGERPRINT_BYTES = 1840
QUERY_OFFSETS_FINGERPRINT_SHA256 = "59669b6964a943e3dc44892389b825152c762e8a7803d8847600656bd6c20bfc"
QUERY_OFFSETS_FINGERPRINT_RETAINED_BYTES = 537
QUERY_OFFSETS_FINGERPRINT_RETAINED_SHA256 = "4b9f113b60974f771c2887b45f6b935dae6ec084ef1648b1ed4615a4dd461797"
QUERY_OFFSETS_FINGERPRINT_ORIGINAL_BYTES = 539
QUERY_OFFSETS_FINGERPRINT_ORIGINAL_SHA256 = "09ab304007cc0b85afc6609758eec43fa7a5c7c5323a2f274634f91948592f46"
QUERY_OFFSETS_TESTS_START = b"\n#[cfg(all(test, worker_decisions_hia))]\nmod native_audit_query_offsets_tests {\n"
QUERY_OFFSETS_TESTS_BYTES = 10237
QUERY_OFFSETS_TESTS_SHA256 = "5ac98d1e4114dfadbe1c191901c83184cdafbeb388b3fa9029a875df04db9c2a"
QUERY_OFFSETS_LIB_ADDITION = b"#[cfg(worker_decisions_hia)]\npub mod audit_query_offsets;\n\n"
QUERY_OFFSETS_LIB_ACTIVE_BYTES = 5511
QUERY_OFFSETS_LIB_ACTIVE_SHA256 = "730265833972cd8e2596ef1266337dde91e3354e1321d3ab650a2e1761568957"
QUERY_OFFSETS_LIB_PARENT_BYTES = 5452
QUERY_OFFSETS_LIB_PARENT_SHA256 = "d4fb4d6014a57115aa6535f65a8158b97a91de2a685fe3015c395d7e5f2955b2"
QUERY_OFFSETS_BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query_offsets.rs"
QUERY_OFFSETS_BOUNDARY_BYTES = 7830
QUERY_OFFSETS_BOUNDARY_SHA256 = "48e28a8cd3d9a0e1489bbb4761a99e02d6daa49c2a66b3a42938228abdba51f9"
QUERY_OFFSETS_NATIVE = "hia/src/worker_agent/audit_query_offsets.hepta"
QUERY_OFFSETS_NATIVE_BYTES = 6949
QUERY_OFFSETS_NATIVE_SHA256 = "4a196683e7ff9f1df160ef3a930a0f0fbf64514b1b983cd10818c00791705c47"
QUERY_OFFSETS_HISTORICAL_FILES = ((LOOKUP_ACTIVE_BYTES, LOOKUP_ACTIVE_SHA256),
                                *LOOKUP_HISTORICAL_FILES)

def require(value, message):
    if not value:
        raise ValueError(message)


def exact(raw, length, identity):
    return len(raw) == length and sha256(raw).hexdigest() == identity


def converter_block(raw, declaration=ORIGINAL_DECLARATION):
    require(raw.count(declaration) == 1, "Original audit converter is ambiguous")
    start = raw.index(declaration)
    end = raw.find(b"\n}\n", start)
    require(end >= start, "Original audit converter is incomplete")
    return raw[start:end + 3]


def selected_region(raw):
    require(raw.count(ORIGINAL_DECLARATION) == raw.count(REGION_END) == 1,
            "Selected audit region boundary differs")
    start = raw.index(ORIGINAL_DECLARATION)
    end = raw.index(REGION_END)
    require(end > start and exact(raw[start:end], SELECTED_BYTES, SELECTED_SHA256),
            "Selected audit region bytes differ")
    return start, end


def markdown_selected_region(raw):
    require(raw.count(MARKDOWN_REGION_START) == raw.count(MARKDOWN_REGION_END) == 1,
            "Selected audit Markdown region boundary differs")
    start = raw.index(MARKDOWN_REGION_START)
    end = raw.index(MARKDOWN_REGION_END)
    require(end > start and exact(raw[start:end], MARKDOWN_SELECTED_BYTES,
                                 MARKDOWN_SELECTED_SHA256),
            "Selected audit Markdown region bytes differ")
    return start, end


def selection_selected_region(raw):
    require(raw.count(SELECTION_REGION_START) == raw.count(SELECTION_REGION_END) == 1,
            "Selected audit selection region boundary differs")
    start, end = raw.index(SELECTION_REGION_START), raw.index(SELECTION_REGION_END)
    require(end > start and exact(raw[start:end], SELECTION_SELECTED_BYTES,
                                 SELECTION_SELECTED_SHA256),
            "Selected audit selection region bytes differ")
    return start, end


def display_selected_region(raw):
    require(raw.count(DISPLAY_SELECTED_DECLARATION) == raw.count(DISPLAY_REGION_END) == 1,
            "Selected audit display region boundary differs")
    start, end = raw.index(DISPLAY_SELECTED_DECLARATION), raw.index(DISPLAY_REGION_END)
    require(end > start and exact(raw[start:end], DISPLAY_SELECTED_BYTES,
                                 DISPLAY_SELECTED_SHA256),
            "Selected audit display region bytes differ")
    return start, end


def display_schema_region(raw):
    require(raw.count(DISPLAY_SCHEMA_DECLARATION)
            == raw.count(DISPLAY_SCHEMA_REGION_START)
            == raw.count(ORIGINAL_DECLARATION) == 1,
            "Selected audit display schema boundary differs")
    start, end = raw.index(DISPLAY_SCHEMA_REGION_START), raw.index(ORIGINAL_DECLARATION)
    require(end > start
            and exact(raw[start:start + len(CFG)], DISPLAY_SCHEMA_CFG_BYTES,
                      DISPLAY_SCHEMA_CFG_SHA256)
            and exact(raw[start + len(CFG):end], DISPLAY_SCHEMA_BYTES, DISPLAY_SCHEMA_SHA256),
            "Retained original audit schema helper changed")
    return start, end


def display_tests_region(raw):
    require(raw.count(DISPLAY_TESTS_START) == 1,
            "Selected audit display tests boundary differs")
    start = raw.index(DISPLAY_TESTS_START)
    require(exact(raw[start:], DISPLAY_TESTS_BYTES, DISPLAY_TESTS_SHA256),
            "Selected audit display tests bytes differ")
    return start, len(raw)


def index_handler_region(raw):
    require(raw.count(INDEX_HANDLER_START) == raw.count(INDEX_HELPER_START) == 1,
            "Selected audit index handler boundary differs")
    start, end = raw.index(INDEX_HANDLER_START), raw.index(INDEX_HELPER_START)
    require(end > start and exact(raw[start:end], INDEX_HANDLER_BYTES, INDEX_HANDLER_SHA256),
            "Selected audit index handler bytes differ")
    return start, end


def index_helper_region(raw):
    require(raw.count(INDEX_HELPER_START) == raw.count(INDEX_HELPER_END) == 1,
            "Selected audit index helper boundary differs")
    start, end = raw.index(INDEX_HELPER_START), raw.index(INDEX_HELPER_END)
    require(end > start and exact(raw[start:end], INDEX_HELPER_BYTES, INDEX_HELPER_SHA256),
            "Selected audit index helper bytes differ")
    return start, end


def index_retained_region(raw, declaration, length, identity):
    start_marker = CFG + declaration
    require(raw.count(declaration) == raw.count(start_marker) == 1
            and raw.count(CFG + start_marker) == 0,
            "Selected audit index retained helper boundary differs")
    start = raw.index(start_marker)
    body = converter_block(raw, declaration) + b"\n"
    end = start + len(CFG) + len(body)
    require(exact(raw[start:start + len(CFG)], INDEX_GATE_BYTES, INDEX_GATE_SHA256)
            and exact(body, length, identity)
            and raw[start + len(CFG):end] == body,
            "Retained original audit index helper changed")
    return start, end


def index_tests_region(raw):
    require(raw.count(INDEX_TESTS_START) == 1,
            "Selected audit index tests boundary differs")
    start = raw.index(INDEX_TESTS_START)
    require(exact(raw[start:], INDEX_TESTS_BYTES, INDEX_TESTS_SHA256),
            "Selected audit index tests bytes differ")
    return start, len(raw)


def jsonl_helper_region(raw):
    require(raw.count(JSONL_HELPER_START) == raw.count(JSONL_HELPER_END) == 1,
            "Selected audit JSONL helper boundary differs")
    start, end = raw.index(JSONL_HELPER_START), raw.index(JSONL_HELPER_END)
    require(start < end and exact(raw[start:end], JSONL_HELPER_BYTES, JSONL_HELPER_SHA256),
            "Selected audit JSONL helper bytes differ")
    return start, end


def jsonl_seam_region(raw):
    require(raw.count(JSONL_SELECTED_SEAM) == 1,
            "Selected audit JSONL per-row seam differs")
    start = raw.index(JSONL_SELECTED_SEAM)
    end = start + len(JSONL_SELECTED_SEAM)
    require(exact(raw[start:end], JSONL_SEAM_BYTES, JSONL_SEAM_SHA256),
            "Selected audit JSONL per-row seam bytes differ")
    return start, end


def jsonl_tests_region(raw):
    require(raw.count(JSONL_TESTS_START) == 1,
            "Selected audit JSONL tests boundary differs")
    start = raw.index(JSONL_TESTS_START)
    require(exact(raw[start:], JSONL_TESTS_BYTES, JSONL_TESTS_SHA256),
            "Selected audit JSONL tests bytes differ")
    return start, len(raw)




def query_offsets_task_region(raw):
    require(raw.count(QUERY_OFFSETS_TASK_DECLARATION)
            == raw.count(QUERY_OFFSETS_TASK_RETAINED)
            == raw.count(CFG + QUERY_OFFSETS_TASK_RETAINED) == 1,
            "Selected audit query offsets task boundary differs")
    start = raw.index(QUERY_OFFSETS_TASK_DECLARATION)
    retained = converter_block(raw, QUERY_OFFSETS_TASK_RETAINED)
    end = raw.index(QUERY_OFFSETS_TASK_RETAINED) + len(retained)
    require(start < end and exact(raw[start:end], QUERY_OFFSETS_TASK_BYTES,
                                 QUERY_OFFSETS_TASK_SHA256),
            "Selected audit query offsets task bytes differ")
    return start, end


def query_offsets_fingerprint_region(raw):
    require(raw.count(QUERY_OFFSETS_FINGERPRINT_DECLARATION)
            == raw.count(QUERY_OFFSETS_FINGERPRINT_RETAINED)
            == raw.count(CFG + QUERY_OFFSETS_FINGERPRINT_RETAINED)
            == raw.count(QUERY_OFFSETS_HELPER_DECLARATION)
            == raw.count(b"#[cfg(worker_decisions_hia)]\n"
                         + QUERY_OFFSETS_HELPER_DECLARATION) == 1,
            "Selected audit query offsets fingerprint boundary differs")
    start = raw.index(QUERY_OFFSETS_FINGERPRINT_DECLARATION)
    helper = converter_block(raw, QUERY_OFFSETS_HELPER_DECLARATION)
    end = raw.index(QUERY_OFFSETS_HELPER_DECLARATION) + len(helper)
    require(start < end and exact(raw[start:end], QUERY_OFFSETS_FINGERPRINT_BYTES,
                                 QUERY_OFFSETS_FINGERPRINT_SHA256),
            "Selected audit query offsets fingerprint bytes differ")
    return start, end


def query_offsets_tests_region(raw):
    require(raw.count(QUERY_OFFSETS_TESTS_START) == 1,
            "Selected audit query offsets tests boundary differs")
    start = raw.index(QUERY_OFFSETS_TESTS_START)
    require(exact(raw[start:], QUERY_OFFSETS_TESTS_BYTES, QUERY_OFFSETS_TESTS_SHA256),
            "Selected audit query offsets tests bytes differ")
    return start, len(raw)


def recover_query_offsets_parent(raw):
    # A live source must prove active thirteen. Historical byte strings are
    # only intermediate pure inverse inputs or explicitly isolated fixtures.
    task_start, task_end = query_offsets_task_region(raw)
    fingerprint_start, fingerprint_end = query_offsets_fingerprint_region(raw)
    tests_start, tests_end = query_offsets_tests_region(raw)
    lookup_start, lookup_end = lookup_selected_region(raw)
    handler_start, handler_end = query_handler_region(raw)
    require(task_start < task_end <= lookup_start < lookup_end == fingerprint_start
            < fingerprint_end <= handler_start < handler_end <= tests_start < tests_end,
            "Selected audit query offsets region order differs")
    task_retained = converter_block(raw[task_start:task_end], QUERY_OFFSETS_TASK_RETAINED)
    fingerprint_retained = converter_block(
        raw[fingerprint_start:fingerprint_end], QUERY_OFFSETS_FINGERPRINT_RETAINED)
    require(exact(task_retained, QUERY_OFFSETS_TASK_RETAINED_BYTES,
                  QUERY_OFFSETS_TASK_RETAINED_SHA256),
            "Retained original audit task query changed")
    require(exact(fingerprint_retained, QUERY_OFFSETS_FINGERPRINT_RETAINED_BYTES,
                  QUERY_OFFSETS_FINGERPRINT_RETAINED_SHA256),
            "Retained original audit fingerprint query changed")
    task_original = task_retained.replace(QUERY_OFFSETS_TASK_RETAINED,
                                          QUERY_OFFSETS_TASK_DECLARATION, 1)
    fingerprint_original = fingerprint_retained.replace(QUERY_OFFSETS_FINGERPRINT_RETAINED,
                                                        QUERY_OFFSETS_FINGERPRINT_DECLARATION, 1)
    require(exact(task_original, QUERY_OFFSETS_TASK_ORIGINAL_BYTES,
                  QUERY_OFFSETS_TASK_ORIGINAL_SHA256),
            "Original audit task query identity differs")
    require(exact(fingerprint_original, QUERY_OFFSETS_FINGERPRINT_ORIGINAL_BYTES,
                  QUERY_OFFSETS_FINGERPRINT_ORIGINAL_SHA256),
            "Original audit fingerprint query identity differs")
    parent = (raw[:task_start] + task_original + raw[task_end:fingerprint_start]
              + fingerprint_original + raw[fingerprint_end:tests_start])
    require(exact(parent, QUERY_OFFSETS_PARENT_BYTES, QUERY_OFFSETS_PARENT_SHA256),
            "Retained twelfth-selected audit parent changed")
    require(exact(raw, QUERY_OFFSETS_ACTIVE_BYTES, QUERY_OFFSETS_ACTIVE_SHA256),
            "Selected audit query offsets module changed")
    return parent


def recover_query_offsets_lib_parent(raw):
    require(exact(raw, QUERY_OFFSETS_LIB_ACTIVE_BYTES, QUERY_OFFSETS_LIB_ACTIVE_SHA256),
            "Selected audit query offsets lib identity differs")
    require(raw.count(QUERY_OFFSETS_LIB_ADDITION) == 1,
            "Selected audit query offsets module declaration differs")
    parent = raw.replace(QUERY_OFFSETS_LIB_ADDITION, b"", 1)
    require(exact(parent, QUERY_OFFSETS_LIB_PARENT_BYTES, QUERY_OFFSETS_LIB_PARENT_SHA256),
            "Retained twelfth lib changed")
    return parent


def read_query_offsets_source(root, relative, length, identity, label):
    path = Path(root) / relative
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Selected audit query offsets " + label + " source is missing or aliased")
    raw = path.read_bytes()
    require(exact(raw, length, identity),
            "Selected audit query offsets " + label + " source identity differs")
    return raw


def lookup_imports_region(raw):
    require(raw.count(LOOKUP_SELECTED_IMPORTS) == 1
            and raw.count(LOOKUP_ORIGINAL_IMPORTS) == 0,
            "Selected audit lookup imports differ")
    start = raw.index(LOOKUP_SELECTED_IMPORTS)
    end = start + len(LOOKUP_SELECTED_IMPORTS)
    require(exact(raw[start:end], LOOKUP_IMPORTS_BYTES, LOOKUP_IMPORTS_SHA256),
            "Selected audit lookup imports bytes differ")
    return start, end


def lookup_selected_region(raw):
    require(raw.count(LOOKUP_REGION_START)
            == raw.count(LOOKUP_SELECTED_DECLARATION)
            == raw.count(LOOKUP_REGION_END)
            == raw.count(LOOKUP_RETAINED_DECLARATION) == 1
            and raw.count(LOOKUP_ORIGINAL_DECLARATION) == 2,
            "Selected audit lookup region boundary differs")
    start, end = raw.index(LOOKUP_REGION_START), raw.index(LOOKUP_REGION_END)
    require(start < end and exact(raw[start:end], LOOKUP_REGION_BYTES, LOOKUP_REGION_SHA256),
            "Selected audit lookup region bytes differ")
    return start, end


def lookup_tests_region(raw):
    require(raw.count(LOOKUP_TESTS_START) == 1,
            "Selected audit lookup tests boundary differs")
    start = raw.index(LOOKUP_TESTS_START)
    require(exact(raw[start:], LOOKUP_TESTS_BYTES, LOOKUP_TESTS_SHA256),
            "Selected audit lookup tests bytes differ")
    return start, len(raw)


def recover_lookup_parent(raw):
    # Every current file must first prove active twelve. Exact older complete
    # byte strings remain pure inverse inputs only, never current-file binds.
    imports_start, imports_end = lookup_imports_region(raw)
    start, end = lookup_selected_region(raw)
    tests_start, tests_end = lookup_tests_region(raw)
    handler_start, handler_end = query_handler_region(raw)
    generic = converter_block(raw, LOOKUP_REGION_END)
    require(exact(generic, LOOKUP_GENERIC_QUERY_BYTES, LOOKUP_GENERIC_QUERY_SHA256),
            "Original audit lookup generic query helper changed")
    require(imports_start < imports_end <= start < end <= handler_start < handler_end
            <= tests_start < tests_end,
            "Selected audit lookup region order differs")
    region = raw[start:end]
    require(region.count(CFG + LOOKUP_RETAINED_DECLARATION) == 1,
            "Retained original audit lookup cfg changed")
    retained = converter_block(region, LOOKUP_RETAINED_DECLARATION)
    require(exact(retained, LOOKUP_RETAINED_BYTES, LOOKUP_RETAINED_SHA256),
            "Retained original audit lookup function changed")
    original = retained.replace(LOOKUP_RETAINED_DECLARATION, LOOKUP_ORIGINAL_DECLARATION, 1)
    require(exact(original, LOOKUP_ORIGINAL_BYTES, LOOKUP_ORIGINAL_SHA256),
            "Original audit lookup identity differs")
    original_region = original + b"\n"
    require(exact(original_region, LOOKUP_ORIGINAL_REGION_BYTES, LOOKUP_ORIGINAL_REGION_SHA256),
            "Original audit lookup region identity differs")
    parent = (raw[:imports_start] + LOOKUP_ORIGINAL_IMPORTS + raw[imports_end:start]
              + original_region + raw[end:tests_start])
    require(exact(parent, LOOKUP_PARENT_BYTES, LOOKUP_PARENT_SHA256),
            "Retained eleventh-selected audit parent changed")
    require(exact(raw, LOOKUP_ACTIVE_BYTES, LOOKUP_ACTIVE_SHA256),
            "Selected audit lookup module changed")
    return parent


def recover_lookup_lib_parent(raw):
    require(exact(raw, LOOKUP_LIB_ACTIVE_BYTES, LOOKUP_LIB_ACTIVE_SHA256),
            "Selected audit lookup lib identity differs")
    require(raw.count(LOOKUP_LIB_ADDITION) == 1,
            "Selected audit lookup module declaration differs")
    parent = raw.replace(LOOKUP_LIB_ADDITION, b"", 1)
    require(exact(parent, LOOKUP_LIB_PARENT_BYTES, LOOKUP_LIB_PARENT_SHA256),
            "Retained eleventh lib changed")
    return parent


def read_lookup_source(root, relative, length, identity, label):
    path = Path(root) / relative
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Selected audit lookup " + label + " source is missing or aliased")
    raw = path.read_bytes()
    require(exact(raw, length, identity),
            "Selected audit lookup " + label + " source identity differs")
    return raw


def index_validation_selected_region(raw):
    require(raw.count(INDEX_VALIDATION_REGION_START)
            == raw.count(INDEX_VALIDATION_REGION_END)
            == raw.count(INDEX_VALIDATION_SELECTED_DECLARATION)
            == raw.count(INDEX_VALIDATION_RETAINED_DECLARATION) == 1,
            "Selected audit index validation region boundary differs")
    start, end = raw.index(INDEX_VALIDATION_REGION_START), raw.index(INDEX_VALIDATION_REGION_END)
    require(start < end and exact(raw[start:end], INDEX_VALIDATION_REGION_BYTES,
                                 INDEX_VALIDATION_REGION_SHA256),
            "Selected audit index validation region bytes differ")
    return start, end


def index_validation_tests_region(raw):
    require(raw.count(INDEX_VALIDATION_TESTS_START) == 1,
            "Selected audit index validation tests boundary differs")
    start = raw.index(INDEX_VALIDATION_TESTS_START)
    require(exact(raw[start:], INDEX_VALIDATION_TESTS_BYTES, INDEX_VALIDATION_TESTS_SHA256),
            "Selected audit index validation tests bytes differ")
    return start, len(raw)


def recover_index_validation_parent(raw):
    # This layer accepts only actual active eleven. Complete historical parents
    # remain pure inverse inputs; no current file reader binds them as eleven.
    start, end = index_validation_selected_region(raw)
    tests_start, tests_end = index_validation_tests_region(raw)
    handler_start, handler_end = query_handler_region(raw)
    require(start < end <= handler_start < handler_end <= tests_start < tests_end,
            "Selected audit index validation region order differs")
    region = raw[start:end]
    require(region.count(CFG + INDEX_VALIDATION_RETAINED_DECLARATION) == 1,
            "Retained original audit index validator cfg changed")
    retained = converter_block(region, INDEX_VALIDATION_RETAINED_DECLARATION)
    require(exact(retained, INDEX_VALIDATION_RETAINED_BYTES, INDEX_VALIDATION_RETAINED_SHA256),
            "Retained original audit index validator changed")
    original = retained.replace(INDEX_VALIDATION_RETAINED_DECLARATION,
                                INDEX_VALIDATION_REGION_START, 1)
    require(exact(original, INDEX_VALIDATION_ORIGINAL_BYTES, INDEX_VALIDATION_ORIGINAL_SHA256),
            "Original audit index validator identity differs")
    original_region = original + b"\n"
    require(exact(original_region, INDEX_VALIDATION_ORIGINAL_REGION_BYTES,
                  INDEX_VALIDATION_ORIGINAL_REGION_SHA256),
            "Original audit index validation region identity differs")
    parent = raw[:start] + original_region + raw[end:tests_start]
    require(exact(parent, INDEX_VALIDATION_PARENT_BYTES, INDEX_VALIDATION_PARENT_SHA256),
            "Retained tenth-selected audit parent changed")
    require(exact(raw, INDEX_VALIDATION_ACTIVE_BYTES, INDEX_VALIDATION_ACTIVE_SHA256),
            "Selected audit index validation module changed")
    return parent


def recover_index_validation_lib_parent(raw):
    require(exact(raw, INDEX_VALIDATION_LIB_ACTIVE_BYTES, INDEX_VALIDATION_LIB_ACTIVE_SHA256),
            "Selected audit index validation lib identity differs")
    require(raw.count(INDEX_VALIDATION_LIB_ADDITION) == 1,
            "Selected audit index validation module declaration differs")
    parent = raw.replace(INDEX_VALIDATION_LIB_ADDITION, b"", 1)
    require(exact(parent, INDEX_VALIDATION_LIB_PARENT_BYTES, INDEX_VALIDATION_LIB_PARENT_SHA256),
            "Retained tenth lib changed")
    return parent


def read_index_validation_source(root, relative, length, identity, label):
    path = Path(root) / relative
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Selected audit index validation " + label + " source is missing or aliased")
    raw = path.read_bytes()
    require(exact(raw, length, identity),
            "Selected audit index validation " + label + " source identity differs")
    return raw



def query_bridge_region(raw):
    require(raw.count(QUERY_BRIDGE_START) == 1
            and raw.count(QUERY_BRIDGE_DECLARATION) == 1
            and raw.count(QUERY_HANDLER_DECLARATION) == 1,
            "Selected audit query bridge boundary differs")
    start = raw.index(QUERY_BRIDGE_START)
    end = raw.index(QUERY_HANDLER_DECLARATION)
    require(start < end and exact(raw[start:end], QUERY_BRIDGE_BYTES, QUERY_BRIDGE_SHA256),
            "Selected audit query bridge bytes differ")
    return start, end


def query_handler_region(raw):
    require(raw.count(QUERY_HANDLER_DECLARATION) == 1,
            "Selected audit query handler boundary differs")
    start = raw.index(QUERY_HANDLER_DECLARATION)
    block = converter_block(raw, QUERY_HANDLER_DECLARATION)
    end = start + len(block)
    require(raw[start:end] == block
            and exact(block, QUERY_HANDLER_BYTES, QUERY_HANDLER_SHA256),
            "Selected audit query handler bytes differ")
    return start, end


def query_tests_region(raw):
    require(raw.count(QUERY_TESTS_START) == 1,
            "Selected audit query tests boundary differs")
    start = raw.index(QUERY_TESTS_START)
    require(exact(raw[start:], QUERY_TESTS_BYTES, QUERY_TESTS_SHA256),
            "Selected audit query tests bytes differ")
    return start, len(raw)


def recover_query_parent(raw):
    # Only actual active ten enters this layer. Fixed older files are explicit
    # pure inverse inputs; they cannot qualify as a current file.
    bridge_start, bridge_end = query_bridge_region(raw)
    handler_start, handler_end = query_handler_region(raw)
    tests_start, tests_end = query_tests_region(raw)
    require(bridge_start < bridge_end == handler_start < handler_end
            <= tests_start < tests_end,
            "Selected audit query region order differs")
    handler = raw[handler_start:handler_end]
    require(handler.count(QUERY_SELECTED_EXPRESSION) == 1
            and handler.count(QUERY_ORIGINAL_EXPRESSION) == 0,
            "Selected audit query final expression differs")
    original = handler.replace(QUERY_SELECTED_EXPRESSION, QUERY_ORIGINAL_EXPRESSION, 1)
    require(exact(original, QUERY_ORIGINAL_HANDLER_BYTES, QUERY_ORIGINAL_HANDLER_SHA256),
            "Retained ninth query handler changed")
    parent = raw[:bridge_start] + original + raw[handler_end:tests_start]
    require(exact(parent, QUERY_PARENT_BYTES, QUERY_PARENT_SHA256),
            "Retained ninth-selected audit parent changed")
    require(exact(raw, QUERY_ACTIVE_BYTES, QUERY_ACTIVE_SHA256),
            "Selected audit query module changed")
    return parent


def recover_query_lib_parent(raw):
    require(exact(raw, QUERY_LIB_ACTIVE_BYTES, QUERY_LIB_ACTIVE_SHA256),
            "Selected audit query lib identity differs")
    require(raw.count(QUERY_LIB_ADDITION) == 1,
            "Selected audit query module declaration differs")
    parent = raw.replace(QUERY_LIB_ADDITION, b"", 1)
    require(exact(parent, QUERY_LIB_PARENT_BYTES, QUERY_LIB_PARENT_SHA256),
            "Retained ninth lib changed")
    return parent


def read_query_source(root, relative, length, identity, label):
    path = Path(root) / relative
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Selected audit query " + label + " source is missing or aliased")
    raw = path.read_bytes()
    require(exact(raw, length, identity),
            "Selected audit query " + label + " source identity differs")
    return raw


def provenance_imports_region(raw):
    require(raw.count(PROVENANCE_SELECTED_IMPORTS) == 1
            and raw.count(SELECTED_IMPORTS) == 0,
            "Selected audit provenance imports differ")
    start = raw.index(PROVENANCE_SELECTED_IMPORTS)
    end = start + len(PROVENANCE_SELECTED_IMPORTS)
    require(exact(raw[start:end], PROVENANCE_SELECTED_IMPORTS_BYTES,
                  PROVENANCE_SELECTED_IMPORTS_SHA256)
            and exact(SELECTED_IMPORTS, PROVENANCE_ORIGINAL_IMPORTS_BYTES,
                      PROVENANCE_ORIGINAL_IMPORTS_SHA256),
            "Selected audit provenance import bytes differ")
    return start, end


def provenance_selected_region(raw):
    marker = PROVENANCE_SELECTED_CFG + PROVENANCE_SELECTED_DECLARATION
    require(raw.count(marker) == raw.count(PROVENANCE_SELECTED_DECLARATION) == 1,
            "Selected audit provenance converter boundary differs")
    start = raw.index(marker) + len(PROVENANCE_SELECTED_CFG)
    block = converter_block(raw, PROVENANCE_SELECTED_DECLARATION)
    end = start + len(block)
    require(raw[start:end] == block
            and exact(block, PROVENANCE_SELECTED_BYTES, PROVENANCE_SELECTED_SHA256),
            "Selected audit provenance converter bytes differ")
    return start, end


def provenance_tests_region(raw):
    require(raw.count(PROVENANCE_TESTS_START) == 1,
            "Selected audit provenance tests boundary differs")
    start = raw.index(PROVENANCE_TESTS_START)
    require(exact(raw[start:], PROVENANCE_TESTS_BYTES, PROVENANCE_TESTS_SHA256),
            "Selected audit provenance tests bytes differ")
    return start, len(raw)


def recover_provenance_parent(raw):
    # This entry accepts only active nine. Exact older files remain pure inverse
    # inputs; a current file reader never presents them as a ninth consumer.
    imports_start, imports_end = provenance_imports_region(raw)
    selected_start, selected_end = provenance_selected_region(raw)
    tests_start, tests_end = provenance_tests_region(raw)
    require(imports_start < imports_end <= selected_start < selected_end
            <= tests_start < tests_end,
            "Selected audit provenance region order differs")
    require(exact(PROVENANCE_ORIGINAL_SELECTED, PROVENANCE_ORIGINAL_SELECTED_BYTES,
                  PROVENANCE_ORIGINAL_SELECTED_SHA256),
            "Retained eighth provenance converter constant changed")
    parent = raw[:tests_start]
    parent = (parent[:selected_start] + PROVENANCE_ORIGINAL_SELECTED
              + parent[selected_end:])
    parent = parent[:imports_start] + SELECTED_IMPORTS + parent[imports_end:]
    require(exact(parent, PROVENANCE_PARENT_BYTES, PROVENANCE_PARENT_SHA256),
            "Retained eighth-selected audit parent changed")
    require(exact(raw, PROVENANCE_ACTIVE_BYTES, PROVENANCE_ACTIVE_SHA256),
            "Selected audit provenance module changed")
    return parent


def recover_provenance_lib_parent(raw):
    require(exact(raw, PROVENANCE_LIB_ACTIVE_BYTES, PROVENANCE_LIB_ACTIVE_SHA256),
            "Selected audit provenance lib identity differs")
    require(raw.count(PROVENANCE_LIB_ADDITION) == 1,
            "Selected audit provenance module declaration differs")
    parent = raw.replace(PROVENANCE_LIB_ADDITION, b"", 1)
    require(exact(parent, PROVENANCE_LIB_PARENT_BYTES, PROVENANCE_LIB_PARENT_SHA256),
            "Retained eighth lib changed")
    return parent


def read_provenance_source(root, relative, length, identity, label):
    path = Path(root) / relative
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Selected audit provenance " + label + " source is missing or aliased")
    raw = path.read_bytes()
    require(exact(raw, length, identity),
            "Selected audit provenance " + label + " source identity differs")
    return raw


def recover_jsonl_parent(raw):
    # Only active eight is accepted here. Recovered whole parents are explicit
    # inputs to lower inverses and never qualify as an active-eighth file.
    helper_start, helper_end = jsonl_helper_region(raw)
    seam_start, seam_end = jsonl_seam_region(raw)
    tests_start, tests_end = jsonl_tests_region(raw)
    handler_end = helper_end + len(converter_block(raw, JSONL_HELPER_END))
    require(helper_start < helper_end <= seam_start < seam_end <= handler_end
            <= tests_start < tests_end,
            "Selected audit JSONL region order differs")
    parent = (raw[:helper_start] + raw[helper_end:seam_start] + JSONL_ORIGINAL_SEAM
              + raw[seam_end:tests_start])
    require(exact(parent, JSONL_PARENT_BYTES, JSONL_PARENT_SHA256),
            "Retained seventh-selected audit parent changed")
    require(exact(raw, JSONL_ACTIVE_BYTES, JSONL_ACTIVE_SHA256),
            "Selected audit JSONL module changed")
    return parent


def recover_jsonl_lib_parent(raw):
    require(exact(raw, JSONL_LIB_ACTIVE_BYTES, JSONL_LIB_ACTIVE_SHA256),
            "Selected audit JSONL lib identity differs")
    require(raw.count(JSONL_LIB_ADDITION) == 1,
            "Selected audit JSONL module declaration differs")
    parent = raw.replace(JSONL_LIB_ADDITION, b"", 1)
    require(exact(parent, JSONL_LIB_PARENT_BYTES, JSONL_LIB_PARENT_SHA256),
            "Retained seventh lib changed")
    return parent



def recover_index_parent(raw):
    # This entry accepts only active seven. Earlier complete fixed files are
    # historical inputs to recover_original_audit, never an active-seven bind.
    handler_start, handler_end = index_handler_region(raw)
    helper_start, helper_end = index_helper_region(raw)
    phase_start, phase_end = index_retained_region(
        raw, INDEX_PHASE_DECLARATION, INDEX_PHASE_BYTES, INDEX_PHASE_SHA256)
    builder_start, builder_end = index_retained_region(
        raw, INDEX_BUILDER_DECLARATION, INDEX_BUILDER_BYTES, INDEX_BUILDER_SHA256)
    tests_start, tests_end = index_tests_region(raw)
    require(phase_start < phase_end <= builder_start < builder_end <= handler_start
            < handler_end == helper_start < helper_end <= tests_start < tests_end,
            "Selected audit index region order differs")
    prior_handler = raw[handler_start:handler_end]
    for selected, original in INDEX_HANDLER_REPLACEMENTS:
        require(prior_handler.count(selected) == 1 and prior_handler.count(original) == 0,
                "Selected audit index caller differs")
        prior_handler = prior_handler.replace(selected, original, 1)
    require(exact(prior_handler, INDEX_ORIGINAL_HANDLER_BYTES, INDEX_ORIGINAL_HANDLER_SHA256),
            "Retained display-selected audit handler changed")
    replacements = (
        (tests_start, tests_end, b""),
        (helper_start, helper_end, b""),
        (handler_start, handler_end, prior_handler),
        (builder_start, builder_start + len(CFG), b""),
        (phase_start, phase_start + len(CFG), b""),
    )
    parent = raw
    for start, end, replacement in replacements:
        parent = parent[:start] + replacement + parent[end:]
    require(exact(parent, INDEX_PARENT_BYTES, INDEX_PARENT_SHA256),
            "Retained display-selected audit parent changed")
    require(exact(raw, INDEX_ACTIVE_BYTES, INDEX_ACTIVE_SHA256),
            "Selected audit index module changed")
    return parent



def recover_display_parent(raw):
    if exact(raw, DISPLAY_PARENT_BYTES, DISPLAY_PARENT_SHA256):
        return raw
    start, end = display_selected_region(raw)
    schema_start, schema_end = display_schema_region(raw)
    tests_start, tests_end = display_tests_region(raw)
    require(schema_start < schema_end <= start < end <= tests_start < tests_end,
            "Selected audit display region order differs")
    region = raw[start:end]
    retained = converter_block(raw, RETAINED_DECLARATION)
    require(retained.startswith(RETAINED_SIGNATURE),
            "Retained original audit signature changed")
    original = retained.replace(RETAINED_SIGNATURE, ORIGINAL_SIGNATURE, 1)
    require(exact(original, CONVERTER_BYTES, CONVERTER_SHA256),
            "Retained original audit converter changed")
    require(region.startswith(DISPLAY_SELECTED_SIGNATURE)
            and retained.count(DISPLAY_SHARED_SUFFIX) == region.count(DISPLAY_SHARED_SUFFIX) == 1,
            "Retained original audit display normalization differs")
    # Recover only the changed normalization prefix from the strictly retained
    # original converter. Preserve the selected converter's entire shared suffix,
    # including derived provenance and the existing native reputation consumer.
    prefix = retained[len(RETAINED_SIGNATURE):retained.index(DISPLAY_SHARED_SUFFIX)]
    prior_selected = (DISPLAY_SELECTED_SIGNATURE + prefix
                      + region[region.index(DISPLAY_SHARED_SUFFIX):])
    require(exact(prior_selected, DISPLAY_ORIGINAL_SELECTED_BYTES,
                  DISPLAY_ORIGINAL_SELECTED_SHA256),
            "Retained reputation-selected audit converter changed")
    parent = raw[:tests_start]
    parent = parent[:start] + prior_selected + parent[end:]
    parent = parent[:schema_start] + parent[schema_start + len(CFG):]
    require(exact(parent, DISPLAY_PARENT_BYTES, DISPLAY_PARENT_SHA256),
            "Retained selection-selected audit parent changed")
    require(exact(raw, DISPLAY_ACTIVE_BYTES, DISPLAY_ACTIVE_SHA256),
            "Selected audit display module changed")
    return parent


def recover_selection_parent(raw):
    if exact(raw, SELECTION_PARENT_BYTES, SELECTION_PARENT_SHA256):
        return raw
    # Keep the historical selection rejection diagnostic before undoing display.
    selection_selected_region(raw)
    raw = recover_display_parent(raw)
    start, end = selection_selected_region(raw)
    region = raw[start:end]
    retained = converter_block(region, SELECTION_RETAINED_DECLARATION)
    require(retained.startswith(SELECTION_RETAINED_SIGNATURE)
            and retained.endswith(SELECTION_RETAINED_END),
            "Retained original selection helper signature changed")
    original_filter = retained[len(SELECTION_RETAINED_SIGNATURE):-len(SELECTION_RETAINED_END)]
    require(exact(original_filter, SELECTION_FILTER_BYTES, SELECTION_FILTER_SHA256),
            "Retained original audit selection loop changed")
    handler = converter_block(region, SELECTION_REGION_START)
    require(handler.count(SELECTION_CALL) == 1, "Selected audit selection caller changed")
    original = handler.replace(SELECTION_CALL, original_filter, 1) + b"\n"
    require(exact(original, SELECTION_ORIGINAL_BYTES, SELECTION_ORIGINAL_SHA256),
            "Retained original audit export handler changed")
    parent = raw[:start] + original + raw[end:]
    require(exact(parent, SELECTION_PARENT_BYTES, SELECTION_PARENT_SHA256),
            "Retained Markdown-selected audit parent changed")
    return parent


def recover_markdown_parent(raw):
    if exact(raw, MARKDOWN_PARENT_BYTES, MARKDOWN_PARENT_SHA256):
        return raw
    # Preserve the existing strict Markdown diagnostic on a changed inner layer.
    # The selection layer has no authority to normalize or relax that region.
    markdown_selected_region(raw)
    raw = recover_selection_parent(raw)
    start, end = markdown_selected_region(raw)
    region = raw[start:end]
    escape = converter_block(region, MARKDOWN_ESCAPE_DECLARATION)
    require(exact(escape, MARKDOWN_ESCAPE_BYTES, MARKDOWN_ESCAPE_SHA256),
            "Retained original Markdown escape changed")
    retained = converter_block(region, MARKDOWN_RETAINED_DECLARATION)
    # Reverse only rustfmt's exact three-line spelling of the renamed function.
    # The renderer body, escape body and their original separator bytes stay exact.
    require(retained.startswith(MARKDOWN_RETAINED_SIGNATURE),
            "Retained original Markdown renderer signature changed")
    renderer = retained.replace(MARKDOWN_RETAINED_SIGNATURE, MARKDOWN_ORIGINAL_SIGNATURE, 1)
    require(exact(renderer, MARKDOWN_RENDERER_BYTES, MARKDOWN_RENDERER_SHA256),
            "Retained original Markdown renderer changed")
    original = escape + b"\n" + renderer + b"\n"
    require(exact(original, MARKDOWN_ORIGINAL_BYTES, MARKDOWN_ORIGINAL_SHA256),
            "Retained original Markdown region changed")
    parent = raw[:start] + original + raw[end:]
    require(exact(parent, MARKDOWN_PARENT_BYTES, MARKDOWN_PARENT_SHA256),
            "Retained reputation-selected audit parent changed")
    return parent


def recover_original_audit(raw):
    if not any(exact(raw, length, identity)
               for length, identity in PATH_FORMAT_HISTORICAL_FILES):
        raw = recover_path_format_parent(raw)
    if not any(exact(raw, length, identity)
               for length, identity in QUERY_OFFSETS_HISTORICAL_FILES):
        raw = recover_query_offsets_parent(raw)
    if not any(exact(raw, length, identity)
               for length, identity in LOOKUP_HISTORICAL_FILES):
        raw = recover_lookup_parent(raw)
    if not any(exact(raw, length, identity)
               for length, identity in INDEX_VALIDATION_HISTORICAL_FILES):
        raw = recover_index_validation_parent(raw)
    if not any(exact(raw, length, identity) for length, identity in QUERY_HISTORICAL_FILES):
        raw = recover_query_parent(raw)
    if not any(exact(raw, length, identity)
               for length, identity in PROVENANCE_HISTORICAL_FILES):
        raw = recover_provenance_parent(raw)
    # Complete historical byte strings are intermediate oracles only. Every
    # other byte string must first pass the strict active-eighth inverse.
    if not any(exact(raw, length, identity) for length, identity in JSONL_HISTORICAL_FILES):
        raw = recover_jsonl_parent(raw)
    # Historical files are accepted only at their complete fixed identities.
    # Every other input must first pass the active seventh inverse.
    historical = (
        (DISPLAY_ACTIVE_BYTES, DISPLAY_ACTIVE_SHA256),
        (DISPLAY_PARENT_BYTES, DISPLAY_PARENT_SHA256),
        (SELECTION_PARENT_BYTES, SELECTION_PARENT_SHA256),
        (MARKDOWN_PARENT_BYTES, MARKDOWN_PARENT_SHA256),
        (ORIGINAL_BYTES, ORIGINAL_SHA256),
    )
    if not any(exact(raw, length, identity) for length, identity in historical):
        raw = recover_index_parent(raw)
    if not exact(raw, ORIGINAL_BYTES, ORIGINAL_SHA256):
        raw = recover_markdown_parent(raw)
        start, end = selected_region(raw)
        retained = converter_block(raw[start:end], RETAINED_DECLARATION)
        # rustfmt folds the renamed private signature, while the original
        # public signature retains its three exact lines. Reverse only this
        # fixed spelling; never normalize whitespace in the retained body.
        require(retained.startswith(RETAINED_SIGNATURE),
                "Retained original audit signature changed")
        original = retained.replace(RETAINED_SIGNATURE, ORIGINAL_SIGNATURE, 1)
        require(exact(original, CONVERTER_BYTES, CONVERTER_SHA256),
                "Retained original audit converter changed")
        raw = raw[:start] + original + raw[end:]
        require(raw.count(SELECTED_IMPORTS) == 1 and raw.count(ORIGINAL_IMPORTS) == 0,
                "Selected audit import differs")
        raw = raw.replace(SELECTED_IMPORTS, ORIGINAL_IMPORTS, 1)
    require(exact(raw, ORIGINAL_BYTES, ORIGINAL_SHA256),
            "Retained original audit module changed")
    require(exact(converter_block(raw), CONVERTER_BYTES, CONVERTER_SHA256),
            "Original audit converter identity differs")
    return raw


def read_original_audit(path=None):
    path = ROOT / AUDIT if path is None else Path(path)
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Original audit source is missing or aliased")
    # A file presented by a current extractor must be active fourteen. Earlier
    # guards receive their exact readers only inside explicit parent suites.
    return recover_original_audit(recover_path_format_parent(path.read_bytes()))


def original_audit_binding(root=ROOT):
    path = Path(root) / AUDIT
    read_original_audit(path)
    active = path.read_bytes()
    path_format_parent = recover_path_format_parent(active)
    query_offsets_parent = recover_query_offsets_parent(path_format_parent)
    lookup_parent = recover_lookup_parent(query_offsets_parent)
    index_validation_parent = recover_index_validation_parent(lookup_parent)
    query_parent = recover_query_parent(index_validation_parent)
    provenance_parent = recover_provenance_parent(query_parent)
    jsonl_parent = recover_jsonl_parent(provenance_parent)
    lib_path = Path(root) / JSONL_LIB
    require(lib_path.is_file() and lib_path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (lib_path, *lib_path.parents)),
            "Selected audit query offsets lib source is missing or aliased")
    active_lib = lib_path.read_bytes()
    path_format_active_lib = active_lib
    shell_lib_projection = None
    if not exact(active_lib, PATH_FORMAT_LIB_ACTIVE_BYTES, PATH_FORMAT_LIB_ACTIVE_SHA256):
        from hia.tests import worker_shell_program_original as shell_reference
        reader_name = "hia/tests/worker_shell_program_original.py"
        require(Path(shell_reference.__file__).resolve() == Path(root) / reader_name,
                "Shell classifier lib reader belongs to another checkout")
        reader_raw = shell_reference.regular(Path(root) / reader_name)
        reader_pin = {"bytes": 2272, "sha256": "40165ffa7ba1237ee35a041031e52704f973683a9f4f2f787cffa1be09d93afd"}
        require(shell_reference.identity(reader_raw) == reader_pin,
                "Shell classifier lib reader identity differs")
        require(shell_reference.regular(lib_path) == active_lib,
                "Shell classifier lib source changed during recovery")
        path_format_active_lib = shell_reference.recover_source(root, JSONL_LIB, active_lib)
        require(exact(path_format_active_lib, PATH_FORMAT_LIB_ACTIVE_BYTES, PATH_FORMAT_LIB_ACTIVE_SHA256),
                "Shell classifier lib did not recover the exact path-format parent")
        shell_lib_projection = {
            "input": {"path": JSONL_LIB, **shell_reference.identity(active_lib)},
            "recovered_path_format_parent": shell_reference.identity(path_format_active_lib),
            "reader": {"path": reader_name, **reader_pin},
            "inverse": {"path": shell_reference.INVERSE_PATH, **shell_reference.INVERSE_IDENTITY},
            "projection_applied": True,
            "complete_source_inverse_verified": True,
        }
    query_offsets_active_lib = recover_path_format_lib_parent(path_format_active_lib)
    lookup_active_lib = recover_query_offsets_lib_parent(query_offsets_active_lib)
    index_validation_active_lib = recover_lookup_lib_parent(lookup_active_lib)
    query_active_lib = recover_index_validation_lib_parent(index_validation_active_lib)
    provenance_active_lib = recover_query_lib_parent(query_active_lib)
    jsonl_active_lib = recover_provenance_lib_parent(provenance_active_lib)
    recover_jsonl_lib_parent(jsonl_active_lib)
    read_path_format_source(root, PATH_FORMAT_BOUNDARY, PATH_FORMAT_BOUNDARY_BYTES,
                            PATH_FORMAT_BOUNDARY_SHA256, "boundary")
    read_path_format_source(root, PATH_FORMAT_NATIVE, PATH_FORMAT_NATIVE_BYTES,
                            PATH_FORMAT_NATIVE_SHA256, "native")
    read_query_offsets_source(root, QUERY_OFFSETS_BOUNDARY, QUERY_OFFSETS_BOUNDARY_BYTES,
                              QUERY_OFFSETS_BOUNDARY_SHA256, "boundary")
    read_query_offsets_source(root, QUERY_OFFSETS_NATIVE, QUERY_OFFSETS_NATIVE_BYTES,
                              QUERY_OFFSETS_NATIVE_SHA256, "native")
    read_lookup_source(root, LOOKUP_BOUNDARY, LOOKUP_BOUNDARY_BYTES,
                       LOOKUP_BOUNDARY_SHA256, "boundary")
    read_lookup_source(root, LOOKUP_NATIVE, LOOKUP_NATIVE_BYTES,
                       LOOKUP_NATIVE_SHA256, "native")
    read_index_validation_source(root, INDEX_VALIDATION_BOUNDARY, INDEX_VALIDATION_BOUNDARY_BYTES,
                                 INDEX_VALIDATION_BOUNDARY_SHA256, "boundary")
    read_index_validation_source(root, INDEX_VALIDATION_NATIVE, INDEX_VALIDATION_NATIVE_BYTES,
                                 INDEX_VALIDATION_NATIVE_SHA256, "native")
    read_provenance_source(root, PROVENANCE_BOUNDARY, PROVENANCE_BOUNDARY_BYTES,
                           PROVENANCE_BOUNDARY_SHA256, "boundary")
    read_provenance_source(root, PROVENANCE_NATIVE, PROVENANCE_NATIVE_BYTES,
                           PROVENANCE_NATIVE_SHA256, "native")
    read_query_source(root, QUERY_BOUNDARY, QUERY_BOUNDARY_BYTES,
                      QUERY_BOUNDARY_SHA256, "boundary")
    for relative, length, identity in QUERY_NATIVE_SOURCES:
        read_query_source(root, relative, length, identity, "native")
    index_parent = recover_index_parent(jsonl_parent)
    # JSONL helper/seam/tests belong to the exact verified eighth parent.
    # Provenance imports/converter/tests and lib bind the verified ninth parent.
    # Query helper/handler/tests bind the verified tenth parent.
    # Index validation region/tests and lib bind the exact verified eleventh parent.
    # Lookup imports/region/tests and its lib declaration bind the verified twelfth parent.
    # Query offsets task/fingerprint regions, tests and lib bind active thirteen.
    # Index handler/helper/tests
    # are verified in the exact recovered seventh parent. Selection and display
    # test extents are verified in the exact recovered sixth parent.
    markdown_selected_region(index_parent)
    selection_selected_region(index_parent)
    display_parent = recover_display_parent(index_parent)
    selected_region(display_parent)
    display_selected_region(index_parent)
    display_schema_region(index_parent)
    display_tests_region(index_parent)
    return {
        "retained_file_bytes": ORIGINAL_BYTES,
        "retained_file_sha256": ORIGINAL_SHA256,
        "original_converter_bytes": CONVERTER_BYTES,
        "original_converter_sha256": CONVERTER_SHA256,
        "active_file_bytes": len(active),
        "active_file_sha256": sha256(active).hexdigest(),
        "selected_region_bytes": SELECTED_BYTES,
        "selected_region_sha256": SELECTED_SHA256,
        "markdown_parent_file_bytes": MARKDOWN_PARENT_BYTES,
        "markdown_parent_file_sha256": MARKDOWN_PARENT_SHA256,
        "original_markdown_region_bytes": MARKDOWN_ORIGINAL_BYTES,
        "original_markdown_region_sha256": MARKDOWN_ORIGINAL_SHA256,
        "original_markdown_escape_bytes": MARKDOWN_ESCAPE_BYTES,
        "original_markdown_escape_sha256": MARKDOWN_ESCAPE_SHA256,
        "original_markdown_renderer_bytes": MARKDOWN_RENDERER_BYTES,
        "original_markdown_renderer_sha256": MARKDOWN_RENDERER_SHA256,
        "markdown_selected_region_bytes": MARKDOWN_SELECTED_BYTES,
        "markdown_selected_region_sha256": MARKDOWN_SELECTED_SHA256,
        "selection_parent_file_bytes": SELECTION_PARENT_BYTES,
        "selection_parent_file_sha256": SELECTION_PARENT_SHA256,
        "original_selection_region_bytes": SELECTION_ORIGINAL_BYTES,
        "original_selection_region_sha256": SELECTION_ORIGINAL_SHA256,
        "original_selection_filter_bytes": SELECTION_FILTER_BYTES,
        "original_selection_filter_sha256": SELECTION_FILTER_SHA256,
        "selection_selected_region_bytes": SELECTION_SELECTED_BYTES,
        "selection_selected_region_sha256": SELECTION_SELECTED_SHA256,
        "selected_region_source": "verified_display_parent",
        "display_parent_file_bytes": DISPLAY_PARENT_BYTES,
        "display_parent_file_sha256": DISPLAY_PARENT_SHA256,
        "display_original_selected_region_bytes": DISPLAY_ORIGINAL_SELECTED_BYTES,
        "display_original_selected_region_sha256": DISPLAY_ORIGINAL_SELECTED_SHA256,
        "display_selected_region_bytes": DISPLAY_SELECTED_BYTES,
        "display_selected_region_sha256": DISPLAY_SELECTED_SHA256,
        "display_original_schema_bytes": DISPLAY_SCHEMA_BYTES,
        "display_original_schema_sha256": DISPLAY_SCHEMA_SHA256,
        "display_schema_cfg_bytes": DISPLAY_SCHEMA_CFG_BYTES,
        "display_schema_cfg_sha256": DISPLAY_SCHEMA_CFG_SHA256,
        "display_selected_tests_bytes": DISPLAY_TESTS_BYTES,
        "display_selected_tests_sha256": DISPLAY_TESTS_SHA256,
        "index_projection_applied": True,
        "index_parent_file_bytes": INDEX_PARENT_BYTES,
        "index_parent_file_sha256": INDEX_PARENT_SHA256,
        "index_selected_handler_bytes": INDEX_HANDLER_BYTES,
        "index_selected_handler_sha256": INDEX_HANDLER_SHA256,
        "index_original_handler_bytes": INDEX_ORIGINAL_HANDLER_BYTES,
        "index_original_handler_sha256": INDEX_ORIGINAL_HANDLER_SHA256,
        "index_selected_helper_bytes": INDEX_HELPER_BYTES,
        "index_selected_helper_sha256": INDEX_HELPER_SHA256,
        "index_original_phase_bytes": INDEX_PHASE_BYTES,
        "index_original_phase_sha256": INDEX_PHASE_SHA256,
        "index_original_builder_bytes": INDEX_BUILDER_BYTES,
        "index_original_builder_sha256": INDEX_BUILDER_SHA256,
        "index_retained_cfg_bytes_each": INDEX_GATE_BYTES,
        "index_retained_cfg_sha256_each": INDEX_GATE_SHA256,
        "index_selected_tests_bytes": INDEX_TESTS_BYTES,
        "index_selected_tests_sha256": INDEX_TESTS_SHA256,
        "selection_selected_region_source": "verified_index_parent",
        "display_selected_tests_source": "verified_index_parent",
        "display_parent_source": "verified_index_parent",
        "jsonl_projection_applied": True,
        "jsonl_parent_file_bytes": JSONL_PARENT_BYTES,
        "jsonl_parent_file_sha256": JSONL_PARENT_SHA256,
        "jsonl_selected_helper_bytes": JSONL_HELPER_BYTES,
        "jsonl_selected_helper_sha256": JSONL_HELPER_SHA256,
        "jsonl_selected_seam_bytes": JSONL_SEAM_BYTES,
        "jsonl_selected_seam_sha256": JSONL_SEAM_SHA256,
        "jsonl_selected_tests_bytes": JSONL_TESTS_BYTES,
        "jsonl_selected_tests_sha256": JSONL_TESTS_SHA256,
        "jsonl_lib_file_bytes": len(jsonl_active_lib),
        "jsonl_lib_file_sha256": sha256(jsonl_active_lib).hexdigest(),
        "jsonl_parent_lib_bytes": JSONL_LIB_PARENT_BYTES,
        "jsonl_parent_lib_sha256": JSONL_LIB_PARENT_SHA256,
        "jsonl_module_declaration_bytes": len(JSONL_LIB_ADDITION),
        "jsonl_module_declaration_sha256": sha256(JSONL_LIB_ADDITION).hexdigest(),
        "jsonl_selected_helper_source": "verified_provenance_parent",
        "jsonl_selected_seam_source": "verified_provenance_parent",
        "jsonl_selected_tests_source": "verified_provenance_parent",
        "index_selected_handler_source": "verified_jsonl_parent",
        "index_selected_helper_source": "verified_jsonl_parent",
        "index_selected_tests_source": "verified_jsonl_parent",
        "provenance_projection_applied": True,
        "provenance_parent_file_bytes": len(provenance_parent),
        "provenance_parent_file_sha256": sha256(provenance_parent).hexdigest(),
        "provenance_selected_imports_bytes": PROVENANCE_SELECTED_IMPORTS_BYTES,
        "provenance_selected_imports_sha256": PROVENANCE_SELECTED_IMPORTS_SHA256,
        "provenance_selected_converter_bytes": PROVENANCE_SELECTED_BYTES,
        "provenance_selected_converter_sha256": PROVENANCE_SELECTED_SHA256,
        "provenance_original_converter_bytes": PROVENANCE_ORIGINAL_SELECTED_BYTES,
        "provenance_original_converter_sha256": PROVENANCE_ORIGINAL_SELECTED_SHA256,
        "provenance_selected_tests_bytes": PROVENANCE_TESTS_BYTES,
        "provenance_selected_tests_sha256": PROVENANCE_TESTS_SHA256,
        "provenance_selected_source": "verified_query_parent",
        "provenance_lib_file_bytes": len(provenance_active_lib),
        "provenance_lib_file_sha256": sha256(provenance_active_lib).hexdigest(),
        "provenance_parent_lib_bytes": len(jsonl_active_lib),
        "provenance_parent_lib_sha256": sha256(jsonl_active_lib).hexdigest(),
        "provenance_module_declaration_bytes": len(PROVENANCE_LIB_ADDITION),
        "provenance_module_declaration_sha256": sha256(PROVENANCE_LIB_ADDITION).hexdigest(),
        "provenance_boundary_file": PROVENANCE_BOUNDARY,
        "provenance_boundary_bytes": PROVENANCE_BOUNDARY_BYTES,
        "provenance_boundary_sha256": PROVENANCE_BOUNDARY_SHA256,
        "provenance_native_file": PROVENANCE_NATIVE,
        "provenance_native_bytes": PROVENANCE_NATIVE_BYTES,
        "provenance_native_sha256": PROVENANCE_NATIVE_SHA256,
        "query_projection_applied": True,
        "query_parent_file_bytes": len(query_parent),
        "query_parent_file_sha256": sha256(query_parent).hexdigest(),
        "query_selected_bridge_bytes": QUERY_BRIDGE_BYTES,
        "query_selected_bridge_sha256": QUERY_BRIDGE_SHA256,
        "query_selected_handler_bytes": QUERY_HANDLER_BYTES,
        "query_selected_handler_sha256": QUERY_HANDLER_SHA256,
        "query_original_handler_bytes": QUERY_ORIGINAL_HANDLER_BYTES,
        "query_original_handler_sha256": QUERY_ORIGINAL_HANDLER_SHA256,
        "query_selected_tests_bytes": QUERY_TESTS_BYTES,
        "query_selected_tests_sha256": QUERY_TESTS_SHA256,
        "query_selected_source": "verified_index_validation_parent",
        "query_lib_file_bytes": len(query_active_lib),
        "query_lib_file_sha256": sha256(query_active_lib).hexdigest(),
        "query_parent_lib_bytes": len(provenance_active_lib),
        "query_parent_lib_sha256": sha256(provenance_active_lib).hexdigest(),
        "query_module_declaration_bytes": len(QUERY_LIB_ADDITION),
        "query_module_declaration_sha256": sha256(QUERY_LIB_ADDITION).hexdigest(),
        "query_boundary_file": QUERY_BOUNDARY,
        "query_boundary_bytes": QUERY_BOUNDARY_BYTES,
        "query_boundary_sha256": QUERY_BOUNDARY_SHA256,
        "query_native_sources": [
            {"path": relative, "bytes": length, "sha256": identity}
            for relative, length, identity in QUERY_NATIVE_SOURCES
        ],
        "index_validation_projection_applied": True,
        "index_validation_parent_file_bytes": len(index_validation_parent),
        "index_validation_parent_file_sha256": sha256(index_validation_parent).hexdigest(),
        "index_validation_selected_region_bytes": INDEX_VALIDATION_REGION_BYTES,
        "index_validation_selected_region_sha256": INDEX_VALIDATION_REGION_SHA256,
        "index_validation_original_region_bytes": INDEX_VALIDATION_ORIGINAL_REGION_BYTES,
        "index_validation_original_region_sha256": INDEX_VALIDATION_ORIGINAL_REGION_SHA256,
        "index_validation_original_validator_bytes": INDEX_VALIDATION_ORIGINAL_BYTES,
        "index_validation_original_validator_sha256": INDEX_VALIDATION_ORIGINAL_SHA256,
        "index_validation_selected_tests_bytes": INDEX_VALIDATION_TESTS_BYTES,
        "index_validation_selected_tests_sha256": INDEX_VALIDATION_TESTS_SHA256,
        "index_validation_selected_source": "verified_lookup_parent",
        "index_validation_lib_file_bytes": len(index_validation_active_lib),
        "index_validation_lib_file_sha256": sha256(index_validation_active_lib).hexdigest(),
        "index_validation_parent_lib_bytes": len(query_active_lib),
        "index_validation_parent_lib_sha256": sha256(query_active_lib).hexdigest(),
        "index_validation_module_declaration_bytes": len(INDEX_VALIDATION_LIB_ADDITION),
        "index_validation_module_declaration_sha256": sha256(INDEX_VALIDATION_LIB_ADDITION).hexdigest(),
        "index_validation_boundary_file": INDEX_VALIDATION_BOUNDARY,
        "index_validation_boundary_bytes": INDEX_VALIDATION_BOUNDARY_BYTES,
        "index_validation_boundary_sha256": INDEX_VALIDATION_BOUNDARY_SHA256,
        "index_validation_native_file": INDEX_VALIDATION_NATIVE,
        "index_validation_native_bytes": INDEX_VALIDATION_NATIVE_BYTES,
        "index_validation_native_sha256": INDEX_VALIDATION_NATIVE_SHA256,
        "lookup_projection_applied": True,
        "lookup_parent_file_bytes": len(lookup_parent),
        "lookup_parent_file_sha256": sha256(lookup_parent).hexdigest(),
        "lookup_selected_imports_bytes": LOOKUP_IMPORTS_BYTES,
        "lookup_selected_imports_sha256": LOOKUP_IMPORTS_SHA256,
        "lookup_original_imports_bytes": LOOKUP_ORIGINAL_IMPORTS_BYTES,
        "lookup_original_imports_sha256": LOOKUP_ORIGINAL_IMPORTS_SHA256,
        "lookup_selected_region_bytes": LOOKUP_REGION_BYTES,
        "lookup_selected_region_sha256": LOOKUP_REGION_SHA256,
        "lookup_original_region_bytes": LOOKUP_ORIGINAL_REGION_BYTES,
        "lookup_original_region_sha256": LOOKUP_ORIGINAL_REGION_SHA256,
        "lookup_original_function_bytes": LOOKUP_ORIGINAL_BYTES,
        "lookup_original_function_sha256": LOOKUP_ORIGINAL_SHA256,
        "lookup_generic_query_bytes": LOOKUP_GENERIC_QUERY_BYTES,
        "lookup_generic_query_sha256": LOOKUP_GENERIC_QUERY_SHA256,
        "lookup_selected_tests_bytes": LOOKUP_TESTS_BYTES,
        "lookup_selected_tests_sha256": LOOKUP_TESTS_SHA256,
        "lookup_selected_source": "verified_query_offsets_parent",
        "lookup_lib_file_bytes": len(lookup_active_lib),
        "lookup_lib_file_sha256": sha256(lookup_active_lib).hexdigest(),
        "lookup_parent_lib_bytes": len(index_validation_active_lib),
        "lookup_parent_lib_sha256": sha256(index_validation_active_lib).hexdigest(),
        "lookup_module_declaration_bytes": len(LOOKUP_LIB_ADDITION),
        "lookup_module_declaration_sha256": sha256(LOOKUP_LIB_ADDITION).hexdigest(),
        "lookup_boundary_file": LOOKUP_BOUNDARY,
        "lookup_boundary_bytes": LOOKUP_BOUNDARY_BYTES,
        "lookup_boundary_sha256": LOOKUP_BOUNDARY_SHA256,
        "lookup_native_file": LOOKUP_NATIVE,
        "lookup_native_bytes": LOOKUP_NATIVE_BYTES,
        "lookup_native_sha256": LOOKUP_NATIVE_SHA256,
        "query_offsets_projection_applied": True,
        "query_offsets_parent_file_bytes": len(query_offsets_parent),
        "query_offsets_parent_file_sha256": sha256(query_offsets_parent).hexdigest(),
        "query_offsets_selected_task_bytes": QUERY_OFFSETS_TASK_BYTES,
        "query_offsets_selected_task_sha256": QUERY_OFFSETS_TASK_SHA256,
        "query_offsets_original_task_bytes": QUERY_OFFSETS_TASK_ORIGINAL_BYTES,
        "query_offsets_original_task_sha256": QUERY_OFFSETS_TASK_ORIGINAL_SHA256,
        "query_offsets_selected_fingerprint_bytes": QUERY_OFFSETS_FINGERPRINT_BYTES,
        "query_offsets_selected_fingerprint_sha256": QUERY_OFFSETS_FINGERPRINT_SHA256,
        "query_offsets_original_fingerprint_bytes": QUERY_OFFSETS_FINGERPRINT_ORIGINAL_BYTES,
        "query_offsets_original_fingerprint_sha256": QUERY_OFFSETS_FINGERPRINT_ORIGINAL_SHA256,
        "query_offsets_selected_tests_bytes": QUERY_OFFSETS_TESTS_BYTES,
        "query_offsets_selected_tests_sha256": QUERY_OFFSETS_TESTS_SHA256,
        "query_offsets_selected_source": "verified_path_format_parent",
        "query_offsets_lib_file_bytes": len(query_offsets_active_lib),
        "query_offsets_lib_file_sha256": sha256(query_offsets_active_lib).hexdigest(),
        "query_offsets_parent_lib_bytes": len(lookup_active_lib),
        "query_offsets_parent_lib_sha256": sha256(lookup_active_lib).hexdigest(),
        "query_offsets_module_declaration_bytes": len(QUERY_OFFSETS_LIB_ADDITION),
        "query_offsets_module_declaration_sha256": sha256(QUERY_OFFSETS_LIB_ADDITION).hexdigest(),
        "query_offsets_boundary_file": QUERY_OFFSETS_BOUNDARY,
        "query_offsets_boundary_bytes": QUERY_OFFSETS_BOUNDARY_BYTES,
        "query_offsets_boundary_sha256": QUERY_OFFSETS_BOUNDARY_SHA256,
        "query_offsets_native_file": QUERY_OFFSETS_NATIVE,
        "query_offsets_native_bytes": QUERY_OFFSETS_NATIVE_BYTES,
        "query_offsets_native_sha256": QUERY_OFFSETS_NATIVE_SHA256,
        "path_format_projection_applied": True,
        "path_format_parent_file_bytes": len(path_format_parent),
        "path_format_parent_file_sha256": sha256(path_format_parent).hexdigest(),
        "path_format_selected_region_bytes": PATH_FORMAT_REGION_BYTES,
        "path_format_selected_region_sha256": PATH_FORMAT_REGION_SHA256,
        "path_format_original_function_bytes": PATH_FORMAT_ORIGINAL_BYTES,
        "path_format_original_function_sha256": PATH_FORMAT_ORIGINAL_SHA256,
        "path_format_selected_tests_bytes": PATH_FORMAT_TESTS_BYTES,
        "path_format_selected_tests_sha256": PATH_FORMAT_TESTS_SHA256,
        "path_format_selected_source": "active_file",
        "path_format_lib_file_bytes": len(path_format_active_lib),
        "path_format_lib_file_sha256": sha256(path_format_active_lib).hexdigest(),
        "shell_program_lib_projection": shell_lib_projection,
        "path_format_parent_lib_bytes": len(query_offsets_active_lib),
        "path_format_parent_lib_sha256": sha256(query_offsets_active_lib).hexdigest(),
        "path_format_boundary_file": PATH_FORMAT_BOUNDARY,
        "path_format_boundary_bytes": PATH_FORMAT_BOUNDARY_BYTES,
        "path_format_boundary_sha256": PATH_FORMAT_BOUNDARY_SHA256,
        "path_format_native_file": PATH_FORMAT_NATIVE,
        "path_format_native_bytes": PATH_FORMAT_NATIVE_BYTES,
        "path_format_native_sha256": PATH_FORMAT_NATIVE_SHA256,
        "reader_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
    }


# Additive active-fourteen format routing; every prior identity remains unchanged.
PATH_FORMAT_ACTIVE_BYTES = 158708
PATH_FORMAT_ACTIVE_SHA256 = "271d82088fa1fd2f48fe6adb6258699311ea1d8f8d4b7a47007d252bdd5d5051"
PATH_FORMAT_PARENT_BYTES = 154511
PATH_FORMAT_PARENT_SHA256 = "8be5f923075a53d5efaf1f3b28f890fdf471b23341d632f839c7355cc7d225ce"
PATH_FORMAT_REGION_BYTES = 966
PATH_FORMAT_REGION_SHA256 = "893909838c633cb5d5ea754909b8c441445a7d26f7229d192a9ca3964be5b336"
PATH_FORMAT_ORIGINAL_BYTES = 361
PATH_FORMAT_ORIGINAL_SHA256 = "e2faf9c73aaef8ff17c14b56d8fbf2c39d3e9a476b6dc9423dc3b74bd2d36db6"
PATH_FORMAT_RETAINED_BYTES = 359
PATH_FORMAT_RETAINED_SHA256 = "eb9f53fccd6bb930795bd07621bff6b42d85821fcb2f04681852b01ff5c926b3"
PATH_FORMAT_TESTS_BYTES = 3593
PATH_FORMAT_TESTS_SHA256 = "e9e9cdbf8287b5ec52329f7a842cfe295ad0fdf3c1c67fd31a266ebb8ad91fde"
PATH_FORMAT_LIB_ACTIVE_BYTES = 5567
PATH_FORMAT_LIB_ACTIVE_SHA256 = "c1414e769a4c6d2be7d573d78fa4dba4c0915cad08c77ad71329a158364b63c1"
PATH_FORMAT_LIB_PARENT_BYTES = 5511
PATH_FORMAT_LIB_PARENT_SHA256 = "730265833972cd8e2596ef1266337dde91e3354e1321d3ab650a2e1761568957"
PATH_FORMAT_BOUNDARY_BYTES = 1818
PATH_FORMAT_BOUNDARY_SHA256 = "db20372e857b5893f8603fd7dce58a0aca6a871e983ac4d1826eb9eb78896b37"
PATH_FORMAT_NATIVE_BYTES = 3880
PATH_FORMAT_NATIVE_SHA256 = "c43d3c6b327d5b33113f561720faef6a5919f0e0098b5e1cb797eb5237c34919"
PATH_FORMAT_DECLARATION = b'pub(crate) fn detect_audit_export_format('
PATH_FORMAT_RETAINED_DECLARATION = b'fn detect_audit_export_format_original('
PATH_FORMAT_REGION_END = b'#[cfg(any(not(worker_decisions_hia), test))]\npub(crate) fn markdown_escape('
PATH_FORMAT_TESTS_START = b'\n#[cfg(all(test, worker_decisions_hia))]\nmod native_audit_path_format_tests {\n'
PATH_FORMAT_LIB_ADDITION = b'#[cfg(worker_decisions_hia)]\npub mod audit_path_format;\n'
PATH_FORMAT_BOUNDARY = 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_path_format.rs'
PATH_FORMAT_NATIVE = 'hia/src/worker_agent/audit_path_format.hepta'
PATH_FORMAT_HISTORICAL_FILES = ((QUERY_OFFSETS_ACTIVE_BYTES, QUERY_OFFSETS_ACTIVE_SHA256), *QUERY_OFFSETS_HISTORICAL_FILES)


def path_format_selected_region(raw):
    require(raw.count(PATH_FORMAT_DECLARATION) == 1
            and raw.count(PATH_FORMAT_RETAINED_DECLARATION) == 1
            and raw.count(CFG + PATH_FORMAT_RETAINED_DECLARATION) == 1
            and raw.count(PATH_FORMAT_REGION_END) == 1,
            "Selected audit path format region boundary differs")
    start, end = raw.index(PATH_FORMAT_DECLARATION), raw.index(PATH_FORMAT_REGION_END)
    require(start < end and exact(raw[start:end], PATH_FORMAT_REGION_BYTES,
                                  PATH_FORMAT_REGION_SHA256),
            "Selected audit path format region bytes differ")
    return start, end


def path_format_tests_region(raw):
    require(raw.count(PATH_FORMAT_TESTS_START) == 1,
            "Selected audit path format tests boundary differs")
    start = raw.index(PATH_FORMAT_TESTS_START)
    require(exact(raw[start:], PATH_FORMAT_TESTS_BYTES, PATH_FORMAT_TESTS_SHA256),
            "Selected audit path format tests bytes differ")
    return start, len(raw)


def recover_path_format_parent(raw):
    start, end = path_format_selected_region(raw)
    tests_start, tests_end = path_format_tests_region(raw)
    require(start < end <= tests_start < tests_end,
            "Selected audit path format region order differs")
    retained = converter_block(raw[start:end], PATH_FORMAT_RETAINED_DECLARATION)
    require(exact(retained, PATH_FORMAT_RETAINED_BYTES, PATH_FORMAT_RETAINED_SHA256),
            "Retained original audit path format changed")
    original = retained.replace(PATH_FORMAT_RETAINED_DECLARATION, PATH_FORMAT_DECLARATION, 1)
    require(exact(original, PATH_FORMAT_ORIGINAL_BYTES, PATH_FORMAT_ORIGINAL_SHA256),
            "Original audit path format identity differs")
    parent = raw[:start] + original + b"\n" + raw[end:tests_start]
    require(exact(parent, PATH_FORMAT_PARENT_BYTES, PATH_FORMAT_PARENT_SHA256),
            "Retained thirteenth-selected audit parent changed")
    require(exact(raw, PATH_FORMAT_ACTIVE_BYTES, PATH_FORMAT_ACTIVE_SHA256),
            "Selected audit path format module changed")
    return parent


def recover_path_format_lib_parent(raw):
    require(exact(raw, PATH_FORMAT_LIB_ACTIVE_BYTES, PATH_FORMAT_LIB_ACTIVE_SHA256),
            "Selected audit path format lib identity differs")
    require(raw.count(PATH_FORMAT_LIB_ADDITION) == 1,
            "Selected audit path format module declaration differs")
    parent = raw.replace(PATH_FORMAT_LIB_ADDITION, b"", 1)
    require(exact(parent, PATH_FORMAT_LIB_PARENT_BYTES, PATH_FORMAT_LIB_PARENT_SHA256),
            "Retained thirteenth lib changed")
    return parent


def read_path_format_source(root, relative, length, identity, label):
    path = Path(root) / relative
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Selected audit path format " + label + " source is missing or aliased")
    raw = path.read_bytes()
    require(exact(raw, length, identity),
            "Selected audit path format " + label + " source identity differs")
    return raw


# Active fifteen: shell-program selection changes only verified caller/lib sources.
def original_audit_binding(root=ROOT):
    from hia.tests.worker_audit_shell_projection import binding
    return binding(root)
