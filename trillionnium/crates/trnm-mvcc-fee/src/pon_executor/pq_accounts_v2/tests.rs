use super::*;
use crate::pon_executor::{self, BlockExecution, ExecutionControl};
#[path = "../../../../trnm-protocol/tests/support/native_pq_accounts_fixture.rs"]
mod fixture;
use fixture::{Key, Witness};

fn setup() -> (Config, State, Hash, Key, Key) {
    let a = Key::public_test_seed(101);
    let b = Key::public_test_seed(102);
    let (cfg, state, genesis) = genesis(
        &[
            GenesisAccount {
                spki: a.spki.clone(),
                balance: 10_000_000,
            },
            GenesisAccount {
                spki: b.spki.clone(),
                balance: 10_000_000,
            },
        ],
        1000,
    )
    .unwrap();
    (cfg, state, genesis, a, b)
}
fn common(cfg: &Config, account: Hash, nonce: u64, generation: u64) -> wire::Common {
    wire::Common {
        context: context(cfg).unwrap(),
        account,
        nonce,
        expires_at: 2000,
        max_fee: 100_000,
        generation,
    }
}
fn ordinary(
    cfg: &Config,
    key: &Key,
    account: Hash,
    nonce: u64,
    generation: u64,
    kind: u8,
    payload: &[u8],
) -> Vec<u8> {
    fixture::signed(
        &common(cfg, account, nonce, generation),
        kind,
        payload,
        &[Witness {
            key,
            role: 1,
            generation,
            carried: false,
        }],
        None,
    )
}
fn rotation(
    cfg: &Config,
    parent: &State,
    account: Hash,
    nonce: u64,
    generation: u64,
    prior: &Key,
    next: &Key,
) -> Vec<u8> {
    fixture::signed(
        &common(cfg, account, nonce, generation),
        wire::ROTATE,
        &[
            (generation + 1).to_be_bytes().as_slice(),
            &authority_digest(parent, account, cfg).unwrap(),
        ]
        .concat(),
        &[
            Witness {
                key: prior,
                role: 3,
                generation,
                carried: false,
            },
            Witness {
                key: next,
                role: 4,
                generation: generation + 1,
                carried: true,
            },
        ],
        None,
    )
}
fn transfer_payload(recipient: Hash, amount: u64) -> Vec<u8> {
    [
        recipient.as_slice(),
        &amount.to_le_bytes(),
        &0_u16.to_be_bytes(),
    ]
    .concat()
}
fn execute(
    parent: &State,
    cfg: &Config,
    height: u64,
    miner: Hash,
    raws: &[Vec<u8>],
    timestamp: Option<u64>,
) -> Result<pon_executor::Output> {
    pon_executor::relation_only(pon_executor::execute_with_control(
        parent,
        BlockExecution {
            timestamp,
            transactions: raws,
            height,
            miner,
            parent_id: [height as u8; 32],
            workers: 1,
        },
        cfg,
        &ExecutionControl::new(&pon_executor::no_cancellation, &()),
    ))
}

#[test]
fn real_pq_positive_funding_registration_state_resolved_transfer_and_zero_credit() {
    let (cfg, state, _, a, _) = setup();
    let new = Key::public_test_seed(103);
    let raw = ordinary(&cfg, &a, a.id, 1, 1, 1, &transfer_payload(new.id, 100_000));
    assert_eq!(raw.len(), 3751);
    let funded = execute(&state, &cfg, 1, new.id, &[raw], Some(1001)).unwrap();
    let name = hex::encode(new.id);
    assert_eq!(
        funded.state[&format!("account:{name}")],
        json!({"balance":100_000,"nonce":0})
    );
    assert!(!funded.state.contains_key(&auth_key(&name)));
    let register = fixture::signed(
        &common(&cfg, new.id, 1, 0),
        wire::REGISTER,
        &1_u64.to_be_bytes(),
        &[Witness {
            key: &new,
            role: 2,
            generation: 1,
            carried: true,
        }],
        None,
    );
    assert_eq!(register.len(), 5691);
    let active = execute(&funded.state, &cfg, 2, new.id, &[register], Some(1002)).unwrap();
    assert_eq!(active.state[&auth_key(&name)], authority(1, new.id, false));
    assert_eq!(active.state[&format!("account:{name}")]["nonce"], 1);
    // Unlike genesis authority, permissionless REGISTER consumed nonce one.
    // Retaining that real authority while restoring the funded nonce is invalid.
    let mut restored_funding_nonce = active.state.clone();
    restored_funding_nonce
        .get_mut(&format!("account:{name}"))
        .unwrap()["nonce"] = json!(0);
    assert_eq!(
        (
            validate_state(&restored_funding_nonce, &cfg),
            execute(&restored_funding_nonce, &cfg, 3, new.id, &[], Some(1003)).is_err()
        ),
        (Err("PQ2_AUTHORITY_NONCE"), true)
    );
    let next = Key::public_test_seed(105);
    let rotate = rotation(&cfg, &active.state, new.id, 2, 1, &new, &next);
    let rotated = execute(&active.state, &cfg, 3, new.id, &[rotate], Some(1003)).unwrap();
    assert_eq!(
        rotated.state[&auth_key(&name)],
        authority(2, next.id, false)
    );
    assert_eq!(rotated.state[&format!("account:{name}")]["nonce"], 2);
    let mut restored_registration_nonce = rotated.state.clone();
    restored_registration_nonce
        .get_mut(&format!("account:{name}"))
        .unwrap()["nonce"] = json!(1);
    assert_eq!(
        (
            validate_state(&restored_registration_nonce, &cfg),
            execute(
                &restored_registration_nonce,
                &cfg,
                4,
                new.id,
                &[],
                Some(1004)
            )
            .is_err()
        ),
        (Err("PQ2_AUTHORITY_NONCE"), true)
    );
    let raw = ordinary(&cfg, &new, new.id, 2, 1, 1, &transfer_payload(a.id, 17));
    let done = execute(&active.state, &cfg, 3, new.id, &[raw], Some(1003)).unwrap();
    assert_eq!(done.metrics.signature_verifications, 1);
    assert_eq!(done.state[&format!("account:{name}")]["nonce"], 2);
    validate_state(&done.state, &cfg).unwrap();
    assert_eq!(
        done.root,
        pon_executor::root_for_config(&done.state, &cfg).unwrap()
    );
    let empty = Key::public_test_seed(104);
    let zero = ordinary(&cfg, &a, a.id, 1, 1, 1, &transfer_payload(empty.id, 0));
    let out = execute(&state, &cfg, 1, empty.id, &[zero], Some(1001)).unwrap();
    assert!(!out
        .state
        .contains_key(&format!("account:{}", hex::encode(empty.id))));
    // Exercise the actual original zero-subsidy reward producer and maturity
    // function directly. This is an M06 boundary control, not a mined block.
    let height = cfg.limit("subsidy_halving_interval").unwrap() * 64;
    let mut zero_reward_state = state.clone();
    let updates =
        super::super::block_reward_updates(&state, height, empty.id, [9; 32], 0, &cfg).unwrap();
    assert!(updates
        .iter()
        .any(|(k, v)| k.starts_with("reward:") && v["amount"] == 0));
    zero_reward_state.extend(updates);
    super::super::mandatory(
        &mut zero_reward_state,
        height + cfg.limit("reward_maturity_blocks").unwrap(),
        &cfg,
        None,
        None,
    )
    .unwrap();
    assert!(!zero_reward_state.contains_key(&format!("account:{}", hex::encode(empty.id))));
}

