#[cfg(unix)]
mod artifact;
#[cfg(not(unix))]
mod artifact {
    pub(super) fn read(_path: &std::path::Path) -> anyhow::Result<String> {
        anyhow::bail!("safe worker audit artifact reads are unavailable on this platform")
    }
}

use anyhow::{anyhow, Result};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    fs,
    io::Write,
    path::{Path, PathBuf},
};

use crate::{load_ingress_records, MessageIngressRecord};
#[cfg(any(not(worker_decisions_hia), test))]
use crate::{
    normalized_agent_protocol, normalized_compliance_profile, normalized_optional_field,
    normalized_provenance_label, normalized_provider_request_id, reputation_gap_bps_from_best,
    reputation_signal_from_delta, reputation_surface, trim_boundary_audit_fillers,
};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub(crate) struct EnterpriseAuditExportRecord {
    pub(crate) request_id: String,
    pub(crate) task_id: u64,
    pub(crate) status: String,
    pub(crate) provider_request_id: Option<String>,
    pub(crate) provenance_schema_version: Option<String>,
    pub(crate) provenance_fingerprint: Option<String>,
    pub(crate) provider: Option<String>,
    pub(crate) model: Option<String>,
    pub(crate) adapter: Option<String>,
    pub(crate) agent_protocol: Option<String>,
    pub(crate) compliance_profile: Option<String>,
    #[serde(default)]
    pub(crate) reputation_label: Option<String>,
    #[serde(default)]
    pub(crate) reputation_delta: Option<i32>,
    #[serde(default)]
    pub(crate) reputation_tier: Option<u8>,
    #[serde(default)]
    pub(crate) reputation_weight_bps: Option<u16>,
    #[serde(default)]
    pub(crate) reputation_score_bps: Option<i32>,
    #[serde(default)]
    pub(crate) reputation_rank_ordinal: Option<u8>,
    #[serde(default)]
    pub(crate) reputation_gap_bps_from_best: Option<i32>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub(crate) struct AuditExportIndex {
    pub(crate) version: u8,
    pub(crate) total_records: usize,
    pub(crate) by_task_id: BTreeMap<String, Vec<usize>>,
    pub(crate) by_status: BTreeMap<String, Vec<usize>>,
    pub(crate) by_status_phase: BTreeMap<String, Vec<usize>>,
    pub(crate) by_provider: BTreeMap<String, Vec<usize>>,
    pub(crate) by_model: BTreeMap<String, Vec<usize>>,
    pub(crate) by_agent_protocol: BTreeMap<String, Vec<usize>>,
    pub(crate) by_compliance_profile: BTreeMap<String, Vec<usize>>,
    pub(crate) by_provenance_fingerprint: BTreeMap<String, Vec<usize>>,
}

#[cfg(any(not(worker_decisions_hia), test))]
pub(crate) fn audit_status_phase(status: &str) -> &'static str {
    match status {
        "completed" | "slashed" | "rejected" | "cancelled" => "terminal",
        _ => "active",
    }
}

#[cfg(any(not(worker_decisions_hia), test))]
pub(crate) fn build_audit_export_index(
    exports: &[EnterpriseAuditExportRecord],
) -> AuditExportIndex {
    let mut by_task_id = BTreeMap::<String, Vec<usize>>::new();
    let mut by_status = BTreeMap::<String, Vec<usize>>::new();
    let mut by_status_phase = BTreeMap::<String, Vec<usize>>::new();
    let mut by_provider = BTreeMap::<String, Vec<usize>>::new();
    let mut by_model = BTreeMap::<String, Vec<usize>>::new();
    let mut by_agent_protocol = BTreeMap::<String, Vec<usize>>::new();
    let mut by_compliance_profile = BTreeMap::<String, Vec<usize>>::new();
    let mut by_provenance_fingerprint = BTreeMap::<String, Vec<usize>>::new();

    for (idx, rec) in exports.iter().enumerate() {
        by_task_id
            .entry(rec.task_id.to_string())
            .or_default()
            .push(idx);

        if let Some(status) = normalized_optional_field(Some(rec.status.as_str())) {
            let normalized_status = status.to_ascii_lowercase();
            by_status
                .entry(normalized_status.clone())
                .or_default()
                .push(idx);
            by_status_phase
                .entry(audit_status_phase(&normalized_status).to_string())
                .or_default()
                .push(idx);
        }

        if let Some(provider) = normalized_optional_field(rec.provider.as_deref()) {
            by_provider.entry(provider).or_default().push(idx);
        }

        if let Some(model) = normalized_optional_field(rec.model.as_deref()) {
            by_model.entry(model).or_default().push(idx);
        }

        if let Some(agent_protocol) = normalized_agent_protocol(rec.agent_protocol.as_deref()) {
            by_agent_protocol
                .entry(agent_protocol)
                .or_default()
                .push(idx);
        }

        if let Some(compliance_profile) =
            normalized_compliance_profile(rec.compliance_profile.as_deref())
        {
            by_compliance_profile
                .entry(compliance_profile)
                .or_default()
                .push(idx);
        }

        if let Some(fingerprint) =
            normalized_provenance_label(rec.provenance_fingerprint.as_deref(), 128)
                .map(|value| value.to_ascii_lowercase())
        {
            by_provenance_fingerprint
                .entry(fingerprint)
                .or_default()
                .push(idx);
        }
    }

    AuditExportIndex {
        version: 1,
        total_records: exports.len(),
        by_task_id,
        by_status,
        by_status_phase,
        by_provider,
        by_model,
        by_agent_protocol,
        by_compliance_profile,
        by_provenance_fingerprint,
    }
}

pub(crate) fn query_audit_export_by_task_id<'a>(
    exports: &'a [EnterpriseAuditExportRecord],
    index: &AuditExportIndex,
    task_id: u64,
) -> Vec<&'a EnterpriseAuditExportRecord> {
    #[cfg(not(worker_decisions_hia))]
    {
        query_audit_export_by_task_id_original(exports, index, task_id)
    }
    #[cfg(worker_decisions_hia)]
    {
        let Some(offsets) = index.by_task_id.get(&task_id.to_string()) else {
            return Vec::new();
        };
        selected_audit_query_offset_rows(exports, offsets)
    }
}

#[cfg(any(not(worker_decisions_hia), test))]
fn query_audit_export_by_task_id_original<'a>(
    exports: &'a [EnterpriseAuditExportRecord],
    index: &AuditExportIndex,
    task_id: u64,
) -> Vec<&'a EnterpriseAuditExportRecord> {
    index
        .by_task_id
        .get(&task_id.to_string())
        .into_iter()
        .flat_map(|rows| rows.iter().filter_map(|idx| exports.get(*idx)))
        .collect()
}

#[cfg(not(worker_decisions_hia))]
pub(crate) fn normalize_provenance_fingerprint_lookup(value: &str) -> Option<String> {
    normalize_provenance_fingerprint_lookup_original(value)
}

#[cfg(worker_decisions_hia)]
pub(crate) fn normalize_provenance_fingerprint_lookup(value: &str) -> Option<String> {
    trnm_worker_task_state_boundary::audit_lookup::normalize(value)
        .expect("native audit lookup projection must preserve its complete typed contract")
}

#[cfg(any(not(worker_decisions_hia), test))]
fn normalize_provenance_fingerprint_lookup_original(value: &str) -> Option<String> {
    let mut normalized =
        trim_boundary_audit_fillers(normalized_optional_field(Some(value))?.as_str()).to_string();

    for _ in 0..16 {
        let bytes = normalized.as_bytes();
        let mut peeled = false;

        if bytes.len() >= 2
            && ((bytes[0] == b'\'' && bytes[bytes.len() - 1] == b'\'')
                || (bytes[0] == b'"' && bytes[bytes.len() - 1] == b'"')
                || (bytes[0] == b'`' && bytes[bytes.len() - 1] == b'`'))
        {
            normalized = normalized[1..normalized.len() - 1].trim().to_string();
            peeled = true;
        } else if bytes.len() >= 4
            && bytes[0] == b'\\'
            && bytes[bytes.len() - 2] == b'\\'
            && ((bytes[1] == b'\'' && bytes[bytes.len() - 1] == b'\'')
                || (bytes[1] == b'"' && bytes[bytes.len() - 1] == b'"')
                || (bytes[1] == b'`' && bytes[bytes.len() - 1] == b'`'))
        {
            normalized = normalized[2..normalized.len() - 2].trim().to_string();
            peeled = true;
        }

        if peeled {
            normalized = trim_boundary_audit_fillers(normalized.as_str()).to_string();
            if normalized.is_empty() {
                return None;
            }
            continue;
        }

        break;
    }
    normalized_provenance_label(Some(normalized.as_str()), 128).map(|v| v.to_ascii_lowercase())
}

pub(crate) fn query_audit_export_by_provenance_fingerprint<'a>(
    exports: &'a [EnterpriseAuditExportRecord],
    index: &AuditExportIndex,
    provenance_fingerprint: &str,
) -> Vec<&'a EnterpriseAuditExportRecord> {
    #[cfg(not(worker_decisions_hia))]
    {
        query_audit_export_by_provenance_fingerprint_original(
            exports,
            index,
            provenance_fingerprint,
        )
    }
    #[cfg(worker_decisions_hia)]
    {
        let Some(normalized) = normalize_provenance_fingerprint_lookup(provenance_fingerprint)
        else {
            return Vec::new();
        };
        let Some(offsets) = index.by_provenance_fingerprint.get(&normalized) else {
            return Vec::new();
        };
        selected_audit_query_offset_rows(exports, offsets)
    }
}

#[cfg(any(not(worker_decisions_hia), test))]
fn query_audit_export_by_provenance_fingerprint_original<'a>(
    exports: &'a [EnterpriseAuditExportRecord],
    index: &AuditExportIndex,
    provenance_fingerprint: &str,
) -> Vec<&'a EnterpriseAuditExportRecord> {
    let Some(normalized) = normalize_provenance_fingerprint_lookup(provenance_fingerprint) else {
        return Vec::new();
    };
    index
        .by_provenance_fingerprint
        .get(&normalized)
        .into_iter()
        .flat_map(|rows| rows.iter().filter_map(|idx| exports.get(*idx)))
        .collect()
}

#[cfg(worker_decisions_hia)]
fn selected_audit_query_offset_rows<'a>(
    exports: &'a [EnterpriseAuditExportRecord],
    offsets: &[usize],
) -> Vec<&'a EnterpriseAuditExportRecord> {
    trnm_worker_task_state_boundary::audit_query_offsets::select(exports.len(), offsets)
        .expect("native audit query offset selection must preserve its complete typed contract")
        .into_iter()
        .map(|offset| &exports[offset])
        .collect()
}

#[derive(Debug, Serialize)]
pub(crate) struct QueryAuditRecord {
    #[serde(flatten)]
    pub(crate) record: EnterpriseAuditExportRecord,
    pub(crate) proof_type: Option<String>,
    pub(crate) settlement_status: String,
    pub(crate) timestamp_unix_ms: Option<u128>,
}

impl From<EnterpriseAuditExportRecord> for QueryAuditRecord {
    fn from(record: EnterpriseAuditExportRecord) -> Self {
        let settlement_status = record.status.clone();
        Self {
            record,
            proof_type: None,
            settlement_status,
            timestamp_unix_ms: None,
        }
    }
}

#[derive(Debug, Serialize)]
pub(crate) struct QueryAuditOutput {
    pub(crate) hit_indexes: Vec<usize>,
    pub(crate) records: Vec<QueryAuditRecord>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(crate) provenance_fingerprint: Option<String>,
}

pub(crate) fn audit_export_index_path(output_file: &Path) -> PathBuf {
    PathBuf::from(format!("{}.index.json", output_file.display()))
}

pub(crate) fn validate_audit_export_index(
    index: &AuditExportIndex,
    exports_len: usize,
) -> Result<()> {
    #[cfg(not(worker_decisions_hia))]
    {
        validate_audit_export_index_original(index, exports_len)
    }
    #[cfg(worker_decisions_hia)]
    {
        validate_audit_export_index_selected(index, exports_len)
    }
}

