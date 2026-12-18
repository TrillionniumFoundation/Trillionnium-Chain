//! Translate the actual HIA checkpoint wire to the original public Rust type.
use super::*;
use trnm_generation_prepare_boundary as boundary;

impl NativeGenerationStoreV2 {
    pub(super) fn recovery_checkpoint_native_v45(&self) -> Result<GenerationRecoveryCheckpointV3> {
        let configuration: [u8; 100] = encode(&self.configuration)?.try_into().map_err(|_| {
            NativeBudgetErrorV1::Io(std::io::Error::other(boundary::errors::ErrorAbiFault(
                "V45 typed configuration extent differs",
            )))
        })?;
        let execution = boundary::execute_checkpoint::<NativeBudgetErrorV1>(
            &self.connection,
            boundary::CheckpointRequest {
                journal: &self.journal_identity,
                configuration: &configuration,
            },
        );
        match execution.result {
            Ok(value) => Ok(GenerationRecoveryCheckpointV3 {
                sequence: value.sequence,
                root: value.root,
            }),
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
