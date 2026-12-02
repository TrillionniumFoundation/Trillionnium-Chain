//! Failure-only test evidence independent of successful libtest output capture.
//! No business operation, retry, live deadline or production path is changed.
use super::{Process, Worker};
use crate::pq_rollback_witness::test_observation;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    fs::OpenOptions,
    io::Read,
    os::unix::fs::{MetadataExt, OpenOptionsExt},
    sync::atomic::{AtomicUsize, Ordering},
};

const PREFIX: &str = "TRNM_PQ_FIXTURE_FAILURE_V1 ";
const PHASE_PREFIX: &str = "TRNM_PQ_FIXTURE_PHASE_DETAILS_V1 ";
const MAX_CHILD_BYTES: usize = 32 * 1024;
const MAX_LINE_BYTES: usize = 16 * 1024;
const MAX_FAILURE_LOG_BYTES: usize = 64 * 1024;
// Separate, finite failure evidence; the existing 256 KiB observer budget and
// its normal output remain unchanged. This does not grant execution authority.
static FAILURE_LOG_REMAINING: AtomicUsize = AtomicUsize::new(MAX_FAILURE_LOG_BYTES);

fn projection(snapshot: &Value) -> Value {
    let fields = [
        "schema",
        "process_id",
        "measurement_unavailable",
        "encoding_truncated",
        "cpu_is_calling_thread_only",
        "operation_ids_are_process_local",
        "mark_order",
        "records_started",
        "records_completed",
        "records_closed",
        "records_overwritten",
        "measurement_failures",
        "has_open_operations",
        "scope_snapshot_is_final",
        "failure_checkpoint_saved",
        "last_failure",
        "last_service_failure",
        "last_tcp_failure",
    ];
    let mut value = serde_json::Map::new();
    for field in fields {
        value.insert(
            field.to_owned(),
            snapshot.get(field).cloned().unwrap_or(Value::Null),
        );
    }
    let records = snapshot
        .get("records")
        .and_then(Value::as_array)
        .map(|rows| {
            rows.iter()
                .take(8)
                .map(|row| {
                    let mut record = serde_json::Map::new();
                    for field in [
                        "id",
                        "kind",
                        "closed",
                        "accepted",
                        "error",
                        "wall_ns",
                        "thread_cpu_ns",
                        "original_remaining_ns",
                        "effective_remaining_ns",
                        "last_phase",
                        "transport_entered",
                        "cas_commit_attempted",
                        "cas_committed",
                        "local_commit_attempted",
                        "local_committed",
                        "matching_cas_receipt",
                    ] {
                        record.insert(
                            field.to_owned(),
                            row.get(field).cloned().unwrap_or(Value::Null),
                        );
                    }
                    Value::Object(record)
                })
                .collect::<Vec<_>>()
        });
    value.insert(
        "records".to_owned(),
        records.map_or(Value::Null, Value::Array),
    );
    value.insert(
        "nested_intervals_are_not_additive".to_owned(),
        Value::Bool(true),
    );
    value.insert("observation_has_authority".to_owned(), Value::Bool(false));
    Value::Object(value)
}

