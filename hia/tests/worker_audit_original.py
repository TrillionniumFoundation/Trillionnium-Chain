"""Recover the exact active audit oracle through its declared native selection.

The whole old file and converter keep their independent identities. Only the
exact selected conversion region and its cfg import are reversed; changed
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


def recover_original_audit(raw):
    if not exact(raw, ORIGINAL_BYTES, ORIGINAL_SHA256):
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
    return {
        "retained_file_bytes": ORIGINAL_BYTES,
        "retained_file_sha256": ORIGINAL_SHA256,
        "original_converter_bytes": CONVERTER_BYTES,
        "original_converter_sha256": CONVERTER_SHA256,
        "active_file_bytes": len(active),
        "active_file_sha256": sha256(active).hexdigest(),
        "selected_region_bytes": SELECTED_BYTES,
        "selected_region_sha256": SELECTED_SHA256,
        "reader_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
    }
