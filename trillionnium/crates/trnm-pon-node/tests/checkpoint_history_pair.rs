//! Positive source-side readback only. Two stable local development stores.
//! No destination ownership, new genesis, signature or migration authorization.
use serde_json::Value;
use std::time::{Duration, Instant};
use trnm_mvcc_fee::content_commitment_v1::MAX_MIGRATION_HISTORY_BYTES_V2;
use trnm_mvcc_fee::pon_executor::pq_accounts_v2::migration_inventory_v1::{
    LedgerDisposition, SourcePins,
};
use trnm_pon_node::{development_public, digest, Node, Packet, Settings};
use trnm_protocol::content_commitment::{
    ContentClaimV1, ContentContextV1, ContentKind, ContentReadBudget,
};
use trnm_protocol::crypto_profile::{CryptoProfile, ProfileBinding, ProfileScope};

fn context(cfg: &Settings) -> ContentContextV1 {
    let profile = CryptoProfile::CandidateMlDsa65V1
        .bind(ProfileBinding {
            network: cfg.network(),
            parameters: cfg.parameters(),
            genesis: cfg.genesis(),
            protocol_version: 1,
            scope: ProfileScope::WholeSystemCandidate,
            activation_height: 0,
            retirement_height: None,
        })
        .unwrap();
    ContentContextV1::new(&profile, ContentKind::MigrationCheckpoint, [23; 64], 1).unwrap()
}

fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(30)
}

fn read_pair(node: &Node, pins: SourcePins, claim: &ContentClaimV1, vector: &Value) -> Value {
    let active = node.active().unwrap();
    let report = node.inspect_pq_migration_checkpoint(pins).unwrap();
    assert_eq!(report.source_network, hex::encode(pins.network));
    assert_eq!(
        report.source_parameters,
        hex::encode(node.settings().parameters())
    );
    assert_eq!(report.source_genesis, vector["genesis"]);
    assert_eq!(report.checkpoint, vector["block_id"]);
    assert_eq!(report.state_root, vector["post_state_root"]);
    assert_eq!(report.source_height, 1);
    assert_eq!(report.state_rows, 8);
    assert_eq!(report.accounts.rows, 4);
    assert_eq!(report.accounts.units, 39_999_701);
    assert_eq!(report.accounts_with_nonce_floor, 1);
    assert_eq!(report.greatest_nonce_floor, 1);
    assert_eq!(report.rewards.rows, 1);
    assert_eq!(report.rewards.units, 1299);
    assert_eq!(
        report.issued_units,
        report.accounts.units + report.rewards.units
    );
    assert_eq!(report.issued_units, 40_001_000);
    assert_eq!(report.inert_metadata_rows, 2);
    assert_eq!(report.unclassified_rows, 1);
    assert!(report.unclassified_key_examples[0].starts_with("work:"));
    assert_eq!(report.disposition, LedgerDisposition::PreservationRequired);
    assert_eq!(report.unresolved_scope.len(), 5);
    assert_eq!(node.active().unwrap(), active);

    let mut budget = ContentReadBudget::new(1, claim.content_len() + 1).unwrap();
    let history = node
        .verify_migration_history_v2(pins, claim, &mut budget, deadline())
        .unwrap();
    assert_eq!(history.observation().claim(), claim);
    assert_eq!(history.block_count(), report.source_height);
    assert_eq!(history.checkpoint(), pins.checkpoint);
    assert_eq!(budget.reads_reserved(), 1);
    assert_eq!(budget.bytes_reserved(), claim.content_len() + 1);
    assert_eq!(node.active().unwrap(), active);
    serde_json::to_value(report).unwrap()
}

#[test]
fn transfer_inventory_and_cmh2_agree_across_backends_branch_change_and_reopen() {
    let cfg = Settings::development(None).unwrap();
    let vector: Value = serde_json::from_str(include_str!(
        "../../../../formal/pon-nakamoto-v1/vectors/accepted-block/expected.json"
    ))
    .unwrap();
    let now = vector["observed_logical_time"].as_u64().unwrap();
    let pins = SourcePins {
        network: cfg.network(),
        genesis: digest(vector["genesis"].as_str().unwrap()).unwrap(),
        checkpoint: digest(vector["block_id"].as_str().unwrap()).unwrap(),
    };
    let first = Packet {
        header: trnm_protocol::pon_wire::Header::decode(include_bytes!(
            "../../../../formal/pon-nakamoto-v1/vectors/accepted-block/header.bin"
        ))
        .unwrap(),
        transactions: vec![include_bytes!(
            "../../../../formal/pon-nakamoto-v1/vectors/accepted-block/transaction.bin"
        )
        .to_vec()],
        proof: include_bytes!("../../../../formal/pon-nakamoto-v1/vectors/accepted-block/work.bin")
            .to_vec(),
    };
    let a = tempfile::tempdir().unwrap();
    let b = tempfile::tempdir().unwrap();
    let mut left = Node::open(a.path(), cfg.clone(), 1).unwrap();
    let mut right = Node::open_with_authenticated_state(b.path(), cfg.clone(), 1).unwrap();
    for node in [&mut left, &mut right] {
        assert_eq!(node.admit(&first, now).unwrap(), pins.checkpoint);
        node.activate_observed(pins.checkpoint, now).unwrap();
        assert_eq!(node.active().unwrap().0, pins.checkpoint);
    }
    // Derive one expected observation on the left and retain it unchanged.
    // The right store supplies its own full historical bytes for verification.
    let mut budget = ContentReadBudget::new(1, MAX_MIGRATION_HISTORY_BYTES_V2 + 1).unwrap();
    let original = left
        .observe_migration_history_v2(pins, &context(&cfg), &mut budget, deadline())
        .unwrap();
    let claim = original.claim();
    let report = read_pair(&left, pins, claim, &vector);
    assert_eq!(read_pair(&right, pins, claim, &vector), report);
    let mut parent = cfg.genesis();
    for height in 1..=2 {
        let time = cfg.genesis_time() + 10 * height;
        let miner = development_public(3).unwrap();
        let packet = left.make(parent, vec![], miner, time, 4096).unwrap();
        parent = packet.id().unwrap();
        for node in [&mut left, &mut right] {
            assert_eq!(node.admit(&packet, now).unwrap(), parent);
        }
    }
    for node in [&mut left, &mut right] {
        assert_eq!(node.activate_observed(parent, now).unwrap(), parent);
        assert_ne!(parent, pins.checkpoint);
        assert_eq!(read_pair(node, pins, claim, &vector), report);
        let current = SourcePins {
            checkpoint: parent,
            ..pins
        };
        let newer = node.inspect_pq_migration_checkpoint(current).unwrap();
        assert_eq!(newer.source_height, 2);
        assert_eq!(newer.accounts_with_nonce_floor, 0);
        assert_eq!(newer.greatest_nonce_floor, 0);
    }
    drop(left);
    drop(right);
    let left = Node::open(a.path(), cfg.clone(), 1).unwrap();
    let right = Node::open_with_authenticated_state(b.path(), cfg, 1).unwrap();
    for node in [&left, &right] {
        assert_eq!(node.active().unwrap().0, parent);
        assert_eq!(read_pair(node, pins, claim, &vector), report);
    }
}
