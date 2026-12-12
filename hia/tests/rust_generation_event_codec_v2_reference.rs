// The appended private Event and NativeTaskPinV2 declarations are captured
// byte-for-byte from the separately pinned original source. Every public
// field type and Borsh serializer is linked from the locked original build.
use borsh::{BorshDeserialize, BorshSerialize};
use std::io::{Read, Write};
use trnm_service_settlement::{
    native_budget::{NativeBudgetAnchorV1, NativePaymentObservationV1},
    native_generation_budget_v2::{
        ClockCheckpointV2, FailureV2, GenerationStatementV2, Hash, IndependentFullVerdictV2,
        ProviderJobV2, SettlementIntentV2,
    },
};

fn span(out: &mut impl Write, offset: usize, len: usize) -> std::io::Result<()> {
    out.write_all(&u32::try_from(offset).unwrap().to_le_bytes())?;
    out.write_all(&u32::try_from(len).unwrap().to_le_bytes())
}

fn observation(raw: &[u8], out: &mut impl Write) -> std::io::Result<()> {
    if raw.is_empty() || raw.len() > 16384 {
        return out.write_all(&[101]);
    }
    let Ok(decoded) = borsh::from_slice::<Event>(raw) else {
        return out.write_all(&[101]);
    };
    assert_eq!(borsh::to_vec(&decoded)?, raw);
    let mut one = (0, 0);
    let mut two = (0, 0);
    let (tag, id) = match decoded {
        Event::Prepare { statement, .. } => (0, statement.id().unwrap()),
        Event::Intent { id, .. } => (1, id),
        Event::BindJob { id, job } => {
            one = (raw.len() - job.job_id.len(), job.job_id.len());
            assert_eq!(&raw[one.0..one.0 + one.1], job.job_id.as_bytes());
            (2, id)
        }
        Event::Verified { id, verdict, .. } => {
            // The actual Borsh encoding of the trailing fixed-size values
            // defines the starting point, without using the HIA offsets.
            let end = raw.len()
                - borsh::to_vec(&(
                    verdict.verifier_binary_sha256,
                    verdict.owned_execution_evidence,
                    &verdict.consumed,
                ))?
                .len();
            two = (end - verdict.sdk.len(), verdict.sdk.len());
            one = (
                two.0 - 4 - verdict.profile_id.len(),
                verdict.profile_id.len(),
            );
            assert_eq!(&raw[one.0..one.0 + one.1], verdict.profile_id.as_bytes());
            assert_eq!(&raw[two.0..two.0 + two.1], verdict.sdk.as_bytes());
            (3, id)
        }
        Event::Failure { id, .. } => (4, id),
        Event::Cancel { id, .. } => (5, id),
        Event::Settlement { id, intent, .. } => {
            one = (raw.len() - intent.exact_wire.len(), intent.exact_wire.len());
            assert_eq!(&raw[one.0..one.0 + one.1], intent.exact_wire.as_slice());
            (6, id)
        }
        Event::Payment { id, .. } => (7, id),
    };
    out.write_all(&[0, tag])?;
    out.write_all(&id)?;
    span(out, one.0, one.1)?;
    span(out, two.0, two.1)?;
    Ok(())
}

fn main() -> std::io::Result<()> {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input)?;
    let mut remaining = input.as_slice();
    let mut out = std::io::stdout().lock();
    while !remaining.is_empty() {
        let (header, rest) = remaining.split_at(4);
        let size = u32::from_le_bytes(header.try_into().unwrap()) as usize;
        let (payload, tail) = rest.split_at(size);
        observation(payload, &mut out)?;
        remaining = tail;
    }
    Ok(())
}