#[test]
fn dual_rotation_keeps_stable_task_permissions_and_actual_key_reads() {
    let (cfg, state, _, owner, provider) = setup();
    let next = Key::public_test_seed(105);
    // A genesis key starts at generation one without consuming a nonce. Its
    // first real dual-signed rotation must therefore remain valid at nonce one.
    let minimum = execute(
        &state,
        &cfg,
        1,
        owner.id,
        &[rotation(&cfg, &state, owner.id, 1, 1, &owner, &next)],
        Some(1001),
    )
    .unwrap();
    let name = hex::encode(owner.id);
    let account_key = format!("account:{name}");
    assert_eq!(minimum.state[&account_key]["nonce"], 1);
    validate_state(&minimum.state, &cfg).unwrap();
    let mut reverted = minimum.state.clone();
    reverted.get_mut(&account_key).unwrap()["nonce"] = json!(0);
    assert_eq!(
        (
            validate_state(&reverted, &cfg),
            execute(&reverted, &cfg, 2, owner.id, &[], Some(1002)).is_err(),
        ),
        (Err("PQ2_AUTHORITY_NONCE"), true)
    );
    let budget = 50_000_u64;
    let deadline = 20_u64;
    let task = hash(
        b"task-instance-v3",
        &[
            &cfg.network,
            &cfg.parameters,
            &owner.id,
            &1_u64.to_le_bytes(),
            &provider.id,
            &budget.to_le_bytes(),
            &deadline.to_le_bytes(),
        ],
    );
    let payload = [
        task.as_slice(),
        &provider.id,
        &budget.to_le_bytes(),
        &deadline.to_le_bytes(),
    ]
    .concat();
    let reserve = ordinary(&cfg, &owner, owner.id, 1, 1, 2, &payload);
    let reserved = execute(&state, &cfg, 1, owner.id, &[reserve], Some(1001)).unwrap();
    let rotate = rotation(&cfg, &reserved.state, owner.id, 2, 1, &owner, &next);
    let rotated = execute(
        &reserved.state,
        &cfg,
        2,
        owner.id,
        std::slice::from_ref(&rotate),
        Some(1002),
    )
    .unwrap();
    assert_eq!(rotated.metrics.signature_verifications, 2);
    assert_eq!(
        rotated.state[&auth_key(&name)],
        authority(2, next.id, false)
    );
    assert_eq!(
        rotated.state[&status_key(&name, 1)],
        authority(1, owner.id, true)
    );
    let cancelled = ordinary(&cfg, &next, owner.id, 3, 2, 3, &task);
    let prepared = prepare_signature(&rotated.state, &cancelled, 1003, &cfg).unwrap();
    let patch = apply(&rotated.state, &prepared, 3, &cfg, None).unwrap();
    for key in [auth_key(&name), key_key(&name, 2), status_key(&name, 2)] {
        assert!(patch.reads.contains_key(&key));
    }
    let cancelled = execute(&rotated.state, &cfg, 3, owner.id, &[cancelled], Some(1003)).unwrap();
    assert_eq!(
        cancelled.state[&format!("task:{}", hex::encode(task))]["status"],
        "cancelled"
    );
    let old = ordinary(&cfg, &owner, owner.id, 3, 1, 3, &task);
    assert!(execute(&rotated.state, &cfg, 3, owner.id, &[old], Some(1003)).is_err());
    let wrong = ordinary(&cfg, &provider, provider.id, 1, 1, 3, &task);
    assert!(execute(&rotated.state, &cfg, 3, owner.id, &[wrong], Some(1003)).is_err());
    let output = [9; 32];
    let receipt = ordinary(
        &cfg,
        &provider,
        provider.id,
        1,
        1,
        4,
        &[task.as_slice(), &output].concat(),
    );
    let received = execute(&rotated.state, &cfg, 3, owner.id, &[receipt], Some(1003)).unwrap();
    let accept = ordinary(
        &cfg,
        &next,
        owner.id,
        3,
        2,
        5,
        &[task.as_slice(), &output].concat(),
    );
    let settled = execute(&received.state, &cfg, 4, owner.id, &[accept], Some(1004)).unwrap();
    assert_eq!(
        settled.state[&format!("task:{}", hex::encode(task))]["status"],
        "settled"
    );
    // The same-account authority-changing rule is independent of transaction order.
    let extra = ordinary(
        &cfg,
        &owner,
        owner.id,
        3,
        1,
        1,
        &transfer_payload(provider.id, 1),
    );
    for raws in [vec![rotate.clone(), extra.clone()], vec![extra, rotate]] {
        assert_eq!(
            validate_block(&reserved.state, &raws, owner.id, Some(1002), &cfg),
            Err("PQ2_AUTHORITY_BLOCK_MUTEX")
        );
    }
}

