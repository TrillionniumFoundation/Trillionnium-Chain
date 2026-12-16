//! Borrowed original Node owner and Connection wiring for native HIA prepare.
//! The ABI adapter encodes typed values and moves actual owner errors; it does
//! not observe funding twice, replay a decision, or reopen the SQLite path.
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
        .map_err(|_| abi("V32 typed boundary extent differs"))
}

struct BorrowedOwner<'a, O> {
    owner: &'a mut O,
    statement: &'a GenerationStatementV2,
    statement_wire: &'a [u8; 569],
    journal: Hash,
}

impl<O: NativeGenerationOwnerV2> boundary::Owner<NativeBudgetErrorV1> for BorrowedOwner<'_, O> {
    fn clock(&mut self) -> Result<[u8; 40]> {
        wire(&self.owner.clock_checkpoint()?)
    }

    fn funding(&mut self, source: [u8; 33]) -> Result<boundary::Funding> {
        let expected = wire::<33>(&NativeFundingSourceV1::Task(self.statement.task))?;
        if source != expected {
            return Err(abi(
                "V32 funding request changed the borrowed statement's task",
            ));
        }
        let observed = self
            .owner
            .observe_funding(NativeFundingSourceV1::Task(self.statement.task))?;
        Ok(boundary::Funding {
            anchor: wire(&observed.anchor)?,
            source: wire(&observed.source)?,
            row: observed.row,
        })
    }

    fn claim(&mut self, statement: &[u8; 569], journal: [u8; 32]) -> Result<()> {
        if statement != self.statement_wire || journal != self.journal {
            return Err(abi(
                "V32 claim request changed the borrowed statement or retained journal",
            ));
        }
        self.owner.claim_generation_task(self.statement, journal)
    }
}

impl NativeGenerationStoreV2 {
    pub(super) fn prepare_native_v32(
        &mut self,
        owner: &mut impl NativeGenerationOwnerV2,
        statement: GenerationStatementV2,
    ) -> Result<Hash> {
        let statement_wire = wire::<569>(&statement)?;
        let configuration = wire::<100>(&self.configuration)?;
        let mut borrowed = BorrowedOwner {
            owner,
            statement: &statement,
            statement_wire: &statement_wire,
            journal: self.journal_identity,
        };
        let fence = self.recovery_expected_v3.map(|expected| boundary::Fence {
            sequence: expected.sequence,
            root: expected.root,
        });
        let execution = boundary::execute(
            &mut self.connection,
            &mut borrowed,
            boundary::Request {
                journal: &self.journal_identity,
                configuration: &configuration,
                statement: &statement_wire,
                fence,
            },
        );
        if let Some(committed) = execution.committed {
            if self.recovery_expected_v3.is_some() {
                // Observed immediately after this invocation's real COMMIT,
                // including when its later readback failed. This is never a
                // newly read physical head or a substituted success result.
                self.recovery_committed_v3 =
                    Some(recovery_checkpoint_v3::checkpoint_from_parts_v3(
                        self.recovery_context_v3()?,
                        committed.event_count,
                        committed.event_root,
                    )?);
            }
        }
        match execution.result {
            Ok(committed) => Ok(committed.id),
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
