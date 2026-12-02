// Appended solely to the locked original test copy.
#[cfg(test)]
fn hia_ack_filled(hashes: &PersistedAckHashes) -> u8 {
    u8::from(hashes.commit_tx_hash.is_some()) | (u8::from(hashes.reveal_tx_hash.is_some()) << 1)
}

#[cfg(test)]
fn hia_ack_slot_parse(mark: u8, input: Option<String>) -> Option<String> {
    println!("HIA_ACK_SLOT_PARSE {mark}");
    normalize_persisted_tx_hash(input)
}

#[cfg(test)]
fn hia_ack_slots_observe(before: u8, called: u8, result: &PersistedAckHashes) {
    let after = hia_ack_filled(result);
    let taken = before ^ after;
    let missing = 3 ^ after;
    println!("HIA_ACK_SLOT_ROW {}:{}", hex::encode([before,called,taken]),
             hex::encode([taken,missing,u8::from(missing==0)]));
}

#[cfg(test)]
fn hia_ack_native_slots(input: [u8; 3]) -> [u8; 3] {
    use std::io::{BufRead, Read};
    if std::env::var("TRNM_TEST_ACK_SLOTS").as_deref() == Ok("ondemand") {
        let result = hia_ack_live_request("L",&input);
        let out: [u8;3] = result.try_into().unwrap();
        assert!(out[0] <= 3 && out[1] <= 3 && out[2] <= 1);
        println!("HIA_ACK_SLOT_ROW {}:{}",hex::encode(input),hex::encode(out));
        return out;
    }
    let mut line = String::new();
    std::io::stdin().lock().take(16).read_line(&mut line).unwrap();
    let expected = format!("{}:",hex::encode(input));
    let body = line.strip_suffix('\n').unwrap().strip_prefix(&expected).unwrap();
    let out: [u8; 3] = hex::decode(body).unwrap().try_into().unwrap();
    assert_eq!(hex::encode(out),body);
    assert!(out[0] <= 3 && out[1] <= 3 && out[2] <= 1);
    println!("HIA_ACK_SLOT_ROW {}:{}",hex::encode(input),body);
    out
}
