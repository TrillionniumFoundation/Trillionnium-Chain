//! Actual GS42 against the retained original public method on independent
//! SQLite journals. Owner observations are explicit trusted-boundary fixtures;
//! this differential suite does not claim live verifier or custody acceptance.
use super::*;
use rusqlite::hooks::{AuthAction, AuthContext, Authorization, TransactionOperation};
use std::sync::{
    atomic::{AtomicUsize, Ordering},
    Arc,
};

type EventRow = (u64, Vec<u8>, Vec<u8>);
type JournalImage = (Vec<u8>, Vec<u8>, u64, Vec<u8>, Vec<EventRow>);
const EXACT: &[u8] = b"GS42-EXACT-ORIGINAL-WIRE";

struct SettlementOwner {
    inner: MockOwner,
    case: &'static str,
    calls: Vec<&'static str>,
    seen: Vec<(GenerationStatementV2, Vec<u8>)>,
    pointer: Option<usize>,
    failure_at: u8,
    failure: Option<NativeBudgetErrorV1>,
}
impl SettlementOwner {
    fn failure(&mut self, at: u8) -> Result<()> {
        if self.failure_at == at {
            if let Some(error) = self.failure.take() {
                return Err(error);
            }
        }
        Ok(())
    }
}
impl NativeFundingOwnerV1 for SettlementOwner {
    fn observe_funding(
        &mut self,
        source: NativeFundingSourceV1,
    ) -> Result<NativeFundingObservationV1> {
        self.calls.push("funding");
        self.failure(17)?;
        let mut value = self.inner.observe_funding(source)?;
        match self.case {
            "funding_source" => value.source = NativeFundingSourceV1::Reward(statement().task),
            "funding_task" => value.source = NativeFundingSourceV1::Task([77; 32]),
            _ => {}
        }
        Ok(value)
    }
    fn observe_payment(&mut self, _: &NativePaymentQueryV1) -> Result<NativePaymentObservationV1> {
        panic!("settlement preparation requested a payment observation")
    }
}
impl NativeGenerationOwnerV2 for SettlementOwner {
    fn claim_generation_task(&mut self, _: &GenerationStatementV2, _: Hash) -> Result<()> {
        panic!("settlement preparation requested another task claim")
    }
    fn clock_checkpoint(&mut self) -> Result<ClockCheckpointV2> {
        self.calls.push("clock");
        self.failure(16)?;
        self.inner.clock_checkpoint()
    }
    fn verify_full_generation(
        &mut self,
        _: &GenerationStatementV2,
        _: &ProviderJobV2,
        _: &GenerationEvidenceV2<'_>,
    ) -> Result<IndependentFullVerdictV2> {
        panic!("settlement preparation requested another proof verification")
    }
    fn check_settlement_wire(
        &mut self,
        s: &GenerationStatementV2,
        exact: &[u8],
    ) -> Result<NativePaymentQueryV1> {
        self.calls.push("wire");
        if let Some(pointer) = self.pointer {
            assert_eq!(exact.as_ptr() as usize, pointer);
        }
        self.seen.push((s.clone(), exact.to_vec()));
        self.failure(18)?;
        let mut query = self.inner.check_settlement_wire(s, exact)?;
        match self.case {
            "query_source" => query.source = NativeFundingSourceV1::Quota(s.task),
            "query_task" => query.source = NativeFundingSourceV1::Task([76; 32]),
            "query_subject" => query.subject[0] ^= 1,
            "query_beneficiary" => query.beneficiary[0] ^= 1,
            "query_zero" => query.maximum_gross_units = 0,
            "query_small" => query.maximum_gross_units = 99,
            "query_large" => query.maximum_gross_units = 101,
            "query_zero_operation" => query.operation = [0; 32],
            "query_used_operation" => query.operation = s.provider_operation,
            _ => {}
        }
        if self.case.starts_with("query_before_") {
            query.subject[0] ^= 1;
        }
        Ok(query)
    }
}

