//! Real selected-owner computation through original SQLite M12 admission.
//! Current authored numeric fixtures and test-only keys/prices. No Settle.
use super::*;
use crate::pft_consumption_binding_v1::{
    selected_pft_output_rows_v1, PftConsumptionBindingErrorV1 as BindingError,
    PftConsumptionPinsV1, PreparedPftConsumptionReceiptV1, PFT_OUTPUT_ROW_METER_V1,
    PFT_OUTPUT_ROW_RESOURCE_CLASS_V1, PFT_OUTPUT_ROW_UNIT_V1,
};
use trnm_service_settlement::*;

fn h(byte: u8) -> Hash32V1 {
    Hash32V1([byte; 32])
}

struct M12 {
    _temp: tempfile::TempDir,
    config: ConsumptionSettlementStoreConfigV1,
}

impl M12 {
    fn new(versions: &[[u8; 64]], funding: u128, attempt: u32) -> Self {
        let temp = tempfile::tempdir().unwrap();
        let registered = |seed: u8, agent: u8, key: u8| {
            let secret =
                trnm_crypto_primitives::signing_key_from_hex(&hex::encode([seed; 32])).unwrap();
            RegisteredBilateralKeyV1 {
                agent_id: AgentIdV1([agent; 32]),
                key_id: AgentKeyIdV1([key; 32]),
                public_key: hex::decode(trnm_crypto_primitives::public_key_hex(&secret))
                    .unwrap()
                    .try_into()
                    .unwrap(),
                policy_revision: 1,
                key_generation: 1,
            }
        };
        let mut prices = versions
            .iter()
            .map(|version| ConsumptionPriceV1 {
                resource_class: PFT_OUTPUT_ROW_RESOURCE_CLASS_V1,
                resource_id: version.to_vec(),
                meter_id: PFT_OUTPUT_ROW_METER_V1.to_vec(),
                meter_version: 1,
                unit: PFT_OUTPUT_ROW_UNIT_V1,
                unit_price: 3,
            })
            .collect::<Vec<_>>();
        prices.sort();
        let trust = ConsumptionSettlementFreshGenesisTrustBundleV1 {
            schema_version: SCHEMA_VERSION_V1,
            context: ProtocolContextV1 {
                genesis_hash: h(1),
                chain_id: "pft-consumption-local-test".into(),
                protocol_version: 1,
                stack_profile_hash: h(2),
            },
            initial_order_height: 9,
            initial_order_block_id: h(90),
            provider: registered(7, 10, 11),
            consumer: registered(9, 20, 21),
            task_id: TaskIdV1([30; 32]),
            lease_id: LeaseIdV1([31; 32]),
            attempt,
            result_id: ResultIdV1([32; 32]),
            result_revision: 1,
            result_status: RESULT_STATUS_FINAL_VALID_V1,
            escrow_id: EscrowIdV1([33; 32]),
            escrow_version: 1,
            asset_id: h(34),
            escrow_funding: funding,
            provider_account_id: AccountIdV1([40; 32]),
            consumer_account_id: AccountIdV1([41; 32]),
            protocol_account_id: AccountIdV1([42; 32]),
            provider_opening_balance: 100,
            consumer_opening_balance: 200,
            protocol_opening_balance: 300,
            prices,
            accepted_evidence_certificates: vec![AvailabilityCertificateIdV1([50; 32])],
            related_party_policy_hash: h(51),
            settlement_policy: SettlementPolicyV1 {
                schema_version: SCHEMA_VERSION_V1,
                policy_revision: 1,
                minimum_rollup_challenge_blocks: 2,
                maximum_rollups: 1,
                protocol_fee_numerator: 1,
                protocol_fee_denominator: 10,
                fee_schedule_hash: h(52),
            },
        };
        Self {
            config: ConsumptionSettlementStoreConfigV1 {
                path: temp.path().join("m12.sqlite"),
                store_id: h(60),
                trust_bundle: trust,
            },
            _temp: temp,
        }
    }
    fn open(&self) -> ConsumptionSettlementStoreV1 {
        ConsumptionSettlementStoreV1::open(self.config.clone()).unwrap()
    }
    fn execution(&self, height: u64) -> ConsumptionCommittedExecutionContextV1 {
        ConsumptionCommittedExecutionContextV1 {
            schema_version: SCHEMA_VERSION_V1,
            context: self.config.trust_bundle.context.clone(),
            expected_order_height: 9,
            expected_order_block_id: h(90),
            order_height: height,
            order_block_id: if height == 9 { h(90) } else { h(91) },
        }
    }
    fn draft(&self, readout: &r::PftSelectedReadoutV1, height: u64) -> ConsumptionReceiptBodyV1 {
        let trust = &self.config.trust_bundle;
        ConsumptionReceiptBodyV1 {
            schema_version: SCHEMA_VERSION_V1,
            context: trust.context.clone(),
            provider_id: trust.provider.agent_id,
            consumer_id: trust.consumer.agent_id,
            task_id: trust.task_id,
            lease_id: trust.lease_id,
            attempt: trust.attempt,
            result_id: trust.result_id,
            meter_id: PFT_OUTPUT_ROW_METER_V1.to_vec(),
            meter_version: 1,
            sequence: 1,
            period_start_height: height,
            period_end_height: height,
            usage: vec![selected_pft_output_rows_v1(readout)],
            prior_receipt_id: None,
            cumulative_usage: vec![],
            cumulative_usage_root: h(0),
            cumulative_charge: 0,
            evidence_certificate_id: trust.accepted_evidence_certificates[0],
            related_party_policy_hash: trust.related_party_policy_hash,
        }
    }
    fn sign(&self, body: &ConsumptionReceiptBodyV1) -> ConsumptionReceiptV1 {
        let id = consumption_receipt_id_v1(body).unwrap();
        let entry = |registered: &RegisteredBilateralKeyV1, seed: u8, domain: &str| {
            // Exact existing fixed-field Borsh BilateralSignatureStatementV1.
            let mut bytes = SCHEMA_VERSION_V1.to_le_bytes().to_vec();
            bytes.extend(id.0);
            bytes.extend(registered.agent_id.0);
            bytes.extend(registered.key_id.0);
            bytes.push(KEY_ROLE_BILATERAL_RECEIPT_V1);
            bytes.extend(registered.policy_revision.to_le_bytes());
            bytes.extend(registered.key_generation.to_le_bytes());
            bytes.extend(body.period_end_height.to_le_bytes());
            let mut digest = Sha256::new();
            digest.update((domain.len() as u32).to_le_bytes());
            digest.update(domain.as_bytes());
            digest.update(bytes);
            let secret =
                trnm_crypto_primitives::signing_key_from_hex(&hex::encode([seed; 32])).unwrap();
            BilateralSignatureEntryV1 {
                agent_id: registered.agent_id,
                key_id: registered.key_id,
                key_role: KEY_ROLE_BILATERAL_RECEIPT_V1,
                policy_revision: registered.policy_revision,
                key_generation: registered.key_generation,
                authority_height: body.period_end_height,
                signature_scheme: SIGNATURE_SCHEME_ED25519_V1,
                signature: hex::decode(trnm_crypto_primitives::sign_hex(
                    &secret,
                    &digest.finalize(),
                ))
                .unwrap(),
            }
        };
        ConsumptionReceiptV1 {
            body: body.clone(),
            provider_signature: entry(
                &self.config.trust_bundle.provider,
                7,
                "trnm.portable.v2.consumption-receipt-provider-signature.v1",
            ),
            consumer_signature: entry(
                &self.config.trust_bundle.consumer,
                9,
                "trnm.portable.v2.consumption-receipt-consumer-signature.v1",
            ),
        }
    }
}