// These M06 unit controls deliberately use an UNVERIFIED synthetic Header.
// Its externally selected hash is a trust fixture, not an asserted W1 proof.
// The separate native Node control must export an actually admitted source block.
fn synthetic_legacy_checkpoint(owner: Hash, provider: Hash) -> (Config, CheckpointMaterial, Hash) {
    let cfg = Config::installed().unwrap();
    let state = State::from([
        ("meta:issued".into(), json!(20_010_123)),
        ("model:current".into(), json!(hex::encode([0; 32]))),
        (
            format!("account:{}", hex::encode(owner)),
            json!({"balance":10_000_000,"nonce":7}),
        ),
        (
            format!("account:{}", hex::encode(provider)),
            json!({"balance":10_000_000,"nonce":3}),
        ),
        (
            format!("task:{}", hex::encode([207; 32])),
            json!({"owner":hex::encode(owner),"provider":hex::encode(provider),"remaining":10_000,"deadline":30,"status":"reserved","output":null}),
        ),
        (
            format!("reward:{}", hex::encode([208; 32])),
            json!({"owner":hex::encode(provider),"amount":123,"maturity":17}),
        ),
    ]);
    let material = CheckpointMaterial {
        genesis: [209; 32],
        header: trnm_protocol::pon_wire::Header {
            network: cfg.network,
            parameters: cfg.parameters,
            parent: [210; 32],
            height: 10,
            timestamp: 1200,
            target: [255; 32],
            miner: owner,
            transactions: [0; 32],
            state: pon_executor::root_for_config(&state, &cfg).unwrap(),
            receipts: [0; 32],
            work_task: [211; 32],
            nonce: 0,
        },
        trace: [212; 32],
        state,
    };
    let checkpoint = material.header.block_id(material.trace);
    (cfg, material, checkpoint)
}
fn synthetic_registry(
    cfg: &Config,
    material: &CheckpointMaterial,
    rows: &[(Hash, &Key)],
) -> TrustedPqPrecommitments {
    TrustedPqPrecommitments::pin(
        cfg.network,
        material.genesis,
        &rows
            .iter()
            .map(|(account, key)| PrecommittedAccount {
                source_account: *account,
                spki: key.spki.clone(),
                generation: 9,
            })
            .collect::<Vec<_>>(),
    )
    .unwrap()
}
fn synthetic_repin(
    registry: TrustedPqPrecommitments,
    cfg: &Config,
    mut material: CheckpointMaterial,
) -> Result<TrustedMigrationAnchor> {
    material.header.state = pon_executor::root_for_config(&material.state, cfg)?;
    let checkpoint = material.header.block_id(material.trace);
    registry.pin_checkpoint(checkpoint, material, cfg)
}
fn claim(cfg: &Config, stable: Hash, nonce: u64, prior: &Key, next: &Key) -> Vec<u8> {
    fixture::signed(
        &common(cfg, stable, nonce, 0),
        wire::CLAIM,
        &migration_claim_payload(cfg, stable).unwrap(),
        &[
            Witness {
                key: prior,
                role: 5,
                generation: 9,
                carried: false,
            },
            Witness {
                key: next,
                role: 6,
                generation: 1,
                carried: true,
            },
        ],
        None,
    )
}

#[test]
fn anchored_migration_conserves_all_accounts_tasks_rewards_and_claims_once() {
    let owner = [201; 32];
    let provider = [202; 32];
    let prior_owner = Key::public_test_seed(101);
    let prior_provider = Key::public_test_seed(102);
    let new_owner = Key::public_test_seed(103);
    let (source_cfg, source, checkpoint) = synthetic_legacy_checkpoint(owner, provider);
    let registry = synthetic_registry(
        &source_cfg,
        &source,
        &[(owner, &prior_owner), (provider, &prior_provider)],
    );
    let anchor = registry
        .pin_checkpoint(checkpoint, source.clone(), &source_cfg)
        .unwrap();
    let (cfg, state, _) = genesis_with_trusted_migration(&[], 1500, anchor).unwrap();
    assert_eq!(state["meta:issued"], source.state["meta:issued"]);
    assert_eq!(super::super::funds(&state).unwrap(), 20_010_123);
    for (key, value) in source
        .state
        .iter()
        .filter(|(key, _)| key.starts_with("account:"))
    {
        assert_eq!(state[key], *value);
    }
    let task = format!("task:{}", hex::encode([207; 32]));
    let reward = format!("reward:{}", hex::encode([208; 32]));
    assert_eq!(state[&task]["remaining"], 10_000);
    assert_eq!(state[&task]["deadline"], 20);
    assert_eq!(state[&reward]["amount"], 123);
    assert_eq!(state[&reward]["maturity"], 7);
    assert_eq!(
        crate::continuity_v1::capacity(&state, 0, &cfg)
            .unwrap()
            .reward_queue_reserve,
        19
    );
    let mut missing_reward = state.clone();
    missing_reward.remove(&reward);
    assert!(crate::continuity_v1::check_state(&missing_reward, 0, &cfg).is_err());
    let unauthorized = ordinary(&cfg, &prior_owner, owner, 8, 1, 3, &[207; 32]);
    assert!(execute(&state, &cfg, 1, new_owner.id, &[unauthorized], Some(1501)).is_err());
    let raw = claim(&cfg, owner, 8, &prior_owner, &new_owner);
    assert_eq!(raw.len(), 9432);
    let out = execute(
        &state,
        &cfg,
        1,
        new_owner.id,
        std::slice::from_ref(&raw),
        Some(1501),
    )
    .unwrap();
    let name = hex::encode(owner);
    assert_eq!(out.metrics.signature_verifications, 2);
    assert_eq!(out.state[&format!("account:{name}")]["nonce"], 8);
    assert_eq!(
        out.state[&auth_key(&name)],
        authority(1, new_owner.id, false)
    );
    assert_eq!(out.state[&format!("pq-import-v2:{name}")]["claimed"], true);
    // A completed CLAIM necessarily consumed source_nonce + 1. A retained
    // authority paired with a pre-CLAIM nonce is an inconsistent imported State,
    // even when all immutable anchor and key records are still unchanged.
    for reverted_nonce in [0, 6, 7] {
        let mut reverted = out.state.clone();
        reverted.get_mut(&format!("account:{name}")).unwrap()["nonce"] = json!(reverted_nonce);
        assert_eq!(
            validate_state(&reverted, &cfg),
            Err("PQ2_IMPORT_CLAIM_NONCE"),
            "claimed account retained pre-CLAIM nonce {reverted_nonce}"
        );
        assert!(execute(&reverted, &cfg, 2, new_owner.id, &[], Some(1502)).is_err());
    }
    // CLAIM consumes source_nonce + 1, and every later real dual-signed key
    // rotation consumes one more nonce. Retaining later key generations while
    // rewinding only the account nonce must fail the complete State grammar.
    let next_owner = Key::public_test_seed(104);
    let last_owner = Key::public_test_seed(105);
    let keys = [&new_owner, &next_owner, &last_owner];
    let mut rotated_state = out.state.clone();
    for (index, pair) in keys.windows(2).enumerate() {
        let generation = index as u64 + 1;
        let nonce = 8 + generation;
        let height = generation + 1;
        let raw = rotation(
            &cfg,
            &rotated_state,
            owner,
            nonce,
            generation,
            pair[0],
            pair[1],
        );
        let rotated = execute(
            &rotated_state,
            &cfg,
            height,
            pair[1].id,
            &[raw],
            Some(1500 + height),
        )
        .unwrap();
        assert_eq!(rotated.metrics.signature_verifications, 2);
        assert_eq!(rotated.state[&format!("account:{name}")]["nonce"], nonce);
        validate_state(&rotated.state, &cfg).unwrap();
        for reverted_nonce in 8..nonce {
            let mut reverted = rotated.state.clone();
            reverted.get_mut(&format!("account:{name}")).unwrap()["nonce"] = json!(reverted_nonce);
            assert_eq!(
                (
                    validate_state(&reverted, &cfg),
                    execute(
                        &reverted,
                        &cfg,
                        height + 1,
                        pair[1].id,
                        &[],
                        Some(1501 + height),
                    )
                    .is_err(),
                ),
                (Err("PQ2_AUTHORITY_NONCE"), true),
                "generation {} retained nonce {reverted_nonce}",
                generation + 1
            );
        }
        rotated_state = rotated.state;
    }
    let after_rotation = ordinary(&cfg, &last_owner, owner, 11, 3, 3, &[207; 32]);
    let rotated_cancelled = execute(
        &rotated_state,
        &cfg,
        4,
        last_owner.id,
        &[after_rotation],
        Some(1504),
    )
    .unwrap();
    assert_eq!(rotated_cancelled.state[&task]["status"], "cancelled");
    // A coherent earlier branch remains valid with its own generation and
    // nonce; this check must not introduce local history into consensus State.
    validate_state(&out.state, &cfg).unwrap();
    assert!(execute(&out.state, &cfg, 2, new_owner.id, &[raw], Some(1502)).is_err());
    let cancel = ordinary(&cfg, &new_owner, owner, 9, 1, 3, &[207; 32]);
    let cancelled = execute(&out.state, &cfg, 2, new_owner.id, &[cancel], Some(1502)).unwrap();
    assert_eq!(cancelled.state[&task]["status"], "cancelled");
    assert_eq!(cancelled.state[&task]["remaining"], 0);
    assert_eq!(
        super::super::funds(&cancelled.state).unwrap(),
        super::super::num(&cancelled.state["meta:issued"]).unwrap()
    );
    validate_state(&cancelled.state, &cfg).unwrap();
    let mut mature = cancelled.state;
    for height in 3..=7 {
        mature = execute(
            &mature,
            &cfg,
            height,
            new_owner.id,
            &[],
            Some(1500 + height),
        )
        .unwrap()
        .state;
    }
    assert!(!mature.contains_key(&reward));
    assert_eq!(
        mature[&format!("account:{}", hex::encode(provider))]["balance"],
        10_000_123
    );
    assert_eq!(
        mature[&format!("account:{}", hex::encode(provider))]["nonce"],
        3
    );
    assert_eq!(
        mature[&format!("pq-import-v2:{}", hex::encode(provider))]["claimed"],
        false
    );
    assert_eq!(
        crate::continuity_v1::capacity(&mature, 7, &cfg)
            .unwrap()
            .reward_queue_reserve,
        13
    );
    // Claim's old independent PQ precommitment is not the legacy Ed key. Both
    // prior proof and new possession are cryptographic. A wrong prior signer
    // or corrupted new possession fails; an owner may legitimately select a
    // different new key when BOTH proofs authenticate that same complete core.
    let forged = claim(&cfg, owner, 8, &prior_provider, &new_owner);
    assert!(execute(&state, &cfg, 1, new_owner.id, &[forged], Some(1501)).is_err());
    let mut bad = claim(&cfg, owner, 8, &prior_owner, &new_owner);
    *bad.last_mut().unwrap() ^= 1;
    assert!(execute(&state, &cfg, 1, new_owner.id, &[bad], Some(1501)).is_err());
    let (fresh, _, _, _, _) = setup();
    assert!(migration_claim_payload(&fresh, owner).is_err());
}