fn image(store: &NativeGenerationStoreV2) -> JournalImage {
    let (configuration, journal, sequence, root) = store
        .connection
        .query_row(
            "SELECT configuration,journal,sequence,root FROM native_generation_meta_v2",
            [],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?)),
        )
        .unwrap();
    let mut query = store
        .connection
        .prepare("SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence")
        .unwrap();
    let rows = query
        .query_map([], |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)))
        .unwrap()
        .collect::<rusqlite::Result<Vec<_>>>()
        .unwrap();
    (configuration, journal, sequence, root, rows)
}
fn fixture(path: &Path, stage: usize) -> (NativeGenerationStoreV2, SettlementOwner, Hash) {
    let s = statement();
    let mut store = NativeGenerationStoreV2::open(path, cfg()).unwrap();
    store.journal_identity = [91; 32];
    store
        .connection
        .execute(
            "UPDATE native_generation_meta_v2 SET journal=?1",
            [[91u8; 32].as_slice()],
        )
        .unwrap();
    let mut inner = MockOwner::new(&s);
    let id = store.prepare(&mut inner, s.clone()).unwrap();
    if stage >= 1 {
        assert!(matches!(
            store.begin(&mut inner, id).unwrap(),
            DispatchDecisionV2::New
        ));
        store.bind_job(id, job(&s)).unwrap();
    }
    if stage >= 2 {
        store.verify(&mut inner, id, &evidence()).unwrap();
    }
    inner.receipt(&s);
    if stage >= 3 {
        assert!(matches!(
            store
                .prepare_settlement_original_v2(&mut inner, id, EXACT.to_vec())
                .unwrap(),
            DispatchDecisionV2::New
        ));
    }
    if stage >= 4 {
        inner.paid = true;
        store.record_payment_original_v2(&mut inner, id).unwrap();
    }
    (
        store,
        SettlementOwner {
            inner,
            case: "new",
            calls: vec![],
            seen: vec![],
            pointer: None,
            failure_at: 0,
            failure: None,
        },
        id,
    )
}
fn outcome(result: &Result<DispatchDecisionV2>) -> String {
    match result {
        Ok(DispatchDecisionV2::New) => "New".into(),
        Ok(DispatchDecisionV2::Pending) => "Pending".into(),
        Ok(DispatchDecisionV2::Done) => "Done".into(),
        Err(error) => format!("{error:?}|{error}"),
    }
}
fn wire_for(case: &str) -> Vec<u8> {
    let length = match case {
        "wire1" => Some(1),
        "wire4095" => Some(4095),
        "wire4096" => Some(4096),
        "wire0" => Some(0),
        "wire4097" => Some(4097),
        "wire8192" => Some(8192),
        "replay_changed" => return b"GS42-EXACT-CHANGED-WIRE".to_vec(),
        _ if case.contains("empty") => Some(0),
        _ if case.contains("oversize") => Some(4097),
        _ => None,
    };
    length.map_or_else(
        || EXACT.to_vec(),
        |n| (0..n).map(|i| (i % 251) as u8).collect(),
    )
}
fn configure(
    case: &'static str,
    store: &mut NativeGenerationStoreV2,
    owner: &mut SettlementOwner,
    id: Hash,
) {
    owner.case = case;
    match case {
        "cancelled" => store.cancel(id, [82; 32]).unwrap(),
        "failed" => store
            .fail(
                id,
                FailureV2 {
                    kind: FailureKindV2::Unknown,
                    evidence_digest: [83; 32],
                    consumed: None,
                },
            )
            .unwrap(),
        "stale_fence" => {
            let mut expected = store.recovery_checkpoint_v3().unwrap();
            expected.root[0] ^= 1;
            store.recovery_expected_v3 = Some(expected);
        }
        "clock_domain" => owner.inner.clock.clock_domain[0] ^= 1,
        "clock_early" => owner.inner.clock.now_ns = 99,
        "clock_deadline" => owner.inner.clock.now_ns = 10000,
        "clock_max" => owner.inner.clock.now_ns = u64::MAX,
        "clock_first" => owner.inner.clock.now_ns = 100,
        "clock_last" => owner.inner.clock.now_ns = 9999,
        "funding_missing" => owner.inner.row = None,
        "funding_reserved" => owner.inner.row.as_mut().unwrap()["status"] = json!("reserved"),
        "funding_spent" => owner.inner.row.as_mut().unwrap()["status"] = json!("spent"),
        "funding_output" => owner.inner.row.as_mut().unwrap()["output"] = json!(hex([78; 32])),
        "funding_bad_output" => owner.inner.row.as_mut().unwrap()["output"] = json!("bad"),
        "funding_bad_owner" => owner.inner.row.as_mut().unwrap()["owner"] = json!(3),
        "funding_owner" => owner.inner.row.as_mut().unwrap()["owner"] = json!(hex([79; 32])),
        "funding_provider" => owner.inner.row.as_mut().unwrap()["provider"] = json!(hex([80; 32])),
        "funding_bad_amount" => owner.inner.row.as_mut().unwrap()["remaining"] = json!("100"),
        "funding_zero" => owner.inner.row.as_mut().unwrap()["remaining"] = json!(0),
        "funding_repin" => owner.inner.row.as_mut().unwrap()["remaining"] = json!(99),
        "funding_bad_deadline" => owner.inner.row.as_mut().unwrap()["deadline"] = json!(null),
        "funding_deadline" => owner.inner.row.as_mut().unwrap()["deadline"] = json!(21),
        "chain_deadline" => owner.inner.anchor.height = statement().chain_deadline,
        "context_network" | "query_before_context" => owner.inner.anchor.network[0] ^= 1,
        "context_parameters" => owner.inner.anchor.parameters[0] ^= 1,
        "context_genesis" => owner.inner.anchor.genesis[0] ^= 1,
        "stale_generation" | "query_before_stale" => owner.inner.anchor.generation = 0,
        "stale_block" => {
            owner.inner.anchor.generation = 1;
            owner.inner.anchor.block[0] ^= 8;
        }
        "stale_state" => {
            owner.inner.anchor.generation = 1;
            owner.inner.anchor.state_root[0] ^= 1;
        }
        "stale_height" => {
            owner.inner.anchor.generation = 1;
            owner.inner.anchor.height = 0;
        }
        "newer_generation" => owner.inner.anchor.generation += 1,
        "max_generation" => owner.inner.anchor.generation = u64::MAX,
        _ => {}
    }
    if case.starts_with("context_before_") {
        owner.inner.anchor.network[0] ^= 1;
    }
    if case.starts_with("stale_before_") {
        owner.inner.anchor.generation = 0;
    }
    owner.failure_at = match case {
        "clock_error" | "replay_ignore_owner" => 16,
        "funding_error" => 17,
        "wire_error" => 18,
        _ if case.starts_with("owner_before_") => 18,
        _ => 0,
    };
    if owner.failure_at != 0 {
        owner.failure = Some(NativeBudgetErrorV1::Owner(case.into()));
    }
}

