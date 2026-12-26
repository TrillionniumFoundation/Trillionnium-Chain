//! Bounded fresh loopback check; not the original 48-row throughput benchmark.
//! Only synthetic tensors and localhost connections; no retained data or production claim.
use super::*;
#[test]
fn fresh_first_size_two_modes_two_budget_arms() {
    let fixture = fixture::create(PAYLOAD_SIZES[0]).unwrap();
    let start = Instant::now();
    let deadline = start + Duration::from_secs(120);
    let peers = (0..2)
        .map(|i| sources::start(&fixture, i, deadline, Matrix::Original).unwrap())
        .collect::<Vec<_>>();
    let mut findings = Vec::new();
    for mode in ["window_w64", "parallel_2_w64"] {
        for budget_on in [false, true] {
            let row = observe(&fixture, &peers, mode, budget_on, 0, deadline, start);
            println!("{}", row);
            findings.push(row);
        }
    }
    let mut final_states = Vec::new();
    for source in peers {
        let state = source.finish().unwrap();
        println!("{}", state);
        final_states.push(state);
    }
    for r in &findings {
        assert_eq!(r["status"], "PASS_LOCAL_OBSERVATION");
        assert_eq!(r["payload_bytes"], PAYLOAD_SIZES[0]);
        assert_eq!(r["complete_payload_verified"], true);
        assert_eq!(r["wire_counts_agree_at_client_proxy_source"], true);
        assert_eq!(r["client_error"], Value::Null);
        assert_eq!(
            r["client_network"]["connections"],
            if r["mode"] == "parallel_2_w64" { 2 } else { 1 }
        );
    }
    for (index, state) in final_states.iter().enumerate() {
        let count = if index == 0 { 2 } else { 1 };
        assert_eq!(state["budget_off_network"]["connections"], count);
        assert_eq!(state["budget_on_network"]["connections"], count);
        assert!(
            state["budget_on_source_work"]["chunk_loads"]
                .as_u64()
                .unwrap()
                > 0
        );
        assert_eq!(state["budget_on_source_work"]["refusal_latched"], false);
    }
}

#[test]
fn fresh_matched_io_three_modes_keep_exact_owners_and_payload() {
    let fixture = fixture::create(PAYLOAD_SIZES[0]).unwrap();
    let start = Instant::now();
    let deadline = start + Duration::from_secs(120);
    let matrix = Matrix::MatchedIo;
    let peers = (0..2)
        .map(|i| sources::start(&fixture, i, deadline, matrix).unwrap())
        .collect::<Vec<_>>();
    let mut findings = Vec::new();
    for &mode in matrix.modes() {
        for budget_on in [false, true] {
            let row = observe(&fixture, &peers, mode, budget_on, 0, deadline, start);
            println!("{}", row);
            findings.push(row);
        }
    }
    for peer in peers {
        let state = peer.finish().unwrap();
        println!("{}", state);
        assert_eq!(
            state["budget_off_network"]["connections"],
            state["budget_on_network"]["connections"]
        );
        assert_eq!(state["budget_on_source_work"]["refusal_latched"], false);
    }
    for row in &findings {
        assert_eq!(row["status"], "PASS_LOCAL_OBSERVATION");
        assert_eq!(row["payload_bytes"], PAYLOAD_SIZES[0]);
        assert_eq!(row["complete_payload_verified"], true);
        assert_eq!(row["wire_counts_agree_at_client_proxy_source"], true);
        assert_eq!(row["client_error"], Value::Null);
        assert_eq!(
            row["client_network"]["connections"],
            if row["mode"] == "parallel_2_w64" {
                2
            } else {
                1
            }
        );
    }
    assert_eq!(findings.len(), 6);
}
