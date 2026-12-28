//! Real CAS and TCP paths, with distinct batch records and unchanged results.
use super::*;
use crate::{cell::digest_hex, normal_phase_observer, ready_batch_observer};

#[test]
fn ready_batch_trace_measures_one_cas_call_with_two_members() {
    let f = fixture(2 * 16_384, 16_384);
    let destination =
        CellStoreV1::open(&f.directory.path().join("batch-trace.sqlite"), config()).unwrap();
    let chunks: Vec<_> = f
        .binding
        .manifest()
        .chunks()
        .iter()
        .zip(f.bytes.chunks(16_384))
        .collect();
    let legacy =
        normal_phase_observer::Collector::begin_with_publication_subphases(Some("separate-v1"))
            .unwrap();
    let collector = ready_batch_observer::Collector::begin("two-members-v1").unwrap();
    ready_batch_measure!(
        [219; 32],
        f.binding.manifest_id(),
        &chunks,
        destination.put_chunk_batch_with_deadline(&chunks, Some(limits().deadline))
    )
    .unwrap();
    let snapshot = collector.finish();
    assert!(snapshot.complete());
    let value = snapshot.json();
    assert_eq!(value["attempted_batches"], 1);
    let row = &value["records"][0];
    assert_eq!(row["batch_id"], 1);
    assert_eq!(row["member_count"], 2);
    assert_eq!(row["payload_bytes"], f.bytes.len());
    assert_eq!(row["session_operation_id"], digest_hex([219; 32]));
    assert_eq!(row["manifest_id"], digest_hex(f.binding.manifest_id()));
    assert_eq!(row["member_digests"][0], digest_hex(chunks[0].0.sha256));
    assert_eq!(row["member_digests"][1], digest_hex(chunks[1].0.sha256));
    assert_eq!(row["outcome"], "returned_ok");
    let ns = |key: &str| row[key].as_str().unwrap().parse::<u64>().unwrap();
    assert_eq!(
        ns("wall_ns"),
        ns("end_monotonic_ns") - ns("start_monotonic_ns")
    );
    let legacy = legacy.finish();
    assert!(legacy.complete());
    assert_eq!(
        legacy.json()["phases"]["receiver_chunk_publish"]["calls"],
        0
    );
    for (chunk, bytes) in chunks {
        assert_eq!(destination.chunk(chunk.sha256).unwrap().unwrap(), bytes);
    }
}

#[test]
fn ready_batch_trace_tcp_success_and_capacity_error_preserve_prior_commit() {
    let f = fixture(3 * 16_384, 16_384);
    for capacity_failure in [false, true] {
        let reservation = limits();
        let (address, worker) = start_seed(&f.cache, &f.binding, reservation);
        let mut cache_config = config();
        if capacity_failure {
            cache_config.max_chunk_rows = 1;
        }
        let path = f
            .directory
            .path()
            .join(format!("trace-{capacity_failure}.sqlite"));
        let destination = CellStoreV1::open(&path, cache_config).unwrap();
        let mut session = CellBep52PeerSessionV1::new([220; 32], reservation).unwrap();
        let collector = ready_batch_observer::Collector::begin("tcp-batch-v1").unwrap();
        let result = fetch_cell_bep52_storage_parallel_ready_batch_v1(
            &destination,
            &f.binding,
            &[address],
            *b"-CV2001-read-peer001",
            CellBep52StorageParallelismV1::new(
                1,
                CellBep52StorageRequestWindowV1::new(64).unwrap(),
            )
            .unwrap(),
            &mut session,
        );
        let snapshot = collector.finish();
        let seed_result = worker.join().unwrap();
        assert!(snapshot.complete());
        let value = snapshot.json();
        let rows = value["records"].as_array().unwrap();
        for (i, row) in rows.iter().enumerate() {
            assert_eq!(row["batch_id"], i + 1);
            assert_eq!(row["member_count"], 1);
            assert_eq!(
                row["session_operation_id"],
                digest_hex(session.operation_id())
            );
        }
        if capacity_failure {
            eprintln!("ready_batch_trace_capacity_seed_result: {seed_result:?}");
            assert!(result.is_err());
            assert_eq!(rows.len(), 2);
            assert_eq!(rows[0]["outcome"], "returned_ok");
            assert_eq!(rows[1]["outcome"], "returned_err");
            assert_eq!(session.usage().completed_fetches, 0);
        } else {
            seed_result.unwrap();
            let report = result.unwrap();
            assert_eq!(rows.len() as u64, report.successful_publication_batches);
            assert_eq!(rows.len() as u64, report.published_chunks);
            assert!(rows.iter().all(|r| r["outcome"] == "returned_ok"));
            assert_eq!(session.usage().completed_fetches, 1);
        }
        assert_eq!(session.deadline(), reservation.deadline);
        assert_eq!(session.usage().connection_attempts, 1);
        drop(destination);
        let reopened = CellStoreV1::open(&path, cache_config).unwrap();
        assert_eq!(
            reopened.cache_usage().unwrap().chunk_rows,
            if capacity_failure { 1 } else { 3 }
        );
        if !capacity_failure {
            reopened.verify_complete(f.binding.manifest()).unwrap();
        }
        // Error after the first successful batch retains that exact first member.
        let (index, first) = f
            .binding
            .manifest()
            .chunks()
            .iter()
            .enumerate()
            .find(|(_, chunk)| rows[0]["member_digests"][0] == digest_hex(chunk.sha256))
            .unwrap();
        assert_eq!(
            reopened.chunk(first.sha256).unwrap().unwrap(),
            &f.bytes[index * 16_384..(index + 1) * 16_384]
        );
    }
}
