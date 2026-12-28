//! Normal-path complete-release observation from complementary real CAS files.
//! Two loopback sources each lack part of one original tensor member. This is
//! neither a model-quality benchmark nor independent-node/DA qualification.

use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    error::Error,
    fs, io,
    net::{SocketAddr, TcpListener, TcpStream},
    path::PathBuf,
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc, Arc,
    },
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

// Reuse the original valid full-release metadata/tensor fixture byte for byte.
// The complete producer CAS and all raw payload files are removed by partition
// before any serving thread is started; only the complementary CAS files remain.
#[path = "parallel_throughput_observer/fixture.rs"]
mod fixture;
#[path = "partial_release_observer/sources.rs"]
mod sources;

const PAYLOADS: [usize; 2] = [8 * 1024 * 1024 + 252, 16 * 1024 * 1024 + 252];
const COHORTS: usize = 3;
const WINDOW: usize = 16;
const CASE_DEADLINE: Duration = Duration::from_secs(120);

fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 64 << 20,
        max_logical_bytes: 48 << 20,
        max_chunk_rows: 128,
        max_manifest_rows: 32,
    }
}

fn bound(deadline: Instant) -> CellResultV1<()> {
    if Instant::now() >= deadline {
        Err(CellErrorV1::Invalid("partial observer original deadline"))
    } else {
        Ok(())
    }
}

fn check(value: bool, message: &'static str) -> CellResultV1<()> {
    if value {
        Ok(())
    } else {
        Err(CellErrorV1::Invalid(message))
    }
}

fn owner_limits(plan: &CellBep52ReleasePlanV2, deadline: Instant) -> CellBep52ReleaseLimitsV2 {
    CellBep52ReleaseLimitsV2 {
        deadline,
        request_timeout: Duration::from_secs(10),
        max_connections: plan.bindings().len() as u64 + 1,
        max_received_bytes: 2 * plan.payload_bytes() + (1 << 20),
        max_sent_bytes: 2 * plan.payload_bytes() + (1 << 20),
        max_messages: 100_000,
        max_readback_bytes: 2 * plan.payload_bytes(),
        max_readback_chunks: 2 * plan.chunks(),
        max_readback_attempts: 2,
    }
}

fn wire(usage: &CellBep52PeerUsageV1) -> Value {
    json!({
        "connections": usage.connection_attempts,
        "received_bytes": usage.received_bytes, "sent_bytes": usage.sent_bytes,
        "received_messages": usage.received_messages, "sent_messages": usage.sent_messages,
        "refused_connections": usage.refused_connections,
        "completed_fetches": usage.completed_fetches,
    })
}

fn snapshot(f: &fixture::Fixture) -> CellResultV1<CellReleaseSnapshotV1> {
    let count = (f.binding.manifest().size() - 4104) / 4;
    let contract = CellTensorContractV1::new(
        f.plan.version().model().id(),
        vec![CellTensorFileV1 {
            file_index: 0,
            tensors: vec![CellTensorSpecV1 {
                name: "weight".into(),
                dtype: CellTensorDTypeV1::F32,
                shape: vec![count],
            }],
        }],
    )?;
    check(
        contract.id() == f.tensor_contract,
        "independent tensor contract pin",
    )?;
    let tensors = CellTensorModelManifestV1::new(f.plan.version().model().clone(), contract)?;
    CellReleaseSnapshotV1::new(f.plan.version().clone(), tensors, 1, [19; 32])
}