#[test]
fn migration_refuses_unprojected_nonmonetary_source_state() {
    let owner = [201; 32];
    let provider = [202; 32];
    let a = Key::public_test_seed(101);
    let b = Key::public_test_seed(102);
    let (cfg, material, _) = synthetic_legacy_checkpoint(owner, provider);
    let registry = synthetic_registry(&cfg, &material, &[(owner, &a), (provider, &b)]);
    // These are deliberately opaque source-reader fixtures, not claims that
    // a particular application/retirement transition has already occurred.
    // A root and a balanced monetary projection cannot authorize discarding
    // records whose original owner and preservation rule are unknown.
    for key in [
        "debt:legacy",
        "revoked:legacy",
        "retired:legacy",
        "execution:pending",
        "contribution:retained",
        "evaluation-archive:retained",
        "meta:issued:legacy",
        crate::continuity_v1::MAINTENANCE_KEY,
    ] {
        let mut source = material.clone();
        source
            .state
            .insert(key.into(), json!("unresolved-source-owner"));
        assert_eq!(
            synthetic_repin(registry.clone(), &cfg, source).err(),
            Some("PQ2_UNSUPPORTED_SOURCE_STATE"),
            "unprojected source record {key} was silently omitted"
        );
    }
}

#[test]
fn migration_refuses_zero_value_quota_and_release_records() {
    let owner = [201; 32];
    let provider = [202; 32];
    let a = Key::public_test_seed(101);
    let b = Key::public_test_seed(102);
    let (cfg, material, _) = synthetic_legacy_checkpoint(owner, provider);
    let registry = synthetic_registry(&cfg, &material, &[(owner, &a), (provider, &b)]);
    for prefix in ["quota:", "release:"] {
        let mut source = material.clone();
        source.state.insert(
            format!("{prefix}{}", hex::encode([213; 32])),
            json!({"owner":hex::encode(owner),"remaining":0,"deadline":30,"status":"open"}),
        );
        assert_eq!(
            synthetic_repin(registry.clone(), &cfg, source).err(),
            Some("PQ2_UNSUPPORTED_SOURCE_STATE"),
            "zero remaining value erased {prefix} lifecycle state"
        );
    }
}

#[test]
fn migration_requires_the_explicit_empty_current_model_sentinel() {
    let owner = [201; 32];
    let provider = [202; 32];
    let a = Key::public_test_seed(101);
    let b = Key::public_test_seed(102);
    let (cfg, material, _) = synthetic_legacy_checkpoint(owner, provider);
    let registry = synthetic_registry(&cfg, &material, &[(owner, &a), (provider, &b)]);
    for current in [Some(json!(hex::encode([214; 32]))), Some(Value::Null), None] {
        let mut source = material.clone();
        if let Some(value) = current {
            source.state.insert("model:current".into(), value);
        } else {
            source.state.remove("model:current");
        }
        assert_eq!(
            synthetic_repin(registry.clone(), &cfg, source).err(),
            Some("PQ2_UNSUPPORTED_SOURCE_STATE"),
            "source current-model state was reset to an empty destination"
        );
    }
    assert!(synthetic_repin(registry, &cfg, material).is_ok());
}

