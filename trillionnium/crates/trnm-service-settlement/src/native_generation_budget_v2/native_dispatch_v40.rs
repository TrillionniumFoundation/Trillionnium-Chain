//! Typed forwarding to the selected HIA BEGIN coordinator. The existing owner,
//! connection and outer recovery fence remain live borrowed capabilities.
//! No journal snapshot, record decision or funding policy is replayed here.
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
        .map_err(|_| abi("V40 typed boundary extent differs"))
}

struct BorrowedOwner<'a, O> {
    owner: &'a mut O,
    journal: Hash,
}

impl<O: NativeGenerationOwnerV2> boundary::Owner<NativeBudgetErrorV1> for BorrowedOwner<'_, O> {
    fn clock(&mut self) -> Result<[u8; 40]> {
        wire(&self.owner.clock_checkpoint()?)
    }

    fn funding(&mut self, source: [u8; 33]) -> Result<boundary::Funding> {
        let source = NativeFundingSourceV1::try_from_slice(&source)
            .map_err(|_| abi("V40 funding source is not an actual typed value"))?;
        let observed = self.owner.observe_funding(source)?;
        Ok(boundary::Funding {
            anchor: wire(&observed.anchor)?,
            source: wire(&observed.source)?,
            row: observed.row,
        })
    }

    fn claim(&mut self, statement: &[u8; 569], journal: [u8; 32]) -> Result<()> {
        if journal != self.journal {
            return Err(abi("V40 claim changed the retained journal identity"));
        }
        let statement = GenerationStatementV2::try_from_slice(statement)
            .map_err(|_| abi("V40 claim statement is not an actual typed value"))?;
        self.owner.claim_generation_task(&statement, journal)
    }
}

impl NativeGenerationStoreV2 {
    pub(super) fn begin_native_v40(
        &mut self,
        owner: &mut impl NativeGenerationOwnerV2,
        id: Hash,
    ) -> Result<DispatchDecisionV2> {
        // Keep the original update's ordering before borrowing its connection.
        let context = self
            .recovery_expected_v3
            .map(|_| self.recovery_context_v3())
            .transpose()?;
        let configuration = wire::<100>(&self.configuration)?;
        let fence = self.recovery_expected_v3.map(|point| boundary::Fence {
            sequence: point.sequence,
            root: point.root,
        });
        let mut borrowed = BorrowedOwner {
            owner,
            journal: self.journal_identity,
        };
        let execution = boundary::execute_dispatch(
            &mut self.connection,
            &mut borrowed,
            boundary::DispatchRequest {
                journal: &self.journal_identity,
                configuration: &configuration,
                record: id,
                fence,
            },
        );
        if let (Some(context), Some(committed)) = (context, execution.committed) {
            // The real first COMMIT remains observed if subsequent readback
            // fails. A current physical head cannot substitute this observation.
            self.recovery_committed_v3 = Some(recovery_checkpoint_v3::checkpoint_from_parts_v3(
                context,
                committed.event_count,
                committed.event_root,
            )?);
        }
        match execution.result {
            Ok(result) => Ok(match result.decision {
                boundary::DispatchDecision::New => DispatchDecisionV2::New,
                boundary::DispatchDecision::Pending => DispatchDecisionV2::Pending,
                boundary::DispatchDecision::Done => DispatchDecisionV2::Done,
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