#[cfg(all(test, worker_decisions_hia))]
std::thread_local! {
    static AUDIT_INDEX_VALIDATION_NATIVE_CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

#[cfg(worker_decisions_hia)]
fn validate_audit_export_index_selected(
    index: &AuditExportIndex,
    exports_len: usize,
) -> Result<()> {
    #[cfg(test)]
    AUDIT_INDEX_VALIDATION_NATIVE_CALLS.with(|calls| calls.set(calls.get() + 1));
    let error = trnm_worker_task_state_boundary::audit_index_validation::validate(
        index.version,
        index.total_records,
        exports_len,
        [
            &index.by_task_id,
            &index.by_status,
            &index.by_status_phase,
            &index.by_provider,
            &index.by_model,
            &index.by_agent_protocol,
            &index.by_compliance_profile,
            &index.by_provenance_fingerprint,
        ],
    )?;
    match error {
        None => Ok(()),
        Some(message) => Err(anyhow::anyhow!(message)),
    }
}

#[cfg(any(not(worker_decisions_hia), test))]
fn validate_audit_export_index_original(
    index: &AuditExportIndex,
    exports_len: usize,
) -> Result<()> {
    if index.version != 1 {
        anyhow::bail!(
            "unsupported audit index version={} (expected=1)",
            index.version
        );
    }
    if index.total_records != exports_len {
        anyhow::bail!(
            "audit index total_records mismatch: index={} exports={}",
            index.total_records,
            exports_len
        );
    }

    for (label, offsets) in [
        ("by_task_id", &index.by_task_id),
        ("by_status", &index.by_status),
        ("by_status_phase", &index.by_status_phase),
        ("by_provider", &index.by_provider),
        ("by_model", &index.by_model),
        ("by_agent_protocol", &index.by_agent_protocol),
        ("by_compliance_profile", &index.by_compliance_profile),
        (
            "by_provenance_fingerprint",
            &index.by_provenance_fingerprint,
        ),
    ] {
        for (key, rows) in offsets {
            for idx in rows {
                if *idx >= index.total_records {
                    anyhow::bail!(
                        "audit index offset out of bounds: map={} key={} idx={} total_records={}",
                        label,
                        key,
                        idx,
                        index.total_records
                    );
                }
            }
        }
    }

    Ok(())
}

pub(crate) fn build_provenance_fingerprint(
    schema_version: Option<&str>,
    provider: Option<&str>,
    model: Option<&str>,
    adapter: Option<&str>,
    agent_protocol: Option<&str>,
    compliance_profile: Option<&str>,
) -> Option<String> {
    let schema = schema_version?;
    let has_any_provenance_label = provider.is_some()
        || model.is_some()
        || adapter.is_some()
        || agent_protocol.is_some()
        || compliance_profile.is_some();
    if !has_any_provenance_label {
        return None;
    }

    let material = format!(
        "schema={};provider={};model={};adapter={};agent_protocol={};compliance_profile={}",
        schema,
        provider.unwrap_or("-"),
        model.unwrap_or("-"),
        adapter.unwrap_or("-"),
        agent_protocol.unwrap_or("-"),
        compliance_profile.unwrap_or("-")
    );
    let mut h = Sha256::new();
    h.update(material.as_bytes());
    Some(hex::encode(h.finalize()))
}

#[cfg(any(not(worker_decisions_hia), test))]
pub(crate) fn normalized_schema_version(value: Option<&str>) -> Option<String> {
    let normalized = normalized_optional_field(value)?.to_ascii_lowercase();
    let alias_key: String = normalized
        .chars()
        .filter(|c| c.is_ascii_alphanumeric())
        .collect();
    match alias_key.as_str() {
        "llmv1" | "llm1" => Some("llm.v1".to_string()),
        "llmv2" | "llm2" => Some("llm.v2".to_string()),
        _ => None,
    }
}

pub(crate) fn to_enterprise_audit_export(
    rec: &MessageIngressRecord,
) -> EnterpriseAuditExportRecord {
    #[cfg(not(worker_decisions_hia))]
    {
        to_enterprise_audit_export_original(rec)
    }
    #[cfg(worker_decisions_hia)]
    {
        to_enterprise_audit_export_selected(rec)
    }
}

#[cfg(any(not(worker_decisions_hia), test))]
fn to_enterprise_audit_export_original(rec: &MessageIngressRecord) -> EnterpriseAuditExportRecord {
    let provenance = rec.llm_provenance.as_ref();
    let schema_version = normalized_schema_version(rec.provenance_schema_version.as_deref());
    let is_v2 = schema_version.as_deref() == Some("llm.v2");

    let provider = normalized_provenance_label(provenance.and_then(|p| p.provider.as_deref()), 64);
    let model = normalized_provenance_label(provenance.and_then(|p| p.model.as_deref()), 128);
    let adapter = normalized_provenance_label(provenance.and_then(|p| p.adapter.as_deref()), 64);
    let agent_protocol = is_v2
        .then(|| normalized_agent_protocol(provenance.and_then(|p| p.agent_protocol.as_deref())))
        .flatten();
    let compliance_profile = is_v2
        .then(|| {
            normalized_compliance_profile(provenance.and_then(|p| p.compliance_profile.as_deref()))
        })
        .flatten();

    let provenance_fingerprint = build_provenance_fingerprint(
        schema_version.as_deref(),
        provider.as_deref(),
        model.as_deref(),
        adapter.as_deref(),
        agent_protocol.as_deref(),
        compliance_profile.as_deref(),
    );

    let reputation_signal = rec.reputation_delta.and_then(reputation_signal_from_delta);
    let reputation_surface = reputation_signal.map(reputation_surface);
    let reputation_gap_bps = reputation_signal.map(reputation_gap_bps_from_best);

    EnterpriseAuditExportRecord {
        request_id: rec.request_id.clone(),
        task_id: rec.task_id,
        status: rec.status.clone(),
        provider_request_id: normalized_provider_request_id(rec.provider_request_id.as_deref()),
        provenance_schema_version: schema_version,
        provenance_fingerprint,
        provider,
        model,
        adapter,
        agent_protocol,
        compliance_profile,
        reputation_label: reputation_surface.map(|surface| surface.label.to_string()),
        reputation_delta: reputation_surface.map(|surface| surface.delta),
        reputation_tier: reputation_surface.map(|surface| surface.tier),
        reputation_weight_bps: reputation_surface.map(|surface| surface.weight_bps),
        reputation_score_bps: reputation_surface.map(|surface| surface.score_bps),
        reputation_rank_ordinal: reputation_surface.map(|surface| surface.rank_ordinal),
        reputation_gap_bps_from_best: reputation_gap_bps,
    }
}

#[cfg(worker_decisions_hia)]
fn to_enterprise_audit_export_selected(rec: &MessageIngressRecord) -> EnterpriseAuditExportRecord {
    use trnm_worker_task_state_boundary::audit_display::{project, DisplayField};
    use trnm_worker_task_state_boundary::audit_provenance::{
        project as project_provenance, ProvenanceField,
    };

    let provenance = rec.llm_provenance.as_ref();
    let schema_version = project(
        DisplayField::SchemaVersion,
        rec.provenance_schema_version.as_deref(),
    )
    .expect("selected native Worker audit schema projection refused its typed request");
    let is_v2 = schema_version.as_deref() == Some("llm.v2");

    let provider = project(
        DisplayField::Provider,
        provenance.and_then(|p| p.provider.as_deref()),
    )
    .expect("selected native Worker audit provider projection refused its typed request");
    let model = project(
        DisplayField::Model,
        provenance.and_then(|p| p.model.as_deref()),
    )
    .expect("selected native Worker audit model projection refused its typed request");
    let adapter = project(
        DisplayField::Adapter,
        provenance.and_then(|p| p.adapter.as_deref()),
    )
    .expect("selected native Worker audit adapter projection refused its typed request");
    let agent_protocol = is_v2
        .then(|| {
            project_provenance(
                ProvenanceField::AgentProtocol,
                provenance.and_then(|p| p.agent_protocol.as_deref()),
            )
            .expect("selected native Worker audit protocol projection refused its typed request")
        })
        .flatten();
    let compliance_profile = is_v2
        .then(|| {
            project_provenance(
                ProvenanceField::ComplianceProfile,
                provenance.and_then(|p| p.compliance_profile.as_deref()),
            )
            .expect("selected native Worker audit compliance projection refused its typed request")
        })
        .flatten();

    let provenance_fingerprint = build_provenance_fingerprint(
        schema_version.as_deref(),
        provider.as_deref(),
        model.as_deref(),
        adapter.as_deref(),
        agent_protocol.as_deref(),
        compliance_profile.as_deref(),
    );

    #[cfg(test)]
    AUDIT_REPUTATION_NATIVE_CALLS.with(|calls| calls.set(calls.get() + 1));
    let reputation =
        trnm_worker_task_state_boundary::audit_reputation::project(rec.reputation_delta)
            .expect("selected native Worker audit projection refused its typed request");

    EnterpriseAuditExportRecord {
        request_id: rec.request_id.clone(),
        task_id: rec.task_id,
        status: rec.status.clone(),
        provider_request_id: project_provenance(
            ProvenanceField::ProviderRequestId,
            rec.provider_request_id.as_deref(),
        )
        .expect("selected native Worker audit request ID projection refused its typed request"),
        provenance_schema_version: schema_version,
        provenance_fingerprint,
        provider,
        model,
        adapter,
        agent_protocol,
        compliance_profile,
        reputation_label: reputation.as_ref().map(|value| value.label().to_string()),
        reputation_delta: reputation.map(|value| value.delta),
        reputation_tier: reputation.map(|value| value.tier),
        reputation_weight_bps: reputation.map(|value| value.weight_bps),
        reputation_score_bps: reputation.map(|value| value.score_bps),
        reputation_rank_ordinal: reputation.map(|value| value.rank_ordinal),
        reputation_gap_bps_from_best: reputation.map(|value| value.gap_bps_from_best),
    }
}

#[cfg(all(test, worker_decisions_hia))]
thread_local! {
    static AUDIT_REPUTATION_NATIVE_CALLS: std::cell::Cell<u64> = const { std::cell::Cell::new(0) };
}

#[cfg(all(test, worker_decisions_hia))]
mod native_audit_reputation_tests {
    use super::{
        to_enterprise_audit_export, to_enterprise_audit_export_original, MessageIngressRecord,
        AUDIT_REPUTATION_NATIVE_CALLS,
    };

    fn record(delta: Option<i32>) -> MessageIngressRecord {
        serde_json::from_value(serde_json::json!({
            "request_id": "audit|鏈\r\n😀",
            "task_id": u64::MAX,
            "channel": "fixture",
            "user_id": "local-test",
            "session_id": "native-audit",
            "text": "ordinary conversion fixture",
            "idempotency_key": "native-audit-reputation",
            "status": "reveal_submitted",
            "created_at_unix_ms": 7,
            "provider_request_id": "  provider-request-鏈  ",
            "provenance_schema_version": "LLM.v2",
            "llm_provenance": {
                "provider": "  fixture-provider  ",
                "model": "  model  ",
                "adapter": "  local  ",
                "agent_protocol": "a2a",
                "compliance_profile": "cn-pii-restricted"
            },
            "reputation_delta": delta
        }))
        .unwrap()
    }

    fn compare(rec: &MessageIngressRecord) {
        let original = to_enterprise_audit_export_original(rec);
        let calls = AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get());
        let selected = to_enterprise_audit_export(rec);
        assert_eq!(
            AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get()),
            calls + 1
        );
        assert_eq!(selected, original);
        assert_eq!(
            serde_json::to_vec(&selected).unwrap(),
            serde_json::to_vec(&original).unwrap()
        );
    }

    #[test]
    fn selected_audit_reputation_matches_original_optional_signed_domain() {
        let mut values = vec![None, Some(i32::MIN), Some(i32::MAX)];
        values.extend((-5..=5).map(Some));
        for index in 0u32..1024 {
            values.push(Some(index.wrapping_mul(0x9e37_79b9) as i32));
        }
        for value in values {
            compare(&record(value));
        }
    }

    #[test]
    fn selected_audit_reputation_preserves_complete_provenance_and_export_bytes() {
        for schema in [
            None,
            Some(""),
            Some("llm.v1"),
            Some("LLM V2"),
            Some("unknown"),
        ] {
            for delta in [None, Some(3), Some(-1), Some(-2), Some(-3), Some(42)] {
                let mut rec = record(delta);
                rec.provenance_schema_version = schema.map(str::to_string);
                compare(&rec);
                rec.llm_provenance = None;
                compare(&rec);
                rec.provider_request_id = None;
                rec.status = "failed_adapter".to_string();
                compare(&rec);
            }
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum AuditExportFormat {
    Jsonl,
    Markdown,
}

pub(crate) fn detect_audit_export_format(path: &Path) -> AuditExportFormat {
    #[cfg(not(worker_decisions_hia))]
    {
        detect_audit_export_format_original(path)
    }
    #[cfg(worker_decisions_hia)]
    {
        use std::os::unix::ffi::OsStrExt;
        if trnm_worker_task_state_boundary::audit_path_format::is_markdown(
            path.as_os_str().as_bytes(),
        )
        .expect("native audit path format contract")
        {
            AuditExportFormat::Markdown
        } else {
            AuditExportFormat::Jsonl
        }
    }
}

#[cfg(any(not(worker_decisions_hia), test))]
fn detect_audit_export_format_original(path: &Path) -> AuditExportFormat {
    if path
        .extension()
        .and_then(|ext| ext.to_str())
        .map(|ext| ext.eq_ignore_ascii_case("md") || ext.eq_ignore_ascii_case("markdown"))
        .unwrap_or(false)
    {
        AuditExportFormat::Markdown
    } else {
        AuditExportFormat::Jsonl
    }
}

#[cfg(any(not(worker_decisions_hia), test))]
pub(crate) fn markdown_escape(value: Option<&str>) -> String {
    value
        .unwrap_or("-")
        .replace(['\r', '\n'], " ")
        .replace('|', "\\|")
}

#[cfg(not(worker_decisions_hia))]
pub(crate) fn render_enterprise_audit_markdown(exports: &[EnterpriseAuditExportRecord]) -> String {
    render_enterprise_audit_markdown_original(exports)
}

#[cfg(worker_decisions_hia)]
pub(crate) fn render_enterprise_audit_markdown(exports: &[EnterpriseAuditExportRecord]) -> String {
    use trnm_worker_task_state_boundary::audit_markdown::{
        self as native, ReputationFields, TableToken,
    };

    const CONTRACT: &str = "selected native Worker audit Markdown contract failed";
    let mut output = native::table_token(TableToken::Header).expect(CONTRACT);
    let row_start = native::table_token(TableToken::RowStart).expect(CONTRACT);
    let separator = native::table_token(TableToken::Separator).expect(CONTRACT);
    let row_end = native::table_token(TableToken::RowEnd).expect(CONTRACT);
    for rec in exports {
        output.extend_from_slice(&row_start);
        native::append_cell(&mut output, Some(rec.request_id.as_str())).expect(CONTRACT);
        output.extend_from_slice(&separator);
        output.extend_from_slice(
            &native::table_token(TableToken::TaskId(rec.task_id)).expect(CONTRACT),
        );
        for text in [
            Some(rec.status.as_str()),
            rec.provider_request_id.as_deref(),
            rec.provenance_schema_version.as_deref(),
            rec.provenance_fingerprint.as_deref(),
            rec.provider.as_deref(),
            rec.model.as_deref(),
            rec.adapter.as_deref(),
            rec.agent_protocol.as_deref(),
            rec.compliance_profile.as_deref(),
            rec.reputation_label.as_deref(),
        ] {
            output.extend_from_slice(&separator);
            native::append_cell(&mut output, text).expect(CONTRACT);
        }
        output.extend_from_slice(
            &native::reputation_tail(ReputationFields {
                delta: rec.reputation_delta,
                tier: rec.reputation_tier,
                weight_bps: rec.reputation_weight_bps,
                score_bps: rec.reputation_score_bps,
                rank_ordinal: rec.reputation_rank_ordinal,
                gap_bps_from_best: rec.reputation_gap_bps_from_best,
            })
            .expect(CONTRACT),
        );
        output.extend_from_slice(&row_end);
    }
    String::from_utf8(output).expect("selected native Worker audit Markdown is not UTF-8")
}

#[cfg(any(not(worker_decisions_hia), test))]
pub(crate) fn render_enterprise_audit_markdown_original(
    exports: &[EnterpriseAuditExportRecord],
) -> String {
    let mut out = String::from(
        "| request_id | task_id | status | provider_request_id | provenance_schema_version | provenance_fingerprint | provider | model | adapter | agent_protocol | compliance_profile | reputation_label | reputation_delta | reputation_tier | reputation_weight_bps | reputation_score_bps | reputation_rank_ordinal | reputation_gap_bps_from_best |\n",
    );
    out.push_str("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n");

    for rec in exports {
        let row = format!(
            "| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |\n",
            markdown_escape(Some(rec.request_id.as_str())),
            rec.task_id,
            markdown_escape(Some(rec.status.as_str())),
            markdown_escape(rec.provider_request_id.as_deref()),
            markdown_escape(rec.provenance_schema_version.as_deref()),
            markdown_escape(rec.provenance_fingerprint.as_deref()),
            markdown_escape(rec.provider.as_deref()),
            markdown_escape(rec.model.as_deref()),
            markdown_escape(rec.adapter.as_deref()),
            markdown_escape(rec.agent_protocol.as_deref()),
            markdown_escape(rec.compliance_profile.as_deref()),
            markdown_escape(rec.reputation_label.as_deref()),
            markdown_escape(rec.reputation_delta.map(|value| value.to_string()).as_deref()),
            markdown_escape(rec.reputation_tier.map(|value| value.to_string()).as_deref()),
            markdown_escape(rec.reputation_weight_bps.map(|value| value.to_string()).as_deref()),
            markdown_escape(rec.reputation_score_bps.map(|value| value.to_string()).as_deref()),
            markdown_escape(rec.reputation_rank_ordinal.map(|value| value.to_string()).as_deref()),
            markdown_escape(
                rec.reputation_gap_bps_from_best
                    .map(|value| value.to_string())
                    .as_deref(),
            ),
        );
        out.push_str(&row);
    }

    out
}

#[cfg(all(test, worker_decisions_hia))]
mod native_audit_markdown_tests {
    use super::*;

    fn record() -> EnterpriseAuditExportRecord {
        EnterpriseAuditExportRecord {
            request_id: "request|链\r\n😀\0".to_string(),
            task_id: 0,
            status: "status|é\r\n\0".to_string(),
            provider_request_id: None,
            provenance_schema_version: None,
            provenance_fingerprint: None,
            provider: None,
            model: None,
            adapter: None,
            agent_protocol: None,
            compliance_profile: None,
            reputation_label: None,
            reputation_delta: None,
            reputation_tier: None,
            reputation_weight_bps: None,
            reputation_score_bps: None,
            reputation_rank_ordinal: None,
            reputation_gap_bps_from_best: None,
        }
    }

    fn compare(records: &[EnterpriseAuditExportRecord]) -> String {
        let selected = render_enterprise_audit_markdown(records);
        assert_eq!(selected, render_enterprise_audit_markdown_original(records));
        selected
    }

    #[test]
    fn selected_markdown_matches_original_typed_rows_and_single_header() {
        let header = compare(&[]);
        let absent = record();
        let mut empty = absent.clone();
        let mut escaped = absent.clone();
        for (row, value) in [(&mut empty, ""), (&mut escaped, "|\r\n链😀\0\\|é")] {
            for (index, field) in [
                &mut row.provider_request_id,
                &mut row.provenance_schema_version,
                &mut row.provenance_fingerprint,
                &mut row.provider,
                &mut row.model,
                &mut row.adapter,
                &mut row.agent_protocol,
                &mut row.compliance_profile,
                &mut row.reputation_label,
            ]
            .into_iter()
            .enumerate()
            {
                *field = Some(if value.is_empty() {
                    String::new()
                } else {
                    format!("field-{index}:{value}")
                });
            }
        }
        assert_ne!(
            compare(std::slice::from_ref(&absent)),
            compare(std::slice::from_ref(&empty))
        );
        let mut records = vec![absent, empty, escaped];
        for mask in 0u8..64 {
            for (delta, tier, weight, score, rank, gap) in [
                (i32::MIN, 0, 0, i32::MIN, 0, i32::MIN),
                (0, u8::MAX, u16::MAX, 0, u8::MAX, 0),
                (i32::MAX, 1, 1, i32::MAX, 1, i32::MAX),
            ] {
                let mut row = record();
                row.task_id = u64::from(mask).wrapping_mul(0x0101_0101_0101_0101);
                row.reputation_delta = (mask & 1 != 0).then_some(delta);
                row.reputation_tier = (mask & 2 != 0).then_some(tier);
                row.reputation_weight_bps = (mask & 4 != 0).then_some(weight);
                row.reputation_score_bps = (mask & 8 != 0).then_some(score);
                row.reputation_rank_ordinal = (mask & 16 != 0).then_some(rank);
                row.reputation_gap_bps_from_best = (mask & 32 != 0).then_some(gap);
                records.push(row);
            }
        }
        for byte in u8::MIN..=u8::MAX {
            let mut row = record();
            row.reputation_tier = Some(byte);
            row.reputation_rank_ordinal = Some(byte ^ 0xad);
            records.push(row);
        }
        for value in [i32::MIN, i32::MIN + 1, -1, 0, 1, i32::MAX - 1, i32::MAX] {
            let mut row = record();
            row.reputation_delta = Some(value);
            row.reputation_score_bps = Some(!value);
            row.reputation_gap_bps_from_best = Some(value);
            records.push(row);
        }
        for task in [
            0,
            1,
            9,
            10,
            99,
            100,
            u64::from(u32::MAX),
            u64::from(u32::MAX) + 1,
            1 << 63,
            u64::MAX - 1,
            u64::MAX,
        ] {
            let mut row = record();
            row.task_id = task;
            records.push(row);
        }
        let mut seed = 0x71ab_52d0_9846_3fceu64;
        for _ in 0..128 {
            seed = seed
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            let mut row = record();
            row.task_id = seed;
            row.reputation_delta = Some((seed >> 32) as i32);
            row.reputation_tier = Some(seed as u8);
            row.reputation_weight_bps = Some((seed >> 16) as u16);
            row.reputation_score_bps = Some(seed as i32);
            row.reputation_rank_ordinal = Some((seed >> 40) as u8);
            row.reputation_gap_bps_from_best = Some((seed.rotate_left(17) >> 32) as i32);
            records.push(row);
        }
        assert_eq!(records.len(), 597);
        let selected = compare(&records);
        assert_eq!(selected.matches(header.as_str()).count(), 1);
        assert_eq!(selected.lines().count(), records.len() + 2);
    }

    #[test]
    fn selected_markdown_preserves_large_cells_and_utf8_fragment_seams() {
        use trnm_worker_task_state_boundary::audit_markdown::CELL_PAYLOAD_BYTES;

        let boundary = CELL_PAYLOAD_BYTES;
        let mut text = "|".repeat(boundary - 1);
        text.push('é');
        text.push_str(&"|".repeat(2 * boundary - 1 - text.len()));
        text.push_str("\r\n链😀|\0");
        assert_eq!(&text.as_bytes()[boundary - 1..boundary + 1], "é".as_bytes());
        assert_eq!(
            &text.as_bytes()[2 * boundary - 1..2 * boundary + 1],
            b"\r\n"
        );
        assert!(text.len() > 1 << 20);
        let mut large = record();
        large.request_id = text;
        large.task_id = u64::MAX;
        large.model = Some(String::new());
        large.reputation_delta = Some(i32::MIN);
        large.reputation_tier = Some(u8::MAX);
        large.reputation_weight_bps = Some(u16::MAX);
        large.reputation_score_bps = Some(i32::MAX);
        large.reputation_rank_ordinal = Some(u8::MAX);
        large.reputation_gap_bps_from_best = Some(i32::MIN);
        let selected = compare(&[large, record()]);
        assert!(selected.len() > 2 << 20);
        let header = render_enterprise_audit_markdown_original(&[]);
        assert_eq!(selected.matches(header.as_str()).count(), 1);
        assert_eq!(selected.lines().count(), 4);
    }
}

#[cfg(worker_decisions_hia)]
fn serialize_enterprise_audit_jsonl_selected(
    export: &EnterpriseAuditExportRecord,
) -> Result<String> {
    use trnm_worker_task_state_boundary::audit_jsonl::{encode_line, AuditJsonlRow};

    let line = encode_line(&AuditJsonlRow {
        request_id: export.request_id.as_str(),
        task_id: export.task_id,
        status: export.status.as_str(),
        provider_request_id: export.provider_request_id.as_deref(),
        provenance_schema_version: export.provenance_schema_version.as_deref(),
        provenance_fingerprint: export.provenance_fingerprint.as_deref(),
        provider: export.provider.as_deref(),
        model: export.model.as_deref(),
        adapter: export.adapter.as_deref(),
        agent_protocol: export.agent_protocol.as_deref(),
        compliance_profile: export.compliance_profile.as_deref(),
        reputation_label: export.reputation_label.as_deref(),
        reputation_delta: export.reputation_delta,
        reputation_tier: export.reputation_tier,
        reputation_weight_bps: export.reputation_weight_bps,
        reputation_score_bps: export.reputation_score_bps,
        reputation_rank_ordinal: export.reputation_rank_ordinal,
        reputation_gap_bps_from_best: export.reputation_gap_bps_from_best,
    })
    .map_err(|error| anyhow!("native audit JSONL serialization failed: {error}"))?;
    #[cfg(test)]
    AUDIT_JSONL_SELECTED_ROWS.with(|rows| rows.set(rows.get() + 1));
    Ok(line)
}

#[cfg(all(test, worker_decisions_hia))]
std::thread_local! {
    static AUDIT_JSONL_SELECTED_ROWS: std::cell::Cell<u64> = const { std::cell::Cell::new(0) };
}

pub(crate) fn handle_export_audit(ingress_file: PathBuf, output_file: PathBuf) -> Result<()> {
    let records = load_ingress_records(&ingress_file)?;
    let exports = collect_audit_exports(records)?;

    if let Some(parent) = output_file.parent() {
        fs::create_dir_all(parent)?;
    }

    let mut file = fs::File::create(&output_file)?;
    match detect_audit_export_format(&output_file) {
        AuditExportFormat::Jsonl => {
            for export in &exports {
                #[cfg(worker_decisions_hia)]
                let line = serialize_enterprise_audit_jsonl_selected(export)?;
                #[cfg(not(worker_decisions_hia))]
                let line = serde_json::to_string(export)?;
                file.write_all(line.as_bytes())?;
                file.write_all(b"\n")?;
            }
        }
        AuditExportFormat::Markdown => {
            file.write_all(render_enterprise_audit_markdown(&exports).as_bytes())?;
        }
    }

    let index = prepare_export_audit_index(&exports)?;
    if let Some(first) = exports.first() {
        let _ = query_audit_export_by_task_id(&exports, index.for_query(), first.task_id);
    }
    let index_file = audit_export_index_path(&output_file);
    fs::write(&index_file, index.serialize_pretty()?)?;

    println!(
        "[agent] exported audit records={} file={} index_file={} format={:?}",
        exports.len(),
        output_file.display(),
        index_file.display(),
        detect_audit_export_format(&output_file)
    );
    Ok(())
}

struct PreparedAuditExportIndex {
    index: AuditExportIndex,
    #[cfg(worker_decisions_hia)]
    wire: trnm_worker_task_state_boundary::audit_index::IndexWire,
}

impl PreparedAuditExportIndex {
    fn for_query(&self) -> &AuditExportIndex {
        #[cfg(all(test, worker_decisions_hia))]
        AUDIT_INDEX_NATIVE_STAGES.with(|stages| stages.borrow_mut().push("query"));
        &self.index
    }

    fn serialize_pretty(&self) -> Result<String> {
        #[cfg(not(worker_decisions_hia))]
        {
            Ok(serde_json::to_string_pretty(&self.index)?)
        }
        #[cfg(worker_decisions_hia)]
        {
            // Measurement and emission happen only here, after the handler's
            // original first-task query. Reuse the exact native grouped wire.
            let json = self
                .wire
                .serialize_pretty()
                .map_err(|error| anyhow!("native audit index serialization failed: {error:?}"))?;
            #[cfg(test)]
            AUDIT_INDEX_NATIVE_STAGES.with(|stages| stages.borrow_mut().push("serialize"));
            Ok(json)
        }
    }
}

fn prepare_export_audit_index(
    exports: &[EnterpriseAuditExportRecord],
) -> Result<PreparedAuditExportIndex> {
    #[cfg(not(worker_decisions_hia))]
    {
        Ok(PreparedAuditExportIndex {
            index: build_audit_export_index(exports),
        })
    }
    #[cfg(worker_decisions_hia)]
    {
        use trnm_worker_task_state_boundary::audit_index::{group, IndexRow};

        // These are the complete already-selected and converted rows, in their
        // original order. No Rust key construction, normalization, grouping,
        // sorting or chunking takes place on the selected path.
        let rows: Vec<_> = exports
            .iter()
            .map(|record| IndexRow {
                task_id: record.task_id,
                status: record.status.as_str(),
                provider: record.provider.as_deref(),
                model: record.model.as_deref(),
                agent_protocol: record.agent_protocol.as_deref(),
                compliance_profile: record.compliance_profile.as_deref(),
                provenance_fingerprint: record.provenance_fingerprint.as_deref(),
            })
            .collect();
        let native = group(&rows)
            .map_err(|error| anyhow!("native audit index grouping failed: {error:?}"))?;
        #[cfg(test)]
        AUDIT_INDEX_NATIVE_STAGES.with(|stages| stages.borrow_mut().push("group"));
        let maps = native.maps;
        Ok(PreparedAuditExportIndex {
            index: AuditExportIndex {
                version: 1,
                total_records: maps.total_records,
                by_task_id: maps.by_task_id,
                by_status: maps.by_status,
                by_status_phase: maps.by_status_phase,
                by_provider: maps.by_provider,
                by_model: maps.by_model,
                by_agent_protocol: maps.by_agent_protocol,
                by_compliance_profile: maps.by_compliance_profile,
                by_provenance_fingerprint: maps.by_provenance_fingerprint,
            },
            wire: native.wire,
        })
    }
}

#[cfg(all(test, worker_decisions_hia))]
std::thread_local! {
    static AUDIT_INDEX_NATIVE_STAGES: std::cell::RefCell<Vec<&'static str>> =
        const { std::cell::RefCell::new(Vec::new()) };
}

fn collect_audit_exports(
    records: Vec<MessageIngressRecord>,
) -> Result<Vec<EnterpriseAuditExportRecord>> {
    #[cfg(worker_decisions_hia)]
    {
        collect_audit_exports_selected(records)
    }
    #[cfg(not(worker_decisions_hia))]
    {
        Ok(collect_audit_exports_original(records))
    }
}

#[cfg(worker_decisions_hia)]
fn collect_audit_exports_selected(
    records: Vec<MessageIngressRecord>,
) -> Result<Vec<EnterpriseAuditExportRecord>> {
    // Decide the entire ordered snapshot before any conversion or output I/O.
    // The boundary sends every original UTF-8 status to the existing HIA entry.
    let selection = {
        let statuses: Vec<&str> = records.iter().map(|rec| rec.status.as_str()).collect();
        trnm_worker_task_state_boundary::audit_selection::select_statuses(&statuses)
            .map_err(|error| anyhow!("native audit selection failed: {error:?}"))?
    };
    #[cfg(test)]
    AUDIT_SELECTION_NATIVE_CALLS.with(|counter| counter.set(counter.get() + 1));
    let mut exports = Vec::new();
    for (rec, selected) in records.iter().zip(selection) {
        if selected {
            exports.push(to_enterprise_audit_export(rec));
        }
    }
    Ok(exports)
}

#[cfg(any(not(worker_decisions_hia), test))]
fn collect_audit_exports_original(
    records: Vec<MessageIngressRecord>,
) -> Vec<EnterpriseAuditExportRecord> {
    let mut exports = Vec::new();

    for rec in &records {
        if matches!(
            rec.status.as_str(),
            "reveal_submitted" | "rejected" | "failed_submission" | "failed_adapter"
        ) {
            exports.push(to_enterprise_audit_export(rec));
        }
    }

    exports
}

#[cfg(all(test, worker_decisions_hia))]
std::thread_local! {
    static AUDIT_SELECTION_NATIVE_CALLS: std::cell::Cell<u64> = const { std::cell::Cell::new(0) };
}

#[cfg(all(test, worker_decisions_hia))]
mod native_audit_selection_tests {
    use super::*;

    fn record(index: u64, status: &str) -> MessageIngressRecord {
        serde_json::from_value(serde_json::json!({
            "request_id": format!("request-{}|鏈\n\0", index % 3),
            "task_id": index,
            "channel": "fixture",
            "user_id": "local-test",
            "session_id": "native-audit-selection",
            "text": "ordinary ordered audit fixture",
            "idempotency_key": format!("selection-{index}"),
            "status": status,
            "created_at_unix_ms": 7,
            "provider_request_id": "  fixture-request  ",
            "provenance_schema_version": "LLM.v2",
            "llm_provenance": {
                "provider": " fixture ",
                "model": " model ",
                "adapter": " local ",
                "agent_protocol": "a2a",
                "compliance_profile": "cn-pii-restricted"
            },
            "reputation_delta": -1
        }))
        .unwrap()
    }

    fn compare(
        records: Vec<MessageIngressRecord>,
        wanted: &[usize],
    ) -> Vec<EnterpriseAuditExportRecord> {
        let original = collect_audit_exports_original(records.clone());
        let explicit: Vec<_> = wanted
            .iter()
            .map(|&index| to_enterprise_audit_export_original(&records[index]))
            .collect();
        assert_eq!(original, explicit);
        let native_calls = AUDIT_SELECTION_NATIVE_CALLS.with(|counter| counter.get());
        let conversions = AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get());
        let selected = collect_audit_exports(records).unwrap();
        assert_eq!(
            AUDIT_SELECTION_NATIVE_CALLS.with(|counter| counter.get()),
            native_calls + 1
        );
        assert_eq!(
            AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get()),
            conversions + wanted.len() as u64
        );
        assert_eq!(selected, original);
        assert_eq!(
            serde_json::to_vec(&selected).unwrap(),
            serde_json::to_vec(&original).unwrap()
        );
        selected
    }

    #[test]
    fn selected_audit_selection_preserves_literal_order_and_conversion_attendance() {
        let statuses = [
            "",
            "reveal_submitted",
            "Rejected",
            "rejected",
            "rejected ",
            "failed_submission",
            "failed_adapter",
            "reveal_submitted\n",
            "REVEAL_SUBMITTED",
            " rejected",
            "rejected\0",
            "鏈😀",
            "failed_adapter",
            "rejected",
            "pending",
            "\0",
            "failed_adapter\u{200b}",
            "\u{feff}rejected",
            "failed_submissioN",
            "é",
        ];
        let mut records: Vec<_> = statuses
            .iter()
            .enumerate()
            .map(|(index, status)| record(index as u64, status))
            .collect();
        records[13] = records[3].clone();
        let selected = compare(records, &[1, 3, 5, 6, 12, 13]);
        assert_eq!(selected[1], selected[5]);
    }

    #[test]
    fn selected_audit_selection_accepts_empty_and_full_journal_count() {
        use trnm_worker_task_state_boundary::audit_selection::{
            select_statuses, SelectionError, MAX_RECORDS,
        };

        assert_eq!(MAX_RECORDS, crate::worker_journal::MAX_LOG_RECORDS);
        assert!(compare(Vec::new(), &[]).is_empty());
        let template: MessageIngressRecord = serde_json::from_value(serde_json::json!({
            "request_id": "",
            "task_id": 7,
            "channel": "",
            "user_id": "",
            "session_id": "",
            "text": "",
            "idempotency_key": "",
            "status": "reveal_submitted?",
            "created_at_unix_ms": 0
        }))
        .unwrap();
        let mut records = vec![template; MAX_RECORDS];
        records[0].status = "rejected".to_string();
        records[MAX_RECORDS / 2].status = "failed_submission".to_string();
        records[MAX_RECORDS / 2].task_id = u64::MAX;
        records[MAX_RECORDS - 1] = records[0].clone();
        let frame_bytes = 8 + records
            .iter()
            .map(|rec| 4 + rec.status.len())
            .sum::<usize>();
        assert!(frame_bytes > 1 << 20);
        let selected = compare(records, &[0, MAX_RECORDS / 2, MAX_RECORDS - 1]);
        assert_eq!(selected[0], selected[2]);
        assert_eq!(selected[1].task_id, u64::MAX);
        assert_eq!(
            select_statuses(&vec![""; MAX_RECORDS + 1]),
            Err(SelectionError::InvalidInput)
        );
    }

    #[test]
    fn selected_audit_selection_preserves_statuses_beyond_fixture_extents() {
        for bytes in [(1 << 20) + 1, (17 << 20) + 1] {
            let mut excluded = record(8, "");
            excluded.status = "q".repeat(bytes);
            excluded.status.push_str("\0鏈😀");
            let selected = compare(
                vec![
                    record(2, "reveal_submitted"),
                    excluded,
                    record(2, "failed_adapter"),
                ],
                &[0, 2],
            );
            assert_eq!(selected.len(), 2);
        }
        let mut full = record(9, "");
        let overhead = serde_json::to_vec(&full).unwrap().len() + 1;
        let bytes = crate::worker_journal::MAX_LOG_BYTES as usize - overhead;
        assert!(bytes > 17 << 20);
        // ASCII needs no JSON expansion: this one complete record plus its
        // newline exactly fits the original journal's 64-MiB file capacity.
        full.status = "x".repeat(bytes);
        assert!(compare(vec![full], &[]).is_empty());
    }

    #[test]
    fn selected_audit_export_preserves_io_order_and_actual_artifact_bytes() {
        let directory = tempfile::tempdir().unwrap();
        let journal = directory.path().join("ingress.jsonl");
        let destination = directory.path().join("new-output");
        let records = vec![
            record(2, "rejected"),
            record(9, "Rejected"),
            record(2, "rejected"),
        ];
        let mut valid = Vec::new();
        for rec in &records {
            valid.extend_from_slice(&serde_json::to_vec(rec).unwrap());
            valid.push(b'\n');
        }
        let mut malformed = valid.clone();
        // This status would be excluded, but its incomplete typed row must
        // still fail the original whole-journal decoder before selection.
        malformed.extend_from_slice(b"{\"status\":\"pending\"}\n");
        fs::write(&journal, &malformed).unwrap();
        let native_calls = AUDIT_SELECTION_NATIVE_CALLS.with(|counter| counter.get());
        let conversions = AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get());
        let error = handle_export_audit(journal.clone(), destination.join("audit.md")).unwrap_err();
        assert!(error.to_string().contains("invalid worker journal record"));
        assert!(!destination.exists());
        assert_eq!(fs::read(&journal).unwrap(), malformed);
        assert_eq!(
            AUDIT_SELECTION_NATIVE_CALLS.with(|counter| counter.get()),
            native_calls
        );
        assert_eq!(
            AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get()),
            conversions
        );

        let expected = collect_audit_exports_original(records);
        let expected_index =
            serde_json::to_vec_pretty(&build_audit_export_index(&expected)).unwrap();
        let mut expected_jsonl = Vec::new();
        for row in &expected {
            expected_jsonl.extend_from_slice(&serde_json::to_vec(row).unwrap());
            expected_jsonl.push(b'\n');
        }
        let expected_markdown = render_enterprise_audit_markdown_original(&expected).into_bytes();
        fs::write(&journal, &valid).unwrap();
        for (extension, wanted) in [("jsonl", expected_jsonl), ("md", expected_markdown)] {
            let output = destination.join(format!("audit.{extension}"));
            let calls = AUDIT_SELECTION_NATIVE_CALLS.with(|counter| counter.get());
            handle_export_audit(journal.clone(), output.clone()).unwrap();
            assert_eq!(
                AUDIT_SELECTION_NATIVE_CALLS.with(|counter| counter.get()),
                calls + 1
            );
            assert_eq!(fs::read(&output).unwrap(), wanted);
            assert_eq!(
                fs::read(audit_export_index_path(&output)).unwrap(),
                expected_index
            );
            assert_eq!(fs::read(&journal).unwrap(), valid);

            fs::write(&journal, &malformed).unwrap();
            let before_calls = AUDIT_SELECTION_NATIVE_CALLS.with(|counter| counter.get());
            assert!(handle_export_audit(journal.clone(), output.clone()).is_err());
            assert_eq!(fs::read(&output).unwrap(), wanted);
            assert_eq!(
                fs::read(audit_export_index_path(&output)).unwrap(),
                expected_index
            );
            assert_eq!(
                AUDIT_SELECTION_NATIVE_CALLS.with(|counter| counter.get()),
                before_calls
            );
            fs::write(&journal, &valid).unwrap();
        }
    }
}