#[test]
fn migration_refuses_omissions_ambiguous_ids_untranslated_liabilities_and_unbound_roots() {
    let owner = [201; 32];
    let provider = [202; 32];
    let a = Key::public_test_seed(101);
    let b = Key::public_test_seed(102);
    let (cfg, material, checkpoint) = synthetic_legacy_checkpoint(owner, provider);
    let registry = synthetic_registry(&cfg, &material, &[(owner, &a), (provider, &b)]);
    let missing = synthetic_registry(&cfg, &material, &[(owner, &a)]);
    assert!(missing
        .pin_checkpoint(checkpoint, material.clone(), &cfg)
        .is_err());
    let extra = synthetic_registry(
        &cfg,
        &material,
        &[(owner, &a), (provider, &b), ([203; 32], &a)],
    );
    assert!(extra
        .pin_checkpoint(checkpoint, material.clone(), &cfg)
        .is_err());
    let mut wrong_root = material.clone();
    wrong_root.header.state[0] ^= 1;
    assert!(registry
        .clone()
        .pin_checkpoint(checkpoint, wrong_root, &cfg)
        .is_err());
    let mut incomplete = material.clone();
    incomplete
        .state
        .remove(&format!("reward:{}", hex::encode([208; 32])));
    assert!(synthetic_repin(registry.clone(), &cfg, incomplete).is_err());
    for height in [0, u64::MAX] {
        let mut bad = material.clone();
        bad.header.height = height;
        assert!(synthetic_repin(registry.clone(), &cfg, bad).is_err());
    }
    let mut nonce = material.clone();
    nonce
        .state
        .get_mut(&format!("account:{}", hex::encode(owner)))
        .unwrap()["nonce"] = json!(u64::MAX);
    assert!(synthetic_repin(registry.clone(), &cfg, nonce).is_err());
    // A source nonce of MAX - 1 still permits its one final CLAIM. A retained
    // second generation would require an unrepresentable additional nonce.
    let mut last_nonce = material.clone();
    let name = hex::encode(owner);
    last_nonce
        .state
        .get_mut(&format!("account:{name}"))
        .unwrap()["nonce"] = json!(u64::MAX - 1);
    let final_anchor = synthetic_repin(registry.clone(), &cfg, last_nonce).unwrap();
    let (final_cfg, final_state, _) =
        genesis_with_trusted_migration(&[], 1500, final_anchor).unwrap();
    let final_key = Key::public_test_seed(103);
    let last_claim = claim(&final_cfg, owner, u64::MAX, &a, &final_key);
    let last = execute(
        &final_state,
        &final_cfg,
        1,
        final_key.id,
        &[last_claim],
        Some(1501),
    )
    .unwrap();
    assert_eq!(last.state[&format!("account:{name}")]["nonce"], u64::MAX);
    validate_state(&last.state, &final_cfg).unwrap();
    let mut impossible = last.state;
    impossible.insert(status_key(&name, 1), authority(1, final_key.id, true));
    install_key(&mut impossible, &name, 2, b.id, &b.spki);
    assert_eq!(
        (
            validate_state(&impossible, &final_cfg),
            execute(&impossible, &final_cfg, 2, final_key.id, &[], Some(1502)).is_err(),
        ),
        (Err("PQ2_AUTHORITY_NONCE"), true)
    );
    for (key, field, value) in [
        (
            format!("task:{}", hex::encode([207; 32])),
            "deadline",
            10_u64,
        ),
        (
            format!("reward:{}", hex::encode([208; 32])),
            "maturity",
            10_u64,
        ),
        (
            format!("reward:{}", hex::encode([208; 32])),
            "maturity",
            31_u64,
        ),
    ] {
        let mut bad = material.clone();
        bad.state.get_mut(&key).unwrap()[field] = json!(value);
        assert!(synthetic_repin(registry.clone(), &cfg, bad).is_err());
    }
    let mut liability = material.clone();
    liability
        .state
        .insert("quota:unsupported".into(), json!({"remaining":1}));
    liability
        .state
        .insert("meta:issued".into(), json!(20_010_124));
    assert!(synthetic_repin(registry.clone(), &cfg, liability).is_err());
    // A colliding destination seed account is rejected instead of replacing or
    // double-crediting a source balance. Here account ID is deliberately a PQ ID.
    let (collision_cfg, collision, collision_id) = synthetic_legacy_checkpoint(a.id, provider);
    let collision_registry =
        synthetic_registry(&collision_cfg, &collision, &[(a.id, &a), (provider, &b)]);
    let anchor = collision_registry
        .pin_checkpoint(collision_id, collision, &collision_cfg)
        .unwrap();
    assert!(genesis_with_trusted_migration(
        &[GenesisAccount {
            spki: a.spki.clone(),
            balance: 1
        }],
        1500,
        anchor
    )
    .is_err());
    // Exact boundary translation uses subtraction, with no overflow or fresh
    // grace period: source MAX-1 -> destination 0, obligations MAX -> 1.
    let mut edge = material.clone();
    edge.header.height = u64::MAX - 1;
    edge.state
        .get_mut(&format!("task:{}", hex::encode([207; 32])))
        .unwrap()["deadline"] = json!(u64::MAX);
    edge.state
        .get_mut(&format!("reward:{}", hex::encode([208; 32])))
        .unwrap()["maturity"] = json!(u64::MAX);
    let anchor = synthetic_repin(registry, &cfg, edge).unwrap();
    let (_, state, _) = genesis_with_trusted_migration(&[], 1500, anchor).unwrap();
    assert_eq!(
        state[&format!("task:{}", hex::encode([207; 32]))]["deadline"],
        1
    );
    assert_eq!(
        state[&format!("reward:{}", hex::encode([208; 32]))]["maturity"],
        1
    );
}

// Thread-local observation counts completed attempts to hash the real complete
// configuration. It is test-only and cannot become a runtime validation cache.
std::thread_local! {
    static CONFIG_DIGEST_CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}
pub(super) fn record_config_digest() {
    CONFIG_DIGEST_CALLS.with(|calls| calls.set(calls.get() + 1));
}
fn config_digest_work<T>(call: impl FnOnce() -> T) -> (T, usize) {
    let before = CONFIG_DIGEST_CALLS.with(std::cell::Cell::get);
    let result = call();
    let after = CONFIG_DIGEST_CALLS.with(std::cell::Cell::get);
    (result, after - before)
}

fn config_batch(cfg: &Config, a: &Key, b: &Key) -> Vec<Vec<u8>> {
    (0..16)
        .map(|index| {
            let (key, recipient) = if index % 2 == 0 { (a, b.id) } else { (b, a.id) };
            ordinary(
                cfg,
                key,
                key.id,
                index / 2 + 1,
                1,
                1,
                &transfer_payload(recipient, 1),
            )
        })
        .collect()
}