fn readout(
    f: &mut F,
    packet: &[u8],
    expected: &l::PftNativeExpectationsV1,
) -> r::PftSelectedReadoutV1 {
    let current = f.owner.snapshot().unwrap();
    r::predict_selected_pft(
        use_selected_owner(f, &current, &exec()),
        &candidate(),
        packet,
        expected,
        || true,
    )
    .unwrap()
}
fn prepare(
    f: &mut F,
    m12: &M12,
    store: &ConsumptionSettlementStoreV1,
    height: u64,
    packet: &[u8],
    expected: &l::PftNativeExpectationsV1,
) -> PreparedPftConsumptionReceiptV1 {
    let actual = readout(f, packet, expected);
    let draft = m12.draft(&actual, height);
    PreparedPftConsumptionReceiptV1::prepare(
        actual,
        PftConsumptionPinsV1 {
            version: f.version.commitment(),
            input: &expected.input,
        },
        store,
        &store.fresh_readback().unwrap(),
        &m12.execution(height),
        draft,
    )
    .unwrap()
}
fn distinct_request() -> (Vec<u8>, l::PftNativeExpectationsV1) {
    let mut packet: Value = serde_json::from_slice(&features("first")).unwrap();
    let mut expected = expectation("first");
    expected.input.request_id = [199; 32];
    packet["request_id"] = hex::encode(expected.input.request_id).into();
    let raw = serde_json::to_vec(&packet).unwrap();
    expected.input.feature_packet_sha256 = hash(&raw);
    (raw, expected)
}