// Retain the same bounded raw snapshot for a separate, later diagnostic frame.
// The original typed-cause projection and its read/identity checks stay intact.
fn child_snapshot(external: &Process) -> (Value, Option<Value>) {
    // Cleanup must already have observed this exact child's exit. Missing,
    // oversized, changed or malformed evidence is unknown, never a zero result.
    if external.status.is_none() {
        return (
            json!({"status":"UNKNOWN","reason":"child_exit_not_observed"}),
            None,
        );
    }
    let read = || -> Option<Value> {
        let mut file = OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC | libc::O_NONBLOCK)
            .open(external.directory.path().join(test_observation::CHILD_FILE))
            .ok()?;
        let before = file.metadata().ok()?;
        if !before.is_file() || before.nlink() != 1 || before.len() > MAX_CHILD_BYTES as u64 {
            return None;
        }
        let mut bytes = Vec::new();
        (&mut file)
            .take(MAX_CHILD_BYTES as u64 + 1)
            .read_to_end(&mut bytes)
            .ok()?;
        let after = file.metadata().ok()?;
        let identity = |m: &std::fs::Metadata| {
            (
                m.dev(),
                m.ino(),
                m.mode(),
                m.nlink(),
                m.len(),
                m.mtime(),
                m.mtime_nsec(),
                m.ctime(),
                m.ctime_nsec(),
            )
        };
        if identity(&before) != identity(&after)
            || bytes.len() != before.len() as usize
            || bytes.len() > MAX_CHILD_BYTES
            || bytes.last() != Some(&b'\n')
        {
            return None;
        }
        let prefix = test_observation::PREFIX.as_bytes();
        let body = bytes.strip_prefix(prefix)?;
        if body[..body.len() - 1].contains(&b'\n') {
            return None;
        }
        let value: Value = serde_json::from_slice(body).ok()?;
        if value["schema"] != "pon-pq-test-phase-observation-v1"
            || value["process_id"].as_u64() != Some(u64::from(external.pid))
        {
            return None;
        }
        Some(value)
    };
    read().map_or_else(
        || {
            (
                json!({"status":"UNKNOWN","reason":"bounded_original_child_snapshot_unavailable"}),
                None,
            )
        },
        |snapshot| {
            (
                json!({"status":"OBSERVED","snapshot":projection(&snapshot)}),
                Some(snapshot),
            )
        },
    )
}

fn encode_line(value: &Value, remaining: &AtomicUsize) -> Option<String> {
    encode_prefixed_line(PREFIX, value, remaining)
}

fn encode_prefixed_line(prefix: &str, value: &Value, remaining: &AtomicUsize) -> Option<String> {
    let encoded = serde_json::to_string(value).ok()?;
    let bytes = prefix.len().checked_add(encoded.len())?.checked_add(1)?;
    if bytes > MAX_LINE_BYTES {
        return None;
    }
    remaining
        .fetch_update(Ordering::AcqRel, Ordering::Acquire, |n| {
            n.checked_sub(bytes)
        })
        .ok()?;
    Some(format!("{prefix}{encoded}\n"))
}

#[derive(Clone, Copy)]
enum CasSide {
    Client,
    Service,
}

fn cas_phase_details(snapshot: &Value, side: CasSide) -> Value {
    let (kind, names): (&str, &[&str]) = match side {
        CasSide::Client => (
            "client_cas",
            &[
                "client_entry",
                "challenge_and_body",
                "request_sign_including_self_verify",
                "before_send_hook",
                "before_transport",
                "transport",
                "reply_context",
                "client_reply_verify",
                "client_final",
            ],
        ),
        CasSide::Service => (
            "service_cas",
            &[
                "service_entry_and_storage",
                "service_request_context",
                "service_request_verify",
                "service_read",
                "service_cas",
                "service_commit",
                "service_final_storage",
                "reply_sign_including_self_verify",
                "service_final",
            ],
        ),
    };
    let records = snapshot.get("records").and_then(Value::as_array);
    let record = records
        .into_iter()
        .flatten()
        .take(8)
        .filter(|row| row["kind"].as_str() == Some(kind) && row["id"].as_u64().is_some())
        .max_by_key(|row| row["id"].as_u64());
    let phases = record
        .and_then(|row| row.get("phases"))
        .and_then(Value::as_array);
    let rows = names.iter().map(|name| {
        let mut matching = phases.into_iter().flatten().take(33)
            .filter(|phase| phase["phase"].as_str() == Some(*name));
        let first = matching.next();
        let duplicate = matching.next().is_some();
        let samples = first.filter(|_| !duplicate).and_then(|row| row.get("samples"));
        let mut fields = serde_json::Map::new();
        for field in ["started", "completed", "failed", "unfinished", "wall_ns",
                      "thread_cpu_ns", "wall_unknown", "cpu_unknown"] {
            fields.insert(field.to_owned(), samples.and_then(|value| value.get(field))
                .and_then(Value::as_u64).map_or(Value::Null, Value::from));
        }
        json!({"phase":name,
            "status":if duplicate {"DUPLICATE"} else if first.is_none() {"MISSING"} else {"OBSERVED"},
            "unknown_numeric_fields":fields.iter().filter_map(|(key,value)|value.is_null().then_some(key)).collect::<Vec<_>>(),
            "samples":fields})
    }).collect::<Vec<_>>();
    json!({
        "kind":kind, "process_id":snapshot["process_id"].as_u64(),
        "record_id":record.and_then(|row|row["id"].as_u64()),
        "status":if snapshot["measurement_unavailable"] == true {"SOURCE_UNAVAILABLE"}
            else if snapshot["encoding_truncated"] == true {"SOURCE_TRUNCATED"}
            else if record.is_none() {"RECORD_MISSING"}
            else if phases.is_none() {"PHASES_MISSING"} else {"OBSERVED"},
        "record_scan_truncated":records.is_some_and(|rows|rows.len()>8),
        "phase_scan_truncated":phases.is_some_and(|rows|rows.len()>33),
        "selection":"latest matching id among at most eight retained records",
        "phases":rows,
    })
}