fn compute(
    f: &fixture::Fixture,
    snapshot: &CellReleaseSnapshotV1,
    store: &CellStoreV1,
    operation: CellDigestV1,
    deadline: Instant,
    cancelled: &AtomicBool,
) -> CellResultV1<Value> {
    let started = Instant::now();
    let count = (f.binding.manifest().size() - 4104) / 4;
    let limits = CellResidencyConfigV1 {
        max_resident_bytes: f.plan.payload_bytes(),
        max_resident_closures: 2,
        max_chunk_references: f.plan.chunks() as usize,
    };
    let expected = CellReleaseSnapshotLoaderContextV1 {
        snapshot: snapshot.commitment(),
        composition_profile: [19; 32],
        version: CellVersionLoaderContextV1 {
            commitment: f.plan.version().commitment(),
            model: &f.model,
            environment: &f.environment,
        },
    };
    let mut pool = CellResidencyV1::new(limits)?;
    pool.prepare_cached(
        store,
        f.plan.version().model().closure(),
        &f.model,
        deadline,
        cancelled,
    )?;
    pool.prepare_cached(
        store,
        f.plan.version().environment(),
        &f.environment,
        deadline,
        cancelled,
    )?;
    let admitted = pool.admit_local_release_snapshot(
        operation, snapshot, &expected, limits, deadline, cancelled,
    )?;
    let admission_ns = started.elapsed().as_nanos();
    admitted.with_local(operation, &expected, |view| -> CellResultV1<Value> {
        check(view.version().commitment() == f.plan.version().commitment()
            && view.version().model().files().len() == 3
            && view.version().environment().files().len() == 1,
            "complete resident release view")?;
        let composition: Vec<u8> = view.composition().chunks().flatten().copied().collect();
        check(composition == b"{\"format\":\"dense-observer-v1\",\"weights\":\"base.safetensors\"}",
            "actual composition rules bytes")?;
        let environment: Vec<u8> = view.version().environment().files()[0]
            .chunks().flatten().copied().collect();
        check(environment == b"explicit-loopback-observer-runtime", "actual environment bytes")?;
        let tensor = view.tensors()
            .tensor(0, "weight")
            .ok_or(CellErrorV1::Invalid("typed weight absent"))?;
        check(tensor.shape() == [count] && tensor.dtype() == CellTensorDTypeV1::F32,
            "typed tensor shape/dtype")?;
        let mut input = Sha256::new();
        let mut output = Sha256::new();
        let mut reference = Sha256::new();
        // Every input and output is below 2^24 and exactly representable in
        // F32. The reference uses integer algebra independent of the loaded
        // payload and its floating-point multiply/add.
        check(2 * count + 1 < 1 << 24, "observer exact F32 reference range")?;
        for index in 0..count {
            if index.is_multiple_of(4096) {
                bound(deadline)?;
                check(!cancelled.load(Ordering::Acquire), "observer cancelled computation")?;
            }
            let value = tensor.read_f32(index)?;
            check(value.to_bits() == (index as f32).to_bits(), "all-element input mismatch")?;
            let actual = value * 2.0 + 1.0;
            let expected_integer = 2 * index + 1;
            let expected = expected_integer as f32;
            check(actual.to_bits() == expected.to_bits(), "all-element output mismatch")?;
            input.update(value.to_le_bytes());
            output.update(actual.to_le_bytes());
            reference.update(expected.to_le_bytes());
        }
        bound(deadline)?;
        let output: [u8; 32] = output.finalize().into();
        let reference: [u8; 32] = reference.finalize().into();
        check(output == reference, "complete output reference digest")?;
        Ok(json!({
            "all_elements_checked": count, "output_elements": count,
            "input_sha256": hex::encode(input.finalize()),
            "output_sha256": hex::encode(output), "reference_sha256": hex::encode(reference),
            "reference": "all i: input=float32(i); output=2*input+1; expected=float32(2*i+1), exact below 2^24",
            "snapshot_sha512": hex::encode(snapshot.commitment()),
            "composition_sha256": hex::encode(Sha256::digest(&composition)),
            "environment_sha256": hex::encode(Sha256::digest(&environment)),
            "typed_manifest": hex::encode(snapshot.tensors().id()),
            "tensor_contract": hex::encode(f.tensor_contract),
            "admission_ns": admission_ns, "admission_and_compute_ns": started.elapsed().as_nanos(),
            "resident_bytes": pool.usage().unique_payload_bytes,
            "resident_closures": pool.usage().resident_closures,
            "complete_snapshot_with_local": true,
        }))
    })?
}