// This helper belongs only to the handler's immediately preceding original
// QueryAuditRecord::from construction. Its three decorators have fixed values;
// the generic Rust structs and their Serialize behavior remain available.
fn serialize_constructed_query_audit_output(out: &QueryAuditOutput) -> Result<String> {
    #[cfg(not(worker_decisions_hia))]
    {
        Ok(serde_json::to_string_pretty(out)?)
    }
    #[cfg(worker_decisions_hia)]
    {
        use trnm_worker_task_state_boundary::audit_query::{encode_output, AuditQueryRow};

        let hits = out
            .hit_indexes
            .iter()
            .map(|&ordinal| u64::try_from(ordinal))
            .collect::<std::result::Result<Vec<_>, _>>()?;
        let records: Vec<_> = out
            .records
            .iter()
            .map(|decorated| {
                let record = &decorated.record;
                AuditQueryRow {
                    request_id: record.request_id.as_str(),
                    task_id: record.task_id,
                    status: record.status.as_str(),
                    provider_request_id: record.provider_request_id.as_deref(),
                    provenance_schema_version: record.provenance_schema_version.as_deref(),
                    provenance_fingerprint: record.provenance_fingerprint.as_deref(),
                    provider: record.provider.as_deref(),
                    model: record.model.as_deref(),
                    adapter: record.adapter.as_deref(),
                    agent_protocol: record.agent_protocol.as_deref(),
                    compliance_profile: record.compliance_profile.as_deref(),
                    reputation_label: record.reputation_label.as_deref(),
                    reputation_delta: record.reputation_delta,
                    reputation_tier: record.reputation_tier,
                    reputation_weight_bps: record.reputation_weight_bps,
                    reputation_score_bps: record.reputation_score_bps,
                    reputation_rank_ordinal: record.reputation_rank_ordinal,
                    reputation_gap_bps_from_best: record.reputation_gap_bps_from_best,
                }
            })
            .collect();
        #[cfg(test)]
        AUDIT_QUERY_NATIVE_CALLS.with(|calls| calls.set(calls.get() + 1));
        encode_output(&hits, &records, out.provenance_fingerprint.as_deref())
            .map_err(|error| anyhow!("native audit query serialization failed: {error}"))
    }
}

#[cfg(all(test, worker_decisions_hia))]
std::thread_local! {
    static AUDIT_QUERY_NATIVE_CALLS: std::cell::Cell<u64> = const { std::cell::Cell::new(0) };
}