fn encode_phase_details(
    parent: &Value,
    child: Option<&Value>,
    typed_cause_line: &str,
    remaining: &AtomicUsize,
) -> Option<String> {
    let cause_digest = format!("{:x}", Sha256::digest(typed_cause_line.as_bytes()));
    let details = json!({
        "schema":"pon-pq-test-failure-phase-details-v1",
        "typed_cause_sha256":cause_digest,
        "stage":"after_owned_cleanup",
        "parent":cas_phase_details(parent, CasSide::Client),
        "child":child.map(|snapshot|cas_phase_details(snapshot, CasSide::Service)),
        "child_snapshot_available":child.is_some(),
        "nested_intervals_are_not_additive":true,
        "snapshot_is_not_service_completion":true,
        "observation_has_authority":false,
        "qualification":false,
    });
    encode_prefixed_line(PHASE_PREFIX, &details, remaining)
}

pub(super) fn emit(scope: &test_observation::Scope, worker: &Worker, external: &Process) {
    let parent_snapshot = scope.snapshot();
    let (child, child_snapshot) = child_snapshot(external);
    let value = json!({
        "schema":"pon-pq-test-unexpected-failure-v1",
        "stage":"after_owned_cleanup",
        "parent":projection(&parent_snapshot),
        "child":child,
        "worker_join_observed":worker.joined,
        "child_exit_observed":external.status.is_some(),
        "child_exit_success":external.status.map(|status|status.success()),
        "metrics":worker.metrics.as_ref(),
        "business_result_preserved":true,
        "request_retry":false,
        "qualification":false,
    });
    let line = encode_line(&value, &FAILURE_LOG_REMAINING).or_else(|| {
        encode_line(
            &json!({
                "schema":"pon-pq-test-unexpected-failure-v1",
                "status":"UNKNOWN",
                "reason":"failure_record_oversized_or_budget_exhausted",
                "business_result_preserved":true,
                "qualification":false,
            }),
            &FAILURE_LOG_REMAINING,
        )
    });
    if let Some(line) = line {
        eprint!("{line}");
        // Original cause is encoded, charged and emitted first, byte-for-byte
        // under its existing profile. A supplement never causes its fallback.
        // Both frames share the unchanged finite process budget; later failures
        // can still exhaust it. No emitted supplement means unknown phase data.
        if let Some(phases) = encode_phase_details(
            &parent_snapshot,
            child_snapshot.as_ref(),
            &line,
            &FAILURE_LOG_REMAINING,
        ) {
            eprint!("{phases}");
        }
    }
}

