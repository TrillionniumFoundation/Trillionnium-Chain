"""Recover the exact active audit oracle through its declared native selection.

The Markdown outer inverse first recovers the exact reputation-selected parent.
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


def recover_markdown_parent(raw):
    if exact(raw, MARKDOWN_PARENT_BYTES, MARKDOWN_PARENT_SHA256):
        return raw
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
        "reader_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
    }