pub(crate) fn handle_query_audit(
    output_file: PathBuf,
    task_id: Option<u64>,
    provenance_fingerprint: Option<String>,
) -> Result<()> {
    if task_id.is_some() == provenance_fingerprint.is_some() {
        return Err(anyhow!(
            "query-audit requires exactly one filter: --task-id or --provenance-fingerprint"
        ));
    }

    let index_file = audit_export_index_path(&output_file);
    if !index_file.exists() {
        return Err(anyhow!(
            "query-audit missing index file: {}",
            index_file.display()
        ));
    }

    if detect_audit_export_format(&output_file) != AuditExportFormat::Jsonl {
        return Err(anyhow!(
            "query-audit only supports JSONL audit exports: {}",
            output_file.display()
        ));
    }

    let mut exports = Vec::new();
    for line in artifact::read(&output_file)?.lines() {
        if line.trim().is_empty() {
            continue;
        }
        exports.push(serde_json::from_str::<EnterpriseAuditExportRecord>(line)?);
    }
    let index: AuditExportIndex = serde_json::from_str(&artifact::read(&index_file)?)?;
    validate_audit_export_index(&index, exports.len())?;

    let (hit_indexes, records, normalized_fp) = if let Some(task_id) = task_id {
        let key = task_id.to_string();
        let hits = index.by_task_id.get(&key).cloned().unwrap_or_default();
        let rows: Vec<EnterpriseAuditExportRecord> =
            query_audit_export_by_task_id(&exports, &index, task_id)
                .into_iter()
                .cloned()
                .collect();
        (hits, rows, None)
    } else {
        let raw = provenance_fingerprint.expect("checked above");
        let normalized = normalize_provenance_fingerprint_lookup(raw.as_str())
            .ok_or_else(|| anyhow!("invalid provenance fingerprint filter"))?;
        let hits = index
            .by_provenance_fingerprint
            .get(&normalized)
            .cloned()
            .unwrap_or_default();
        let rows: Vec<EnterpriseAuditExportRecord> =
            query_audit_export_by_provenance_fingerprint(&exports, &index, &normalized)
                .into_iter()
                .cloned()
                .collect();
        (hits, rows, Some(normalized))
    };

    let out = QueryAuditOutput {
        hit_indexes,
        records: records.into_iter().map(QueryAuditRecord::from).collect(),
        provenance_fingerprint: normalized_fp,
    };
    println!("{}", serialize_constructed_query_audit_output(&out)?);
    Ok(())
}

#[cfg(all(test, worker_decisions_hia))]
mod native_audit_display_tests {
    use super::*;

    fn record() -> MessageIngressRecord {
        serde_json::from_value(serde_json::json!({
            "request_id": "display|鏈\r\n\0😀",
            "task_id": u64::MAX,
            "channel": "fixture",
            "user_id": "local-test",
            "session_id": "native-audit-display",
            "text": "complete display conversion fixture",
            "idempotency_key": "native-audit-display",
            "status": "reveal_submitted",
            "created_at_unix_ms": 7,
            "provider_request_id": "  request-鏈  ",
            "provenance_schema_version": "LLM.v2",
            "llm_provenance": {
                "provider": " Provider A ",
                "model": " Model B ",
                "adapter": " Adapter C ",
                "agent_protocol": "A2A",
                "compliance_profile": "CN-PII-RESTRICTED"
            },
            "reputation_delta": -1
        }))
        .unwrap()
    }

    fn set_label(rec: &mut MessageIngressRecord, field: usize, value: Option<String>) {
        let provenance = rec.llm_provenance.as_mut().unwrap();
        match field {
            0 => provenance.provider = value,
            1 => provenance.model = value,
            2 => provenance.adapter = value,
            _ => panic!("invalid display fixture field"),
        }
    }

    fn label(export: &EnterpriseAuditExportRecord, field: usize) -> Option<&str> {
        match field {
            0 => export.provider.as_deref(),
            1 => export.model.as_deref(),
            2 => export.adapter.as_deref(),
            _ => panic!("invalid display fixture field"),
        }
    }

    fn compare(rec: &MessageIngressRecord) -> EnterpriseAuditExportRecord {
        let original = to_enterprise_audit_export_original(rec);
        let calls = AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get());
        let selected = to_enterprise_audit_export(rec);
        assert_eq!(
            AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get()),
            calls + 1,
            "the ordinary dispatcher must use the selected converter"
        );
        assert_eq!(selected, original);
        assert_eq!(
            serde_json::to_value(&selected)
                .unwrap()
                .as_object()
                .unwrap()
                .len(),
            18
        );
        assert_eq!(
            serde_json::to_vec(&selected).unwrap(),
            serde_json::to_vec(&original).unwrap()
        );

        // These are the complete records supplied to the production index and
        // renderers, including duplicate row ordinals and derived provenance.
        let original_rows = [original.clone(), original];
        let selected_rows = [selected.clone(), selected.clone()];
        assert_eq!(selected_rows, original_rows);
        let jsonl = |rows: &[EnterpriseAuditExportRecord]| {
            let mut output = Vec::new();
            for row in rows {
                output.extend_from_slice(serde_json::to_string(row).unwrap().as_bytes());
                output.push(b'\n');
            }
            output
        };
        assert_eq!(jsonl(&selected_rows), jsonl(&original_rows));
        assert_eq!(
            render_enterprise_audit_markdown(&selected_rows),
            render_enterprise_audit_markdown_original(&original_rows)
        );
        let selected_index = build_audit_export_index(&selected_rows);
        let original_index = build_audit_export_index(&original_rows);
        validate_audit_export_index(&selected_index, selected_rows.len()).unwrap();
        assert_eq!(selected_index, original_index);
        assert_eq!(
            serde_json::to_string_pretty(&selected_index).unwrap(),
            serde_json::to_string_pretty(&original_index).unwrap()
        );
        assert_eq!(
            selected_index
                .by_task_id
                .get(&rec.task_id.to_string())
                .map(Vec::as_slice),
            Some([0, 1].as_slice())
        );
        selected
    }

    #[test]
    fn selected_audit_display_optional_aliases_and_ascii_labels_match_complete_exports() {
        for (schema, expected) in [
            (None, None),
            (Some(""), None),
            (Some("LLM.v1"), Some("llm.v1")),
            (Some("llm1"), Some("llm.v1")),
            (Some(" L L_M/V.2 "), Some("llm.v2")),
            (Some("l/🧾l_m\0v.2"), Some("llm.v2")),
            (Some("LLMv3"), None),
            (Some("ＬＬＭ2"), None),
        ] {
            for has_provenance in [false, true] {
                let mut rec = record();
                rec.provenance_schema_version = schema.map(str::to_string);
                if !has_provenance {
                    rec.llm_provenance = None;
                }
                let output = compare(&rec);
                assert_eq!(output.provenance_schema_version.as_deref(), expected);
                let v2 = has_provenance && expected == Some("llm.v2");
                assert_eq!(output.agent_protocol.as_deref(), v2.then_some("a2a"));
                assert_eq!(
                    output.compliance_profile.as_deref(),
                    v2.then_some("cn-pii-restricted")
                );
                assert_eq!(
                    output.provenance_fingerprint.is_some(),
                    has_provenance && expected.is_some()
                );
            }
        }
        for (value, expected) in [
            (None, None),
            (Some(""), None),
            (Some("  \t\n"), None),
            (Some(" Keep Case !\"\\|[]{} "), Some("Keep Case !\"\\|[]{}")),
            (Some("a B  c!"), Some("a B  c!")),
        ] {
            let mut rec = record();
            rec.reputation_delta = Some(i32::MIN);
            for field in 0..3 {
                set_label(&mut rec, field, value.map(str::to_string));
            }
            let output = compare(&rec);
            for field in 0..3 {
                assert_eq!(label(&output, field), expected);
            }
        }
        let printable: String = (0x20u8..=0x7e).map(char::from).collect();
        let value = format!("A{printable}Z");
        let mut rec = record();
        set_label(&mut rec, 1, Some(value.clone()));
        assert_eq!(compare(&rec).model, Some(value));
    }

    #[test]
    fn selected_audit_display_unicode_whitespace_and_invalid_characters_match_complete_exports() {
        let whitespace = [
            9, 10, 11, 12, 13, 32, 0x85, 0xa0, 0x1680, 0x2000, 0x2001, 0x2002, 0x2003, 0x2004,
            0x2005, 0x2006, 0x2007, 0x2008, 0x2009, 0x200a, 0x2028, 0x2029, 0x202f, 0x205f, 0x3000,
        ];
        for code in whitespace {
            let space = char::from_u32(code).unwrap();
            for field in 0..3 {
                let mut rec = record();
                set_label(&mut rec, field, Some(format!("{space}Keep Case !{space}")));
                assert_eq!(label(&compare(&rec), field), Some("Keep Case !"));
                set_label(&mut rec, field, Some(format!("A{space}B")));
                assert_eq!(label(&compare(&rec), field), (code == 32).then_some("A B"));
                set_label(&mut rec, field, Some(space.to_string()));
                assert_eq!(label(&compare(&rec), field), None);
            }
        }
        for code in [
            0, 0x1c, 0x1d, 0x1e, 0x1f, 0x7f, 0xfeff, 0x180e, 0x200b, 0x2060,
        ] {
            let disallowed = char::from_u32(code).unwrap();
            for field in 0..3 {
                let mut rec = record();
                for value in [
                    format!("{disallowed}Keep{disallowed}"),
                    format!("A{disallowed}B"),
                ] {
                    set_label(&mut rec, field, Some(value));
                    assert_eq!(label(&compare(&rec), field), None);
                }
            }
        }
    }

    #[test]
    fn selected_audit_display_trimmed_length_boundaries_match_complete_exports() {
        for (field, maximum) in [(0, 64), (1, 128), (2, 64)] {
            for length in [0, 1, maximum - 1, maximum, maximum + 1] {
                let value = "X".repeat(length);
                let mut rec = record();
                rec.reputation_delta = None;
                set_label(&mut rec, field, Some(format!("\u{3000}{value}\u{85}")));
                let output = compare(&rec);
                assert_eq!(
                    label(&output, field),
                    (length > 0 && length <= maximum).then_some(value.as_str())
                );
            }
        }
    }

    #[test]
    fn selected_audit_display_wide_original_values_match_complete_exports() {
        for bytes in [(1usize << 20) + 1, (17usize << 20) + 1] {
            let padding = "\u{3000}".repeat(bytes.div_ceil(3));
            assert!(padding.len() >= bytes);
            for (field, maximum) in [(0, 64), (1, 128), (2, 64)] {
                let label_value = "K".repeat(maximum);
                let value = format!("{padding}{label_value}{padding}");
                assert!(value.len() > bytes);
                let mut rec = record();
                set_label(&mut rec, field, Some(value));
                assert_eq!(label(&compare(&rec), field), Some(label_value.as_str()));
            }

            let mut schema = "!🧾\0-_".repeat(bytes / 8 + 1);
            assert!(schema.len() > bytes);
            schema.push_str("L-L_M/v.2");
            let mut rec = record();
            rec.provenance_schema_version = Some(schema);
            let output = compare(&rec);
            assert_eq!(output.provenance_schema_version.as_deref(), Some("llm.v2"));
            assert_eq!(output.agent_protocol.as_deref(), Some("a2a"));
            assert_eq!(
                output.compliance_profile.as_deref(),
                Some("cn-pii-restricted")
            );
            assert!(output.provenance_fingerprint.is_some());
            rec.provenance_schema_version.as_mut().unwrap().push('X');
            let output = compare(&rec);
            assert_eq!(output.provenance_schema_version, None);
            assert_eq!(output.agent_protocol, None);
            assert_eq!(output.compliance_profile, None);
            assert_eq!(output.provenance_fingerprint, None);

            let mut rec = record();
            set_label(&mut rec, 1, Some("m".repeat(bytes)));
            assert_eq!(compare(&rec).model, None);
        }
    }
}

#[cfg(all(test, worker_decisions_hia))]
mod native_audit_index_tests {
    use super::*;

    fn record(index: usize, status: &str) -> MessageIngressRecord {
        serde_json::from_value(serde_json::json!({
            "request_id": format!("index|鏈\n\0{}", index % 3),
            "task_id": ([2, 10, 20, u64::MAX, 0, 1][index % 6]),
            "channel": "fixture",
            "user_id": "local-test",
            "session_id": "native-audit-index",
            "text": "complete index fixture",
            "idempotency_key": format!("native-audit-index-{index}"),
            "status": status,
            "created_at_unix_ms": index,
            "provider_request_id": format!(" request-{index} "),
            "provenance_schema_version": if index.is_multiple_of(5) { "llm1" } else { "LLM/v2" },
            "llm_provenance": {
                "provider": ([" Acme ", "Acme West", "Acme!", "acme", "A\"\\B"][index % 5]),
                "model": if index.is_multiple_of(7) { String::new() } else { "M".repeat(128) },
                "adapter": "local",
                "agent_protocol": if index.is_multiple_of(3) { "A2A" } else { "MCP" },
                "compliance_profile": if index.is_multiple_of(5) { "  " } else { "AUDIT_READONLY_V1" }
            },
            "reputation_delta": (index % 11) as i32 - 5
        }))
        .unwrap()
    }

    fn reset_stages() {
        AUDIT_INDEX_NATIVE_STAGES.with(|stages| stages.borrow_mut().clear());
    }

    fn stages() -> Vec<&'static str> {
        AUDIT_INDEX_NATIVE_STAGES.with(|stages| stages.borrow().clone())
    }

    fn compare(exports: &[EnterpriseAuditExportRecord]) {
        let original = build_audit_export_index(exports);
        reset_stages();
        let prepared = prepare_export_audit_index(exports).unwrap();
        assert_eq!(stages(), ["group"]);
        assert!(
            prepared.index == original,
            "native complete canonical index differs from the preserved original builder"
        );
        validate_audit_export_index(&prepared.index, exports.len()).unwrap();
        if let Some(first) = exports.first() {
            assert_eq!(
                query_audit_export_by_task_id(exports, prepared.for_query(), first.task_id),
                query_audit_export_by_task_id(exports, &original, first.task_id)
            );
            if let Some(fingerprint) = first.provenance_fingerprint.as_deref() {
                assert_eq!(
                    query_audit_export_by_provenance_fingerprint(
                        exports,
                        &prepared.index,
                        fingerprint,
                    ),
                    query_audit_export_by_provenance_fingerprint(exports, &original, fingerprint)
                );
            }
        }
        let json = prepared.serialize_pretty().unwrap();
        assert!(
            json == serde_json::to_string_pretty(&original).unwrap(),
            "native entire pretty JSON differs from the original serde output"
        );
        assert!(!json.ends_with('\n'));
        assert_eq!(
            stages(),
            if exports.is_empty() {
                vec!["group", "serialize"]
            } else {
                vec!["group", "query", "serialize"]
            }
        );
    }

    fn original_exports(records: &[MessageIngressRecord]) -> Vec<EnterpriseAuditExportRecord> {
        records
            .iter()
            .filter(|record| {
                matches!(
                    record.status.as_str(),
                    "reveal_submitted" | "rejected" | "failed_submission" | "failed_adapter"
                )
            })
            .map(to_enterprise_audit_export_original)
            .collect()
    }

    fn write_journal(path: &Path, records: &[MessageIngressRecord]) {
        let mut bytes = Vec::new();
        for record in records {
            bytes.extend_from_slice(&serde_json::to_vec(record).unwrap());
            bytes.push(b'\n');
        }
        fs::write(path, bytes).unwrap();
    }

    fn expected_export(exports: &[EnterpriseAuditExportRecord], markdown: bool) -> Vec<u8> {
        if markdown {
            render_enterprise_audit_markdown_original(exports).into_bytes()
        } else {
            let mut bytes = Vec::new();
            for export in exports {
                bytes.extend_from_slice(&serde_json::to_vec(export).unwrap());
                bytes.push(b'\n');
            }
            bytes
        }
    }

    #[test]
    fn selected_audit_index_canonical_maps_and_leaf_boundaries_match_original() {
        let statuses = [
            "rejected",
            "failed_adapter",
            "failed_submission",
            "reveal_submitted",
        ];
        let exports: Vec<_> = (0..257)
            .map(|i| to_enterprise_audit_export(&record(i, statuses[i % 4])))
            .collect();
        for count in [0, 1, 63, 64, 65, 127, 128, 129, 255, 256, 257] {
            compare(&exports[..count]);
        }
        let original = build_audit_export_index(&exports);
        let keys: Vec<_> = original.by_task_id.keys().map(String::as_str).collect();
        assert_eq!(keys, ["0", "1", "10", "18446744073709551615", "2", "20"]);
        assert!(original.by_provider.contains_key("A\"\\B"));
        assert!(original.by_status_phase.contains_key("active"));
        assert!(original.by_status_phase.contains_key("terminal"));
        assert_eq!(original.total_records, 257);
    }

    #[test]
    fn selected_audit_index_full_100000_row_domain_matches_complete_original() {
        let base = to_enterprise_audit_export(&record(1, "rejected"));
        let provider = "P".repeat(64);
        let model = "M".repeat(128);
        let compliance = format!("c{}-001", "a".repeat(59));
        let exports: Vec<_> = (0..100_000)
            .map(|i| {
                let mut export = base.clone();
                export.task_id = if i == 0 {
                    u64::MAX
                } else {
                    (99_999 - i) as u64
                };
                export.status = [
                    "rejected",
                    "failed_adapter",
                    "failed_submission",
                    "reveal_submitted",
                ][i % 4]
                    .to_owned();
                export.provider = Some(provider.clone());
                export.model = Some(model.clone());
                export.agent_protocol = Some(if i % 2 == 0 { "a2a" } else { "mcp" }.into());
                export.compliance_profile = Some(compliance.clone());
                export
            })
            .collect();
        assert_eq!(exports.len(), 100_000);
        assert!(exports.iter().all(|export| {
            export
                .provenance_fingerprint
                .as_ref()
                .is_some_and(|value| value.len() == 64)
        }));
        compare(&exports);
    }

    #[test]
    fn selected_audit_index_actual_handler_keeps_complete_files_and_query_order() {
        let directory = tempfile::tempdir().unwrap();
        let ingress = directory.path().join("ingress.jsonl");
        let statuses = [
            "pending",
            "rejected",
            "failed_adapter",
            "failed_submission",
            "reveal_submitted",
            "Rejected",
            "rejected ",
            "已拒绝",
            "rejected\0",
        ];
        let records: Vec<_> = (0..300)
            .map(|i| record(i, statuses[i % statuses.len()]))
            .collect();
        let expected = original_exports(&records);
        assert!(expected.len() > 128);
        write_journal(&ingress, &records);
        for (extension, markdown) in [("jsonl", false), ("md", true)] {
            let output = directory.path().join(format!("audit.{extension}"));
            reset_stages();
            handle_export_audit(ingress.clone(), output.clone()).unwrap();
            assert_eq!(stages(), ["group", "query", "serialize"]);
            assert_eq!(
                fs::read(&output).unwrap(),
                expected_export(&expected, markdown)
            );
            assert_eq!(
                fs::read(audit_export_index_path(&output)).unwrap(),
                serde_json::to_vec_pretty(&build_audit_export_index(&expected)).unwrap()
            );
        }
    }

    #[test]
    fn selected_audit_index_empty_and_write_failure_keep_original_phase_order() {
        let directory = tempfile::tempdir().unwrap();
        let ingress = directory.path().join("ingress.jsonl");
        for (case, records) in [
            ("empty", Vec::new()),
            (
                "excluded",
                vec![record(0, "pending"), record(1, "Rejected")],
            ),
        ] {
            write_journal(&ingress, &records);
            for (extension, markdown) in [("jsonl", false), ("md", true)] {
                let output = directory.path().join(format!("{case}.{extension}"));
                reset_stages();
                handle_export_audit(ingress.clone(), output.clone()).unwrap();
                assert_eq!(stages(), ["group", "serialize"]);
                assert_eq!(fs::read(&output).unwrap(), expected_export(&[], markdown));
                let bytes = fs::read(audit_export_index_path(&output)).unwrap();
                assert_eq!(bytes.len(), 236);
                assert_eq!(
                    bytes,
                    serde_json::to_vec_pretty(&build_audit_export_index(&[])).unwrap()
                );
            }
        }
        let records = [record(0, "rejected"), record(1, "failed_adapter")];
        let expected = original_exports(&records);
        write_journal(&ingress, &records);
        for (extension, markdown) in [("jsonl", false), ("md", true)] {
            let output = directory.path().join(format!("failure.{extension}"));
            let index_path = audit_export_index_path(&output);
            fs::create_dir(&index_path).unwrap();
            reset_stages();
            assert!(handle_export_audit(ingress.clone(), output.clone()).is_err());
            assert_eq!(stages(), ["group", "query", "serialize"]);
            assert_eq!(
                fs::read(&output).unwrap(),
                expected_export(&expected, markdown)
            );
            assert!(index_path.is_dir());
            assert_eq!(fs::read_dir(index_path).unwrap().count(), 0);
        }
    }
}