#[test]
fn config_check_batch_reuses_one_complete_check_and_keeps_real_signature_debits() {
    let (cfg, state, _, a, b) = setup();
    let raws = config_batch(&cfg, &a, &b);
    for count in [0, 1, 8, 16] {
        let (result, work) =
            config_digest_work(|| validate_block(&state, &raws[..count], a.id, Some(1001), &cfg));
        result.unwrap();
        assert_eq!(
            work, 1,
            "complete config work must not grow with batch size"
        );
    }
    let attempts = std::sync::atomic::AtomicUsize::new(0);
    let (prepared, work) =
        config_digest_work(|| prepare_signature_metered(&state, &raws[0], 1001, &cfg, &attempts));
    let prepared = prepared.unwrap();
    // The existing charge owner retains its own complete configuration check.
    // No signature is aggregated, skipped or credited by this amortization.
    assert_eq!(work, 2);
    assert_eq!(prepared.signature_count(), 1);
    assert_eq!(attempts.load(std::sync::atomic::Ordering::Relaxed), 1);
    let (patch, work) = config_digest_work(|| apply(&state, &prepared, 1, &cfg, None));
    let patch = patch.unwrap();
    assert_eq!(work, 1);
    assert_eq!(
        patch.writes[&format!("account:{}", hex::encode(a.id))]["nonce"],
        1
    );
    assert_eq!(
        config_digest_work(|| validate_current_authority(&state, &raws[0], &cfg)),
        (Ok(()), 1)
    );
    let next = Key::public_test_seed(105);
    let dual = rotation(&cfg, &state, a.id, 1, 1, &a, &next);
    let (prepared, work) =
        config_digest_work(|| prepare_signature_metered(&state, &dual, 1001, &cfg, &attempts));
    assert_eq!(prepared.unwrap().signature_count(), 2);
    assert_eq!(
        work, 3,
        "both real signature attempts retain their budget checks"
    );
    assert_eq!(attempts.load(std::sync::atomic::Ordering::Relaxed), 3);
}

#[test]
fn config_check_never_survives_a_changed_config_or_current_authority() {
    let (cfg, state, _, a, b) = setup();
    let raw = ordinary(&cfg, &a, a.id, 1, 1, 1, &transfer_payload(b.id, 1));
    let prepared = prepare_signature(&state, &raw, 1001, &cfg).unwrap();
    let mut cases = Vec::new();
    let mut changed = cfg.clone();
    changed.params["max_transactions"] =
        json!(cfg.params["max_transactions"].as_u64().unwrap() + 1);
    cases.push(changed);
    let mut changed = cfg.clone();
    changed.fees[1] += 1;
    cases.push(changed);
    let mut changed = cfg.clone();
    changed.model_registry = json!({"changed": true});
    cases.push(changed);
    let mut changed = cfg.clone();
    changed.family[0] ^= 1;
    cases.push(changed);
    let mut changed = cfg.clone();
    changed.plan[0] ^= 1;
    cases.push(changed);
    let mut changed = cfg.clone();
    changed.evaluators.insert("changed".into());
    cases.push(changed);
    let mut changed = cfg.clone();
    changed.network[0] ^= 1;
    cases.push(changed);
    let mut changed = cfg.clone();
    changed.parameters[0] ^= 1;
    cases.push(changed);
    for changed in cases {
        let attempts = std::sync::atomic::AtomicUsize::new(0);
        assert_eq!(
            validate_block(
                &state,
                std::slice::from_ref(&raw),
                a.id,
                Some(1001),
                &changed
            ),
            Err("PQ2_CONFIG_CHANGED")
        );
        assert_eq!(
            prepare_signature_metered(&state, &raw, 1001, &changed, &attempts).err(),
            Some("PQ2_CONFIG_CHANGED")
        );
        assert_eq!(attempts.load(std::sync::atomic::Ordering::Relaxed), 0);
        assert_eq!(
            validate_current_authority(&state, &raw, &changed),
            Err("PQ2_CONFIG_CHANGED")
        );
        assert_eq!(
            apply(&state, &prepared, 1, &changed, None).err(),
            Some("PQ2_CONFIG_CHANGED")
        );
        validate_block(&state, std::slice::from_ref(&raw), a.id, Some(1001), &cfg).unwrap();
    }
    let next = Key::public_test_seed(105);
    let rotated = execute(
        &state,
        &cfg,
        1,
        a.id,
        &[rotation(&cfg, &state, a.id, 1, 1, &a, &next)],
        Some(1001),
    )
    .unwrap();
    assert_eq!(
        apply(&rotated.state, &prepared, 2, &cfg, None).err(),
        Some("PQ2_STALE_AUTHORITY")
    );
    assert_eq!(
        validate_current_authority(&rotated.state, &raw, &cfg),
        Err("PQ2_STALE_AUTHORITY")
    );
    let mut bad_signature = raw.clone();
    *bad_signature.last_mut().unwrap() ^= 1;
    let attempts = std::sync::atomic::AtomicUsize::new(0);
    for expected in [1, 2] {
        assert_eq!(
            prepare_signature_metered(&state, &bad_signature, 1001, &cfg, &attempts).err(),
            Some("PQ2_SIGNATURE")
        );
        assert_eq!(
            attempts.load(std::sync::atomic::Ordering::Relaxed),
            expected
        );
    }
}

#[test]
fn config_check_keeps_late_input_errors_and_complete_parent_validation_order() {
    let (cfg, state, _, a, b) = setup();
    let valid = config_batch(&cfg, &a, &b);
    let mut malformed = valid.clone();
    malformed.last_mut().unwrap()[0] ^= 1;
    let mut orphaned = state.clone();
    orphaned.insert(
        auth_key(&hex::encode([77; 32])),
        authority(1, [77; 32], false),
    );
    let preserved = orphaned.clone();
    assert_eq!(
        validate_block(&orphaned, &malformed, a.id, Some(1001), &cfg),
        Err("PQ2_ENCODING")
    );
    assert_eq!(
        validate_block(&orphaned, &valid, a.id, Some(1001), &cfg),
        Err("PQ2_ORPHAN_AUTHORITY")
    );
    assert_eq!(
        validate_block(&orphaned, &malformed, a.id, None, &cfg),
        Err("PQ2_BLOCK_CONTEXT")
    );
    assert_eq!(
        validate_current_authority(&orphaned, malformed.last().unwrap(), &cfg),
        Err("PQ2_ORPHAN_AUTHORITY")
    );
    assert_eq!(orphaned, preserved);
    let next = Key::public_test_seed(105);
    let dual = rotation(&cfg, &state, a.id, 1, 1, &a, &next);
    for raws in [
        vec![dual.clone(), valid[0].clone()],
        vec![valid[0].clone(), dual],
    ] {
        assert_eq!(
            validate_block(&state, &raws, a.id, Some(1001), &cfg),
            Err("PQ2_AUTHORITY_BLOCK_MUTEX")
        );
    }
}

