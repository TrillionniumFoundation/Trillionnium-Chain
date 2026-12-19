//! Translate typed recovery values through the actual V47 native digest entries.
use super::*;
use trnm_generation_prepare_boundary as boundary;

fn abi_error(fault: boundary::errors::ErrorAbiFault) -> NativeBudgetErrorV1 {
    NativeBudgetErrorV1::Io(std::io::Error::other(fault))
}

#[cfg(test)]
fn typed_checkpoint(
    value: std::result::Result<boundary::CheckpointValue, boundary::RecoveryDigestFailure>,
) -> Result<GenerationRecoveryCheckpointV3> {
    match value {
        Ok(value) => Ok(GenerationRecoveryCheckpointV3 {
            sequence: value.sequence,
            root: value.root,
        }),
        Err(boundary::RecoveryDigestFailure::SequenceOverflow) => {
            Err(NativeBudgetErrorV1::Invalid("GENERATION_RECOVERY_SEQUENCE"))
        }
        Err(boundary::RecoveryDigestFailure::Abi(fault)) => Err(abi_error(fault)),
    }
}

#[cfg(test)]
pub(super) fn checkpoint_from_parts_native_v47(
    context: [u8; 64],
    events: u64,
    event_root: Hash,
) -> Result<GenerationRecoveryCheckpointV3> {
    typed_checkpoint(boundary::execute_recovery_checkpoint_parts(
        &context,
        events,
        &event_root,
    ))
}

pub(super) struct PreparedNativeRecoveryV47 {
    context: [u8; 64],
    scratch: boundary::RecoveryDigestScratch,
    // Error::other boxes its payload. Acquire that storage before an effect,
    // too, so a post-COMMIT ABI refusal only moves an already owned error.
    abi_failure: std::io::Error,
}

impl PreparedNativeRecoveryV47 {
    pub(super) fn complete(
        self,
        events: u64,
        event_root: Hash,
    ) -> Result<GenerationRecoveryCheckpointV3> {
        let Self {
            context,
            mut scratch,
            mut abi_failure,
        } = self;
        match boundary::execute_recovery_checkpoint_parts_with_scratch(
            &context,
            events,
            &event_root,
            &mut scratch,
        ) {
            Ok(value) => Ok(GenerationRecoveryCheckpointV3 {
                sequence: value.sequence,
                root: value.root,
            }),
            Err(boundary::RecoveryDigestFailure::SequenceOverflow) => {
                Err(NativeBudgetErrorV1::Invalid("GENERATION_RECOVERY_SEQUENCE"))
            }
            Err(boundary::RecoveryDigestFailure::Abi(fault)) => {
                if let Some(payload) = abi_failure
                    .get_mut()
                    .and_then(|error| error.downcast_mut::<boundary::errors::ErrorAbiFault>())
                {
                    payload.0 = fault.0;
                }
                Err(NativeBudgetErrorV1::Io(abi_failure))
            }
        }
    }
}

impl NativeGenerationStoreV2 {
    pub(super) fn prepare_recovery_native_v47(&self) -> Result<PreparedNativeRecoveryV47> {
        #[cfg(test)]
        if tests::REFUSE_PREPARATION.with(std::cell::Cell::get) {
            return Err(abi_error(boundary::errors::ErrorAbiFault(
                "V47 injected preallocation refusal",
            )));
        }
        let mut scratch = boundary::RecoveryDigestScratch::try_new().map_err(abi_error)?;
        let abi_failure = std::io::Error::other(boundary::errors::ErrorAbiFault(
            "V47 prepared checkpoint entry refused its typed buffers",
        ));
        let configuration: [u8; 100] = encode(&self.configuration)?.try_into().map_err(|_| {
            abi_error(boundary::errors::ErrorAbiFault(
                "V47 typed configuration extent differs",
            ))
        })?;
        let context = boundary::execute_recovery_context_with_scratch(
            &configuration,
            &self.journal_identity,
            &mut scratch,
        )
        .map_err(abi_error)?;
        Ok(PreparedNativeRecoveryV47 {
            context,
            scratch,
            abi_failure,
        })
    }

