//! Original typed mutation observer. Markers are replaced by unchanged source.
//! The private transport supplies values and never implements the native result.
include_original_encoder_prefix!();
pub mod trnm_types;
use trnm_types::RequestStatus;
include_original_SubmissionRecord!();
include_original_transition_request_status!();
include_original_verifier_status_for_ack_status!();

fn transform(
    mut ingress: Vec<MessageIngressRecord>,
    rec: &SubmissionRecord,
    ack_status: &str,
    commit_tx_hash_for_ack: Option<String>,
    reveal_tx_hash_for_ack: Option<String>,
    reason_code: &str,
) -> Result<(bool, Vec<MessageIngressRecord>)> {
include_original_loop!();
    Ok((changed, ingress))
}

fn observe(bytes: &[u8]) -> Result<(u64, u64, Vec<u8>)> {
    let mut input = Wire { bytes, position: 0 };
    ensure!(input.take(8)? == b"WJIGFU01", "update transport magic");
    ensure!(input.u64()? == 96, "update transport header");
    let task_id = input.u64()?;
    let target = input.u64()?;
    let ack_status = match target {
        3 => "accepted", 4 => "rejected", 6 => "failed",
        _ => return Err(anyhow!("update transport target")),
    };
    let mask = input.u64()?;
    let commit_length = usize::try_from(input.u64()?)?;
    let reveal_length = usize::try_from(input.u64()?)?;
    let reason_length = usize::try_from(input.u64()?)?;
    let wire_length = usize::try_from(input.u64()?)?;
    ensure!(input.take(24)? == [0; 24] && mask <= 3, "update transport reserved");
    ensure!(mask & 1 != 0 || commit_length == 0, "absent commit payload");
    ensure!(mask & 2 != 0 || reveal_length == 0, "absent reveal payload");
    let commit = std::str::from_utf8(input.take(commit_length)?)?.to_owned();
    let reveal = std::str::from_utf8(input.take(reveal_length)?)?.to_owned();
    let reason = std::str::from_utf8(input.take(reason_length)?)?.to_owned();
    ensure!(wire_length == input.bytes.len() - input.position, "update transport extent");
    ensure!(input.take(8)? == b"WJINGE01", "typed transport magic");
    let count = input.u64()?;
    ensure!(count <= 100_000, "typed snapshot count");
    let mut ingress = Vec::new();
    for _ in 0..count { ingress.push(input.record()?); }
    ensure!(input.position == bytes.len(), "typed transport trailing bytes");
    let rec = SubmissionRecord {
        ts_unix_ms: 0, task_id, worker: String::new(), nonce: None,
        commit_hash: String::new(), result_hash: String::new(), salt_hex: String::new(),
        commit_cmd: String::new(), reveal_cmd: String::new(),
    };
    let observed = transform(
        ingress, &rec, ack_status, (mask & 1 != 0).then_some(commit),
        (mask & 2 != 0).then_some(reveal), &reason,
    );
    match observed {
        Ok((false, _)) => Ok((1, count, Vec::new())),
        Ok((true, records)) => match encode(&records) {
            Ok(encoded) => Ok((0, count, encoded)),
            Err(error) => Ok((4, count, error.to_string().into_bytes())),
        },
        Err(error) => {
            // Observational classification only; the unchanged operation above
            // has already returned its actual original anyhow error.
            let text = error.to_string();
            let status = if text.starts_with("unknown request state: ") { 2 } else { 3 };
            ensure!(error.source().is_none(), "original mapped state error acquired a source");
            Ok((status, count, text.into_bytes()))
        }
    }
}

fn main() -> Result<()> {
    let mut input = std::io::stdin().lock();
    let mut output = std::io::stdout().lock();
    let mut word = [0; 8];
    input.read_exact(&mut word)?;
    let count = u64::from_le_bytes(word);
    for _ in 0..count {
        input.read_exact(&mut word)?;
        let mut bytes = vec![0; usize::try_from(u64::from_le_bytes(word))?];
        input.read_exact(&mut bytes)?;
        let (status, records, payload) = observe(&bytes)?;
        output.write_all(&status.to_le_bytes())?;
        output.write_all(&records.to_le_bytes())?;
        output.write_all(&(payload.len() as u64).to_le_bytes())?;
        output.write_all(&payload)?;
    }
    ensure!(input.read(&mut [0; 1])? == 0, "observer trailing input");
    output.flush()?;
    Ok(())
}