#[test]
fn selected_readout_constructs_admits_and_cold_replays_original_m12_receipt_without_payment() {
    let mut f = setup("readout");
    select(&mut f);
    let m12 = M12::new(&[f.version.commitment()], 1000, 1);
    let store = m12.open();
    let before = store.state().unwrap();
    let parent = store.fresh_readback().unwrap();
    let prepared = prepare(
        &mut f,
        &m12,
        &store,
        10,
        &features("first"),
        &expectation("first"),
    );
    check(prepared.readout().prediction(), "first");
    assert_eq!(prepared.body().usage[0].amount, 2);
    assert_eq!(prepared.body().cumulative_charge, 6);
    assert_ne!(prepared.body().usage[0].measurement_commitment, h(0));
    assert_eq!(store.fresh_readback().unwrap(), parent);
    assert_eq!(store.state().unwrap(), before);
    let signed = prepared.sign(|body| Ok(m12.sign(body))).unwrap();
    let outcome = signed.admit(&store).unwrap();
    assert!(!outcome.is_replay());
    assert_eq!(outcome.receipt().operation_kind, 24);
    assert!(outcome.receipt().settlement_id.is_none());
    let state = store.state().unwrap();
    assert_eq!(state.receipts.len(), 1);
    assert_eq!(state.receipts[0].receipt, *signed.receipt());
    assert_eq!(state.accounts, before.accounts);
    assert_eq!(state.escrow, before.escrow);
    assert_eq!(state.result, before.result);
    assert!(state.rollup.is_none() && state.settlement.is_none());
    drop(store);
    let reopened = ConsumptionSettlementStoreV1::open_existing(m12.config.clone()).unwrap();
    assert_eq!(reopened.state().unwrap(), state);
    assert!(signed.admit(&reopened).unwrap().is_replay());
    reopened.confirm_receipt(outcome.receipt()).unwrap();
}

#[test]
fn wrong_version_input_or_usage_refuses_before_any_m12_change() {
    let mut f = setup("readout");
    select(&mut f);
    let m12 = M12::new(&[f.version.commitment()], 1000, 1);
    let store = m12.open();
    let parent = store.fresh_readback().unwrap();
    let expected = expectation("first");
    for case in 0..9 {
        let actual = readout(&mut f, &features("first"), &expected);
        let mut draft = m12.draft(&actual, 10);
        let mut version = f.version.commitment();
        let mut input = expected.input.clone();
        match case {
            0 => version[0] ^= 1,
            1 => input.request_id[0] ^= 1,
            2 => input.feature_packet_sha256[0] ^= 1,
            3 => draft.usage[0].resource_id[0] ^= 1,
            4 => draft.usage[0].amount += 1,
            5 => draft.usage[0].meter_version += 1,
            6 => draft.usage[0].measurement_commitment = h(99),
            7 => draft.usage.push(draft.usage[0].clone()),
            8 => draft.meter_id.push(0),
            _ => unreachable!(),
        }
        assert!(
            PreparedPftConsumptionReceiptV1::prepare(
                actual,
                PftConsumptionPinsV1 {
                    version,
                    input: &input
                },
                &store,
                &parent,
                &m12.execution(10),
                draft,
            )
            .is_err(),
            "case {case}"
        );
        assert_eq!(store.fresh_readback().unwrap(), parent);
    }
    assert!(store.state().unwrap().receipts.is_empty());
}

