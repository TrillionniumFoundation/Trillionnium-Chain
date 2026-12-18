//! Decode the nine original public field types from the actual V44 output.
//! No event replay, resource selection or recovery decision runs in this adapter.
use super::*;
use trnm_generation_prepare_boundary as boundary;

fn abi(reason: &'static str) -> NativeBudgetErrorV1 {
    NativeBudgetErrorV1::Io(std::io::Error::other(boundary::errors::ErrorAbiFault(
        reason,
    )))
}

fn field<T: BorshDeserialize>(raw: &mut &[u8]) -> Result<T> {
    T::deserialize(raw).map_err(|_| abi("V44 public field is not an actual original typed value"))
}

fn decode(mut raw: &[u8]) -> Result<GenerationReadbackV2> {
    let value = GenerationReadbackV2 {
        statement: field(&mut raw)?,
        dispatch_intent: field(&mut raw)?,
        job: field(&mut raw)?,
        verified: field(&mut raw)?,
        failure: field(&mut raw)?,
        cancellation: field(&mut raw)?,
        settlement: field(&mut raw)?,
        historical_payment: field(&mut raw)?,
        resource_charge: field(&mut raw)?,
    };
    if !raw.is_empty() {
        return Err(abi("V44 public body has trailing bytes"));
    }
    Ok(value)
}

impl NativeGenerationStoreV2 {
    pub(super) fn readback_native_v44(&self, id: Hash) -> Result<GenerationReadbackV2> {
        let configuration: [u8; 100] = encode(&self.configuration)?
            .try_into()
            .map_err(|_| abi("V44 typed configuration extent differs"))?;
        let fence = self
            .recovery_committed_v3
            .or(self.recovery_expected_v3)
            .map(|point| boundary::Fence {
                sequence: point.sequence,
                root: point.root,
            });
        let execution = boundary::execute_readback::<NativeBudgetErrorV1>(
            &self.connection,
            boundary::ReadbackRequest {
                journal: &self.journal_identity,
                configuration: &configuration,
                record: id,
                fence,
            },
        );
        match execution.result {
            Ok(raw) => decode(&raw),
            Err(boundary::Failure::Original(original)) => {
                let (error, _phase) = native_error_v32::map_native_failure(original);
                Err(error)
            }
            Err(boundary::Failure::Abi(fault)) => {
                Err(NativeBudgetErrorV1::Io(std::io::Error::other(fault)))
            }
        }
    }
}