    pub(super) fn recovery_context_native_v47(&self) -> Result<[u8; 64]> {
        let configuration: [u8; 100] = encode(&self.configuration)?.try_into().map_err(|_| {
            abi_error(boundary::errors::ErrorAbiFault(
                "V47 typed configuration extent differs",
            ))
        })?;
        boundary::execute_recovery_context(&configuration, &self.journal_identity)
            .map_err(abi_error)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::native_budget::NativeFundingObservationV1;
    use rusqlite::hooks::{AuthContext, Authorization};
    use std::cell::Cell;

    thread_local! {
        pub(super) static REFUSE_PREPARATION: Cell<bool> = const { Cell::new(false) };
    }

    struct RefusePreparation;

    impl RefusePreparation {
        fn arm() -> Self {
            REFUSE_PREPARATION.with(|value| value.set(true));
            Self
        }
    }

    impl Drop for RefusePreparation {
        fn drop(&mut self) {
            REFUSE_PREPARATION.with(|value| value.set(false));
        }
    }

    // This owner only records unexpected callbacks. It cannot return a proof,
    // funding observation, assignment or successful settlement.
    struct UntouchedOwner {
        calls: usize,
    }

    impl UntouchedOwner {
        fn refuse<T>(&mut self) -> Result<T> {
            self.calls += 1;
            Err(NativeBudgetErrorV1::Invalid(
                "V47_TEST_UNEXPECTED_OWNER_CALL",
            ))
        }
    }

    impl NativeFundingOwnerV1 for UntouchedOwner {
        fn observe_funding(
            &mut self,
            _source: NativeFundingSourceV1,
        ) -> Result<NativeFundingObservationV1> {
            self.refuse()
        }

        fn observe_payment(
            &mut self,
            _query: &NativePaymentQueryV1,
        ) -> Result<NativePaymentObservationV1> {
            self.refuse()
        }
    }

    impl NativeGenerationOwnerV2 for UntouchedOwner {
        fn claim_generation_task(
            &mut self,
            _statement: &GenerationStatementV2,
            _journal: Hash,
        ) -> Result<()> {
            self.refuse()
        }

        fn clock_checkpoint(&mut self) -> Result<ClockCheckpointV2> {
            self.refuse()
        }

        fn verify_full_generation(
            &mut self,
            _statement: &GenerationStatementV2,
            _job: &ProviderJobV2,
            _evidence: &GenerationEvidenceV2<'_>,
        ) -> Result<IndependentFullVerdictV2> {
            self.refuse()
        }

        fn check_settlement_wire(
            &mut self,
            _statement: &GenerationStatementV2,
            _wire: &[u8],
        ) -> Result<NativePaymentQueryV1> {
            self.refuse()
        }
    }

    fn store() -> NativeGenerationStoreV2 {
        NativeGenerationStoreV2::open(
            Path::new(":memory:"),
            ConfigurationV2 {
                network: [11; 32],
                parameters: [12; 32],
                genesis: [13; 32],
                max_records: 32,
            },
        )
        .unwrap()
    }

    fn compare_parts(context: [u8; 64], events: u64, root: Hash) {
        let actual = recovery_checkpoint_v3::checkpoint_from_parts_v3(context, events, root);
        let original =
            recovery_checkpoint_v3::checkpoint_from_parts_original_v3(context, events, root);
        match (actual, original) {
            (Ok(actual), Ok(original)) => assert_eq!(actual, original),
            (
                Err(NativeBudgetErrorV1::Invalid(actual)),
                Err(NativeBudgetErrorV1::Invalid(original)),
            ) => {
                assert_eq!(actual, "GENERATION_RECOVERY_SEQUENCE");
                assert_eq!(actual, original);
            }
            (actual, original) => {
                panic!("V47 typed digest result differs: {actual:?} / {original:?}")
            }
        }
    }

    #[test]
    fn v47_preallocation_refusal_preserves_every_selected_mutation_owner_and_fence() {
        type Mutation = fn(&mut NativeGenerationStoreV2, &mut UntouchedOwner) -> Result<()>;
        let operations: &[(&str, Mutation)] = &[
            ("prepare", |store, owner| {
                let statement = GenerationStatementV2::try_from_slice(&[0; 569]).unwrap();
                store.prepare(owner, statement).map(|_| ())
            }),
            ("local", |store, _owner| store.cancel([0; 32], [1; 32])),
            #[cfg(feature = "hia-generation-dispatch-native")]
            ("dispatch", |store, owner| {
                store.begin(owner, [0; 32]).map(|_| ())
            }),
            #[cfg(feature = "hia-generation-verify-native")]
            ("verify", |store, owner| {
                store.verify(
                    owner,
                    [0; 32],
                    &GenerationEvidenceV2 {
                        receipt: &[],
                        header: &[],
                        expected_artifacts: &[],
                        owned_execution_evidence: [0; 32],
                    },
                )
            }),
            #[cfg(feature = "hia-generation-payment-native")]
            ("payment", |store, owner| {
                store.record_payment(owner, [0; 32])
            }),
            #[cfg(feature = "hia-generation-settlement-native")]
            ("settlement", |store, owner| {
                store
                    .prepare_settlement(owner, [0; 32], Vec::new())
                    .map(|_| ())
            }),
        ];
        let mut store = store();
        let expected = store.recovery_checkpoint_original_v3().unwrap();
        let committed = GenerationRecoveryCheckpointV3 {
            sequence: 7,
            root: [17; 64],
        };
        store.recovery_expected_v3 = Some(expected);
        store.recovery_committed_v3 = Some(committed);
        let changes = store.connection.total_changes();
        let configuration = store.configuration.clone();
        let journal = store.journal_identity;
        store
            .connection
            .authorizer(Some(|_: AuthContext<'_>| Authorization::Deny))
            .unwrap();
        let mut owner = UntouchedOwner { calls: 0 };
        let _refusal = RefusePreparation::arm();
        for (name, action) in operations {
            match action(&mut store, &mut owner) {
                Err(NativeBudgetErrorV1::Io(error)) => {
                    assert!(
                        error
                            .to_string()
                            .contains("V47 injected preallocation refusal"),
                        "{name}: {error}"
                    );
                }
                result => panic!("{name}: preallocation refusal was not preserved: {result:?}"),
            }
            assert_eq!(
                owner.calls, 0,
                "{name}: owner callback preceded preparation"
            );
            assert_eq!(store.connection.total_changes(), changes, "{name}");
            assert!(store.connection.is_autocommit(), "{name}");
            assert_eq!(store.configuration, configuration, "{name}");
            assert_eq!(store.journal_identity, journal, "{name}");
            assert_eq!(store.recovery_expected_v3, Some(expected), "{name}");
            assert_eq!(store.recovery_committed_v3, Some(committed), "{name}");
        }
    }

    #[test]
    fn v47_prepared_completion_keeps_its_context_when_new_preparation_is_refused() {
        let mut store = store();
        let expected = store.recovery_checkpoint_original_v3().unwrap();
        store.recovery_expected_v3 = Some(expected);
        let prepared = store.prepare_recovery_checkpoint_v3().unwrap().unwrap();
        let _refusal = RefusePreparation::arm();
        assert!(store.prepare_recovery_checkpoint_v3().is_err());
        store.configuration.network = [91; 32];
        store.journal_identity = [92; 32];
        assert_eq!(prepared.complete(0, [0; 32]).unwrap(), expected);
        assert_eq!(store.recovery_expected_v3, Some(expected));
        assert!(store.recovery_committed_v3.is_none());

        store.recovery_expected_v3 = None;
        assert!(store.prepare_recovery_checkpoint_v3().unwrap().is_none());
    }

    #[test]
    fn v47_public_context_matches_original_for_each_typed_input_bit() {
        let mut store = store();
        let mut baseline = [0u8; 132];
        baseline[..100].copy_from_slice(&encode(&store.configuration).unwrap());
        baseline[100..].copy_from_slice(&store.journal_identity);
        let mut inputs = vec![baseline, [0; 132], [255; 132]];
        for bit in 0..132 * 8 {
            let mut changed = baseline;
            changed[bit / 8] ^= 1 << (bit % 8);
            inputs.push(changed);
        }
        for input in inputs {
            // Context hashing accepts a fixed typed value. This does not assert
            // that every max_records value could create a stored configuration.
            store.configuration = borsh::from_slice(&input[..100]).unwrap();
            store.journal_identity.copy_from_slice(&input[100..]);
            assert_eq!(
                store.recovery_context_v3().unwrap(),
                store.recovery_context_original_v3().unwrap()
            );
            assert_eq!(encode(&store.configuration).unwrap(), input[..100]);
            assert_eq!(store.journal_identity, input[100..]);
        }
    }

    #[test]
    fn v47_checkpoint_parts_preserve_all_input_bits_endianness_and_overflow() {
        for pattern in [0, 1, 0xa7, 255] {
            for events in [
                0,
                1,
                255,
                256,
                65535,
                65536,
                u64::from(u32::MAX),
                u64::from(u32::MAX) + 1,
                (1u64 << 63) - 1,
                1u64 << 63,
                u64::MAX - 1,
                u64::MAX,
            ] {
                compare_parts([pattern; 64], events, [pattern; 32]);
            }
        }
        for bit in 0..104 * 8 {
            let mut input = [0u8; 104];
            input[bit / 8] ^= 1 << (bit % 8);
            compare_parts(
                input[..64].try_into().unwrap(),
                u64::from_be_bytes(input[64..72].try_into().unwrap()),
                input[72..].try_into().unwrap(),
            );
        }
    }

    #[test]
    fn v47_pure_digests_preserve_connection_and_both_recovery_fences() {
        let mut store = store();
        let expected = store.recovery_checkpoint_original_v3().unwrap();
        let committed = GenerationRecoveryCheckpointV3 {
            sequence: 7,
            root: [17; 64],
        };
        store.recovery_expected_v3 = Some(expected);
        store.recovery_committed_v3 = Some(committed);
        let changes = store.connection.total_changes();
        let autocommit = store.connection.is_autocommit();
        let configuration = store.configuration.clone();
        let journal = store.journal_identity;
        store
            .connection
            .authorizer(Some(|_: AuthContext<'_>| Authorization::Deny))
            .unwrap();
        let context = store.recovery_context_v3().unwrap();
        compare_parts(context, 0, [0; 32]);
        compare_parts(context, u64::MAX, [255; 32]);
        assert_eq!(store.connection.total_changes(), changes);
        assert_eq!(store.connection.is_autocommit(), autocommit);
        assert_eq!(store.configuration, configuration);
        assert_eq!(store.journal_identity, journal);
        assert_eq!(store.recovery_expected_v3, Some(expected));
        assert_eq!(store.recovery_committed_v3, Some(committed));
        store
            .connection
            .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
            .unwrap();
    }
}