#[test]
fn native_v42_original_results_full_owner_wires_precedence_and_complete_journals_match() {
    let cases = [
        "new",
        "wire1",
        "wire4095",
        "wire4096",
        "wire0",
        "wire4097",
        "wire8192",
        "pending",
        "paid",
        "replay_ignore_owner",
        "replay_changed",
        "replay_empty",
        "replay_oversize",
        "unknown",
        "stale_fence",
        "unverified",
        "unverified_job",
        "cancelled",
        "failed",
        "clock_domain",
        "clock_early",
        "clock_deadline",
        "clock_max",
        "clock_first",
        "clock_last",
        "funding_source",
        "funding_task",
        "funding_missing",
        "funding_reserved",
        "funding_spent",
        "funding_output",
        "funding_bad_output",
        "funding_bad_owner",
        "funding_owner",
        "funding_provider",
        "funding_bad_amount",
        "funding_zero",
        "funding_repin",
        "funding_bad_deadline",
        "funding_deadline",
        "chain_deadline",
        "context_network",
        "context_parameters",
        "context_genesis",
        "stale_generation",
        "stale_block",
        "stale_state",
        "stale_height",
        "newer_generation",
        "max_generation",
        "query_source",
        "query_task",
        "query_subject",
        "query_beneficiary",
        "query_zero",
        "query_small",
        "query_large",
        "query_zero_operation",
        "query_used_operation",
        "clock_error",
        "funding_error",
        "wire_error",
        "query_before_context",
        "query_before_stale",
        "context_before_empty",
        "context_before_oversize",
        "stale_before_empty",
        "stale_before_oversize",
        "query_before_empty",
        "query_before_oversize",
        "owner_before_empty",
        "owner_before_oversize",
    ];
    for case in cases {
        let directory = tempfile::tempdir().unwrap();
        let stage = match case {
            "unverified" => 0,
            "unverified_job" | "failed" => 1,
            "paid" => 4,
            "pending" => 3,
            _ if case.starts_with("replay_") => 3,
            _ => 2,
        };
        let (mut native, mut a, id) = fixture(&directory.path().join("native.sqlite"), stage);
        let (mut original, mut b, _) = fixture(&directory.path().join("original.sqlite"), stage);
        configure(case, &mut native, &mut a, id);
        configure(case, &mut original, &mut b, id);
        let requested = if case == "unknown" { [0; 32] } else { id };
        let nw = wire_for(case);
        let ow = nw.clone();
        a.pointer = Some(nw.as_ptr() as usize);
        b.pointer = Some(ow.as_ptr() as usize);
        let n = native.prepare_settlement(&mut a, requested, nw);
        let o = original.prepare_settlement_original_v2(&mut b, requested, ow);
        assert_eq!(outcome(&n), outcome(&o), "result {case}");
        assert_eq!(a.calls, b.calls, "original owner order {case}");
        assert_eq!(a.seen, b.seen, "full original owner wire {case}");
        assert_eq!(image(&native), image(&original), "complete journal {case}");
        assert_eq!(native.recovery_committed_v3, original.recovery_committed_v3);
        assert!(native.connection.is_autocommit() && original.connection.is_autocommit());
        if matches!(case, "wire0" | "wire4097" | "wire8192") {
            assert!(n.is_err());
            assert_eq!(a.calls, ["clock", "funding", "wire"]);
            assert_eq!(a.seen[0].1, wire_for(case));
        }
        if case == "new" {
            assert_eq!(outcome(&n), "New");
        }
        if case == "pending" {
            assert_eq!(outcome(&n), "Pending");
        }
        if case == "paid" {
            assert_eq!(outcome(&n), "Done");
        }
        if case.starts_with("replay_")
            || matches!(
                case,
                "pending"
                    | "paid"
                    | "unknown"
                    | "stale_fence"
                    | "unverified"
                    | "unverified_job"
                    | "cancelled"
                    | "failed"
            )
        {
            assert!(a.calls.is_empty(), "premature owner call {case}");
        }
    }
}