#[test]
fn original_task_attempt_sequence_evidence_and_budget_refusals_are_preserved() {
    let mut f = setup("readout");
    select(&mut f);
    let m12 = M12::new(&[f.version.commitment()], 1000, 1);
    let store = m12.open();
    let parent = store.fresh_readback().unwrap();
    let expected = expectation("first");
    for case in 0..8 {
        let actual = readout(&mut f, &features("first"), &expected);
        let mut draft = m12.draft(&actual, 10);
        match case {
            0 => draft.task_id.0[0] ^= 1,
            1 => draft.lease_id.0[0] ^= 1,
            2 => draft.attempt += 1,
            3 => draft.result_id.0[0] ^= 1,
            4 => draft.sequence += 1,
            5 => draft.evidence_certificate_id.0[0] ^= 1,
            6 => draft.period_end_height += 1,
            7 => draft.prior_receipt_id = Some(ConsumptionReceiptIdV1([88; 32])),
            _ => unreachable!(),
        }
        assert!(
            PreparedPftConsumptionReceiptV1::prepare(
                actual,
                PftConsumptionPinsV1 {
                    version: f.version.commitment(),
                    input: &expected.input
                },
                &store,
                &parent,
                &m12.execution(10),
                draft,
            )
            .is_err(),
            "case {case}"
        );
        assert_eq!(store.fresh_readback().unwrap(), parent);
    }
    let low = M12::new(&[f.version.commitment()], 1, 1);
    let low_store = low.open();
    let before = low_store.fresh_readback().unwrap();
    let actual = readout(&mut f, &features("first"), &expected);
    let draft = low.draft(&actual, 10);
    assert!(matches!(
        PreparedPftConsumptionReceiptV1::prepare(
            actual,
            PftConsumptionPinsV1 {
                version: f.version.commitment(),
                input: &expected.input
            },
            &low_store,
            &before,
            &low.execution(10),
            draft,
        ),
        Err(BindingError::Settlement(_))
    ));
    assert_eq!(low_store.fresh_readback().unwrap(), before);
}

#[test]
fn signer_cannot_replace_body_and_original_m12_still_verifies_signatures() {
    let mut f = setup("readout");
    select(&mut f);
    let m12 = M12::new(&[f.version.commitment()], 1000, 1);
    let store = m12.open();
    let before = store.fresh_readback().unwrap();
    for case in 0..6 {
        let prepared = prepare(
            &mut f,
            &m12,
            &store,
            10,
            &features("first"),
            &expectation("first"),
        );
        assert!(matches!(
            prepared.sign(|body| {
                let mut changed = body.clone();
                match case {
                    0 => changed.task_id.0[0] ^= 1,
                    1 => changed.attempt += 1,
                    2 => changed.sequence += 1,
                    3 => changed.usage[0].amount += 1,
                    4 => changed.usage[0].measurement_commitment = h(99),
                    5 => changed.cumulative_charge += 1,
                    _ => unreachable!(),
                }
                Ok(m12.sign(&changed))
            }),
            Err(BindingError::SignerBodyChanged)
        ));
        assert_eq!(store.fresh_readback().unwrap(), before);
    }
    let prepared = prepare(
        &mut f,
        &m12,
        &store,
        10,
        &features("first"),
        &expectation("first"),
    );
    let invalid = prepared
        .sign(|body| {
            let mut receipt = m12.sign(body);
            receipt.consumer_signature.signature[0] ^= 1;
            Ok(receipt)
        })
        .unwrap();
    assert!(matches!(
        invalid.admit(&store),
        Err(BindingError::Settlement(_))
    ));
    assert_eq!(store.fresh_readback().unwrap(), before);
}

