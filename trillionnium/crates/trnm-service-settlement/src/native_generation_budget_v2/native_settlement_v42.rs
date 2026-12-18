//! Typed transport to GS42. The complete original wire and owner stay borrowed
//! while HIA makes the settlement, replay and journal decisions.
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
        .map_err(|_| abi("V42 typed boundary extent differs"))
}

struct BorrowedSettlementOwner<'a, O>(&'a mut O);

impl<O: NativeGenerationOwnerV2> boundary::SettlementOwner<NativeBudgetErrorV1>
    for BorrowedSettlementOwner<'_, O>
{
    fn clock(&mut self) -> Result<[u8; 40]> {
        wire(&self.0.clock_checkpoint()?)
    }

    fn funding(&mut self, source: [u8; 33]) -> Result<boundary::Funding> {
        let source = NativeFundingSourceV1::try_from_slice(&source)
            .map_err(|_| abi("V42 funding source is not an actual typed value"))?;
        let observed = self.0.observe_funding(source)?;
        Ok(boundary::Funding {
            anchor: wire(&observed.anchor)?,
            source: wire(&observed.source)?,
            row: observed.row,
        })
    }

    fn settlement(&mut self, statement: &[u8; 569], exact_wire: &[u8]) -> Result<[u8; 137]> {
        let statement = GenerationStatementV2::try_from_slice(statement)
            .map_err(|_| abi("V42 settlement statement is not an actual typed value"))?;
        // No length predicate or prefix copy precedes the real owner call.
        let query = self.0.check_settlement_wire(&statement, exact_wire)?;
        let mut out = [0; 137];
        out[..33].copy_from_slice(&wire::<33>(&query.source)?);
        out[33..65].copy_from_slice(&query.subject);
        out[65..97].copy_from_slice(&query.beneficiary);
        out[97..129].copy_from_slice(&query.operation);
        out[129..137].copy_from_slice(&query.maximum_gross_units.to_le_bytes());
        Ok(out)
    }
}

impl NativeGenerationStoreV2 {
    pub(super) fn prepare_settlement_native_v42(
        &mut self,
        owner: &mut impl NativeGenerationOwnerV2,
        id: Hash,
        exact_wire: Vec<u8>,
    ) -> Result<DispatchDecisionV2> {
        let context = self
            .recovery_expected_v3
            .map(|_| self.recovery_context_v3())
            .transpose()?;
        let configuration = wire::<100>(&self.configuration)?;
        let fence = self.recovery_expected_v3.map(|point| boundary::Fence {
            sequence: point.sequence,
            root: point.root,
        });
        let mut borrowed = BorrowedSettlementOwner(owner);
        let execution = boundary::execute_settlement(
            &mut self.connection,
            &mut borrowed,
            boundary::SettlementRequest {
                journal: &self.journal_identity,
                configuration: &configuration,
                record: id,
                exact_wire: &exact_wire,
                fence,
            },
        );
        if let (Some(context), Some(committed)) = (context, execution.committed) {
            // Preserve the actual first COMMIT even when its later readback
            // fails. A subsequent physical head cannot substitute for it.
            self.recovery_committed_v3 = Some(recovery_checkpoint_v3::checkpoint_from_parts_v3(
                context,
                committed.event_count,
                committed.event_root,
            )?);
        }
        match execution.result {
            Ok(result) => Ok(match result.decision {
                boundary::SettlementDecision::New => DispatchDecisionV2::New,
                boundary::SettlementDecision::Pending => DispatchDecisionV2::Pending,
                boundary::SettlementDecision::Done => DispatchDecisionV2::Done,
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