fn phase(
    f: &fixture::Fixture,
    snapshot: &CellReleaseSnapshotV1,
    store: &CellStoreV1,
    endpoints: &[Vec<SocketAddr>],
    owner: &mut CellBep52ReleaseSessionV2<'_>,
    warm: bool,
) -> Value {
    let started = Instant::now();
    let before = owner.usage().clone();
    let mut members = Vec::new();
    let expected = CellVersionLoaderContextV1 {
        commitment: f.plan.version().commitment(),
        model: &f.model,
        environment: &f.environment,
    };
    let result = (|| -> CellResultV1<Value> {
        let policy =
            CellBep52StorageParallelismV1::new(2, CellBep52StorageRequestWindowV1::new(WINDOW)?)?;
        let mut downloaded = 0;
        for (index, addresses) in endpoints.iter().enumerate() {
            let report = owner.fetch_member_parallel(
                store,
                index,
                f.plan.commitment(),
                &expected,
                CellBep52ReleaseParallelPeersV1 {
                    endpoints: addresses,
                    local_peer_id: *b"-CP1001-read-peer001",
                    policy,
                },
            )?;
            downloaded += report.fetch.downloaded_bytes;
            check(
                report.fetch.payload_sha256 == f.plan.bindings()[index].manifest().payload_sha256(),
                "member expected payload digest",
            )?;
            if !warm && index == f.member_index {
                check(
                    report.fetch.supplying_peers.len() == 2,
                    "same member needs two real suppliers",
                )?;
            }
            members.push(json!({
                "index": index, "manifest": hex::encode(report.fetch.manifest_id),
                "payload_bytes": report.fetch.payload_bytes,
                "payload_sha256": hex::encode(report.fetch.payload_sha256),
                "downloaded_bytes": report.fetch.downloaded_bytes,
                "downloaded_chunks": report.fetch.downloaded_chunks,
                "cached_chunk_references": report.fetch.cached_chunks,
                "supplying_peers": report.fetch.supplying_peers.iter().map(ToString::to_string).collect::<Vec<_>>(),
                "peak_active_peers": report.peak_active_peers,
                "peak_staged_payload_bytes": report.peak_staged_payload_bytes,
            }));
        }
        let acquisition_ns = started.elapsed().as_nanos();
        check(
            downloaded == if warm { 0 } else { f.plan.payload_bytes() },
            "whole release download count",
        )?;
        if warm {
            check(
                owner.usage().connection_attempts == before.connection_attempts
                    && owner.usage().received_bytes == before.received_bytes
                    && owner.usage().sent_bytes == before.sent_bytes,
                "warm path adds network work",
            )?;
        }
        let readback = owner.verify_complete(store, f.plan.commitment(), &expected)?;
        check(
            readback.manifests == f.plan.bindings().len()
                && readback.payload_bytes == f.plan.payload_bytes(),
            "complete release readback count",
        )?;
        let complete_ns = started.elapsed().as_nanos();
        let calculation = compute(
            f,
            snapshot,
            store,
            owner.operation_id(),
            owner.deadline(),
            &owner.cancellation_handle(),
        )?;
        Ok(json!({
            "acquisition_ns": acquisition_ns, "complete_readback_ns": complete_ns,
            "verified_release_bytes": readback.payload_bytes,
            "verified_release_members": readback.manifests,
            "typed_computation": calculation,
        }))
    })();
    let elapsed = started.elapsed().as_nanos();
    let (status, error, details) = match result {
        Ok(details) => ("pass", None, details),
        Err(error) => ("fail", Some(error.to_string()), Value::Null),
    };
    json!({
        "phase": if warm { "warm_consumer_cas" } else { "empty_consumer_cas" },
        "status": status, "error": error, "wall_ns": elapsed,
        "before_wire": wire(&before), "after_wire": wire(owner.usage()),
        "readback_attempts": owner.readback_usage().attempts,
        "readback_reserved_bytes": owner.readback_usage().reserved_bytes,
        "members": members, "details": details,
        "complete_release_goodput_bytes_s": if status == "pass" { Some(f.plan.payload_bytes() as f64 * 1e9 / elapsed as f64) } else { None },
    })
}