#[test]
fn failure_projection_retains_typed_cause_and_unknown_fields_without_request_data() {
    let source = json!({
        "schema":"pon-pq-test-phase-observation-v1",
        "cpu_is_calling_thread_only":true,
        "operation_ids_are_process_local":true,
        "mark_order":["decode", "verify"],
        "last_tcp_failure":{"error":{"code":"PQ_WITNESS_DEADLINE"}},
        "records":[{"kind":"client_current","accepted":false,"effective_remaining_ns":250000000,
                    "request":"never-export","signature":"never-export"}],
        "request":"never-export",
    });
    let projected = projection(&source);
    assert_eq!(projected["last_tcp_failure"], source["last_tcp_failure"]);
    for field in [
        "cpu_is_calling_thread_only",
        "operation_ids_are_process_local",
        "mark_order",
    ] {
        assert_eq!(projected[field], source[field]);
    }
    assert!(projected["measurement_failures"].is_null());
    assert_eq!(projected["records"][0]["effective_remaining_ns"], 250000000);
    assert!(projected.get("request").is_none());
    assert!(projected["records"][0].get("signature").is_none());
    assert_eq!(projected["observation_has_authority"], false);
}

#[test]
fn failure_receipt_byte_limit_and_exhaustion_never_reset_the_local_budget() {
    let budget = AtomicUsize::new(MAX_FAILURE_LOG_BYTES);
    let huge = json!({"ignored": "x".repeat(MAX_LINE_BYTES)});
    assert!(encode_line(&huge, &budget).is_none());
    assert_eq!(budget.load(Ordering::Acquire), MAX_FAILURE_LOG_BYTES);
    let record = json!({"schema":"pon-pq-test-unexpected-failure-v1","qualification":false});
    let encoded = encode_line(&record, &budget).unwrap();
    assert!(encoded.len() <= MAX_LINE_BYTES);
    assert_eq!(
        budget.load(Ordering::Acquire),
        MAX_FAILURE_LOG_BYTES - encoded.len()
    );
    let exact = AtomicUsize::new(encoded.len());
    assert_eq!(encode_line(&record, &exact).unwrap(), encoded);
    assert_eq!(exact.load(Ordering::Acquire), 0);
    assert!(encode_line(&record, &exact).is_none());
    assert_eq!(exact.load(Ordering::Acquire), 0);
}

#[test]
fn cas_phase_projection_keeps_latest_identity_and_only_fixed_numeric_fields() {
    let mut source = json!({"process_id":17, "records":[
        {"id":5,"kind":"service_cas","phases":[]},
        {"id":6,"kind":"service_cas","request":"never-export","phases":[
            {"phase":"service_commit","samples":{"started":1,"completed":1,
                "wall_ns":7,"thread_cpu_ns":null,"cpu_unknown":1,"failed":"never-export"}},
            {"phase":"never-export","samples":{"wall_ns":999}}]},
        {"id":8,"kind":"client_cas","phases":[]}]});
    let projected = cas_phase_details(&source, CasSide::Service);
    assert_eq!(projected["record_id"], 6);
    assert_eq!(projected["phases"].as_array().unwrap().len(), 9);
    let commit = &projected["phases"][5];
    assert_eq!(commit["phase"], "service_commit");
    assert_eq!(commit["samples"]["wall_ns"], 7);
    assert!(commit["samples"]["thread_cpu_ns"].is_null());
    assert!(commit["samples"]["failed"].is_null());
    assert!(!serde_json::to_string(&projected)
        .unwrap()
        .contains("never-export"));
    source["records"][1]["phases"]
        .as_array_mut()
        .unwrap()
        .push(json!({"phase":"service_commit","samples":{"wall_ns":1}}));
    let duplicate = cas_phase_details(&source, CasSide::Service);
    assert_eq!(duplicate["phases"][5]["status"], "DUPLICATE");
    assert!(duplicate["phases"][5]["samples"]["wall_ns"].is_null());
}