#[cfg(all(test, worker_decisions_hia))]
mod native_audit_jsonl_consumer_tests {
    use super::*;

    fn row() -> EnterpriseAuditExportRecord {
        EnterpriseAuditExportRecord {
            request_id: "request|链\r\n😀\0".to_string(),
            task_id: 0,
            status: "status|é\r\n\0".to_string(),
            provider_request_id: None,
            provenance_schema_version: None,
            provenance_fingerprint: None,
            provider: None,
            model: None,
            adapter: None,
            agent_protocol: None,
            compliance_profile: None,
            reputation_label: None,
            reputation_delta: None,
            reputation_tier: None,
            reputation_weight_bps: None,
            reputation_score_bps: None,
            reputation_rank_ordinal: None,
            reputation_gap_bps_from_best: None,
        }
    }

    fn compare(row: &EnterpriseAuditExportRecord) -> String {
        let selected = serialize_enterprise_audit_jsonl_selected(row).unwrap();
        let original = serde_json::to_string(row).unwrap();
        assert_eq!(selected, original);
        assert!(!selected.as_bytes().contains(&b'\n'));
        assert!(!selected.as_bytes().contains(&b'\r'));
        assert_eq!(
            serde_json::from_str::<EnterpriseAuditExportRecord>(&selected).unwrap(),
            *row
        );
        assert_eq!(
            serde_json::from_str::<serde_json::Value>(&selected)
                .unwrap()
                .as_object()
                .unwrap()
                .len(),
            18
        );
        selected
    }

    fn ingress(request_id: &str, status: &str, task_id: u64) -> MessageIngressRecord {
        serde_json::from_value(serde_json::json!({
            "request_id": request_id,
            "task_id": task_id,
            "channel": "cli",
            "user_id": "jsonl-consumer",
            "session_id": "session",
            "text": "input",
            "idempotency_key": "key",
            "status": status,
            "created_at_unix_ms": 0,
            "provider_request_id": "request-1",
            "provenance_schema_version": " LLM_v2 ",
            "llm_provenance": {
                "provider": " Provider ",
                "model": " Model ",
                "adapter": " Adapter ",
                "agent_protocol": "MCP",
                "compliance_profile": "profile-v1"
            },
            "reputation_delta": 3
        }))
        .unwrap()
    }

    fn journal_bytes(records: &[MessageIngressRecord]) -> Vec<u8> {
        let mut bytes = Vec::new();
        for record in records {
            bytes.extend_from_slice(&serde_json::to_vec(record).unwrap());
            bytes.push(b'\n');
        }
        bytes
    }

    fn original_jsonl(records: &[EnterpriseAuditExportRecord]) -> Vec<u8> {
        let mut bytes = Vec::new();
        for record in records {
            bytes.extend_from_slice(serde_json::to_string(record).unwrap().as_bytes());
            bytes.push(b'\n');
        }
        bytes
    }

    fn reset_selected_rows() {
        AUDIT_JSONL_SELECTED_ROWS.with(|rows| rows.set(0));
    }

    fn selected_rows() -> u64 {
        AUDIT_JSONL_SELECTED_ROWS.with(|rows| rows.get())
    }

    #[test]
    fn selected_audit_jsonl_matches_all_fields_options_and_integer_domains() {
        let absent = row();
        let mut empty = row();
        let mut escaped = row();
        for (record, value) in [(&mut empty, ""), (&mut escaped, "\"\\/\r\n\0é链😀")] {
            for field in [
                &mut record.provider_request_id,
                &mut record.provenance_schema_version,
                &mut record.provenance_fingerprint,
                &mut record.provider,
                &mut record.model,
                &mut record.adapter,
                &mut record.agent_protocol,
                &mut record.compliance_profile,
                &mut record.reputation_label,
            ] {
                *field = Some(value.to_string());
            }
        }
        assert_ne!(compare(&absent), compare(&empty));
        compare(&escaped);

        for mask in 0u16..512 {
            let mut record = row();
            for (bit, field) in [
                &mut record.provider_request_id,
                &mut record.provenance_schema_version,
                &mut record.provenance_fingerprint,
                &mut record.provider,
                &mut record.model,
                &mut record.adapter,
                &mut record.agent_protocol,
                &mut record.compliance_profile,
                &mut record.reputation_label,
            ]
            .into_iter()
            .enumerate()
            {
                *field = (mask & (1u16 << bit) != 0).then(|| {
                    if bit.is_multiple_of(2) {
                        String::new()
                    } else {
                        format!("field-{bit}:\"\\/\0\r\né链😀")
                    }
                });
            }
            compare(&record);
        }

        for mask in 0u8..64 {
            for (delta, tier, weight, score, rank, gap) in [
                (i32::MIN, 0, 0, i32::MIN, 0, i32::MIN),
                (0, u8::MAX, u16::MAX, 0, u8::MAX, 0),
                (i32::MAX, 1, 1, i32::MAX, 1, i32::MAX),
            ] {
                let mut record = row();
                record.task_id = u64::from(mask).wrapping_mul(0x0101_0101_0101_0101);
                record.reputation_delta = (mask & 1 != 0).then_some(delta);
                record.reputation_tier = (mask & 2 != 0).then_some(tier);
                record.reputation_weight_bps = (mask & 4 != 0).then_some(weight);
                record.reputation_score_bps = (mask & 8 != 0).then_some(score);
                record.reputation_rank_ordinal = (mask & 16 != 0).then_some(rank);
                record.reputation_gap_bps_from_best = (mask & 32 != 0).then_some(gap);
                compare(&record);
            }
        }
        for byte in u8::MIN..=u8::MAX {
            let mut record = row();
            record.reputation_tier = Some(byte);
            record.reputation_rank_ordinal = Some(byte ^ 0xad);
            compare(&record);
        }
        for task_id in [
            0,
            1,
            9,
            10,
            99,
            100,
            u64::from(u32::MAX),
            u64::from(u32::MAX) + 1,
            1 << 63,
            u64::MAX - 1,
            u64::MAX,
        ] {
            let mut record = row();
            record.task_id = task_id;
            compare(&record);
        }
    }

    #[test]
    fn selected_audit_jsonl_preserves_utf8_escaping_and_large_typed_fields() {
        let mut alphabet: String = (0u8..=127).map(char::from).collect();
        alphabet.push_str("é链😀\u{80}\u{7ff}\u{800}\u{d7ff}\u{e000}\u{ffff}");
        alphabet.push_str("\u{10000}\u{10ffff}\u{2028}\u{2029}");
        let mut record = row();
        record.request_id = alphabet.clone();
        record.status = alphabet.clone();
        for field in [
            &mut record.provider_request_id,
            &mut record.provenance_schema_version,
            &mut record.provenance_fingerprint,
            &mut record.provider,
            &mut record.model,
            &mut record.adapter,
            &mut record.agent_protocol,
            &mut record.compliance_profile,
            &mut record.reputation_label,
        ] {
            *field = Some(alphabet.clone());
        }
        compare(&record);

        let edge = 1 << 20;
        let mut request_id = "q".repeat(edge - 1);
        request_id.push('é');
        request_id.push_str(&alphabet);
        assert_eq!(&request_id.as_bytes()[edge - 1..edge + 1], "é".as_bytes());
        let mut large = row();
        large.request_id = request_id;
        large.task_id = u64::MAX;
        large.model = Some("m".repeat((17 << 20) + 1) + &alphabet);
        large.reputation_delta = Some(i32::MIN);
        large.reputation_tier = Some(u8::MAX);
        large.reputation_weight_bps = Some(u16::MAX);
        large.reputation_score_bps = Some(i32::MAX);
        large.reputation_rank_ordinal = Some(u8::MAX);
        large.reputation_gap_bps_from_best = Some(i32::MIN);
        let encoded = compare(&large);
        assert!(encoded.len() > 18 << 20);
    }

    #[test]
    fn selected_audit_jsonl_handler_preserves_order_duplicates_formats_and_index() {
        let directory = tempfile::tempdir().unwrap();
        let ingress_file = directory.path().join("ingress.jsonl");
        let first = ingress("same|链\n😀\0", "reveal_submitted", u64::MAX);
        let records = vec![
            first.clone(),
            ingress("excluded", "queued", 3),
            ingress("second", "failed_adapter", 0),
            first,
        ];
        fs::write(&ingress_file, journal_bytes(&records)).unwrap();
        let exports = collect_audit_exports_original(records.clone());
        assert_eq!(exports.len(), 3);
        assert_eq!(exports[0], exports[2]);
        let output = directory.path().join("new-parent/audit.jsonl");
        reset_selected_rows();
        handle_export_audit(ingress_file.clone(), output.clone()).unwrap();
        assert_eq!(selected_rows(), exports.len() as u64);
        assert_eq!(fs::read(&output).unwrap(), original_jsonl(&exports));
        assert_eq!(
            fs::read(audit_export_index_path(&output)).unwrap(),
            serde_json::to_vec_pretty(&build_audit_export_index(&exports)).unwrap()
        );

        let markdown = directory.path().join("audit.MARKDOWN");
        reset_selected_rows();
        handle_export_audit(ingress_file.clone(), markdown.clone()).unwrap();
        assert_eq!(selected_rows(), 0);
        assert_eq!(
            fs::read(&markdown).unwrap(),
            render_enterprise_audit_markdown_original(&exports).as_bytes()
        );
        assert_eq!(
            fs::read(audit_export_index_path(&markdown)).unwrap(),
            serde_json::to_vec_pretty(&build_audit_export_index(&exports)).unwrap()
        );

        fs::write(&ingress_file, b"").unwrap();
        reset_selected_rows();
        handle_export_audit(ingress_file, output.clone()).unwrap();
        assert_eq!(selected_rows(), 0);
        assert!(fs::read(&output).unwrap().is_empty());
        assert_eq!(
            fs::read(audit_export_index_path(&output)).unwrap(),
            serde_json::to_vec_pretty(&build_audit_export_index(&[])).unwrap()
        );
    }

    #[test]
    fn selected_audit_jsonl_handler_retains_input_and_write_failure_order() {
        let directory = tempfile::tempdir().unwrap();
        let ingress_file = directory.path().join("ingress.jsonl");
        let records = vec![
            ingress("first", "rejected", 1),
            ingress("second", "failed_submission", 2),
        ];
        let valid = journal_bytes(&records);
        let mut invalid_json = valid.clone();
        invalid_json.extend_from_slice(b"{\n");
        let mut invalid_utf8 = valid.clone();
        invalid_utf8.extend_from_slice(b"\xff\n");
        let utf8_error = std::str::from_utf8(&invalid_utf8).unwrap_err().to_string();
        let mut incomplete = valid.clone();
        assert_eq!(incomplete.pop(), Some(b'\n'));
        let capacity = "{}\n".repeat(crate::worker_journal::MAX_LOG_RECORDS + 1);
        let cases = [
            (
                "late-json",
                invalid_json,
                "invalid worker journal record".to_string(),
            ),
            ("late-utf8", invalid_utf8, utf8_error),
            (
                "incomplete",
                incomplete,
                "incomplete worker journal record".to_string(),
            ),
            (
                "record-capacity",
                capacity.into_bytes(),
                "worker journal record capacity".to_string(),
            ),
        ];
        for (name, bytes, expected_error) in cases {
            fs::write(&ingress_file, bytes).unwrap();
            let absent = directory.path().join(name).join("absent/audit.jsonl");
            reset_selected_rows();
            let error = handle_export_audit(ingress_file.clone(), absent.clone()).unwrap_err();
            assert_eq!(error.to_string(), expected_error);
            assert_eq!(selected_rows(), 0);
            assert!(!absent.parent().unwrap().exists());
            assert!(!audit_export_index_path(&absent).exists());

            let existing = directory.path().join(name).join("existing/audit.jsonl");
            fs::create_dir_all(existing.parent().unwrap()).unwrap();
            let index = audit_export_index_path(&existing);
            fs::write(&existing, b"existing output\n").unwrap();
            fs::write(&index, b"existing index\n").unwrap();
            reset_selected_rows();
            let error = handle_export_audit(ingress_file.clone(), existing.clone()).unwrap_err();
            assert_eq!(error.to_string(), expected_error);
            assert_eq!(selected_rows(), 0);
            assert_eq!(fs::read(&existing).unwrap(), b"existing output\n");
            assert_eq!(fs::read(&index).unwrap(), b"existing index\n");
        }
        let oversized = fs::File::create(&ingress_file).unwrap();
        oversized
            .set_len(crate::worker_journal::MAX_LOG_BYTES + 1)
            .unwrap();
        drop(oversized);
        let absent = directory.path().join("byte-capacity/absent/audit.jsonl");
        reset_selected_rows();
        let error = handle_export_audit(ingress_file.clone(), absent.clone()).unwrap_err();
        assert_eq!(error.to_string(), "worker journal byte capacity");
        assert_eq!(selected_rows(), 0);
        assert!(!absent.parent().unwrap().exists());

        fs::write(&ingress_file, valid).unwrap();
        let directory_output = directory.path().join("directory-output");
        fs::create_dir(&directory_output).unwrap();
        let index = audit_export_index_path(&directory_output);
        fs::write(&index, b"index before open failure\n").unwrap();
        reset_selected_rows();
        let error = handle_export_audit(ingress_file.clone(), directory_output).unwrap_err();
        assert!(error.downcast_ref::<std::io::Error>().is_some());
        assert_eq!(selected_rows(), 0);
        assert_eq!(fs::read(&index).unwrap(), b"index before open failure\n");

        #[cfg(target_os = "linux")]
        {
            use std::io::Read;
            use std::os::unix::fs::OpenOptionsExt;

            let output = directory.path().join("full-device.jsonl");
            std::os::unix::fs::symlink("/dev/full", &output).unwrap();
            let index = audit_export_index_path(&output);
            fs::write(&index, b"index before write failure\n").unwrap();
            reset_selected_rows();
            let error = handle_export_audit(ingress_file.clone(), output).unwrap_err();
            assert_eq!(
                error
                    .downcast_ref::<std::io::Error>()
                    .unwrap()
                    .raw_os_error(),
                Some(28)
            );
            assert_eq!(selected_rows(), 1);
            assert_eq!(fs::read(index).unwrap(), b"index before write failure\n");

            // A real FIFO reader consumes the first complete line and closes.
            // The large second row then fails its write; the third row must
            // never be encoded and the existing index must remain unchanged.
            let first = ingress("first-complete", "rejected", 11);
            let mut second = ingress("large-second", "failed_submission", 12);
            second.request_id = "q".repeat((17 << 20) + 1);
            let third = ingress("not-encoded", "failed_adapter", 13);
            let expected_first =
                original_jsonl(&collect_audit_exports_original(vec![first.clone()]));
            fs::write(&ingress_file, journal_bytes(&[first, second, third])).unwrap();
            let fifo = directory.path().join("late-write.jsonl");
            rustix::fs::mkfifoat(
                rustix::fs::CWD,
                &fifo,
                rustix::fs::Mode::RUSR | rustix::fs::Mode::WUSR,
            )
            .unwrap();
            let mut reader_file = fs::OpenOptions::new()
                .read(true)
                .custom_flags(rustix::fs::OFlags::NONBLOCK.bits() as i32)
                .open(&fifo)
                .unwrap();
            let index = audit_export_index_path(&fifo);
            fs::write(&index, b"index before late write failure\n").unwrap();
            let reader = std::thread::spawn(move || {
                let deadline = std::time::Instant::now() + std::time::Duration::from_secs(30);
                let mut prefix = Vec::new();
                let mut byte = [0u8; 1];
                loop {
                    assert!(
                        std::time::Instant::now() < deadline,
                        "FIFO fixture deadline"
                    );
                    match reader_file.read(&mut byte) {
                        Ok(1) => {
                            prefix.push(byte[0]);
                            if byte[0] == b'\n' {
                                return prefix;
                            }
                        }
                        Ok(0) => std::thread::sleep(std::time::Duration::from_millis(1)),
                        Ok(_) => unreachable!("one-byte FIFO read exceeded its buffer"),
                        Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                            std::thread::sleep(std::time::Duration::from_millis(1));
                        }
                        Err(error) if error.kind() == std::io::ErrorKind::Interrupted => continue,
                        Err(error) => panic!("FIFO fixture read failed: {error}"),
                    }
                }
            });
            reset_selected_rows();
            let result = handle_export_audit(ingress_file, fifo);
            let received_first = reader.join().unwrap();
            let error = result.unwrap_err();
            assert_eq!(received_first, expected_first);
            assert_eq!(
                error.downcast_ref::<std::io::Error>().unwrap().kind(),
                std::io::ErrorKind::BrokenPipe
            );
            assert_eq!(selected_rows(), 2);
            assert_eq!(
                fs::read(index).unwrap(),
                b"index before late write failure\n"
            );
        }
    }
}

