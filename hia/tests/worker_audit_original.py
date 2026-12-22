"""Recover the exact active audit oracle through its declared native selection.

The selection inverse first recovers the exact Markdown-selected parent.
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


def recover_selection_parent(raw):
    if exact(raw, SELECTION_PARENT_BYTES, SELECTION_PARENT_SHA256):
        return raw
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
    return recover_original_audit(path.read_bytes())


def original_audit_binding(root=ROOT):
    path = Path(root) / AUDIT
    read_original_audit(path)
    active = path.read_bytes()
    selected_region(active)
    markdown_selected_region(active)
    selection_selected_region(active)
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
        "reader_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
    }
