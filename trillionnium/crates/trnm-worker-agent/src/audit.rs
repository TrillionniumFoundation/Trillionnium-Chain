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

use crate::{
    load_ingress_records, normalized_agent_protocol, normalized_compliance_profile,
    normalized_optional_field, normalized_provenance_label, normalized_provider_request_id,
    trim_boundary_audit_fillers, MessageIngressRecord,
};
#[cfg(any(not(worker_decisions_hia), test))]
use crate::{reputation_gap_bps_from_best, reputation_signal_from_delta, reputation_surface};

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

pub(crate) fn audit_status_phase(status: &str) -> &'static str {
    match status {
        "completed" | "slashed" | "rejected" | "cancelled" => "terminal",
        _ => "active",
    }
}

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
    index
        .by_task_id
        .get(&task_id.to_string())
        .into_iter()
        .flat_map(|rows| rows.iter().filter_map(|idx| exports.get(*idx)))
        .collect()
}

pub(crate) fn normalize_provenance_fingerprint_lookup(value: &str) -> Option<String> {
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

    #[cfg(test)]
    AUDIT_REPUTATION_NATIVE_CALLS.with(|calls| calls.set(calls.get() + 1));
    let reputation =
        trnm_worker_task_state_boundary::audit_reputation::project(rec.reputation_delta)
            .expect("selected native Worker audit projection refused its typed request");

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

pub(crate) fn handle_export_audit(ingress_file: PathBuf, output_file: PathBuf) -> Result<()> {
    let records = load_ingress_records(&ingress_file)?;
    let mut exports = Vec::new();

    for rec in &records {
        if matches!(
            rec.status.as_str(),
            "reveal_submitted" | "rejected" | "failed_submission" | "failed_adapter"
        ) {
            exports.push(to_enterprise_audit_export(rec));
        }
    }

    if let Some(parent) = output_file.parent() {
        fs::create_dir_all(parent)?;
    }

    let mut file = fs::File::create(&output_file)?;
    match detect_audit_export_format(&output_file) {
        AuditExportFormat::Jsonl => {
            for export in &exports {
                let line = serde_json::to_string(export)?;
                file.write_all(line.as_bytes())?;
                file.write_all(b"\n")?;
            }
        }
        AuditExportFormat::Markdown => {
            file.write_all(render_enterprise_audit_markdown(&exports).as_bytes())?;
        }
    }

    let index = build_audit_export_index(&exports);
    if let Some(first) = exports.first() {
        let _ = query_audit_export_by_task_id(&exports, &index, first.task_id);
    }
    let index_file = audit_export_index_path(&output_file);
    fs::write(&index_file, serde_json::to_string_pretty(&index)?)?;

    println!(
        "[agent] exported audit records={} file={} index_file={} format={:?}",
        exports.len(),
        output_file.display(),
        index_file.display(),
        detect_audit_export_format(&output_file)
    );
    Ok(())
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
    println!("{}", serde_json::to_string_pretty(&out)?);
    Ok(())
}
