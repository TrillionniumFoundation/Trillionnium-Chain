//! Typed transport to GR43 through the original shared read connection.
//! All record, payment, anchor and second-snapshot decisions are made by HIA.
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
        .map_err(|_| abi("V43 typed boundary extent differs"))
}

struct BorrowedPaymentOwner<'a, O>(&'a mut O);

impl<O: NativeFundingOwnerV1> boundary::PaymentOwner<NativeBudgetErrorV1>
    for BorrowedPaymentOwner<'_, O>
{
    fn payment(&mut self, raw: &[u8; 137]) -> Result<[u8; 321]> {
        let source = NativeFundingSourceV1::try_from_slice(&raw[..33])
            .map_err(|_| abi("V43 payment source is not an actual typed value"))?;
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
    pub(super) fn reobserve_payment_native_v43(
        &self,
        owner: &mut impl NativeFundingOwnerV1,
        id: Hash,
    ) -> Result<NativePaymentObservationV1> {
        let configuration = wire::<100>(&self.configuration)?;
        let fence = self
            .recovery_committed_v3
            .or(self.recovery_expected_v3)
            .map(|point| boundary::Fence {
                sequence: point.sequence,
                root: point.root,
            });
        let mut borrowed = BorrowedPaymentOwner(owner);
        let execution = boundary::execute_reobserve(
            &self.connection,
            &mut borrowed,
            boundary::ReobserveRequest {
                journal: &self.journal_identity,
                configuration: &configuration,
                record: id,
                fence,
            },
        );
        match execution.result {
            Ok(raw) => NativePaymentObservationV1::try_from_slice(&raw)
                .map_err(|_| abi("V43 result is not an actual typed observation")),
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
