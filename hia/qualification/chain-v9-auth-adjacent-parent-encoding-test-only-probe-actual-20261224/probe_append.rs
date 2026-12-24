
#[cfg(test)]
mod exact_adjacent_parent_encoding_probe {
    use super::*;
    use serde_json::{json, Value};
    use std::hint::black_box;
    use std::time::Instant;

    // Experimental operation-local encoding only. Every current State row is
    // still observed, no new authority or retained cache crosses a row/call.
    fn candidate(state: &State) -> Result<CanonicalValues> {
        let mut values: CanonicalValues = BTreeMap::new();
        let mut previous: Option<(&str, &str)> = None;
        for (key, value) in state {
            let encoded = match (value.as_str(), previous) {
                (Some(text), Some((prior_key, prior_text))) if text == prior_text => {
                    match values.get(prior_key.as_bytes()).filter(|bytes| bytes.len() <= 4096) {
                        Some(prior) => {
                            // Preserve the original canonical Vec capacity used
                            // by the conservative workspace/charge accounting.
                            let mut current = Vec::with_capacity(prior.capacity());
                            current.extend_from_slice(prior);
                            if current.capacity() == prior.capacity() {
                                current
                            } else {
                                pon_executor::canonical(value)?
                            }
                        }
                        None => pon_executor::canonical(value)?,
                    }
                }
                _ => pon_executor::canonical(value)?,
            };
            previous = value.as_str().map(|text| (key.as_str(), text));
            values.insert(key.as_bytes().to_vec(), encoded);
        }
        if values.len() > 65_536
            || values
                .iter()
                .any(|(key, value)| key.len() > 160 || value.len() > 4096)
        {
            return Err("LIMIT");
        }
        Ok(values)
    }

    fn assert_same(original: Result<CanonicalValues>, selected: Result<CanonicalValues>) {
        match (original, selected) {
            (Ok(a), Ok(b)) => {
                assert_eq!(a, b);
                for ((ak, av), (bk, bv)) in a.iter().zip(b.iter()) {
                    assert_eq!(ak.capacity(), bk.capacity());
                    assert_eq!(av.capacity(), bv.capacity());
                }
            }
            (Err(a), Err(b)) => assert_eq!(a, b),
            (a, b) => panic!("different exact canonical result: {:?} {:?}", a.err(), b.err()),
        }
    }

    fn original_large_rows() -> State {
        // Exact 2100 x 4080 added synthetic cells from the original large-parent
        // fixture; not a claim to reconstruct the complete native genesis.
        (0..2100)
            .map(|i| (format!("fixture-large-parent:{i:04}"), json!("x".repeat(4080))))
            .collect()
    }

    #[test]
    fn exact_bytes_capacities_error_order_and_controls() {
        let mut cases = vec![State::new(), original_large_rows()];
        cases.push(State::from([
            ("a".into(), json!("")),
            ("b".into(), json!("")),
            ("c".into(), json!("abc\\\"\n\t\u{7f}")),
            ("d".into(), json!("abc\\\"\n\t\u{7f}")),
            ("e".into(), json!("different")),
            ("f".into(), json!("differenz")),
            ("g".into(), json!({"text":"abc","n":1})),
            ("h".into(), json!({"text":"abc","n":1})),
            ("i".into(), json!([1,true,null])),
            ("j".into(), json!(-7)),
        ]));
        cases.push((0..2100).map(|i| (format!("row:{i:04}"), json!(format!("{}{:04}", "x".repeat(4076), i)))).collect());
        cases.push(State::from([("a".into(), json!("x".repeat(4094))), ("b".into(), json!("x".repeat(4094)))]));
        cases.push(State::from([("a".into(), json!("x".repeat(4095))), ("b".into(), json!("x".repeat(4095)))]));
        cases.push(State::from([("a".repeat(161), json!("x")), ("z".into(), json!("非ASCII"))]));
        cases.push(State::from([("a".into(), json!("x".repeat(4095))), ("z".into(), json!(1.5))]));
        cases.push((0..65_537).map(|i| (format!("row:{i:06}"), Value::String(String::new()))).collect());
        for (i, state) in cases.iter().enumerate() {
            assert_same(encode(state), candidate(state));
            if i == 5 { assert_eq!(candidate(state).unwrap_err(), "LIMIT"); }
            if i == 6 { assert_eq!(candidate(state).unwrap_err(), "NONCANONICAL"); }
            if i == 7 { assert_eq!(candidate(state).unwrap_err(), "RANGE"); }
        }
        println!("exact adjacent parent encoding differential: {} controls", cases.len());
    }

    #[test]
    fn actual_large_parent_paired_encode_cost() {
        let state = original_large_rows();
        assert_same(encode(&state), candidate(&state));
        let mut pairs = Vec::new();
        for i in 0..16 {
            let (old, new, old_ns, new_ns) = if i % 2 == 0 {
                let start = Instant::now();
                let old = black_box(encode(black_box(&state)).unwrap());
                let old_ns = start.elapsed().as_nanos();
                let start = Instant::now();
                let new = black_box(candidate(black_box(&state)).unwrap());
                (old, new, old_ns, start.elapsed().as_nanos())
            } else {
                let start = Instant::now();
                let new = black_box(candidate(black_box(&state)).unwrap());
                let new_ns = start.elapsed().as_nanos();
                let start = Instant::now();
                let old = black_box(encode(black_box(&state)).unwrap());
                (old, new, start.elapsed().as_nanos(), new_ns)
            };
            assert_same(Ok(old), Ok(new));
            pairs.push((old_ns as u64, new_ns as u64));
        }
        let mut old: Vec<u64> = pairs.iter().map(|p| p.0).collect();
        let mut new: Vec<u64> = pairs.iter().map(|p| p.1).collect();
        old.sort_unstable();
        new.sort_unstable();
        println!("{}", serde_json::json!({
            "schema":"trnm.auth-parent-adjacent-encoding-test-only-paired-cost.v1",
            "pairs_wall_ns":pairs,
            "original_median_wall_ns":(old[7]+old[8])/2,
            "candidate_median_wall_ns":(new[7]+new[8])/2,
            "rows":state.len(),
            "value_string_bytes":4080,
            "measurement_scope":"operation-local exact encode only, alternating order, bytes and capacities checked after timing, monotonic wall not paid Node CPU, no production selection"
        }));
    }
}