#[test]
fn same_output_has_distinct_input_and_complete_version_measurements() {
    let mut f = setup("readout");
    select(&mut f);
    let mut other = setup("successor");
    select(&mut other);
    let m12 = M12::new(
        &[f.version.commitment(), other.version.commitment()],
        1000,
        1,
    );
    let store = m12.open();
    let before = store.fresh_readback().unwrap();
    let first = prepare(
        &mut f,
        &m12,
        &store,
        10,
        &features("first"),
        &expectation("first"),
    );
    let (packet, expected) = distinct_request();
    let second = prepare(&mut f, &m12, &store, 10, &packet, &expected);
    let successor = prepare(
        &mut other,
        &m12,
        &store,
        10,
        &features("first"),
        &expectation("first"),
    );
    assert_eq!(
        first.readout().prediction().to_le_bytes(),
        second.readout().prediction().to_le_bytes()
    );
    assert_eq!(
        first.readout().prediction().to_le_bytes(),
        successor.readout().prediction().to_le_bytes()
    );
    let a = first.body().usage[0].measurement_commitment;
    assert_ne!(a, second.body().usage[0].measurement_commitment);
    assert_ne!(a, successor.body().usage[0].measurement_commitment);
    assert_eq!(store.fresh_readback().unwrap(), before);
}

#[test]
fn prepare_to_admit_sequence_and_order_advances_refuse_without_reservation() {
    for height in [9, 10] {
        let mut f = setup("readout");
        select(&mut f);
        let m12 = M12::new(&[f.version.commitment()], 1000, 1);
        let store = m12.open();
        let first = prepare(
            &mut f,
            &m12,
            &store,
            height,
            &features("first"),
            &expectation("first"),
        )
        .sign(|body| Ok(m12.sign(body)))
        .unwrap();
        let (packet, expected) = distinct_request();
        let competing = prepare(&mut f, &m12, &store, height, &packet, &expected)
            .sign(|body| Ok(m12.sign(body)))
            .unwrap();
        competing.admit(&store).unwrap();
        let committed = store.fresh_readback().unwrap();
        assert!(matches!(
            first.admit(&store),
            Err(BindingError::Settlement(_))
        ));
        assert_eq!(store.fresh_readback().unwrap(), committed);
        assert_eq!(
            store.state().unwrap().receipts[0].receipt,
            *competing.receipt()
        );
        assert!(competing.admit(&store).unwrap().is_replay());
    }
}

#[test]
fn signing_runs_after_read_snapshot_release_and_late_order_advance_is_rechecked() {
    let mut f = setup("readout");
    select(&mut f);
    let m12 = M12::new(&[f.version.commitment()], 1000, 1);
    let store = m12.open();
    let prepared = prepare(
        &mut f,
        &m12,
        &store,
        10,
        &features("first"),
        &expectation("first"),
    );
    let signed = prepared
        .sign(|body| {
            // A real writer completes while the signing callback is active.
            store.advance_empty_committed_execution_v1(&m12.execution(10))?;
            Ok(m12.sign(body))
        })
        .unwrap();
    let advanced = store.fresh_readback().unwrap();
    assert!(matches!(
        signed.admit(&store),
        Err(BindingError::Settlement(_))
    ));
    assert_eq!(store.fresh_readback().unwrap(), advanced);
    assert!(store.state().unwrap().receipts.is_empty());
}