#[test]
fn config_check_parallel_pq_execution_keeps_roots_receipts_and_joins_cancellation() {
    use crate::pon_executor::{ExecutionError, ExecutionProgress};
    use std::sync::atomic::{AtomicUsize, Ordering};

    let (cfg, state, _, a, b) = setup();
    let raws = config_batch(&cfg, &a, &b);
    let preserved = state.clone();
    let serial = execute(&state, &cfg, 1, a.id, &raws, Some(1001)).unwrap();
    let request = |workers| BlockExecution {
        timestamp: Some(1001),
        transactions: &raws,
        height: 1,
        miner: a.id,
        parent_id: [1; 32],
        workers,
    };
    for workers in [1, 2, 4, 8] {
        let output = pon_executor::relation_only(pon_executor::execute_with_control(
            &state,
            request(workers),
            &cfg,
            &ExecutionControl::new(&pon_executor::no_cancellation, &()),
        ))
        .unwrap();
        assert_eq!(output.state, serial.state);
        assert_eq!(output.receipts, serial.receipts);
        assert_eq!(output.root, serial.root);
        assert_eq!(output.metrics.signature_verifications, raws.len());
        assert_eq!(state, preserved);
    }
    for workers in [2, 4, 8] {
        let entered = AtomicUsize::new(0);
        let left = AtomicUsize::new(0);
        let progress = |point| {
            match point {
                ExecutionProgress::BeforePrepare { .. } => {
                    entered.fetch_add(1, Ordering::AcqRel);
                }
                ExecutionProgress::AfterPrepare { index } => {
                    left.fetch_add(1, Ordering::AcqRel);
                    if index == workers - 1 {
                        return Err("cancel-pq-config-call");
                    }
                }
                _ => {}
            }
            Ok(())
        };
        let result = pon_executor::execute_with_control(
            &state,
            request(workers),
            &cfg,
            &ExecutionControl::new(&progress, &()),
        );
        assert!(matches!(
            result,
            Err(ExecutionError::Cancelled("cancel-pq-config-call"))
        ));
        assert!(entered.load(Ordering::Acquire) >= workers);
        assert_eq!(
            entered.load(Ordering::Acquire),
            left.load(Ordering::Acquire)
        );
        assert_eq!(state, preserved);
    }
}

// These private M06 owner controls use synthetic checkpoint headers. They do
// not certify signatures, admitted history, registry timing or source exit.
fn migration_owner_fixture() -> (Config, CheckpointMaterial, TrustedPqPrecommitments) {
    let (owner, provider) = ([201; 32], [202; 32]);
    let (a, b) = (Key::public_test_seed(101), Key::public_test_seed(102));
    let (cfg, mut m, _) = synthetic_legacy_checkpoint(owner, provider);
    m.state
        .retain(|k, _| !k.starts_with("task:") && !k.starts_with("reward:"));
    let issued = pon_executor::funds(&m.state).unwrap();
    m.state.insert("meta:issued".into(), json!(issued));
    let registry = synthetic_registry(&cfg, &m, &[(owner, &a), (provider, &b)]);
    (cfg, m, registry)
}

fn migration_owner_inventory(
    cfg: &Config,
    m: &CheckpointMaterial,
) -> migration_inventory_v1::CheckpointInventory {
    let mut bound = m.clone();
    bound.header.state = pon_executor::root_for_config(&bound.state, cfg).unwrap();
    let pins = migration_inventory_v1::SourcePins {
        network: cfg.network,
        genesis: bound.genesis,
        checkpoint: bound.header.block_id(bound.trace),
    };
    let before = bound.state.clone();
    let r = migration_inventory_v1::inspect_checkpoint(pins, &bound, cfg).unwrap();
    assert_eq!(bound.state, before);
    assert_eq!(pon_executor::funds(&bound.state).unwrap(), r.issued_units);
    r
}

fn migration_owner_refusal(
    cfg: &Config,
    m: &CheckpointMaterial,
    registry: &TrustedPqPrecommitments,
    quota: bool,
    remaining: u64,
    error: &'static str,
) {
    let before = m.state.clone();
    let r = migration_owner_inventory(cfg, m);
    let rows = if quota { &r.quotas } else { &r.releases };
    assert_eq!(
        (rows.rows, rows.units, rows.nonzero_rows),
        (1, remaining, usize::from(remaining != 0))
    );
    assert_eq!(
        r.disposition,
        migration_inventory_v1::LedgerDisposition::PreservationRequired
    );
    assert_eq!(
        synthetic_repin(registry.clone(), cfg, m.clone()).err(),
        Some(error)
    );
    assert_eq!(m.state, before);
}

fn migration_owner_quota(cfg: &Config, m: &mut CheckpointMaterial) -> Hash {
    let (owner, provider) = ([201; 32], [202; 32]);
    let (units, deadline, nonce) = (4_u64, 13_u64, 8_u64);
    let q = hash(
        b"quota-instance-v3",
        &[
            &cfg.network,
            &cfg.parameters,
            &owner,
            &nonce.to_le_bytes(),
            &owner,
            &provider,
            &units.to_le_bytes(),
            &deadline.to_le_bytes(),
        ],
    );
    let payload = [
        q.as_slice(),
        &owner,
        &provider,
        &units.to_le_bytes(),
        &deadline.to_le_bytes(),
    ]
    .concat();
    let writes = {
        let mut v = View::new(&m.state, None);
        pon_executor::reserve_quota(&mut v, owner, nonce, &payload, m.header.height, cfg).unwrap();
        v.writes
    };
    m.state.extend(writes);
    q
}

fn migration_owner_consume(cfg: &Config, m: &mut CheckpointMaterial, q: Hash, units: u64) {
    let provider = hex::encode([202; 32]);
    let writes = {
        let mut v = View::new(&m.state, None);
        let (key, row) = pon_executor::quota_use_context(
            &mut v,
            &provider,
            q,
            units,
            [223; 32],
            m.header.height,
        )
        .unwrap();
        // Fee zero isolates escrow from the outer fee owner. No verified
        // command or signature is fabricated in this owner component control.
        pon_executor::settle_verified_quota(&mut v, &provider, key, row, units, 0, cfg).unwrap();
        v.writes
    };
    m.state.extend(writes);
}

