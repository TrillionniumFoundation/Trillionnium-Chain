//! Adapter borrowing the actual original owner and generation store.
//! No hashing, generation predicate, event replay or transaction decision is
//! implemented here; the selected HIA coordinator owns those operations.
use super::*;
use boundary::verify_v39::{Evidence, Verdict, VerifyOwner, VerifyRequest};
use trnm_generation_prepare_boundary as boundary;

fn abi(reason: &'static str) -> NativeBudgetErrorV1 {
    NativeBudgetErrorV1::Io(std::io::Error::other(boundary::errors::ErrorAbiFault(
        reason,
    )))
}

fn wire<const N: usize>(value: &impl BorshSerialize) -> Result<[u8; N]> {
    encode(value)?
        .try_into()
        .map_err(|_| abi("V39 typed boundary extent differs"))
}

struct BorrowedOwner<'o, 'e, 'data, O> {
    owner: &'o mut O,
    evidence: &'e GenerationEvidenceV2<'data>,
    verified_statement: Option<GenerationStatementV2>,
}

impl<O: NativeGenerationOwnerV2> boundary::Owner<NativeBudgetErrorV1>
    for BorrowedOwner<'_, '_, '_, O>
{
    fn clock(&mut self) -> Result<[u8; 40]> {
        wire(&self.owner.clock_checkpoint()?)
    }

    fn funding(&mut self, source: [u8; 33]) -> Result<boundary::Funding> {
        let statement = self
            .verified_statement
            .as_ref()
            .ok_or_else(|| abi("V39 funding request preceded the original verifier call"))?;
        let expected = NativeFundingSourceV1::Task(statement.task);
        if source != wire::<33>(&expected)? {
            return Err(abi(
                "V39 funding source changed the original statement task",
            ));
        }
        let observed = self.owner.observe_funding(expected)?;
        Ok(boundary::Funding {
            anchor: wire(&observed.anchor)?,
            source: wire(&observed.source)?,
            row: observed.row,
        })
    }

    fn claim(&mut self, _statement: &[u8; 569], _journal: [u8; 32]) -> Result<()> {
        Err(abi("V39 cannot request a generation claim"))
    }
}

impl<O: NativeGenerationOwnerV2> VerifyOwner<NativeBudgetErrorV1> for BorrowedOwner<'_, '_, '_, O> {
    fn verify(
        &mut self,
        statement: &[u8; 569],
        job_identity: &[u8; 96],
        job_id: &str,
        evidence: Evidence<'_>,
    ) -> Result<Verdict> {
        if !std::ptr::eq(evidence.receipt, self.evidence.receipt)
            || !std::ptr::eq(evidence.header, self.evidence.header)
            || !std::ptr::eq(
                evidence.expected_artifacts,
                self.evidence.expected_artifacts,
            )
            || evidence.owned_execution_evidence != self.evidence.owned_execution_evidence
        {
            return Err(abi(
                "V39 verifier did not receive the original borrowed evidence",
            ));
        }
        let statement = GenerationStatementV2::try_from_slice(statement)
            .map_err(|_| abi("V39 native statement bytes are not the actual typed value"))?;
        let job = ProviderJobV2 {
            provider_namespace: job_identity[..32]
                .try_into()
                .map_err(|_| abi("V39 job namespace extent differs"))?,
            operation: job_identity[32..64]
                .try_into()
                .map_err(|_| abi("V39 job operation extent differs"))?,
            request_digest: job_identity[64..96]
                .try_into()
                .map_err(|_| abi("V39 job request extent differs"))?,
            job_id: job_id.to_owned(),
        };
        self.verified_statement = Some(statement);
        let statement = self
            .verified_statement
            .as_ref()
            .ok_or_else(|| abi("V39 borrowed statement disappeared"))?;
        let result = self
            .owner
            .verify_full_generation(statement, &job, self.evidence)?;
        Ok(Verdict {
            receipt_sha256: result.receipt_sha256,
            header_sha256: result.header_sha256,
            expected_artifacts_sha256: result.expected_artifacts_sha256,
            journal_sha256: result.journal_sha256,
            work_id: result.work_id,
            image_id: result.image_id,
            profile_id: result.profile_id,
            sdk: result.sdk,
            verifier_binary_sha256: result.verifier_binary_sha256,
            owned_execution_evidence: result.owned_execution_evidence,
            consumed: [
                result.consumed.cpu_ns,
                result.consumed.gpu_ns,
                result.consumed.memory_peak_upper_bound_bytes,
                result.consumed.receipt_bytes,
            ],
        })
    }
}

impl NativeGenerationStoreV2 {
    pub(super) fn verify_native_v39(
        &mut self,
        owner: &mut impl NativeGenerationOwnerV2,
        id: Hash,
        evidence: &GenerationEvidenceV2<'_>,
    ) -> Result<()> {
        let configuration = wire::<100>(&self.configuration)?;
        let snapshot_fence = self
            .recovery_committed_v3
            .or(self.recovery_expected_v3)
            .map(|fence| boundary::Fence {
                sequence: fence.sequence,
                root: fence.root,
            });
        let update_fence = self.recovery_expected_v3.map(|fence| boundary::Fence {
            sequence: fence.sequence,
            root: fence.root,
        });
        let mut borrowed = BorrowedOwner {
            owner,
            evidence,
            verified_statement: None,
        };
        let execution = boundary::verify_v39::execute_verify(
            &mut self.connection,
            &mut borrowed,
            VerifyRequest {
                journal: &self.journal_identity,
                configuration: &configuration,
                record: id,
                snapshot_fence,
                update_fence,
                evidence: Evidence {
                    receipt: evidence.receipt,
                    header: evidence.header,
                    expected_artifacts: evidence.expected_artifacts,
                    owned_execution_evidence: evidence.owned_execution_evidence,
                },
            },
        );
        if let Some(committed) = execution.committed {
            if self.recovery_expected_v3.is_some() {
                self.recovery_committed_v3 =
                    Some(recovery_checkpoint_v3::checkpoint_from_parts_v3(
                        self.recovery_context_v3()?,
                        committed.event_count,
                        committed.event_root,
                    )?);
            }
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