#[test]
fn absent_and_truncated_phase_snapshots_remain_explicit_unknowns() {
    let mut source = json!({"records":[{"id":8,"kind":"client_cas"}]});
    let missing = cas_phase_details(&source, CasSide::Client);
    assert_eq!(missing["status"], "PHASES_MISSING");
    assert!(missing["phases"]
        .as_array()
        .unwrap()
        .iter()
        .all(|row| row["status"] == "MISSING" && row["samples"]["wall_ns"].is_null()));
    source["encoding_truncated"] = Value::Bool(true);
    assert_eq!(
        cas_phase_details(&source, CasSide::Client)["status"],
        "SOURCE_TRUNCATED"
    );
    let mut phases = vec![json!({"phase":"transport","samples":{"wall_ns":7}})];
    phases.extend((0..33).map(|_| json!({"phase":"ignored"})));
    let mut records = vec![json!({"id":8,"kind":"client_cas","phases":phases})];
    records.extend((0..7).map(|_| json!({"id":0,"kind":"ignored"})));
    records.push(json!({"id":99,"kind":"client_cas","phases":[]}));
    let bounded = cas_phase_details(&json!({"records":records}), CasSide::Client);
    assert_eq!(bounded["record_id"], 8);
    assert_eq!(bounded["record_scan_truncated"], true);
    assert_eq!(bounded["phase_scan_truncated"], true);
    assert_eq!(bounded["phases"].as_array().unwrap().len(), 9);
}

#[test]
fn separate_phase_frame_preserves_original_cause_and_shared_byte_limits() {
    let value = json!({"schema":"pon-pq-test-unexpected-failure-v1","qualification":false});
    let original = encode_line(&value, &AtomicUsize::new(MAX_FAILURE_LOG_BYTES)).unwrap();
    let exact = AtomicUsize::new(original.len());
    assert_eq!(encode_line(&value, &exact).unwrap(), original);
    assert!(encode_phase_details(&Value::Null, None, &original, &exact).is_none());
    assert_eq!(exact.load(Ordering::Acquire), 0);
    let shared = AtomicUsize::new(MAX_FAILURE_LOG_BYTES);
    assert_eq!(encode_line(&value, &shared).unwrap(), original);
    let phase = encode_phase_details(&Value::Null, None, &original, &shared).unwrap();
    assert!(phase.starts_with(PHASE_PREFIX) && !phase.starts_with(PREFIX));
    let decoded: Value = serde_json::from_str(phase.strip_prefix(PHASE_PREFIX).unwrap()).unwrap();
    assert_eq!(decoded["schema"], "pon-pq-test-failure-phase-details-v1");
    assert_eq!(
        decoded["typed_cause_sha256"],
        format!("{:x}", Sha256::digest(original.as_bytes()))
    );
    assert_eq!(decoded["parent"]["status"], "RECORD_MISSING");
    assert_eq!(decoded["child_snapshot_available"], false);
    assert_eq!(
        shared.load(Ordering::Acquire),
        MAX_FAILURE_LOG_BYTES - original.len() - phase.len()
    );
    let short = AtomicUsize::new(phase.len() - 1);
    assert!(encode_phase_details(&Value::Null, None, &original, &short).is_none());
    assert_eq!(short.load(Ordering::Acquire), phase.len() - 1);
    let overhead = encode_prefixed_line(
        PHASE_PREFIX,
        &json!({"x":""}),
        &AtomicUsize::new(MAX_LINE_BYTES),
    )
    .unwrap()
    .len();
    let budget = AtomicUsize::new(MAX_FAILURE_LOG_BYTES);
    let boundary = json!({"x":"x".repeat(MAX_LINE_BYTES-overhead)});
    assert_eq!(
        encode_prefixed_line(PHASE_PREFIX, &boundary, &budget)
            .unwrap()
            .len(),
        MAX_LINE_BYTES
    );
    let before = budget.load(Ordering::Acquire);
    let oversized = json!({"x":"x".repeat(MAX_LINE_BYTES-overhead+1)});
    assert!(encode_prefixed_line(PHASE_PREFIX, &oversized, &budget).is_none());
    assert_eq!(budget.load(Ordering::Acquire), before);
}