#[cfg(all(test, worker_decisions_hia))]
mod native_audit_provenance_tests {
    use super::*;

    const WHITESPACE: &[u32] = &[
        0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x20, 0x85, 0xa0, 0x1680, 0x2000, 0x2001, 0x2002, 0x2003,
        0x2004, 0x2005, 0x2006, 0x2007, 0x2008, 0x2009, 0x200a, 0x2028, 0x2029, 0x202f, 0x205f,
        0x3000,
    ];
    const FILLERS: &[u32] = &[
        0xfeff, 0x200b, 0x200c, 0x200d, 0x200e, 0x200f, 0x061c, 0x2060, 0x2061, 0x2062, 0x2063,
        0x2064, 0x2066, 0x2067, 0x2068, 0x2069, 0x00ad, 0x034f, 0x180e, 0xfe0e, 0xfe0f,
    ];

    fn record(index: usize) -> MessageIngressRecord {
        let task_id = [2, 10, 20, u64::MAX, 0, 1][index % 6];
        let status = [
            "reveal_submitted",
            "rejected",
            "failed_submission",
            "failed_adapter",
        ][index % 4];
        let delta = [i32::MIN, -2, -1, 0, 1, 2, i32::MAX][index % 7];
        serde_json::from_value(serde_json::json!({
            "request_id": format!("provenance|鏈\n\0{}", index % 3),
            "task_id": task_id,
            "channel": "fixture",
            "user_id": "local-test",
            "session_id": "native-audit-provenance",
            "text": "complete provenance fixture",
            "idempotency_key": format!("native-audit-provenance-{index}"),
            "status": status,
            "created_at_unix_ms": index,
            "provider_request_id": " request-1 ",
            "provenance_schema_version": "LLM/v2",
            "llm_provenance": {
                "provider": " Provider A ",
                "model": " Model B ",
                "adapter": " Adapter C ",
                "agent_protocol": "MCP",
                "compliance_profile": "CN-PII-RESTRICTED"
            },
            "reputation_delta": delta
        }))
        .unwrap()
    }

    fn set_field(rec: &mut MessageIngressRecord, field: usize, value: Option<String>) {
        match field {
            0 => rec.provider_request_id = value,
            1 => rec.llm_provenance.as_mut().unwrap().agent_protocol = value,
            2 => rec.llm_provenance.as_mut().unwrap().compliance_profile = value,
            _ => panic!("invalid provenance fixture field"),
        }
    }

    fn projected(row: &EnterpriseAuditExportRecord, field: usize) -> Option<&str> {
        match field {
            0 => row.provider_request_id.as_deref(),
            1 => row.agent_protocol.as_deref(),
            2 => row.compliance_profile.as_deref(),
            _ => panic!("invalid provenance fixture field"),
        }
    }

    fn compare(rec: &MessageIngressRecord) -> EnterpriseAuditExportRecord {
        let original = to_enterprise_audit_export_original(rec);
        let calls = AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get());
        let selected = to_enterprise_audit_export(rec);
        assert_eq!(
            AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get()),
            calls + 1
        );
        assert_eq!(selected, original);
        let original_json = serde_json::to_string(&original).unwrap();
        assert_eq!(serde_json::to_string(&selected).unwrap(), original_json);
        let native_json = serialize_enterprise_audit_jsonl_selected(&selected).unwrap();
        assert_eq!(native_json, original_json);
        assert_eq!(
            serde_json::from_str::<serde_json::Value>(&native_json)
                .unwrap()
                .as_object()
                .unwrap()
                .len(),
            18
        );
        selected
    }

    #[test]
    fn selected_audit_provenance_options_limits_aliases_and_v2_gating_match_original() {
        let values = [
            vec![
                None,
                Some(String::new()),
                Some(" \t\u{2003} ".into()),
                Some(" \0\u{feff}Req_123-ab.C\u{200b}\u{7f} ".into()),
                Some("-bad".into()),
                Some("bad.".into()),
                Some("a b".into()),
                Some("R".repeat(128)),
                Some("R".repeat(129)),
            ],
            vec![
                None,
                Some(String::new()),
                Some(" \t\u{2003} ".into()),
                Some("m.c.p-2026".into()),
                Some("A2A".into()),
                Some("unknown-protocol".into()),
                Some("mcp\0".into()),
                Some(format!("MCP{}", ".".repeat(125))),
                Some(format!("MCP{}", ".".repeat(126))),
            ],
            vec![
                None,
                Some(String::new()),
                Some(" \t\u{2003} ".into()),
                Some("CN.PII/RESTRICTED_V1".into()),
                Some("a b".into()),
                Some("a--b".into()),
                Some("a\tb".into()),
                Some(format!("A-{}", "b".repeat(62))),
                Some(format!("A-{}", "b".repeat(63))),
            ],
        ];
        for (field, values) in values.into_iter().enumerate() {
            for value in values {
                let mut rec = record(field);
                set_field(&mut rec, field, value);
                compare(&rec);
            }
        }
        let mut canonical = record(0);
        set_field(
            &mut canonical,
            0,
            Some(" \0\u{feff}Req_123-ab.C\u{200b}\u{7f} ".into()),
        );
        set_field(&mut canonical, 1, Some("m.c.p-2026".into()));
        set_field(&mut canonical, 2, Some("CN.PII/RESTRICTED_V1".into()));
        let row = compare(&canonical);
        assert_eq!(row.provider_request_id.as_deref(), Some("Req_123-ab.C"));
        assert_eq!(row.agent_protocol.as_deref(), Some("mcp"));
        assert_eq!(
            row.compliance_profile.as_deref(),
            Some("cn-pii-restricted-v1")
        );
        for schema in [
            None,
            Some(""),
            Some("llm1"),
            Some("LLM/v1"),
            Some("unknown"),
        ] {
            let mut rec = canonical.clone();
            rec.provenance_schema_version = schema.map(str::to_owned);
            let row = compare(&rec);
            assert_eq!(row.agent_protocol, None);
            assert_eq!(row.compliance_profile, None);
            assert_eq!(row.provider_request_id.as_deref(), Some("Req_123-ab.C"));
        }
        let mut absent = record(1);
        absent.llm_provenance = None;
        compare(&absent);
        absent.provenance_schema_version = None;
        compare(&absent);
    }

    #[test]
    fn selected_audit_provenance_unicode_controls_and_fillers_match_original() {
        let canonical = ["Req_123-ab.C", "MCP", "CN-PII"];
        for (field, value) in canonical.into_iter().enumerate() {
            for cp in WHITESPACE
                .iter()
                .chain(FILLERS.iter())
                .copied()
                .chain(0..=31)
                .chain(127..=159)
            {
                let c = char::from_u32(cp).unwrap();
                for text in [format!("{c}{value}{c}"), format!("A{c}B"), c.to_string()] {
                    let mut rec = record(field);
                    set_field(&mut rec, field, Some(text));
                    compare(&rec);
                }
            }
        }
        for c in [
            '\u{feff}', '\u{180e}', '\u{200b}', '\u{2060}', '\u{1c}', '\u{1d}', '\u{1e}', '\u{1f}',
        ] {
            let mut rec = record(0);
            for (field, value) in canonical.into_iter().enumerate() {
                set_field(&mut rec, field, Some(format!("{c}{value}{c}")));
            }
            let row = compare(&rec);
            assert_eq!(row.provider_request_id.as_deref(), Some("Req_123-ab.C"));
            assert_eq!(row.agent_protocol, None);
            assert_eq!(row.compliance_profile, None);
        }
    }

    #[test]
    fn selected_audit_provenance_complete_raw_fields_over_seventeen_mib_match_original() {
        let canonical = ["Req_123-ab.C", "mcp", "cn-pii"];
        for (field, expected) in canonical.into_iter().enumerate() {
            let edge = if field == 0 { "\u{feff}" } else { "\u{2003}" }.repeat(3 * 1024 * 1024);
            let raw = format!("{edge}{expected}{edge}");
            assert!(raw.len() > (17 << 20));
            let mut rec = record(field);
            set_field(&mut rec, field, Some(raw));
            let row = compare(&rec);
            assert_eq!(projected(&row, field), Some(expected));
            set_field(&mut rec, field, Some("!".repeat((17 << 20) + 1)));
            let row = compare(&rec);
            assert_eq!(projected(&row, field), None);
        }
    }

    #[test]
    fn selected_audit_provenance_real_export_preserves_full_rows_index_and_fingerprint_inputs() {
        let mut records: Vec<_> = (0..129).map(record).collect();
        for (i, rec) in records.iter_mut().enumerate() {
            let request = ["\u{feff}Req-1\0", " Req-2 ", "-bad", ""][i % 4];
            let protocol = ["m.c.p-2026", "MCP", "A2A", "unknown"][i % 4];
            let profile = ["CN.PII", "cn-pii", "audit_readonly_v1", "a--b"][i % 4];
            set_field(rec, 0, Some(request.to_string()));
            set_field(rec, 1, Some(protocol.to_string()));
            set_field(rec, 2, Some(profile.to_string()));
            if i.is_multiple_of(11) {
                rec.provenance_schema_version = Some("llm1".to_string());
            }
        }
        records.push(records[1].clone());
        let mut excluded = record(999);
        excluded.status = "queued".to_string();
        records.insert(64, excluded);
        let original_rows: Vec<_> = records
            .iter()
            .filter(|rec| {
                matches!(
                    rec.status.as_str(),
                    "reveal_submitted" | "rejected" | "failed_submission" | "failed_adapter"
                )
            })
            .map(to_enterprise_audit_export_original)
            .collect();
        assert_eq!(original_rows.len(), 130);
        let calls = AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get());
        let selected_rows = collect_audit_exports(records.clone()).unwrap();
        assert_eq!(
            AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get()),
            calls + 130
        );
        assert_eq!(selected_rows, original_rows);
        assert_eq!(selected_rows.last(), selected_rows.get(1));

        let mut alias_a = record(1);
        set_field(&mut alias_a, 1, Some("m.c.p-2026".into()));
        set_field(&mut alias_a, 2, Some("CN.PII".into()));
        let mut alias_b = alias_a.clone();
        set_field(&mut alias_b, 0, Some("Different_Request-1".into()));
        set_field(&mut alias_b, 1, Some("MCP".into()));
        set_field(&mut alias_b, 2, Some("cn-pii".into()));
        let row_a = compare(&alias_a);
        let row_b = compare(&alias_b);
        assert!(row_a.provenance_fingerprint.is_some());
        assert_eq!(row_a.provenance_fingerprint, row_b.provenance_fingerprint);
        assert_ne!(row_a.provider_request_id, row_b.provider_request_id);

        let original_index = build_audit_export_index(&original_rows);
        let prepared = prepare_export_audit_index(&selected_rows).unwrap();
        assert_eq!(prepared.index, original_index);
        validate_audit_export_index(&prepared.index, selected_rows.len()).unwrap();
        assert!(prepared.index.by_agent_protocol.contains_key("mcp"));
        assert!(prepared.index.by_compliance_profile.contains_key("cn-pii"));
        assert_eq!(
            query_audit_export_by_task_id(&selected_rows, prepared.for_query(), 10),
            query_audit_export_by_task_id(&original_rows, &original_index, 10)
        );
        let expected_index = serde_json::to_string_pretty(&original_index).unwrap();
        assert_eq!(prepared.serialize_pretty().unwrap(), expected_index);

        let mut expected_jsonl = Vec::new();
        let mut selected_jsonl = Vec::new();
        for (selected, original) in selected_rows.iter().zip(&original_rows) {
            expected_jsonl.extend_from_slice(serde_json::to_string(original).unwrap().as_bytes());
            expected_jsonl.push(b'\n');
            selected_jsonl.extend_from_slice(
                serialize_enterprise_audit_jsonl_selected(selected)
                    .unwrap()
                    .as_bytes(),
            );
            selected_jsonl.push(b'\n');
        }
        assert_eq!(selected_jsonl, expected_jsonl);
        let expected_markdown = render_enterprise_audit_markdown_original(&original_rows);
        assert_eq!(
            render_enterprise_audit_markdown(&selected_rows),
            expected_markdown
        );

        let dir = tempfile::tempdir().unwrap();
        let ingress = dir.path().join("ingress.jsonl");
        let mut journal = Vec::new();
        for rec in &records {
            journal.extend_from_slice(serde_json::to_vec(rec).unwrap().as_slice());
            journal.push(b'\n');
        }
        fs::write(&ingress, &journal).unwrap();
        for (name, expected) in [
            ("audit.jsonl", expected_jsonl.as_slice()),
            ("audit.md", expected_markdown.as_bytes()),
        ] {
            let output = dir.path().join(name);
            AUDIT_INDEX_NATIVE_STAGES.with(|stages| stages.borrow_mut().clear());
            let before = AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get());
            handle_export_audit(ingress.clone(), output.clone()).unwrap();
            assert_eq!(
                AUDIT_REPUTATION_NATIVE_CALLS.with(|counter| counter.get()),
                before + 130
            );
            assert_eq!(fs::read(&output).unwrap(), expected);
            assert_eq!(
                fs::read(audit_export_index_path(&output)).unwrap(),
                expected_index.as_bytes()
            );
            assert_eq!(
                AUDIT_INDEX_NATIVE_STAGES.with(|stages| stages.borrow().clone()),
                ["group", "query", "serialize"]
            );
            assert_eq!(fs::read(&ingress).unwrap(), journal);
        }
    }
}

#[cfg(all(test, worker_decisions_hia))]
mod native_audit_query_output_tests {
    use super::*;

    fn record(task_id: u64) -> EnterpriseAuditExportRecord {
        EnterpriseAuditExportRecord {
            request_id: "request|鏈\r\n\0😀".into(),
            task_id,
            status: "arbitrary|status\r\n\0".into(),
            provider_request_id: Some(String::new()),
            provenance_schema_version: Some("opaque.schema".into()),
            provenance_fingerprint: Some("opaque fingerprint|鏈".into()),
            provider: Some("not normalized\nprovider".into()),
            model: Some("\0model".into()),
            adapter: Some("🧾".into()),
            agent_protocol: Some("opaque protocol".into()),
            compliance_profile: Some("UPPER / PROFILE".into()),
            reputation_label: Some("custom label".into()),
            reputation_delta: Some(i32::MIN),
            reputation_tier: Some(u8::MAX),
            reputation_weight_bps: Some(u16::MAX),
            reputation_score_bps: Some(i32::MAX),
            reputation_rank_ordinal: Some(u8::MAX),
            reputation_gap_bps_from_best: Some(i32::MIN),
        }
    }

    fn output(
        hits: Vec<usize>,
        rows: Vec<EnterpriseAuditExportRecord>,
        fingerprint: Option<String>,
    ) -> QueryAuditOutput {
        QueryAuditOutput {
            hit_indexes: hits,
            records: rows.into_iter().map(QueryAuditRecord::from).collect(),
            provenance_fingerprint: fingerprint,
        }
    }

    fn compare(out: &QueryAuditOutput) -> String {
        let original = serde_json::to_string_pretty(out).unwrap();
        let calls = AUDIT_QUERY_NATIVE_CALLS.with(|counter| counter.get());
        let selected = serialize_constructed_query_audit_output(out).unwrap();
        assert_eq!(
            AUDIT_QUERY_NATIVE_CALLS.with(|counter| counter.get()),
            calls + 1
        );
        assert_eq!(selected, original);
        assert!(!selected.ends_with('\n'));
        selected
    }

    fn generic_index() -> AuditExportIndex {
        AuditExportIndex {
            version: 1,
            total_records: 2,
            by_task_id: BTreeMap::from([
                ("7".into(), vec![1, 0, 1]),
                ("unused".into(), Vec::new()),
            ]),
            by_status: BTreeMap::from([("does-not-match-status".into(), vec![1, 0, 1])]),
            by_status_phase: BTreeMap::new(),
            by_provider: BTreeMap::from([("not-the-provider".into(), vec![1])]),
            by_model: BTreeMap::new(),
            by_agent_protocol: BTreeMap::new(),
            by_compliance_profile: BTreeMap::new(),
            by_provenance_fingerprint: BTreeMap::from([("a".repeat(64), vec![0, 1, 0])]),
        }
    }

    #[test]
    fn selected_query_output_preserves_generic_fields_options_and_fixed_decorators() {
        for mask in 0u32..512 {
            let mut row = record(u64::MAX);
            let fields = [
                &mut row.provider_request_id,
                &mut row.provenance_schema_version,
                &mut row.provenance_fingerprint,
                &mut row.provider,
                &mut row.model,
                &mut row.adapter,
                &mut row.agent_protocol,
                &mut row.compliance_profile,
                &mut row.reputation_label,
            ];
            for (position, field) in fields.into_iter().enumerate() {
                if mask & (1 << position) == 0 {
                    *field = None;
                }
            }
            let top = if mask.is_multiple_of(3) {
                None
            } else {
                Some("opaque|\"\\\0鏈".into())
            };
            let out = output(vec![usize::MAX], vec![row], top);
            let selected = compare(&out);
            let parsed: serde_json::Value = serde_json::from_str(&selected).unwrap();
            let projected = &parsed["records"][0];
            assert_eq!(projected.as_object().unwrap().len(), 21);
            assert_eq!(projected["proof_type"], serde_json::Value::Null);
            assert_eq!(projected["timestamp_unix_ms"], serde_json::Value::Null);
            assert_eq!(projected["settlement_status"], projected["status"]);
        }
        for mask in 0u8..64 {
            let mut row = record(0);
            if mask & 1 == 0 {
                row.reputation_delta = None;
            }
            if mask & 2 == 0 {
                row.reputation_tier = None;
            }
            if mask & 4 == 0 {
                row.reputation_weight_bps = None;
            }
            if mask & 8 == 0 {
                row.reputation_score_bps = None;
            }
            if mask & 16 == 0 {
                row.reputation_rank_ordinal = None;
            }
            if mask & 32 == 0 {
                row.reputation_gap_bps_from_best = None;
            }
            compare(&output(vec![0], vec![row], Some(String::new())));
        }
        for fingerprint in [None, Some(String::new()), Some("opaque\n\"🧾\0".into())] {
            compare(&output(Vec::new(), Vec::new(), fingerprint));
        }
    }