#[test]
fn migration_owner_quota_spend_keeps_zero_lifecycle_until_original_cleanup() {
    let (cfg, mut m, registry) = migration_owner_fixture();
    let price = cfg.limit("quota_unit_price").unwrap();
    let q = migration_owner_quota(&cfg, &mut m);
    let key = format!("quota:{}", hex::encode(q));
    let original = m.state[&key].clone();
    migration_owner_refusal(
        &cfg,
        &m,
        &registry,
        true,
        4 * price,
        "PQ2_UNSUPPORTED_SOURCE_LIABILITY",
    );
    for units_left in [2, 0] {
        migration_owner_consume(&cfg, &mut m, q, 2);
        let row = &m.state[&key];
        for field in ["owner", "consumer", "provider", "deadline"] {
            assert_eq!(row[field], original[field], "{field}");
        }
        assert_eq!(row["units"], units_left);
        assert_eq!(row["remaining"], units_left * price);
        assert_eq!(
            row["status"],
            if units_left == 0 { "spent" } else { "reserved" }
        );
        migration_owner_refusal(
            &cfg,
            &m,
            &registry,
            true,
            units_left * price,
            if units_left == 0 {
                "PQ2_UNSUPPORTED_SOURCE_STATE"
            } else {
                "PQ2_UNSUPPORTED_SOURCE_LIABILITY"
            },
        );
    }
    let spent = m.state[&key].clone();
    m.header.height = 13;
    assert!(pon_executor::mandatory(&mut m.state, 13, &cfg, None, None)
        .unwrap()
        .is_empty());
    assert_eq!(m.state[&key], spent);
    migration_owner_refusal(&cfg, &m, &registry, true, 0, "PQ2_UNSUPPORTED_SOURCE_STATE");
    m.header.height = 14;
    assert!(pon_executor::mandatory(&mut m.state, 14, &cfg, None, None)
        .unwrap()
        .is_empty());
    assert!(!m.state.contains_key(&key));
    assert_eq!(migration_owner_inventory(&cfg, &m).quotas.rows, 0);
    assert!(synthetic_repin(registry, &cfg, m).is_ok());
}

#[test]
fn migration_owner_quota_expiry_refunds_once_then_retains_zero_record() {
    let (cfg, mut m, registry) = migration_owner_fixture();
    let price = cfg.limit("quota_unit_price").unwrap();
    let q = migration_owner_quota(&cfg, &mut m);
    migration_owner_consume(&cfg, &mut m, q, 2);
    let key = format!("quota:{}", hex::encode(q));
    let owner = format!("account:{}", hex::encode([201; 32]));
    let balance = field(&m.state[&owner], "balance").unwrap();
    let before = m.state[&key].clone();
    m.header.height = 13;
    let receipts = pon_executor::mandatory(&mut m.state, 13, &cfg, None, None).unwrap();
    assert_eq!(receipts.len(), 1);
    assert_eq!(m.state[&key]["remaining"], 0);
    assert_eq!(m.state[&key]["status"], "expired");
    for field in ["owner", "consumer", "provider", "units", "deadline"] {
        assert_eq!(m.state[&key][field], before[field], "{field}");
    }
    assert_eq!(
        field(&m.state[&owner], "balance").unwrap(),
        balance + 2 * price
    );
    migration_owner_refusal(&cfg, &m, &registry, true, 0, "PQ2_UNSUPPORTED_SOURCE_STATE");
    let after = m.state.clone();
    assert!(pon_executor::mandatory(&mut m.state, 13, &cfg, None, None)
        .unwrap()
        .is_empty());
    assert_eq!(m.state, after);
    m.header.height = 14;
    assert!(pon_executor::mandatory(&mut m.state, 14, &cfg, None, None)
        .unwrap()
        .is_empty());
    assert!(!m.state.contains_key(&key));
    assert_eq!(
        field(&m.state[&owner], "balance").unwrap(),
        balance + 2 * price
    );
    assert!(synthetic_repin(registry, &cfg, m).is_ok());
}

#[test]
fn migration_owner_release_expiry_keeps_claims_and_active_model_reference() {
    for current in [false, true] {
        let (cfg, mut m, registry) = migration_owner_fixture();
        let release = hex::encode([224; 32]);
        let key = format!("release:{release}");
        let owner = format!("account:{}", hex::encode([201; 32]));
        let balance = field(&m.state[&owner], "balance").unwrap();
        m.state.get_mut(&owner).unwrap()["balance"] = json!(balance - 11);
        // Original release layout with a retained partial claim. Source
        // creation/adoption history is outside this mandatory-owner control.
        let claims = json!({ (hex::encode([225; 32])): 8 });
        let row = json!({
            "owner":hex::encode([201; 32]),"remaining":11,"budget":19,"total":19,
            "root":hex::encode([226; 32]),"maturity":11,
            "bundle":hex::encode([227; 32]),"artifact":hex::encode([228; 32]),
            "family":hex::encode(cfg.family),"components_root":hex::encode([229; 32]),
            "parent":hex::encode([0; 32]),"leaf_count":2,"claims":claims,
            "deadline":13,"status":"open"
        });
        m.state.insert(key.clone(), row.clone());
        if current {
            m.state.insert("model:current".into(), json!(release));
        }
        let before = m.state.clone();
        m.header.height = 12;
        assert!(pon_executor::mandatory(&mut m.state, 12, &cfg, None, None)
            .unwrap()
            .is_empty());
        assert_eq!(m.state, before);
        migration_owner_refusal(
            &cfg,
            &m,
            &registry,
            false,
            11,
            if current {
                "PQ2_UNSUPPORTED_SOURCE_STATE"
            } else {
                "PQ2_UNSUPPORTED_SOURCE_LIABILITY"
            },
        );
        m.header.height = 13;
        let receipts = pon_executor::mandatory(&mut m.state, 13, &cfg, None, None).unwrap();
        assert_eq!(receipts.len(), 1);
        assert_eq!(m.state[&owner]["balance"], balance);
        let mut expired = row;
        expired["remaining"] = json!(0);
        expired["status"] = json!("expired");
        assert_eq!(m.state[&key], expired);
        assert_eq!(m.state[&key]["claims"], claims);
        migration_owner_refusal(
            &cfg,
            &m,
            &registry,
            false,
            0,
            "PQ2_UNSUPPORTED_SOURCE_STATE",
        );
        m.header.height = 14;
        assert!(pon_executor::mandatory(&mut m.state, 14, &cfg, None, None)
            .unwrap()
            .is_empty());
        assert_eq!(m.state[&owner]["balance"], balance);
        if current {
            assert_eq!(m.state[&key], expired);
            assert_eq!(m.state["model:current"], release);
            let r = migration_owner_inventory(&cfg, &m);
            assert_eq!((r.releases.rows, r.unclassified_rows), (1, 1));
            migration_owner_refusal(
                &cfg,
                &m,
                &registry,
                false,
                0,
                "PQ2_UNSUPPORTED_SOURCE_STATE",
            );
        } else {
            assert!(!m.state.contains_key(&key));
            let r = migration_owner_inventory(&cfg, &m);
            assert_eq!((r.releases.rows, r.unclassified_rows), (0, 0));
            assert!(synthetic_repin(registry, &cfg, m).is_ok());
        }
    }
}
