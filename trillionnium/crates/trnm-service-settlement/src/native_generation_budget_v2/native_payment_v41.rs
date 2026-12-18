//! Typed transport to GP41. The caller's original funding-owner capability,
//! SQLite connection and recovery fence remain borrowed for this invocation.
//! Payment selection and every journal decision belong to the HIA program.
use super::*;
use trnm_generation_prepare_boundary as boundary;

fn abi(reason: &'static str) -> NativeBudgetErrorV1 {
    NativeBudgetErrorV1::Io(std::io::Error::other(boundary::errors::ErrorAbiFault(
        reason,
    )))
}

fn wire<const N: usize>(value: &impl BorshSerialize) -> Result<[u8; N]> {
    encode(value)?
        .try_into()
        .map_err(|_| abi("V41 typed boundary extent differs"))
}

struct BorrowedPaymentOwner<'a, O>(&'a mut O);

impl<O: NativeFundingOwnerV1> boundary::PaymentOwner<NativeBudgetErrorV1>
    for BorrowedPaymentOwner<'_, O>
{
    fn payment(&mut self, raw: &[u8; 137]) -> Result<[u8; 321]> {
        // Decode the fixed wire fields only. GP41 constructed this query from
        // the retained record; the actual owner performs its original check.
        let source = NativeFundingSourceV1::try_from_slice(&raw[..33])
            .map_err(|_| abi("V41 payment source is not an actual typed value"))?;
        let mut subject = [0; 32];
        subject.copy_from_slice(&raw[33..65]);
        let mut beneficiary = [0; 32];
        beneficiary.copy_from_slice(&raw[65..97]);
        let mut operation = [0; 32];
        operation.copy_from_slice(&raw[97..129]);
        let mut maximum = [0; 8];
        maximum.copy_from_slice(&raw[129..137]);
        let query = NativePaymentQueryV1 {
            source,
            subject,
            beneficiary,
            operation,
            maximum_gross_units: u64::from_le_bytes(maximum),
        };
        wire(&self.0.observe_payment(&query)?)
    }
}

impl NativeGenerationStoreV2 {
    pub(super) fn record_payment_native_v41(
        &mut self,
        owner: &mut impl NativeFundingOwnerV1,
        id: Hash,
    ) -> Result<()> {
        let context = self
            .recovery_expected_v3
            .map(|_| self.recovery_context_v3())
            .transpose()?;
        let configuration = wire::<100>(&self.configuration)?;
        let fence = self.recovery_expected_v3.map(|point| boundary::Fence {
            sequence: point.sequence,
            root: point.root,
        });
        let mut borrowed = BorrowedPaymentOwner(owner);
        let execution = boundary::execute_payment(
            &mut self.connection,
            &mut borrowed,
            boundary::PaymentRequest {
                journal: &self.journal_identity,
                configuration: &configuration,
                record: id,
                fence,
            },
        );
        if let (Some(context), Some(committed)) = (context, execution.committed) {
            // Record the actual first COMMIT even when subsequent readback
            // fails. A later physical head cannot replace this observation.
            self.recovery_committed_v3 = Some(recovery_checkpoint_v3::checkpoint_from_parts_v3(
                context,
                committed.event_count,
                committed.event_root,
            )?);
        }
        match execution.result {
            Ok(_) => Ok(()),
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