    #[test]
    fn selected_query_output_keeps_duplicate_unsorted_hits_and_noncovering_generic_maps() {
        let rows = vec![record(42), record(99)];
        let index = generic_index();
        validate_audit_export_index(&index, rows.len()).unwrap();
        let found: Vec<_> = query_audit_export_by_task_id(&rows, &index, 7)
            .into_iter()
            .cloned()
            .collect();
        assert_eq!(
            found,
            vec![rows[1].clone(), rows[0].clone(), rows[1].clone()]
        );
        compare(&output(index.by_task_id["7"].clone(), found, None));
        let found: Vec<_> =
            query_audit_export_by_provenance_fingerprint(&rows, &index, &"A".repeat(64))
                .into_iter()
                .cloned()
                .collect();
        assert_eq!(
            found,
            vec![rows[0].clone(), rows[1].clone(), rows[0].clone()]
        );
        compare(&output(
            index.by_provenance_fingerprint[&"a".repeat(64)].clone(),
            found,
            Some("a".repeat(64)),
        ));
        compare(&output(Vec::new(), rows.clone(), None));
        compare(&output(
            vec![usize::MAX, 0, usize::MAX],
            Vec::new(),
            Some("opaque".into()),
        ));
    }

    #[test]
    fn selected_query_output_duplicate_rows_expand_beyond_artifact_and_old_native_caps() {
        let mut row = record(u64::MAX);
        row.request_id = "x".repeat((1 << 20) - 4096);
        assert!(serde_json::to_string(&row).unwrap().len() <= 1 << 20);
        let rows = (0..65).map(|_| row.clone()).collect();
        let out = output(vec![0; 65], rows, None);
        let text = compare(&out);
        assert!(text.len() > 64 << 20);
        assert_eq!(out.hit_indexes.len(), 65);
    }

    #[test]
    fn selected_query_output_actual_handler_preserves_read_validation_lookup_and_print_order() {
        let directory = tempfile::tempdir().unwrap();
        let artifact = directory.path().join("generic.jsonl");
        let index_path = audit_export_index_path(&artifact);
        let calls = AUDIT_QUERY_NATIVE_CALLS.with(|counter| counter.get());
        let exclusive =
            "query-audit requires exactly one filter: --task-id or --provenance-fingerprint";
        for (task, fingerprint) in [(None, None), (Some(7), Some("非ASCII".into()))] {
            let error = handle_query_audit(artifact.clone(), task, fingerprint).unwrap_err();
            assert_eq!(error.to_string(), exclusive);
        }
        assert_eq!(
            handle_query_audit(artifact.clone(), Some(7), None)
                .unwrap_err()
                .to_string(),
            format!("query-audit missing index file: {}", index_path.display())
        );
        assert_eq!(
            AUDIT_QUERY_NATIVE_CALLS.with(|counter| counter.get()),
            calls
        );

        let markdown = directory.path().join("generic.md");
        std::fs::write(audit_export_index_path(&markdown), b"malformed-index").unwrap();
        assert_eq!(
            handle_query_audit(markdown.clone(), Some(7), None)
                .unwrap_err()
                .to_string(),
            format!(
                "query-audit only supports JSONL audit exports: {}",
                markdown.display()
            )
        );
        std::fs::write(&index_path, b"malformed-index").unwrap();
        std::fs::write(&artifact, b"malformed-export\n").unwrap();
        let expected =
            serde_json::from_str::<EnterpriseAuditExportRecord>("malformed-export").unwrap_err();
        assert_eq!(
            handle_query_audit(artifact.clone(), None, Some("非ASCII".into()))
                .unwrap_err()
                .to_string(),
            expected.to_string()
        );
        let rows = [record(42), record(99)];
        let mut original_artifact = b"\n \t\n".to_vec();
        for row in &rows {
            original_artifact.extend_from_slice(serde_json::to_string(row).unwrap().as_bytes());
            original_artifact.push(b'\n');
        }
        std::fs::write(&artifact, &original_artifact).unwrap();
        let expected = serde_json::from_str::<AuditExportIndex>("malformed-index").unwrap_err();
        assert_eq!(
            handle_query_audit(artifact.clone(), None, Some("非ASCII".into()))
                .unwrap_err()
                .to_string(),
            expected.to_string()
        );
        let mut bad_index = generic_index();
        bad_index
            .by_provider
            .insert("invalid-late-map".into(), vec![2]);
        std::fs::write(
            &index_path,
            serde_json::to_string_pretty(&bad_index).unwrap(),
        )
        .unwrap();
        assert_eq!(
            handle_query_audit(artifact.clone(), None, Some("非ASCII".into()))
                .unwrap_err()
                .to_string(),
            validate_audit_export_index(&bad_index, rows.len())
                .unwrap_err()
                .to_string()
        );
        let original_index = serde_json::to_string_pretty(&generic_index())
            .unwrap()
            .into_bytes();
        std::fs::write(&index_path, &original_index).unwrap();
        assert_eq!(
            handle_query_audit(artifact.clone(), None, Some("非ASCII".into()))
                .unwrap_err()
                .to_string(),
            "invalid provenance fingerprint filter"
        );
        assert_eq!(
            AUDIT_QUERY_NATIVE_CALLS.with(|counter| counter.get()),
            calls
        );
        handle_query_audit(artifact.clone(), Some(7), None).unwrap();
        handle_query_audit(artifact.clone(), None, Some("A".repeat(64))).unwrap();
        assert_eq!(
            AUDIT_QUERY_NATIVE_CALLS.with(|counter| counter.get()),
            calls + 2
        );
        assert_eq!(std::fs::read(&artifact).unwrap(), original_artifact);
        assert_eq!(std::fs::read(&index_path).unwrap(), original_index);
    }
}

#[cfg(all(test, worker_decisions_hia))]
mod native_audit_index_validation_tests {
    use super::*;
    const LABELS: [&str; 8] = [
        "by_task_id",
        "by_status",
        "by_status_phase",
        "by_provider",
        "by_model",
        "by_agent_protocol",
        "by_compliance_profile",
        "by_provenance_fingerprint",
    ];
    fn index(total_records: usize) -> AuditExportIndex {
        AuditExportIndex {
            version: 1,
            total_records,
            by_task_id: BTreeMap::new(),
            by_status: BTreeMap::new(),
            by_status_phase: BTreeMap::new(),
            by_provider: BTreeMap::new(),
            by_model: BTreeMap::new(),
            by_agent_protocol: BTreeMap::new(),
            by_compliance_profile: BTreeMap::new(),
            by_provenance_fingerprint: BTreeMap::new(),
        }
    }
    fn map(index: &mut AuditExportIndex, which: usize) -> &mut BTreeMap<String, Vec<usize>> {
        match which {
            0 => &mut index.by_task_id,
            1 => &mut index.by_status,
            2 => &mut index.by_status_phase,
            3 => &mut index.by_provider,
            4 => &mut index.by_model,
            5 => &mut index.by_agent_protocol,
            6 => &mut index.by_compliance_profile,
            7 => &mut index.by_provenance_fingerprint,
            _ => panic!("invalid fixture map"),
        }
    }
    fn compare(index: &AuditExportIndex, exports: usize) -> Option<String> {
        let original = validate_audit_export_index_original(index, exports)
            .err()
            .map(|error| error.to_string());
        let selected = validate_audit_export_index(index, exports)
            .err()
            .map(|error| error.to_string());
        assert_eq!(
            selected, original,
            "native validator must match the whole original result"
        );
        selected
    }
    #[test]
    fn selected_audit_index_validation_preserves_priority_and_full_usize() {
        for version in [0, 1, 2, u8::MAX] {
            for total in [0, 1, usize::MAX] {
                for exports in [0, 1, usize::MAX] {
                    let mut value = index(total);
                    value.version = version;
                    value.by_status.insert("arbitrary".into(), vec![usize::MAX]);
                    compare(&value, exports);
                }
            }
        }
        let mut value = index(usize::MAX);
        value.by_task_id.insert(
            "not-a-number".into(),
            vec![usize::MAX - 1, 0, usize::MAX - 1],
        );
        assert_eq!(compare(&value, usize::MAX), None);
        value
            .by_task_id
            .get_mut("not-a-number")
            .unwrap()
            .push(usize::MAX);
        assert_eq!(compare(&value, usize::MAX).unwrap(),
            format!("audit index offset out of bounds: map=by_task_id key=not-a-number idx={} total_records={}", usize::MAX, usize::MAX));
    }

    #[test]
    fn selected_audit_index_validation_preserves_all_map_and_raw_key_error_order() {
        let mut empty = index(0);
        for which in 0..8 {
            for key in [
                "",
                "\0\n雪",
                "not-a-task",
                "Unicode🧾",
                "***",
                "{index_path}",
            ] {
                map(&mut empty, which).insert(key.into(), vec![]);
            }
        }
        assert_eq!(compare(&empty, 0), None);
        for (which, label) in LABELS.iter().enumerate() {
            let mut value = index(2);
            for slot in 0..8 {
                map(&mut value, slot).insert(String::new(), vec![1, 0, 1]);
                map(&mut value, slot).insert("uncovered arbitrary 🧾".into(), vec![]);
            }
            let key = "a\0雪\n{index_path}";
            map(&mut value, which).insert(key.into(), vec![1, 0, usize::MAX, 2]);
            if which + 1 < 8 {
                map(&mut value, which + 1).insert(String::new(), vec![2]);
            }
            assert_eq!(compare(&value, 2).unwrap(),
                format!("audit index offset out of bounds: map={label} key={key} idx={} total_records=2", usize::MAX));
            map(&mut value, which).insert(String::new(), vec![2]);
            assert_eq!(
                compare(&value, 2).unwrap(),
                format!("audit index offset out of bounds: map={label} key= idx=2 total_records=2")
            );
        }
    }
    #[test]
    fn selected_audit_index_validation_covers_100001_rows_and_late_generic_map_errors() {
        let count = 100_001;
        let mut value = index(count);
        let mut hits: Vec<_> = (0..count).rev().collect();
        hits.extend([0, count - 1, 0]);
        value.by_task_id.insert("arbitrary".into(), hits);
        for ordinal in 0..count + 1 {
            value
                .by_provider
                .insert(format!("unrelated-{ordinal:06}"), vec![]);
        }
        assert!(value.by_provider.len() > value.total_records);
        assert!(value.by_task_id["arbitrary"].len() > value.total_records);
        assert_eq!(compare(&value, count), None);
        let late = "雪\0\n".repeat(20_000);
        value
            .by_provenance_fingerprint
            .insert(late.clone(), vec![count - 1, count]);
        assert_eq!(compare(&value, count).unwrap(),
            format!("audit index offset out of bounds: map=by_provenance_fingerprint key={late} idx={count} total_records={count}"));
    }

    fn record() -> EnterpriseAuditExportRecord {
        EnterpriseAuditExportRecord {
            request_id: "generic-index-validation".into(),
            task_id: 99,
            status: "arbitrary".into(),
            provider_request_id: None,
            provenance_schema_version: None,
            provenance_fingerprint: None,
            provider: None,
            model: None,
            adapter: None,
            agent_protocol: None,
            compliance_profile: None,
            reputation_label: None,
            reputation_delta: None,
            reputation_tier: None,
            reputation_weight_bps: None,
            reputation_score_bps: None,
            reputation_rank_ordinal: None,
            reputation_gap_bps_from_best: None,
        }
    }
    #[test]
    fn selected_audit_index_validation_actual_query_keeps_parse_and_filter_error_order() {
        let directory = tempfile::tempdir().unwrap();
        let artifact = directory.path().join("generic.jsonl");
        let index_path = audit_export_index_path(&artifact);
        let baseline = AUDIT_INDEX_VALIDATION_NATIVE_CALLS.with(|counter| counter.get());
        let output_baseline = AUDIT_QUERY_NATIVE_CALLS.with(|counter| counter.get());
        assert_eq!(
            handle_query_audit(artifact.clone(), None, None)
                .unwrap_err()
                .to_string(),
            "query-audit requires exactly one filter: --task-id or --provenance-fingerprint"
        );
        assert_eq!(
            handle_query_audit(artifact.clone(), Some(7), None)
                .unwrap_err()
                .to_string(),
            format!("query-audit missing index file: {}", index_path.display())
        );
        std::fs::write(&index_path, b"{").unwrap();
        std::fs::write(&artifact, b"{\n").unwrap();
        let export_error = serde_json::from_str::<EnterpriseAuditExportRecord>("{").unwrap_err();
        assert_eq!(
            handle_query_audit(artifact.clone(), None, Some("非ASCII".into()))
                .unwrap_err()
                .to_string(),
            export_error.to_string()
        );
        let mut original_artifact = serde_json::to_vec(&record()).unwrap();
        original_artifact.push(b'\n');
        std::fs::write(&artifact, &original_artifact).unwrap();
        let index_error = serde_json::from_str::<AuditExportIndex>("{").unwrap_err();
        assert_eq!(
            handle_query_audit(artifact.clone(), None, Some("非ASCII".into()))
                .unwrap_err()
                .to_string(),
            index_error.to_string()
        );
        assert_eq!(
            AUDIT_INDEX_VALIDATION_NATIVE_CALLS.with(|counter| counter.get()),
            baseline
        );

        let mut expected_calls = baseline;
        for (version, total) in [(2, 2), (1, 2), (1, 1)] {
            let mut bad = index(total);
            bad.version = version;
            bad.by_model
                .insert("{index_path}\0雪\n".into(), vec![usize::MAX, 1]);
            let expected = validate_audit_export_index_original(&bad, 1)
                .unwrap_err()
                .to_string();
            std::fs::write(&index_path, serde_json::to_vec_pretty(&bad).unwrap()).unwrap();
            assert_eq!(
                handle_query_audit(artifact.clone(), None, Some("非ASCII".into()))
                    .unwrap_err()
                    .to_string(),
                expected
            );
            expected_calls += 1;
            assert_eq!(
                AUDIT_INDEX_VALIDATION_NATIVE_CALLS.with(|counter| counter.get()),
                expected_calls
            );
            assert_eq!(
                AUDIT_QUERY_NATIVE_CALLS.with(|counter| counter.get()),
                output_baseline
            );
        }

        let mut good = index(1);
        good.by_task_id.insert("7".into(), vec![0, 0]);
        good.by_provenance_fingerprint
            .insert("***".into(), vec![0, 0]);
        good.by_status.insert("\0\n雪".into(), vec![]);
        let original_index = serde_json::to_vec_pretty(&good).unwrap();
        std::fs::write(&index_path, &original_index).unwrap();
        assert_eq!(
            handle_query_audit(artifact.clone(), None, Some("非ASCII".into()))
                .unwrap_err()
                .to_string(),
            "invalid provenance fingerprint filter"
        );
        expected_calls += 1;
        assert_eq!(
            AUDIT_INDEX_VALIDATION_NATIVE_CALLS.with(|counter| counter.get()),
            expected_calls
        );
        assert_eq!(
            AUDIT_QUERY_NATIVE_CALLS.with(|counter| counter.get()),
            output_baseline
        );
        handle_query_audit(artifact.clone(), Some(7), None).unwrap();
        handle_query_audit(artifact.clone(), None, Some("***".into())).unwrap();
        assert_eq!(
            AUDIT_INDEX_VALIDATION_NATIVE_CALLS.with(|counter| counter.get()),
            expected_calls + 2
        );
        assert_eq!(
            AUDIT_QUERY_NATIVE_CALLS.with(|counter| counter.get()),
            output_baseline + 2
        );
        assert_eq!(std::fs::read(&artifact).unwrap(), original_artifact);
        assert_eq!(std::fs::read(&index_path).unwrap(), original_index);
    }
}

#[cfg(all(test, worker_decisions_hia))]
mod native_audit_lookup_tests {
    use super::*;

    fn paired(value: &str) -> Option<String> {
        let expected = normalize_provenance_fingerprint_lookup_original(value);
        let observed = normalize_provenance_fingerprint_lookup(value);
        assert_eq!(observed, expected, "source bytes: {}", value.len());
        observed
    }

    fn record(request_id: &str, task_id: u64) -> EnterpriseAuditExportRecord {
        EnterpriseAuditExportRecord {
            request_id: request_id.to_owned(),
            task_id,
            status: "opaque-status".to_owned(),
            provider_request_id: None,
            provenance_schema_version: None,
            provenance_fingerprint: None,
            provider: None,
            model: None,
            adapter: None,
            agent_protocol: None,
            compliance_profile: None,
            reputation_label: None,
            reputation_delta: None,
            reputation_tier: None,
            reputation_weight_bps: None,
            reputation_score_bps: None,
            reputation_rank_ordinal: None,
            reputation_gap_bps_from_best: None,
        }
    }

    fn empty_index(total_records: usize) -> AuditExportIndex {
        AuditExportIndex {
            version: 1,
            total_records,
            by_task_id: BTreeMap::new(),
            by_status: BTreeMap::new(),
            by_status_phase: BTreeMap::new(),
            by_provider: BTreeMap::new(),
            by_model: BTreeMap::new(),
            by_agent_protocol: BTreeMap::new(),
            by_compliance_profile: BTreeMap::new(),
            by_provenance_fingerprint: BTreeMap::new(),
        }
    }

    #[test]
    fn selected_audit_lookup_preserves_complete_original_scalar_domain() {
        for value in [
            "",
            " \t\r\n",
            "ABC",
            "***",
            "A  B",
            "'ABC\"",
            "\\",
            "\\'",
            "\u{212a}",
            "A\u{e9}B",
            "A\0B",
            "\u{60} A \u{60}",
        ] {
            paired(value);
        }
        for byte in 0..=127u8 {
            paired(&format!("A{}B", char::from(byte)));
        }
        let whitespace = (9..=13)
            .chain([32, 133, 160, 5760])
            .chain(8192..=8202)
            .chain([8232, 8233, 8239, 8287, 12288]);
        let fillers = [
            0xfeff, 0x200b, 0x200c, 0x200d, 0x200e, 0x200f, 0x061c, 0x2060, 0x2061, 0x2062, 0x2063,
            0x2064, 0x2066, 0x2067, 0x2068, 0x2069, 0x00ad, 0x034f, 0x180e, 0xfe0e, 0xfe0f,
        ];
        for code in whitespace.chain(fillers).chain((0..=31).chain(127..=159)) {
            let value = char::from_u32(code).unwrap();
            assert_eq!(
                paired(&format!("{value}ABC{value}")).as_deref(),
                Some("abc")
            );
            paired(&format!("A{value}B"));
            assert_eq!(
                paired(&format!("'{value}ABC{value}'")).as_deref(),
                Some("abc")
            );
        }
        for quote in ['\'', '"', '\u{60}'] {
            for escaped in [false, true] {
                let token = if escaped {
                    format!("\\{quote}")
                } else {
                    quote.to_string()
                };
                for depth in [0, 1, 15, 16, 17, 31, 32, 33, 64, 79] {
                    paired(&format!(
                        "{}ABC{}",
                        token.repeat(depth),
                        token.repeat(depth)
                    ));
                    paired(&token.repeat(depth * 2));
                }
            }
        }
        for code in [0x202a, 0x202e, 0x2065, 0x206f] {
            let value = char::from_u32(code).unwrap();
            assert_eq!(paired(&format!("{value}ABC{value}")), None);
        }
    }

