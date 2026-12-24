// Included only into an isolated current copy of the original trnm-types library.
// Original private atom predicate remains the boundary; native implementation
// owns the subsequent typed report classification and ordering only.
use super::*;
use std::io::Write;

fn atom(value: Option<&str>) -> u8 {
    match value {
        None => 0,
        Some(s) if has_canonical_metadata_atom(s) => 1,
        Some(_) => 2,
    }
}
fn optional(state: u8) -> Option<String> {
    match state {
        0 => None,
        1 => Some("canonical".into()),
        2 => Some(" padded ".into()),
        _ => unreachable!(),
    }
}
fn meter(state: u8) -> Option<TaskMeteringSnapshot> {
    if state == 0 {
        return None;
    }
    Some(
        serde_json::from_value(serde_json::json!({
            "workload_class":"llm_inference","metering_schema":"llm_token_meter_v1",
            "receipt_hash":if state==1 {"receipt"} else {""},
            "prompt_tokens":0,"generated_tokens":0,"decode_steps":0,"kv_bytes_moved":0,
            "normalized_work_units":0,"prompt_token_weight":1,"generated_token_weight":1,
            "decode_step_weight":1,"kv_byte_weight":0
        }))
        .unwrap(),
    )
}
fn settlement(state: u8) -> Option<TaskSettlementSnapshot> {
    if state == 0 {
        return None;
    }
    Some(TaskSettlementSnapshot {
        settlement_schema: "service_usage_v2".into(),
        tokenizer_id: "fixture-tokenizer".into(),
        tokenizer_version: "1".into(),
        output_hash: "fixture-output".into(),
        output_token_count: 1,
        output_root: Some(if state == 1 {
            "root".into()
        } else {
            " bad ".into()
        }),
        output_span_commitment: None,
    })
}
fn settlement_frame(s: Option<&TaskSettlementSnapshot>, frame: &mut Vec<u8>) {
    if let Some(s) = s {
        frame.extend([
            1,
            atom(Some(&s.settlement_schema)),
            atom(Some(&s.tokenizer_id)),
            atom(Some(&s.tokenizer_version)),
            atom(Some(&s.output_hash)),
            atom(s.output_root.as_deref()),
            atom(s.output_span_commitment.as_deref()),
        ]);
    } else {
        frame.extend([0; 7]);
    }
}
fn frame(metadata: &TaskMetadata, fallback: Option<&TaskSettlementSnapshot>) -> Vec<u8> {
    let mut out = b"TMCRPT01".to_vec();
    out.extend([
        atom(metadata.note.as_deref()),
        atom(metadata.task_type.as_deref()),
        atom(metadata.input_hash.as_deref()),
    ]);
    if let Some(model) = metadata.model.as_ref() {
        out.extend([
            1,
            atom(model.model_id.as_deref()),
            atom(model.model_digest.as_deref()),
            atom(model.version.as_deref()),
        ]);
    } else {
        out.extend([0; 4]);
    }
    if let Some(prov) = metadata.provenance.as_ref() {
        out.extend([
            1,
            atom(prov.producer_did.as_deref()),
            atom(prov.produced_at.as_deref()),
            atom(prov.provenance_index.as_deref()),
        ]);
    } else {
        out.extend([0; 4]);
    }
    if let Some(m) = metadata.metering.as_ref() {
        out.extend([
            1,
            atom(Some(&m.workload_class)),
            atom(Some(&m.metering_schema)),
            atom(Some(&m.receipt_hash)),
        ]);
    } else {
        out.extend([0; 4]);
    }
    settlement_frame(metadata.settlement.as_ref(), &mut out);
    settlement_frame(fallback, &mut out);
    assert_eq!(out.len(), 37);
    out
}
fn report_bytes(metadata: &TaskMetadata, fallback: Option<&TaskSettlementSnapshot>) -> [u8; 12] {
    let report = metadata.compatibility_report_with_settlement_snapshot(fallback);
    let p = report.compatibility;
    assert_eq!(
        p,
        metadata.compatibility_profile_with_settlement_snapshot(fallback)
    );
    assert_eq!(
        report.findings,
        metadata.compatibility_findings_with_settlement_snapshot(fallback)
    );
    assert_eq!(report.primary_finding(), report.findings.first().copied());
    assert_eq!(
        report.requires_governance_upgrade,
        p.requires_governance_upgrade()
    );
    let mut out = [0; 12];
    out[..8].copy_from_slice(&[
        u8::from(p.legacy_note_only),
        u8::from(p.canonical_core_fields),
        u8::from(p.complete_metering_snapshot),
        u8::from(p.complete_settlement_snapshot),
        u8::from(p.is_runtime_compatible()),
        u8::from(report.requires_governance_upgrade),
        match report.settlement_snapshot_source {
            TaskSettlementSnapshotSource::Absent => 0,
            TaskSettlementSnapshotSource::LegacyFallback => 1,
            TaskSettlementSnapshotSource::ThreadedMetadata => 2,
        },
        report.findings.len() as u8,
    ]);
    for (i, f) in report.findings.into_iter().enumerate() {
        out[8 + i] = match f {
            TaskMetadataCompatibilityFinding::LegacyNoteOnlyPayload => 1,
            TaskMetadataCompatibilityFinding::NonCanonicalCoreFields => 2,
            TaskMetadataCompatibilityFinding::IncompleteMeteringSnapshot => 3,
            TaskMetadataCompatibilityFinding::IncompleteSettlementSnapshot => 4,
        };
    }
    out
}
fn emit(file: &mut std::fs::File, m: &TaskMetadata, f: Option<&TaskSettlementSnapshot>) {
    file.write_all(&frame(m, f)).unwrap();
    file.write_all(&report_bytes(m, f)).unwrap();
}
#[test]
fn exact_task_metadata_compatibility_report_reference() {
    let mut file =
        std::fs::File::create(std::env::var_os("TRNM_METADATA_COMPAT_CAPTURE").unwrap()).unwrap();
    file.write_all(b"TMREFV01").unwrap();
    for note in 0..3 {
        for task in 0..3 {
            for metering in 0..3 {
                for inline in 0..3 {
                    for fallback in 0..3 {
                        let m = TaskMetadata {
                            note: optional(note),
                            task_type: optional(task),
                            metering: meter(metering),
                            settlement: settlement(inline),
                            ..Default::default()
                        };
                        let f = settlement(fallback);
                        emit(&mut file, &m, f.as_ref());
                    }
                }
            }
        }
    }
    for model in 0..4 {
        for prov in 0..4 {
            for input in 0..3 {
                let m = TaskMetadata {
                    note: Some("legacy".into()),
                    input_hash: optional(input),
                    model: match model {
                        0 => None,
                        1 => Some(TaskModelMetadata::default()),
                        2 => Some(TaskModelMetadata {
                            model_id: optional(1),
                            model_digest: optional(1),
                            version: optional(1),
                        }),
                        _ => Some(TaskModelMetadata {
                            model_id: optional(1),
                            model_digest: optional(2),
                            version: optional(1),
                        }),
                    },
                    provenance: match prov {
                        0 => None,
                        1 => Some(TaskProvenanceMetadata::default()),
                        2 => Some(TaskProvenanceMetadata {
                            producer_did: optional(1),
                            produced_at: optional(1),
                            provenance_index: optional(1),
                            ..Default::default()
                        }),
                        _ => Some(TaskProvenanceMetadata {
                            producer_did: optional(1),
                            produced_at: optional(1),
                            provenance_index: optional(2),
                            ..Default::default()
                        }),
                    },
                    ..Default::default()
                };
                emit(&mut file, &m, None);
            }
        }
    }
    for root in 0..3 {
        for span in 0..3 {
            for placement in 0..3 {
                let mut s = settlement(1).unwrap();
                s.output_root = optional(root);
                s.output_span_commitment = optional(span);
                let mut m = TaskMetadata::default();
                let mut f = None;
                match placement {
                    0 => m.settlement = Some(s),
                    1 => f = Some(s),
                    _ => {
                        m.settlement = Some(s);
                        f = settlement(2);
                    }
                }
                emit(&mut file, &m, f.as_ref());
            }
        }
    }
    for atom in [
        "",
        " ",
        "\u{00a0}",
        "\u{2003}edge",
        "edge\u{00a0}",
        "中间",
        "a b",
        "\u{200b}",
    ] {
        let m = TaskMetadata {
            note: Some(atom.into()),
            ..Default::default()
        };
        emit(&mut file, &m, None);
    }
}