#[test]
fn native_v42_original_wire_allocation_and_owned_errors_survive_every_owner_boundary() {
    #[derive(Debug)]
    struct Marker(Box<[u8; 17]>);
    impl std::fmt::Display for Marker {
        fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
            f.write_str("GS42_OWNED_IO_ERROR")
        }
    }
    impl std::error::Error for Marker {}
    for at in [16, 17, 18] {
        let directory = tempfile::tempdir().unwrap();
        let (mut store, mut owner, id) = fixture(&directory.path().join("native.sqlite"), 2);
        let before = image(&store);
        owner.failure_at = at;
        for io in [false, true] {
            let exact = wire_for("wire8192");
            owner.pointer = Some(exact.as_ptr() as usize);
            owner.calls.clear();
            owner.seen.clear();
            let address;
            if io {
                let owned = Box::new([42u8; 17]);
                address = owned.as_ptr() as usize;
                owner.failure = Some(NativeBudgetErrorV1::Io(std::io::Error::other(Marker(
                    owned,
                ))));
            } else {
                let owned = String::from("GS42_ORIGINAL_OWNED_ERROR");
                address = owned.as_ptr() as usize;
                owner.failure = Some(NativeBudgetErrorV1::Owner(owned));
            }
            match store.prepare_settlement(&mut owner, id, exact) {
                Err(NativeBudgetErrorV1::Owner(actual)) if !io => {
                    assert_eq!(actual.as_ptr() as usize, address)
                }
                Err(NativeBudgetErrorV1::Io(actual)) if io => {
                    let owned = actual.get_ref().unwrap().downcast_ref::<Marker>().unwrap();
                    assert_eq!(owned.0.as_ptr() as usize, address);
                }
                other => panic!("original error object changed: {}", outcome(&other)),
            }
            assert_eq!(
                owner.calls,
                ["clock", "funding", "wire"][..usize::from(at - 15)]
            );
            if at == 18 {
                assert_eq!(owner.seen[0].1, wire_for("wire8192"));
            }
            assert_eq!(image(&store), before);
            assert!(store.connection.is_autocommit());
        }
    }
}

