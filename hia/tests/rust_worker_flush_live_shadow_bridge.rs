// Appended only to the disposable normal-classifier hosted candidate.
#[cfg(test)]
fn hia_live_shadow_observe(frame:[u8;6])->Option<[u8;5]>{
    println!("HIA_ACK_PUB_IN {}",hex::encode(frame));
    crate::hia_ack_live_request("V",&frame).try_into().ok()
}
