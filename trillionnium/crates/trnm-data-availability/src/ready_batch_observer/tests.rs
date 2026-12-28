use super::*;

fn member() -> CellChunkV1 {
    CellChunkV1 {
        size: 1,
        sha256: [7; 32],
    }
}

#[test]
fn bounded_trace_retains_results_and_rejects_incomplete_measurement() {
    let chunk = member();
    let chunks = [(&chunk, [7_u8].as_slice())];
    let collector = Collector::begin("capacity-test-v1").unwrap();
    for i in 0..=CAPACITY {
        let result = ready_batch_measure!([1; 32], [2; 32], &chunks, Ok::<_, &str>(i));
        assert_eq!(result, Ok(i));
    }
    let snapshot = collector.finish();
    assert!(!snapshot.complete());
    let value = snapshot.json();
    assert_eq!(value["attempted_batches"], CAPACITY + 1);
    assert_eq!(value["retained_batches"], CAPACITY);
    assert_eq!(value["incomplete"], true);

    let collector = Collector::begin("clock-and-return-test-v1").unwrap();
    let original: Result<(), &str> =
        ready_batch_measure!([1; 32], [2; 32], &chunks, Err("original-error"));
    assert_eq!(original, Err("original-error"));
    let mut snapshot = collector.finish();
    assert!(snapshot.complete());
    assert_eq!(snapshot.json()["records"][0]["outcome"], "returned_err");
    snapshot.trace.records[0].end_ns = None;
    assert!(!snapshot.complete());
    assert!(snapshot.json()["records"][0]["wall_ns"].is_null());
    snapshot.trace.records[0].start_ns = Some(20);
    snapshot.trace.records[0].end_ns = Some(19);
    assert!(!snapshot.complete());
    assert!(snapshot.json()["records"][0]["wall_ns"].is_null());
}

#[test]
fn collection_is_thread_local_and_new_generations_do_not_reuse_identity() {
    let collector = Collector::begin("scope-test-v1").unwrap();
    assert!(Collector::begin("nested").is_err());
    std::thread::spawn(|| {
        let chunk = member();
        let chunks = [(&chunk, [7_u8].as_slice())];
        ready_batch_measure!([1; 32], [2; 32], &chunks, Ok::<_, ()>(17))
    })
    .join()
    .unwrap()
    .unwrap();
    let first = collector.finish();
    assert!(first.complete());
    assert_eq!(first.json()["attempted_batches"], 0);
    let next = Collector::begin("scope-test-v1").unwrap();
    let chunk = member();
    let chunks = [(&chunk, [7_u8].as_slice())];
    drop(Span::new([1; 32], [2; 32], &chunks));
    let next = next.finish();
    assert!(!next.complete());
    assert_eq!(next.trace.generation, first.trace.generation + 1);
    assert_eq!(next.json()["records"][0]["outcome"], "no_return_observed");
}