#[test]
fn native_v42_physical_sql_refusals_preserve_owner_order_and_rollback_before_retry() {
    for point in 0..3 {
        let directory = tempfile::tempdir().unwrap();
        let (mut native, mut a, id) = fixture(&directory.path().join("native.sqlite"), 2);
        let (mut original, mut b, _) = fixture(&directory.path().join("original.sqlite"), 2);
        let before = image(&native);
        for store in [&mut native, &mut original] {
            store.recovery_expected_v3 = Some(store.recovery_checkpoint_v3().unwrap());
            store
                .connection
                .authorizer(Some(move |context: AuthContext<'_>| {
                    let denied = match point {
                        0 => matches!(
                            context.action,
                            AuthAction::Transaction {
                                operation: TransactionOperation::Begin
                            }
                        ),
                        1 => matches!(
                            context.action,
                            AuthAction::Insert {
                                table_name: "native_generation_events_v2"
                            }
                        ),
                        _ => matches!(
                            context.action,
                            AuthAction::Update {
                                table_name: "native_generation_meta_v2",
                                ..
                            }
                        ),
                    };
                    if denied {
                        Authorization::Deny
                    } else {
                        Authorization::Allow
                    }
                }))
                .unwrap();
        }
        let n = native.prepare_settlement(&mut a, id, EXACT.to_vec());
        let o = original.prepare_settlement_original_v2(&mut b, id, EXACT.to_vec());
        assert!(matches!(n, Err(NativeBudgetErrorV1::Store(_))));
        assert_eq!(outcome(&n), outcome(&o));
        assert_eq!(a.calls, b.calls);
        assert_eq!(a.calls.len(), if point == 0 { 0 } else { 3 });
        for store in [&mut native, &mut original] {
            assert!(store.connection.is_autocommit() && store.recovery_committed_v3.is_none());
            store
                .connection
                .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
                .unwrap();
            assert_eq!(image(store), before);
        }
        assert!(matches!(
            native
                .prepare_settlement(&mut a, id, EXACT.to_vec())
                .unwrap(),
            DispatchDecisionV2::New
        ));
        assert!(matches!(
            original
                .prepare_settlement_original_v2(&mut b, id, EXACT.to_vec())
                .unwrap(),
            DispatchDecisionV2::New
        ));
        assert_eq!(image(&native), image(&original));
    }
}

