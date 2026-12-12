// The minimum funding double allows a disposable original writer to append
// Prepare, Intent, and Bind. It does not verify proofs or authorize payments.
use serde_json::json;
use std::{
    env,
    io::{self, Write},
    path::Path,
};
use trnm_service_settlement::{
    native_budget::{
        NativeBudgetAnchorV1, NativeBudgetErrorV1, NativeFundingObservationV1,
        NativeFundingOwnerV1, NativeFundingSourceV1, NativePaymentObservationV1,
        NativePaymentQueryV1,
    },
    native_generation_budget_v2::{
        ClockCheckpointV2, ConfigurationV2, DispatchDecisionV2, GenerationEvidenceV2,
        GenerationLaneV2, GenerationResourcesV2, GenerationStatementV2, Hash,
        IndependentFullVerdictV2, NativeGenerationOwnerV2, NativeGenerationStoreV2,
        OriginalDeadlineV2, ProviderJobV2, Result,
    },
};

fn h(value: u8) -> Hash {
    [value; 32]
}

fn hex(value: Hash) -> String {
    value.iter().map(|byte| format!("{byte:02x}")).collect()
}

struct Owner {
    statement: GenerationStatementV2,
    journal: Hash,
}
impl NativeFundingOwnerV1 for Owner {
    fn observe_funding(
        &mut self,
        source: NativeFundingSourceV1,
    ) -> Result<NativeFundingObservationV1> {
        assert_eq!(source, NativeFundingSourceV1::Task(self.statement.task));
        Ok(NativeFundingObservationV1 {
            anchor: NativeBudgetAnchorV1 {
                network: h(1),
                parameters: h(2),
                genesis: h(3),
                block: h(30),
                state_root: h(31),
                height: 1,
                generation: 1,
            },
            source,
            row: Some(json!({
                "owner": hex(self.statement.owner), "provider": hex(self.statement.provider),
                "remaining": 100, "deadline": self.statement.chain_deadline,
                "status": "reserved", "output": null,
            })),
        })
    }

    fn observe_payment(&mut self, _: &NativePaymentQueryV1) -> Result<NativePaymentObservationV1> {
        Err(NativeBudgetErrorV1::Invalid(
            "EVENT_ROOT_FIXTURE_NO_PAYMENT",
        ))
    }
}

impl NativeGenerationOwnerV2 for Owner {
    fn claim_generation_task(
        &mut self,
        statement: &GenerationStatementV2,
        journal: Hash,
    ) -> Result<()> {
        assert_eq!(statement, &self.statement);
        assert_eq!(journal, self.journal);
        Ok(())
    }

    fn clock_checkpoint(&mut self) -> Result<ClockCheckpointV2> {
        Ok(ClockCheckpointV2 {
            clock_domain: self.statement.original_deadline.clock_domain,
            now_ns: 200,
        })
    }

    fn verify_full_generation(
        &mut self,
        _: &GenerationStatementV2,
        _: &ProviderJobV2,
        _: &GenerationEvidenceV2<'_>,
    ) -> Result<IndependentFullVerdictV2> {
        Err(NativeBudgetErrorV1::Invalid(
            "EVENT_ROOT_FIXTURE_NO_VERIFIER",
        ))
    }

    fn check_settlement_wire(
        &mut self,
        _: &GenerationStatementV2,
        _: &[u8],
    ) -> Result<NativePaymentQueryV1> {
        Err(NativeBudgetErrorV1::Invalid(
            "EVENT_ROOT_FIXTURE_NO_SETTLEMENT",
        ))
    }
}

fn main() -> io::Result<()> {
    let directory = env::args_os().nth(1).unwrap();
    let directory = Path::new(&directory);
    let mut out = io::stdout().lock();
    for fixture in 1..=2u8 {
        let configuration = ConfigurationV2 {
            network: h(1),
            parameters: h(2),
            genesis: h(3),
            max_records: 16,
        };
        let statement = GenerationStatementV2 {
            lane: GenerationLaneV2::FullW1ProofGeneration,
            task: h(4 + fixture),
            owner: h(5),
            provider: h(6),
            input_sha256: h(7),
            header_sha256: h(8),
            expected_artifacts_sha256: h(9),
            expected_journal_sha256: h(10),
            expected_work_id: h(11),
            image_id: [12; 8],
            guest_sha256: h(13),
            verifier_binary_sha256: h(14),
            execution_source_commitment: h(15),
            original_deadline: OriginalDeadlineV2 {
                clock_domain: h(16),
                winner_ns: 100,
                deadline_ns: 1000,
            },
            chain_deadline: 20,
            provider_namespace: h(17),
            provider_operation: h(18),
            request_digest: h(19),
            resource_cap: GenerationResourcesV2 {
                cpu_ns: 500,
                gpu_ns: 500,
                memory_peak_upper_bound_bytes: 1000,
                receipt_bytes: 1000,
            },
        };
        let job = ProviderJobV2 {
            provider_namespace: statement.provider_namespace,
            operation: statement.provider_operation,
            request_digest: statement.request_digest,
            job_id: format!(
                "fixture-{fixture}-{}",
                "x".repeat((fixture as usize - 1) * 241)
            ),
        };
        let path = directory.join(format!("events-{fixture}.sqlite"));
        let mut writer = NativeGenerationStoreV2::open(&path, configuration.clone()).unwrap();
        let identity = writer.journal_identity();
        let mut owner = Owner {
            statement: statement.clone(),
            journal: identity,
        };
        let id = writer.prepare(&mut owner, statement).unwrap();
        assert!(matches!(
            writer.begin(&mut owner, id).unwrap(),
            DispatchDecisionV2::New
        ));
        writer.bind_job(id, job).unwrap();
        let readback = writer.readback(id).unwrap();
        let commit = writer.recovery_checkpoint_v3().unwrap();
        assert_eq!(commit.sequence, 4);
        let context = writer.recovery_context_v3().unwrap();
        drop(writer);

        let mut reopened = NativeGenerationStoreV2::open(&path, configuration).unwrap();
        assert_eq!(reopened.journal_identity(), identity);
        assert_eq!(reopened.readback(id).unwrap(), readback);
        assert_eq!(reopened.recovery_context_v3().unwrap(), context);
        assert_eq!(reopened.recovery_checkpoint_v3().unwrap(), commit);
        assert!(matches!(
            reopened.begin(&mut owner, id).unwrap(),
            DispatchDecisionV2::Pending
        ));
        assert_eq!(reopened.recovery_checkpoint_v3().unwrap(), commit);
        out.write_all(&identity)?;
        out.write_all(&context)?;
        out.write_all(&commit.sequence.to_be_bytes())?;
        out.write_all(&commit.root)?;
    }
    Ok(())
}