    #[test]
    fn selected_audit_lookup_preserves_two_stage_generic_query_semantics() {
        let exports = vec![record("a", 0), record("b", 1), record("c", 2)];
        for depth in [17usize, 32, 33] {
            let raw = format!("{}ABC{}", "'".repeat(depth), "'".repeat(depth));
            let first_key = format!("{}abc{}", "'".repeat(depth - 16), "'".repeat(depth - 16));
            let second_depth = depth.saturating_sub(32);
            let second_key = format!(
                "{}abc{}",
                "'".repeat(second_depth),
                "'".repeat(second_depth)
            );
            assert_ne!(first_key, second_key);
            let mut index = empty_index(exports.len());
            index
                .by_provenance_fingerprint
                .insert(first_key.clone(), vec![2, 0, 2]);
            index
                .by_provenance_fingerprint
                .insert(second_key.clone(), vec![1, 1, 0]);
            validate_audit_export_index(&index, exports.len()).unwrap();
            let normalized = paired(&raw).unwrap();
            assert_eq!(normalized, first_key);
            assert_eq!(index.by_provenance_fingerprint[&normalized], [2, 0, 2]);
            assert_eq!(paired(&normalized).as_deref(), Some(second_key.as_str()));
            let rows = query_audit_export_by_provenance_fingerprint(&exports, &index, &normalized);
            assert_eq!(
                rows.iter()
                    .map(|row| row.request_id.as_str())
                    .collect::<Vec<_>>(),
                ["b", "b", "a"]
            );
            let out = QueryAuditOutput {
                hit_indexes: index.by_provenance_fingerprint[&normalized].clone(),
                records: rows
                    .into_iter()
                    .cloned()
                    .map(QueryAuditRecord::from)
                    .collect(),
                provenance_fingerprint: Some(normalized),
            };
            assert_eq!(
                serialize_constructed_query_audit_output(&out).unwrap(),
                serde_json::to_string_pretty(&out).unwrap(),
            );
        }
        let mut index = empty_index(exports.len());
        index
            .by_provenance_fingerprint
            .insert("''".to_owned(), vec![2, 0]);
        validate_audit_export_index(&index, exports.len()).unwrap();
        let normalized = paired(&"'".repeat(34)).unwrap();
        assert_eq!(normalized, "''");
        assert_eq!(index.by_provenance_fingerprint[&normalized], [2, 0]);
        assert_eq!(paired(&normalized), None);
        let rows = query_audit_export_by_provenance_fingerprint(&exports, &index, &normalized);
        assert!(rows.is_empty());
        let out = QueryAuditOutput {
            hit_indexes: index.by_provenance_fingerprint[&normalized].clone(),
            records: rows
                .into_iter()
                .cloned()
                .map(QueryAuditRecord::from)
                .collect(),
            provenance_fingerprint: Some(normalized),
        };
        assert_eq!(out.hit_indexes, [2, 0]);
        assert!(out.records.is_empty());
        assert_eq!(
            serialize_constructed_query_audit_output(&out).unwrap(),
            serde_json::to_string_pretty(&out).unwrap(),
        );
    }

    #[test]
    fn selected_audit_lookup_retains_wide_input_domain_and_final_admission() {
        for character in ['\u{200b}', '\u{3000}'] {
            let mut value = character.to_string().repeat(6 * 1024 * 1024);
            value.push_str("ABC");
            assert!(value.len() > 17 * 1024 * 1024);
            assert_eq!(paired(&value).as_deref(), Some("abc"));
        }
        assert_eq!(paired(&"A".repeat(18 * 1024 * 1024)), None);
        assert_eq!(paired(&"A".repeat(128)), Some("a".repeat(128)));
        assert_eq!(paired(&"A".repeat(129)), None);
        let valid = format!("{}{}{}", "'".repeat(17), "A".repeat(126), "'".repeat(17));
        let refused = format!("{}{}{}", "'".repeat(17), "A".repeat(127), "'".repeat(17));
        assert_eq!(paired(&valid).as_ref().map(String::len), Some(128));
        assert_eq!(paired(&refused), None);
    }

    #[test]
    fn selected_audit_lookup_preserves_large_generic_duplicate_and_unordered_hits() {
        let mut exports = vec![record("generic", 0); 100_001];
        for (at, row) in exports.iter_mut().enumerate() {
            row.request_id = format!("generic-{at}");
            row.task_id = at as u64;
        }
        let mut index = empty_index(exports.len());
        let mut expected = vec![100_000, 0, 99_999, 100_000, 1];
        expected.extend(std::iter::repeat_n(100_000, 100_001));
        index
            .by_provenance_fingerprint
            .insert("***".to_owned(), expected.clone());
        index
            .by_status
            .insert("\0\n任意索引键".to_owned(), vec![99_999, 0, 0]);
        validate_audit_export_index(&index, exports.len()).unwrap();
        let normalized = paired("  ***  ").unwrap();
        assert_eq!(normalized, "***");
        assert_eq!(index.by_provenance_fingerprint[&normalized], expected);
        let rows = query_audit_export_by_provenance_fingerprint(&exports, &index, &normalized);
        assert_eq!(rows.len(), expected.len());
        for (row, expected_index) in rows.into_iter().zip(expected) {
            assert!(std::ptr::eq(row, &exports[expected_index]));
        }
    }
}

#[cfg(all(test, worker_decisions_hia))]
mod native_audit_query_offsets_tests {
    use super::*;

    fn record(ordinal: usize) -> EnterpriseAuditExportRecord {
        EnterpriseAuditExportRecord {
            request_id: format!("offset-{ordinal}\n\u{0}界"),
            task_id: u64::MAX - ordinal as u64,
            status: format!("opaque-status-{ordinal}"),
            provider_request_id: Some(format!("original-request-{ordinal}")),
            provenance_schema_version: Some("opaque-schema".to_owned()),
            provenance_fingerprint: Some(format!("record-key-{ordinal}")),
            provider: Some("Unchanged Provider".to_owned()),
            model: Some("Opaque Model".to_owned()),
            adapter: Some("Original.Adapter".to_owned()),
            agent_protocol: Some("arbitrary protocol".to_owned()),
            compliance_profile: Some("unmodified profile".to_owned()),
            reputation_label: Some("unchanged label".to_owned()),
            reputation_delta: Some(i32::MIN),
            reputation_tier: Some(u8::MAX),
            reputation_weight_bps: Some(u16::MAX),
            reputation_score_bps: Some(i32::MAX),
            reputation_rank_ordinal: Some(u8::MAX),
            reputation_gap_bps_from_best: Some(i32::MIN),
        }
    }

    fn index() -> AuditExportIndex {
        AuditExportIndex {
            version: 0,
            total_records: usize::MAX,
            by_task_id: BTreeMap::new(),
            by_status: BTreeMap::from([("\u{0}\n界".to_owned(), vec![usize::MAX])]),
            by_status_phase: BTreeMap::from([("".to_owned(), vec![usize::MAX])]),
            by_provider: BTreeMap::new(),
            by_model: BTreeMap::new(),
            by_agent_protocol: BTreeMap::new(),
            by_compliance_profile: BTreeMap::new(),
            by_provenance_fingerprint: BTreeMap::new(),
        }
    }

    fn same_rows(
        observed: &[&EnterpriseAuditExportRecord],
        expected: &[&EnterpriseAuditExportRecord],
    ) {
        assert_eq!(observed.len(), expected.len());
        for (left, right) in observed.iter().zip(expected) {
            assert!(std::ptr::eq(*left, *right));
        }
    }

    #[test]
    fn selected_audit_query_offsets_preserve_generic_task_rows_and_pointer_identity() {
        let exports = vec![record(0), record(1), record(2)];
        let mut index = index();
        index
            .by_task_id
            .insert("23".to_owned(), vec![2, 3, 0, usize::MAX, 2, 1]);
        index.by_task_id.insert(u64::MAX.to_string(), vec![1, 0, 1]);
        index.by_task_id.insert("0".to_owned(), Vec::new());
        for declared_total in [0, 1, exports.len(), usize::MAX] {
            index.total_records = declared_total;
            for task in [0, 23, 24, u64::MAX] {
                let observed = query_audit_export_by_task_id(&exports, &index, task);
                let expected = query_audit_export_by_task_id_original(&exports, &index, task);
                same_rows(&observed, &expected);
                assert_eq!(
                    serde_json::to_vec(&observed).unwrap(),
                    serde_json::to_vec(&expected).unwrap()
                );
            }
        }
        let observed = query_audit_export_by_task_id(&exports, &index, 23);
        for (row, offset) in observed.iter().zip([2usize, 0, 2, 1]) {
            assert!(std::ptr::eq(*row, &exports[offset]));
        }
        assert_eq!(observed.len(), 4);
        assert!(query_audit_export_by_task_id(&[], &index, 23).is_empty());
    }

    #[test]
    fn selected_audit_query_offsets_preserve_generic_fingerprint_normalization_and_order() {
        let exports = vec![record(0), record(1), record(2)];
        let mut index = index();
        index
            .by_provenance_fingerprint
            .insert("***".to_owned(), vec![2, 3, 2, 0, usize::MAX]);
        index
            .by_provenance_fingerprint
            .insert("abc".to_owned(), vec![1, usize::MAX, 0, 1]);
        index
            .by_provenance_fingerprint
            .insert("'abc'".to_owned(), vec![2, 0, 2]);
        index
            .by_provenance_fingerprint
            .insert("''".to_owned(), vec![2, 1, 2]);
        index
            .by_provenance_fingerprint
            .insert("ABC".to_owned(), vec![usize::MAX]);
        for value in ["***", " AbC ", "界", "", "'ABC'", "missing"] {
            let observed = query_audit_export_by_provenance_fingerprint(&exports, &index, value);
            let expected =
                query_audit_export_by_provenance_fingerprint_original(&exports, &index, value);
            same_rows(&observed, &expected);
            assert_eq!(
                serde_json::to_vec(&observed).unwrap(),
                serde_json::to_vec(&expected).unwrap()
            );
        }
        let wrapped = format!("{}ABC{}", "'".repeat(17), "'".repeat(17));
        let first = normalize_provenance_fingerprint_lookup(&wrapped).unwrap();
        assert_eq!(first, "'abc'");
        let rows_from_raw =
            query_audit_export_by_provenance_fingerprint(&exports, &index, &wrapped);
        let rows_from_first =
            query_audit_export_by_provenance_fingerprint(&exports, &index, &first);
        for (row, offset) in rows_from_raw.iter().zip([2usize, 0, 2]) {
            assert!(std::ptr::eq(*row, &exports[offset]));
        }
        for (row, offset) in rows_from_first.iter().zip([1usize, 0, 1]) {
            assert!(std::ptr::eq(*row, &exports[offset]));
        }
        assert_eq!((rows_from_raw.len(), rows_from_first.len()), (3, 3));
        let empty_wrapped = "'".repeat(34);
        let first = normalize_provenance_fingerprint_lookup(&empty_wrapped).unwrap();
        assert_eq!(first, "''");
        assert_eq!(index.by_provenance_fingerprint[&first], [2, 1, 2]);
        assert!(query_audit_export_by_provenance_fingerprint(&exports, &index, &first).is_empty());
        assert!(query_audit_export_by_provenance_fingerprint(&[], &index, "***").is_empty());
    }

    #[test]
    fn selected_audit_query_offsets_keep_100001_duplicate_unordered_hits() {
        let exports = vec![record(0); 100_001];
        let mut index = index();
        let mut offsets = vec![usize::MAX, exports.len(), 100_000, 0, 100_000, 1];
        offsets.extend((0..100_001usize).map(|ordinal| match ordinal % 5 {
            0 => usize::MAX,
            1 => exports.len(),
            2 => 7,
            _ => 100_000 - ordinal,
        }));
        index.by_task_id.insert("23".to_owned(), offsets.clone());
        index
            .by_provenance_fingerprint
            .insert("***".to_owned(), offsets.clone());
        for declared_total in [0, usize::MAX] {
            index.total_records = declared_total;
            let observed = query_audit_export_by_task_id(&exports, &index, 23);
            let expected = query_audit_export_by_task_id_original(&exports, &index, 23);
            same_rows(&observed, &expected);
            let fingerprint = query_audit_export_by_provenance_fingerprint(&exports, &index, "***");
            let fingerprint_expected =
                query_audit_export_by_provenance_fingerprint_original(&exports, &index, "***");
            same_rows(&fingerprint, &fingerprint_expected);
            same_rows(&observed, &fingerprint);
            for (row, offset) in observed.iter().take(4).zip([100_000usize, 0, 100_000, 1]) {
                assert!(std::ptr::eq(*row, &exports[offset]));
            }
        }
        assert_eq!(index.by_task_id["23"], offsets);
        assert_eq!(index.by_provenance_fingerprint["***"], offsets);
    }

    #[test]
    fn selected_audit_query_offsets_preserve_constructed_query_rows_and_independent_hits() {
        let exports = vec![record(0), record(1), record(2)];
        let mut index = index();
        let offsets = vec![2, usize::MAX, 0, 3, 2];
        index.by_task_id.insert("23".to_owned(), offsets.clone());
        index
            .by_provenance_fingerprint
            .insert("***".to_owned(), offsets.clone());
        for fingerprint in [None, Some("***")] {
            let (observed, expected) = match fingerprint {
                None => (
                    query_audit_export_by_task_id(&exports, &index, 23),
                    query_audit_export_by_task_id_original(&exports, &index, 23),
                ),
                Some(value) => (
                    query_audit_export_by_provenance_fingerprint(&exports, &index, value),
                    query_audit_export_by_provenance_fingerprint_original(&exports, &index, value),
                ),
            };
            same_rows(&observed, &expected);
            let out = QueryAuditOutput {
                hit_indexes: offsets.clone(),
                records: observed
                    .into_iter()
                    .cloned()
                    .map(QueryAuditRecord::from)
                    .collect(),
                provenance_fingerprint: fingerprint.map(str::to_owned),
            };
            let original = QueryAuditOutput {
                hit_indexes: offsets.clone(),
                records: expected
                    .into_iter()
                    .cloned()
                    .map(QueryAuditRecord::from)
                    .collect(),
                provenance_fingerprint: fingerprint.map(str::to_owned),
            };
            assert_eq!(out.hit_indexes.len(), 5);
            assert_eq!(out.records.len(), 3);
            assert_eq!(
                serde_json::to_vec(&out).unwrap(),
                serde_json::to_vec(&original).unwrap()
            );
            assert_eq!(
                serialize_constructed_query_audit_output(&out).unwrap(),
                serde_json::to_string_pretty(&original).unwrap()
            );
            let records = serde_json::to_value(&out).unwrap()["records"]
                .as_array()
                .unwrap()
                .to_vec();
            for row in records {
                assert_eq!(row.as_object().unwrap().len(), 21);
                assert!(row["proof_type"].is_null());
                assert!(row["timestamp"].is_null());
                assert_eq!(row["settlement_status"], row["status"]);
            }
        }
    }
}

#[cfg(all(test, worker_decisions_hia))]
mod native_audit_path_format_tests {
    use super::*;
    use std::ffi::OsStr;
    use std::os::unix::ffi::OsStrExt;

    fn compare(raw: &[u8]) -> AuditExportFormat {
        let path = Path::new(OsStr::from_bytes(raw));
        let expected = detect_audit_export_format_original(path);
        assert_eq!(detect_audit_export_format(path), expected, "{:?}", path);
        expected
    }

    #[test]
    fn selected_audit_path_format_preserves_raw_unix_extension_semantics() {
        for path in [
            b"a.md".as_slice(),
            b"/report.Md",
            b"x.MarKDoWn",
            b".hidden.md",
            b"..md",
            b"x.MD///././",
            b"parent//.//report.markdown/",
            b"\xff.md",
            b"a\x00.md",
            b"folder.md/.",
            b"dir.md/../keep.MD",
            b"foo\\bar.md",
        ] {
            assert_eq!(compare(path), AuditExportFormat::Markdown);
        }
        for path in [
            b"".as_slice(),
            b".",
            b"..",
            b"///",
            b"///.///",
            b".md",
            b".markdown",
            b"a.md/..",
            b"a.md/../.",
            b"a.md/.hidden",
            b"a.md.bak",
            b"a.",
            b"a",
            b"a.JSONL",
            b"a.m\xffd",
            b"a.\xc5\xbfD",
            b"a.mD\x00",
            b"a.md/child",
            b"a.md\\child",
            b"...",
            b"./.markdown/./.",
            b"folder.md/.//..//.",
        ] {
            assert_eq!(compare(path), AuditExportFormat::Jsonl);
        }
        for byte in 0..=u8::MAX {
            compare(&[byte, b'.', b'M', b'd']);
            compare(&[b'a', b'.', byte, b'd']);
            compare(&[b'a', b'.', b'm', byte]);
        }
    }

    #[test]
    fn selected_audit_path_format_preserves_wide_paths_without_a_transport_cap() {
        let mut prefix = vec![b'x'; 1_048_577];
        prefix.extend_from_slice(b".mArKdOwN");
        assert_eq!(compare(&prefix), AuditExportFormat::Markdown);
        prefix.extend_from_slice(b"/..");
        assert_eq!(compare(&prefix), AuditExportFormat::Jsonl);
        let mut suffix = b"wide.MD".to_vec();
        for _ in 0..524_289 {
            suffix.extend_from_slice(b"/.");
        }
        assert_eq!(compare(&suffix), AuditExportFormat::Markdown);
        let mut opaque = vec![0xff; 1_048_577];
        opaque.extend_from_slice(b".md");
        assert_eq!(compare(&opaque), AuditExportFormat::Markdown);
    }

    #[test]
    fn selected_audit_path_format_reaches_actual_export_before_index_publication() {
        let temporary = tempfile::tempdir().unwrap();
        let ingress = temporary.path().join("empty.jsonl");
        fs::write(&ingress, b"").unwrap();
        let markdown = render_enterprise_audit_markdown_original(&[]);
        let index = serde_json::to_string_pretty(&build_audit_export_index(&[])).unwrap();
        for (name, expected) in [
            ("report.MARKDOWN", markdown.as_bytes()),
            (".hidden.Md", markdown.as_bytes()),
            (".md", b"".as_slice()),
            ("report.md.bak", b"".as_slice()),
            ("report.jsonl", b"".as_slice()),
        ] {
            let output = temporary.path().join(name);
            handle_export_audit(ingress.clone(), output.clone()).unwrap();
            assert_eq!(fs::read(&output).unwrap(), expected);
            assert_eq!(
                fs::read(audit_export_index_path(&output)).unwrap(),
                index.as_bytes()
            );
        }
    }
}