#[test]
fn native_v42_commit_refusal_rolls_back_and_acknowledged_retry_replays_without_owner() {
    let directory = tempfile::tempdir().unwrap();
    let (mut native, mut a, id) = fixture(&directory.path().join("native.sqlite"), 2);
    let (mut original, mut b, _) = fixture(&directory.path().join("original.sqlite"), 2);
    let before = image(&native);
    for store in [&mut native, &mut original] {
        store.recovery_expected_v3 = Some(store.recovery_checkpoint_v3().unwrap());
        store.connection.commit_hook(Some(|| true)).unwrap();
    }
    let n = native.prepare_settlement(&mut a, id, EXACT.to_vec());
    let o = original.prepare_settlement_original_v2(&mut b, id, EXACT.to_vec());
    assert!(matches!(n, Err(NativeBudgetErrorV1::Store(_))));
    assert_eq!(outcome(&n), outcome(&o));
    for store in [&mut native, &mut original] {
        assert_eq!(image(store), before);
        assert!(store.connection.is_autocommit() && store.recovery_committed_v3.is_none());
        store.connection.commit_hook(None::<fn() -> bool>).unwrap();
    }
    assert!(matches!(
        native
            .prepare_settlement(&mut a, id, EXACT.to_vec())
            .unwrap(),
        DispatchDecisionV2::New
    ));
    assert!(matches!(
        original
            .prepare_settlement_original_v2(&mut b, id, EXACT.to_vec())
            .unwrap(),
        DispatchDecisionV2::New
    ));
    assert_eq!(image(&native), image(&original));
    assert_eq!(image(&native).2, before.2 + 1);
    let acknowledged = native.recovery_committed_v3.unwrap();
    assert_eq!(original.recovery_committed_v3, Some(acknowledged));
    for store in [&mut native, &mut original] {
        store.recovery_committed_v3 = None;
    }
    let n = native.prepare_settlement(&mut a, id, EXACT.to_vec());
    let o = original.prepare_settlement_original_v2(&mut b, id, EXACT.to_vec());
    assert!(matches!(
        n,
        Err(NativeBudgetErrorV1::Invalid(
            "GENERATION_RECOVERY_TRANSACTION_HEAD"
        ))
    ));
    assert_eq!(outcome(&n), outcome(&o));
    assert_eq!(a.calls.len(), 6);
    assert!(native.recovery_committed_v3.is_none() && original.recovery_committed_v3.is_none());
    for store in [&mut native, &mut original] {
        store.recovery_expected_v3 = Some(acknowledged);
    }
    assert!(matches!(
        native
            .prepare_settlement(&mut a, id, EXACT.to_vec())
            .unwrap(),
        DispatchDecisionV2::Pending
    ));
    assert!(matches!(
        original
            .prepare_settlement_original_v2(&mut b, id, EXACT.to_vec())
            .unwrap(),
        DispatchDecisionV2::Pending
    ));
    assert_eq!(a.calls.len(), 6);
    assert_eq!(a.calls, b.calls);
    assert_eq!(image(&native), image(&original));
    assert_eq!(native.recovery_committed_v3, Some(acknowledged));
}

#[test]
fn native_v42_postcommit_readback_failure_retains_actual_head_and_cold_pending_intent() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("native.sqlite");
    let (mut native, mut a, id) = fixture(&path, 2);
    let (mut original, mut b, _) = fixture(&directory.path().join("original.sqlite"), 2);
    for store in [&mut native, &mut original] {
        store.recovery_expected_v3 = Some(store.recovery_checkpoint_v3().unwrap());
        let begins = Arc::new(AtomicUsize::new(0));
        store
            .connection
            .authorizer(Some(move |context: AuthContext<'_>| {
                if matches!(
                    context.action,
                    AuthAction::Transaction {
                        operation: TransactionOperation::Begin
                    }
                ) && begins.fetch_add(1, Ordering::SeqCst) == 1
                {
                    Authorization::Deny
                } else {
                    Authorization::Allow
                }
            }))
            .unwrap();
    }
    let exact = wire_for("wire4096");
    let n = native.prepare_settlement(&mut a, id, exact.clone());
    let o = original.prepare_settlement_original_v2(&mut b, id, exact.clone());
    assert!(matches!(n, Err(NativeBudgetErrorV1::Store(_))));
    assert_eq!(outcome(&n), outcome(&o));
    assert_eq!(image(&native), image(&original));
    assert_eq!(native.recovery_committed_v3, original.recovery_committed_v3);
    assert!(native.recovery_committed_v3.is_some());
    assert_ne!(native.recovery_committed_v3, native.recovery_expected_v3);
    assert!(native.connection.is_autocommit());
    let retained = image(&native);
    drop(native);
    let mut cold = NativeGenerationStoreV2::open(&path, cfg()).unwrap();
    a.calls.clear();
    a.failure_at = 16;
    a.failure = Some(NativeBudgetErrorV1::Owner(
        "COLD_REPLAY_MUST_NOT_OBSERVE_OWNER".into(),
    ));
    assert!(matches!(
        cold.prepare_settlement(&mut a, id, exact.clone()).unwrap(),
        DispatchDecisionV2::Pending
    ));
    assert!(a.calls.is_empty());
    assert_eq!(image(&cold), retained);
    assert_eq!(
        cold.readback(id).unwrap().settlement.unwrap().exact_wire,
        exact
    );
}

