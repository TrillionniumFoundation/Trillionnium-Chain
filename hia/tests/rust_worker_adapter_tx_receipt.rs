
#[cfg(not(test))]
fn parse_tx_hash(text: &str) -> Option<String> {
    parse_tx_hash_original(text)
}

#[cfg(test)]
fn parse_tx_hash(text: &str) -> Option<String> {
    let observed = parse_tx_hash_original(text);
    if std::env::var_os("TRNM_TEST_CAPTURE_TX_RECEIPT").is_some() {
        assert!(text.len() <= 8192);
        println!("HIA_WORKER_TX_RECEIPT {} {}",hex::encode(text.as_bytes()),
                 hex::encode(observed.as_deref().unwrap_or_default().as_bytes()));
    }
    observed
}

#[test]
fn hia_worker_original_bounded_receipt_vectors() {
    use std::io::BufRead;
    assert!(std::env::var_os("TRNM_TEST_CAPTURE_TX_RECEIPT").is_some());
    for line in std::io::stdin().lock().lines() {
        let raw = hex::decode(line.unwrap()).unwrap();
        let text = std::str::from_utf8(&raw).unwrap();
        let _ = parse_tx_hash(text);
    }
}