#[test]
fn changed_attempt_cannot_reopen_original_owner_or_rebind_prepared_receipt() {
    let mut f = setup("readout");
    select(&mut f);
    let m12 = M12::new(&[f.version.commitment()], 1000, 1);
    let store = m12.open();
    let signed = prepare(
        &mut f,
        &m12,
        &store,
        10,
        &features("first"),
        &expectation("first"),
    )
    .sign(|body| Ok(m12.sign(body)))
    .unwrap();
    let before = store.fresh_readback().unwrap();
    let mut changed = m12.config.clone();
    changed.trust_bundle.attempt = 2;
    assert!(ConsumptionSettlementStoreV1::open_existing(changed).is_err());
    let other = M12::new(&[f.version.commitment()], 1000, 2);
    let other_store = other.open();
    let other_before = other_store.fresh_readback().unwrap();
    // Deliberately equal store-ID labels still cannot bypass M12's task attempt.
    assert!(matches!(
        signed.admit(&other_store),
        Err(BindingError::Settlement(_))
    ));
    assert_eq!(other_store.fresh_readback().unwrap(), other_before);
    assert_eq!(store.fresh_readback().unwrap(), before);
    signed.admit(&store).unwrap();
}

#[test]
fn later_adoption_does_not_relabel_historical_task_version_or_grant_another_use() {
    let mut f = setup("readout");
    let original = select(&mut f);
    let m12 = M12::new(&[f.version.commitment()], 1000, 1);
    let store = m12.open();
    let signed = prepare(
        &mut f,
        &m12,
        &store,
        10,
        &features("first"),
        &expectation("first"),
    )
    .sign(|body| Ok(m12.sign(body)))
    .unwrap();
    let next = version("successor");
    f.owner
        .observe_candidate(
            &next,
            Some(f.version.commitment()),
            CellCandidateEvidenceV1::default(),
        )
        .unwrap();
    f.owner
        .decide(
            [112; 32],
            &original,
            CellAdoptionActionV1::Adopt,
            next.commitment(),
            [172; 64],
        )
        .unwrap();
    assert_eq!(
        f.owner.snapshot().unwrap().selected(),
        Some(next.commitment())
    );
    assert_eq!(
        signed.readout().version_commitment(),
        f.version.commitment()
    );
    signed.admit(&store).unwrap();
    assert_eq!(
        store.state().unwrap().receipts[0].receipt.body.usage[0].resource_id,
        f.version.commitment().to_vec()
    );
    assert!(r::predict_selected_pft(
        use_selected_owner(&mut f, &original, &exec()),
        &candidate(),
        &features("first"),
        &expectation("first"),
        || true
    )
    .is_err());
}

#[test]
fn refused_original_live_execution_cannot_create_a_consumption_receipt() {
    let mut f = setup("readout");
    let current = select(&mut f);
    let m12 = M12::new(&[f.version.commitment()], 1000, 1);
    let store = m12.open();
    let before = store.fresh_readback().unwrap();
    assert!(r::predict_selected_pft(
        use_selected_owner(&mut f, &current, &exec()),
        &candidate(),
        &features("first"),
        &expectation("first"),
        || false
    )
    .is_err());
    assert_eq!(store.fresh_readback().unwrap(), before);
    assert!(store.state().unwrap().receipts.is_empty());
}

#[test]
fn unsigned_builder_refuses_stale_parent_and_preexisting_derived_fields_without_writes() {
    let mut f = setup("readout");
    select(&mut f);
    let m12 = M12::new(&[f.version.commitment()], 1000, 1);
    let store = m12.open();
    let before = store.fresh_readback().unwrap();
    let actual = readout(&mut f, &features("first"), &expectation("first"));
    let mut draft = m12.draft(&actual, 10);
    draft.usage[0].measurement_commitment = h(80);
    let filled = store
        .prepare_receipt_body_v1(&before, &m12.execution(10), &draft)
        .unwrap();
    assert!(store
        .prepare_receipt_body_v1(&before, &m12.execution(10), &filled)
        .is_err());
    assert_eq!(store.fresh_readback().unwrap(), before);
    store
        .advance_empty_committed_execution_v1(&m12.execution(10))
        .unwrap();
    let after = store.fresh_readback().unwrap();
    assert!(store
        .prepare_receipt_body_v1(&before, &m12.execution(10), &draft)
        .is_err());
    assert_eq!(store.fresh_readback().unwrap(), after);
    assert!(store.state().unwrap().receipts.is_empty());
}