fn observe(cohort: usize, payload: usize) -> Result<Value, Box<dyn Error>> {
    let f = fixture::create(payload)?;
    let snapshot = snapshot(&f)?;
    let partition = sources::partition(&f)?;
    let deadline = Instant::now() + CASE_DEADLINE;
    let active = sources::start(&f, &partition, deadline)?;
    let expected = CellVersionLoaderContextV1 {
        commitment: f.plan.version().commitment(),
        model: &f.model,
        environment: &f.environment,
    };
    let operation = [151 + cohort as u8; 32];
    let mut owner = CellBep52ReleaseSessionV2::new(
        operation,
        &f.plan,
        f.plan.commitment(),
        &expected,
        owner_limits(&f.plan, deadline),
    )?;
    let consumer = CellStoreV1::open(&f._directory.path().join("consumer.sqlite"), config())?;
    check(
        consumer.cache_usage()?.chunk_rows == 0,
        "cold consumer not empty",
    )?;
    let endpoints = active.endpoints.clone();
    let cold = phase(&f, &snapshot, &consumer, &endpoints, &mut owner, false);
    let sources = active.finish(cold["status"] != "pass");
    // All source threads and their listeners are gone before the warm path.
    let warm = phase(&f, &snapshot, &consumer, &endpoints, &mut owner, true);
    let sources_pass = sources.iter().all(|source| source["status"] == "pass");
    let all_pass = cold["status"] == "pass" && warm["status"] == "pass" && sources_pass;
    let source_sent: u64 = sources
        .iter()
        .filter_map(|v| v["wire"]["sent_bytes"].as_u64())
        .sum();
    let source_received: u64 = sources
        .iter()
        .filter_map(|v| v["wire"]["received_bytes"].as_u64())
        .sum();
    let matching_wire =
        source_sent == owner.usage().received_bytes && source_received == owner.usage().sent_bytes;
    Ok(json!({
        "cohort": cohort, "tensor_payload_bytes": payload,
        "all_pass": all_pass && matching_wire, "wire_counts_match": matching_wire,
        "complete_release_members": f.plan.bindings().len(),
        "complete_release_payload_bytes": f.plan.payload_bytes(),
        "complete_release_chunk_references": f.plan.chunks(),
        "plan_sha512": hex::encode(f.plan.commitment()),
        "version_sha512": hex::encode(f.plan.version().commitment()),
        "operation": hex::encode(owner.operation_id()),
        "deadline_seconds": CASE_DEADLINE.as_secs(),
        "deadline_unchanged": owner.deadline() == deadline,
        "sources_joined_before_warm": true,
        "snapshot_pinned_before_transfer": hex::encode(snapshot.commitment()),
        "fixture_preparation_ns": f.fixture_preparation_ns,
        "partition": partition.report,
        "phases": [cold, warm], "sources": sources,
        "limitations": "same process, separate SQLite CAS files and TCP sockets on loopback; source pages warmed by creation; no WAN, independent operator, durable DA, model efficacy, CURRENT or FinalUse claim",
    }))
}

fn main() -> Result<(), Box<dyn Error>> {
    if std::env::args().len() != 1 {
        return Err("partial observer takes no arguments; fixed preregistered matrix".into());
    }
    println!(
        "{}",
        json!({
            "schema": "trnm-bep52-complementary-partial-release-observer-v1",
            "event": "preregistration", "cohorts": COHORTS, "payloads": PAYLOADS,
            "planned_cases": COHORTS * PAYLOADS.len(), "planned_phases": COHORTS * PAYLOADS.len() * 2,
            "peers_per_tensor": 2, "window": WINDOW, "case_deadline_seconds": CASE_DEADLINE.as_secs(),
            "source_cpu_limit_seconds": 30,
            "cold": "empty consumer CAS; source pages are not cold physical disk",
            "warm": "same consumer CAS and same release owner/deadline; new resident pool; zero new network required",
            "reference": "check every input and output element; y=2*x+1 against independent exact integer reference",
            "platform": {"os": std::env::consts::OS, "arch": std::env::consts::ARCH, "debug_assertions": cfg!(debug_assertions)},
            "qualification": false,
        })
    );
    let mut all_pass = true;
    let mut observed = 0;
    for cohort in 0..COHORTS {
        let order = if cohort.is_multiple_of(2) {
            PAYLOADS
        } else {
            [PAYLOADS[1], PAYLOADS[0]]
        };
        for payload in order {
            let value = match observe(cohort, payload) {
                Ok(value) => value,
                Err(error) => json!({
                    "cohort": cohort, "tensor_payload_bytes": payload, "all_pass": false,
                    "setup_error": error.to_string(),
                    "phases": [{"phase":"empty_consumer_cas","status":"not_completed"},
                               {"phase":"warm_consumer_cas","status":"not_completed"}],
                }),
            };
            all_pass &= value["all_pass"] == true;
            observed += 1;
            println!("{value}");
        }
    }
    println!(
        "{}",
        json!({"event":"completed", "cases":observed, "all_pass":all_pass})
    );
    if all_pass {
        Ok(())
    } else {
        Err("one or more planned partial-release cases failed".into())
    }
}

#[cfg(target_os = "linux")]
#[test]
fn complementary_partial_sources_complete_release_and_all_typed_outputs() {
    let observation = observe(0, PAYLOADS[0]).unwrap();
    assert_eq!(observation["all_pass"], true, "{observation}");
    assert_eq!(observation["phases"].as_array().unwrap().len(), 2);
}
