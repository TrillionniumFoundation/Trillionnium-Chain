//! Typed forwarding into the separately selected HIA local-mutation program.
//! The original Connection, public Result, and outer recovery owner are retained.
use super::*;
use trnm_generation_prepare_boundary as boundary;

fn abi(reason: &'static str) -> NativeBudgetErrorV1 {
    NativeBudgetErrorV1::Io(std::io::Error::other(boundary::errors::ErrorAbiFault(
        reason,
    )))
}

impl NativeGenerationStoreV2 {
    fn local_native_v33(&mut self, id: Hash, mutation: boundary::LocalMutation<'_>) -> Result<()> {
        // Match the original update's ordering and retain this invocation's
        // context before borrowing the connection. No physical head is reread
        // to manufacture a committed checkpoint.
        let context = self
            .recovery_expected_v3
            .map(|_| self.recovery_context_v3())
            .transpose()?;
        let configuration: [u8; 100] = encode(&self.configuration)?
            .try_into()
            .map_err(|_| abi("V33 configuration extent differs"))?;
        let fence = self.recovery_expected_v3.map(|point| boundary::Fence {
            sequence: point.sequence,
            root: point.root,
        });
        let execution = boundary::execute_local::<NativeBudgetErrorV1>(
            &mut self.connection,
            boundary::LocalRequest {
                journal: &self.journal_identity,
                configuration: &configuration,
                record: id,
                fence,
                mutation,
            },
        );
        if let (Some(context), Some(committed)) = (context, execution.committed) {
            // This observation follows the real first COMMIT, even if its
            // subsequent load fails. It is independent of success or failure.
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

    pub(super) fn bind_job_native_v33(&mut self, id: Hash, job: ProviderJobV2) -> Result<()> {
        self.local_native_v33(
            id,
            boundary::LocalMutation::BindJob {
                provider_namespace: &job.provider_namespace,
                operation: &job.operation,
                request_digest: &job.request_digest,
                job_id: &job.job_id,
            },
        )
    }

    pub(super) fn fail_native_v33(&mut self, id: Hash, failure: FailureV2) -> Result<()> {
        let kind = match failure.kind {
            FailureKindV2::InvalidProof => boundary::LocalFailureKind::InvalidProof,
            FailureKindV2::Failed => boundary::LocalFailureKind::Failed,
            FailureKindV2::Unknown => boundary::LocalFailureKind::Unknown,
            FailureKindV2::ResourceOverrun => boundary::LocalFailureKind::ResourceOverrun,
        };
        self.local_native_v33(
            id,
            boundary::LocalMutation::Fail {
                kind,
                evidence_digest: &failure.evidence_digest,
                consumed: failure.consumed.as_ref().map(GenerationResourcesV2::vector),
            },
        )
    }

    pub(super) fn cancel_native_v33(&mut self, id: Hash, reason: Hash) -> Result<()> {
        self.local_native_v33(id, boundary::LocalMutation::Cancel { reason: &reason })
    }
}
