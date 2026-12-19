use std::io::{Read, Write};
use trnm_checkpoint_store::{ExternalCheckpointAuthorityErrorV2, ExternalJournalCheckpointV1};

fn main() -> std::io::Result<()> {
    let mut all = Vec::new();
    std::io::stdin().read_to_end(&mut all)?;
    let mut input = all.as_slice();
    let mut output = std::io::stdout().lock();
    while !input.is_empty() {
        let (width, remainder) = input.split_at(4);
        let width = u32::from_le_bytes(width.try_into().unwrap()) as usize;
        let (raw, tail) = remainder.split_at(width);
        input = tail;
        match ExternalJournalCheckpointV1::decode_canonical_exact(raw) {
            Ok(value) => {
                assert_eq!(value.encode_canonical(), raw);
                output.write_all(&[0])?;
                output.write_all(&value.record_count().to_be_bytes())?;
                output.write_all(&value.root())?;
            }
            Err(ExternalCheckpointAuthorityErrorV2::InvalidConfig(
                "external journal checkpoint encoding",
            )) => output.write_all(&[100])?,
            Err(ExternalCheckpointAuthorityErrorV2::InvalidConfig(
                "external journal checkpoint empty shape",
            )) => output.write_all(&[101])?,
            Err(error) => panic!("unexpected original decoder error {error}"),
        }
    }
    Ok(())
}