#[test]
fn native_v42_stale_recovery_fence_refuses_before_any_owner_callback() {
    let directory = tempfile::tempdir().unwrap();
    let (mut native, mut a, id) = fixture(&directory.path().join("native.sqlite"), 2);
    let (mut original, mut b, _) = fixture(&directory.path().join("original.sqlite"), 2);
    let before = image(&native);
    for store in [&mut native, &mut original] {
        let mut expected = store.recovery_checkpoint_v3().unwrap();
        expected.root[0] ^= 1;
        store.recovery_expected_v3 = Some(expected);
    }
    let n = native.prepare_settlement(&mut a, id, EXACT.to_vec());
    let o = original.prepare_settlement_original_v2(&mut b, id, EXACT.to_vec());
    assert!(matches!(
        n,
        Err(NativeBudgetErrorV1::Invalid(
            "GENERATION_RECOVERY_TRANSACTION_HEAD"
        ))
    ));
    assert_eq!(outcome(&n), outcome(&o));
    assert!(a.calls.is_empty() && b.calls.is_empty());
    assert_eq!(image(&native), before);
    assert_eq!(image(&original), before);
    assert!(native.connection.is_autocommit() && original.connection.is_autocommit());
}

#[test]
fn native_v42_maximum_wire_crosses_the_first_record_bank_without_overwriting_journal_heads() {
    fn large(path: &Path) -> (NativeGenerationStoreV2, SettlementOwner, Hash) {
        let mut configuration = cfg();
        configuration.max_records = 200;
        let mut store = NativeGenerationStoreV2::open(path, configuration).unwrap();
        store.journal_identity = [91; 32];
        store
            .connection
            .execute(
                "UPDATE native_generation_meta_v2 SET journal=?1",
                [[91u8; 32].as_slice()],
            )
            .unwrap();
        let mut last = None;
        for number in 0u64..181 {
            let mut s = statement();
            s.task[..8].copy_from_slice(&number.to_le_bytes());
            s.provider_operation[..8].copy_from_slice(&number.to_le_bytes());
            s.request_digest[..8].copy_from_slice(&number.to_le_bytes());
            let mut owner = MockOwner::new(&s);
            let id = store.prepare(&mut owner, s.clone()).unwrap();
            last = Some((s, owner, id));
        }
        let (s, mut inner, id) = last.unwrap();
        assert!(matches!(
            store.begin(&mut inner, id).unwrap(),
            DispatchDecisionV2::New
        ));
        store.bind_job(id, job(&s)).unwrap();
        store.verify(&mut inner, id, &evidence()).unwrap();
        inner.receipt(&s);
        (
            store,
            SettlementOwner {
                inner,
                case: "new",
                calls: vec![],
                seen: vec![],
                pointer: None,
                failure_at: 0,
                failure: None,
            },
            id,
        )
    }
    let directory = tempfile::tempdir().unwrap();
    let (mut native, mut a, id) = large(&directory.path().join("native.sqlite"));
    let (mut original, mut b, _) = large(&directory.path().join("original.sqlite"));
    let before = image(&native);
    let exact = wire_for("wire4096");
    let n = native.prepare_settlement(&mut a, id, exact.clone());
    let o = original.prepare_settlement_original_v2(&mut b, id, exact.clone());
    assert_eq!(outcome(&n), "New");
    assert_eq!(outcome(&n), outcome(&o));
    assert_eq!(a.calls, ["clock", "funding", "wire"]);
    assert_eq!(a.seen, b.seen);
    assert_eq!(image(&native), image(&original));
    assert_eq!(image(&native).2, before.2 + 1);
    let retained = image(&native);
    assert!(matches!(
        native
            .prepare_settlement(&mut a, id, exact.clone())
            .unwrap(),
        DispatchDecisionV2::Pending
    ));
    assert_eq!(a.calls.len(), 3);
    assert_eq!(image(&native), retained);
    assert_eq!(native.readback(id).unwrap(), original.readback(id).unwrap());
    assert_eq!(
        native.readback(id).unwrap().settlement.unwrap().exact_wire,
        exact
    );
}