#[test]
fn canonical_preimage_is_retained_and_cold_read_back_through_existing_cell_cas() {
    use trnm_data_availability::cell::{CellCacheConfigV4, CellStoreV1};
    let mut f = setup("readout");
    select(&mut f);
    let m12 = M12::new(&[f.version.commitment()], 1000, 1);
    let store = m12.open();
    let prepared = prepare(
        &mut f,
        &m12,
        &store,
        10,
        &features("first"),
        &expectation("first"),
    );
    let raw = prepared.measurement_preimage().to_vec();
    assert!(raw.len() <= crate::pft_consumption_binding_v1::MAX_PFT_CONSUMPTION_PREIMAGE_BYTES_V1);
    assert_eq!(
        Hash32V1(hash(&raw)),
        prepared.body().usage[0].measurement_commitment
    );
    let source = m12._temp.path().join("measurement.bin");
    std::fs::write(&source, &raw).unwrap();
    let config = || CellCacheConfigV4 {
        max_database_bytes: 8 * 1024 * 1024,
        max_logical_bytes: 2 * 1024 * 1024,
        max_chunk_rows: 64,
        max_manifest_rows: 16,
    };
    let cache_path = m12._temp.path().join("evidence-cas.sqlite");
    let cache = CellStoreV1::open(&cache_path, config()).unwrap();
    let mut context = f.version.model().closure().release().context().clone();
    context.family = "pft-consumption-evidence-v1".into();
    let manifest = cache.pack_file(&source, context, 16_384).unwrap();
    let signed = prepared.sign(|body| Ok(m12.sign(body))).unwrap();
    assert_eq!(signed.measurement_preimage(), raw);
    signed.admit(&store).unwrap();
    drop(cache);
    drop(store);
    let cache = CellStoreV1::open(&cache_path, config()).unwrap();
    let recovered = m12._temp.path().join("measurement-readback.bin");
    cache
        .materialize_until(
            &manifest,
            &recovered,
            std::time::Instant::now() + std::time::Duration::from_secs(10),
        )
        .unwrap();
    let bytes = std::fs::read(recovered).unwrap();
    assert_eq!(bytes, raw);
    let m12_cold = ConsumptionSettlementStoreV1::open_existing(m12.config.clone()).unwrap();
    assert_eq!(
        Hash32V1(hash(&bytes)),
        m12_cold.state().unwrap().receipts[0].receipt.body.usage[0].measurement_commitment
    );
    assert!(m12_cold.state().unwrap().settlement.is_none());
}

#[test]
fn content_verifier_rejects_same_output_relabelled_task_attempt_sequence_and_order() {
    use crate::pft_consumption_binding_v1::verify_selected_pft_measurement_v1;
    let mut f = setup("readout");
    select(&mut f);
    let m12 = M12::new(&[f.version.commitment()], 1000, 1);
    let store = m12.open();
    let prepared = prepare(
        &mut f,
        &m12,
        &store,
        10,
        &features("first"),
        &expectation("first"),
    );
    let execution = m12.execution(10);
    verify_selected_pft_measurement_v1(prepared.readout(), h(60), &execution, prepared.body())
        .unwrap();
    for case in 0..6 {
        let mut body = prepared.body().clone();
        let mut order = execution.clone();
        match case {
            0 => body.task_id.0[0] ^= 1,
            1 => body.attempt += 1,
            2 => body.sequence += 1,
            3 => body.lease_id.0[0] ^= 1,
            4 => body.result_id.0[0] ^= 1,
            5 => order.order_block_id = h(92),
            _ => unreachable!(),
        }
        assert!(
            verify_selected_pft_measurement_v1(prepared.readout(), h(60), &order, &body).is_err(),
            "case {case}"
        );
    }
    assert!(store.state().unwrap().receipts.is_empty());
}
