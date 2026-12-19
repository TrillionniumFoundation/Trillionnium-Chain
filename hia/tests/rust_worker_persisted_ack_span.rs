// Appended only to the exact locked original test copy.
#[cfg(test)]
fn hia_ack_span_observation(source: &str, start: usize, normalized: &str) {
    let start = if normalized.is_empty() { 0 } else { start };
    assert!(normalized.is_empty() || source.get(start..start+normalized.len())==Some(normalized));
    println!("HIA_ACK_SPAN {}:{}:{}", hex::encode(source.as_bytes()), start,
             hex::encode(normalized.as_bytes()));
}

#[cfg(test)]
fn hia_ack_native_span(source: &str) -> String {
    use std::io::{BufRead, Read};
    if std::env::var("TRNM_TEST_ACK_SPAN").as_deref() == Ok("ondemand") {
        let wire = hia_ack_live_request("S",source.as_bytes());
        let (start,span_n) = match wire[0] {
            0 => (u16::from_le_bytes(wire[1..3].try_into().unwrap()) as usize,
                  u16::from_le_bytes(wire[3..5].try_into().unwrap()) as usize),
            1 => { assert_eq!(&wire[1..],[0,0,0,0]); (0,0) }
            _ => panic!("invalid native ACK span status"),
        };
        assert!(if wire[0] == 0 { span_n > 0 } else { start == 0 && span_n == 0 });
        let selected = source.get(start..start.checked_add(span_n).unwrap()).unwrap();
        hia_ack_span_observation(source,start,selected);
        return selected.to_string();
    }
    let mut line = String::new();
    std::io::stdin().lock().take(16500).read_line(&mut line).unwrap();
    let fields: Vec<_> = line.strip_suffix('\n').unwrap().split(':').collect();
    assert_eq!(fields.len(), 3);
    assert_eq!(fields[0], hex::encode(source.as_bytes()));
    let start: usize = fields[1].parse().unwrap();
    let span_n: usize = fields[2].parse().unwrap();
    assert!(span_n != 0 || start == 0);
    let end = start.checked_add(span_n).unwrap();
    let selected = source.get(start..end).unwrap();
    hia_ack_span_observation(source,start,selected);
    selected.to_string()
}

#[cfg(test)]
#[test]
fn hia_worker_original_persisted_ack_span_matrix() {
    use std::io::BufRead;
    for line in std::io::stdin().lock().lines() {
        let raw = hex::decode(line.unwrap()).unwrap();
        let text = String::from_utf8(raw).unwrap();
        let _ = normalize_persisted_tx_hash(Some(text));
    }
}

#[cfg(test)]
#[test]
fn hia_worker_original_persisted_ack_span_outside_bound() {
    let opaque = "x".repeat(8193);
    let value = normalize_persisted_tx_hash(Some(opaque.clone())).unwrap();
    assert_eq!(value, opaque);
}
