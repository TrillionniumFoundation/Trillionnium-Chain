//! Two isolated local stores, one development vector and two input orders.
//! Direct byte replay only. No sockets, timing claims or production authority.
use serde_json::Value;
use trnm_pon_node::{Node, Packet, Settings, development_public, digest};
use trnm_protocol::pon_wire::{Hash, Header};

const NOW: u64 = 1_800_010_000;

fn initial() -> (Packet, Hash) {
    let packet = Packet {
        header: Header::decode(include_bytes!(
            "../../../../formal/pon-nakamoto-v1/vectors/accepted-block/header.bin"
        ))
        .unwrap(),
        transactions: vec![
            include_bytes!(
                "../../../../formal/pon-nakamoto-v1/vectors/accepted-block/transaction.bin"
            )
            .to_vec(),
        ],
        proof: include_bytes!("../../../../formal/pon-nakamoto-v1/vectors/accepted-block/work.bin")
            .to_vec(),
    };
    let reference: Value = serde_json::from_str(include_str!(
        "../../../../formal/pon-nakamoto-v1/vectors/accepted-block/expected.json"
    ))
    .unwrap();
    assert_eq!(hex::encode(packet.id().unwrap()), reference["block_id"]);
    assert_eq!(reference["observed_logical_time"], NOW);
    (
        packet,
        digest(reference["tx_id"].as_str().unwrap()).unwrap(),
    )
}

fn extend(node: &Node, parent: Hash, height: u64, miner: u64) -> Packet {
    let author = development_public(miner).unwrap();
    let time = node.settings().genesis_time() + height * 10;
    node.make(parent, vec![], author, time, 4096).unwrap()
}

fn apply(node: &mut Node, packet: &Packet, selected: Hash) {
    let before = node.active().unwrap();
    let raw = packet.encode().unwrap();
    let decoded = Packet::decode(&raw).unwrap();
    let id = node.admit(&decoded, NOW).unwrap();
    assert_eq!(id, packet.id().unwrap());
    assert_eq!(node.active().unwrap(), before);
    assert_eq!(node.packet(id).unwrap().encode().unwrap(), raw);
    assert_eq!(node.activate_observed(id, NOW).unwrap(), selected);
    let generation = before.1 + u64::from(selected != before.0);
    assert_eq!(node.active().unwrap(), (selected, generation));
}

fn check(node: &Node, tx: Hash, included: Hash, tip: Hash, height: u64) {
    let active = node.active().unwrap();
    assert_eq!(active.0, tip);
    let row = node.confirmation(tx, included, NOW).unwrap();
    assert_eq!(row.transaction, hex::encode(tx));
    assert_eq!(row.genesis, hex::encode(node.settings().genesis()));
    assert_eq!(row.network, hex::encode(node.settings().network()));
    assert_eq!(row.parameters, hex::encode(node.settings().parameters()));
    assert_eq!(row.included_block, hex::encode(included));
    assert_eq!(row.included_height, 1);
    assert_eq!(row.observed_tip, hex::encode(tip));
    assert_eq!(row.observed_height, height);
    assert_eq!(row.active_generation, active.1);
    assert_eq!(row.observed_now, NOW);
    assert_eq!(row.policy, "installed-depth-and-required-work");
    assert_eq!(row.depth, Some(height - 1));
    assert_eq!(row.work_delta, Some(format!("{:0128x}", (height - 1) * 2)));
    assert_eq!(row.required_work_delta, format!("{:0128x}", 12_u64));
    assert_eq!(row.confirmed, height >= 7);
    assert!(!row.reorged && !row.finalized && !row.execution_authority);
    assert_eq!(node.active().unwrap(), active);
}

#[test]
fn same_input_different_order_preserves_confirmed_prefix() {
    let left_dir = tempfile::tempdir().unwrap();
    let right_dir = tempfile::tempdir().unwrap();
    let cfg = Settings::development(None).unwrap();
    let mut left = Node::open(left_dir.path(), cfg.clone(), 1).unwrap();
    let mut right = Node::open_with_authenticated_state(right_dir.path(), cfg.clone(), 1).unwrap();
    let (first, tx) = initial();
    let included = first.id().unwrap();
    let mut tip = included;
    for node in [&mut left, &mut right] {
        apply(node, &first, included);
        check(node, tx, included, included, 1);
    }
    for height in 2..=6 {
        let packet = extend(&left, tip, height, 0);
        tip = packet.id().unwrap();
        for node in [&mut left, &mut right] {
            apply(node, &packet, tip);
            check(node, tx, included, tip, height);
        }
    }
    let a = extend(&left, tip, 7, 1);
    let b = extend(&right, tip, 7, 2);
    let x = a.id().unwrap();
    let y = b.id().unwrap();
    assert_ne!(x, y);
    apply(&mut left, &a, x);
    apply(&mut right, &b, y);
    check(&left, tx, included, x, 7);
    check(&right, tx, included, y, 7);
    apply(&mut left, &b, x);
    apply(&mut right, &a, y);
    check(&left, tx, included, x, 7);
    check(&right, tx, included, y, 7);

    // A strict extension is considered by both stores. Only the right store
    // needs to replace an existing height-7 suffix.
    let last = extend(&left, x, 8, 3);
    let end = last.id().unwrap();
    for node in [&mut left, &mut right] {
        apply(node, &last, end);
        check(node, tx, included, end, 8);
    }
    let agreed = left.read_active().unwrap().2;
    assert_eq!(right.read_active().unwrap().2, agreed);
    let prior = right.active().unwrap();
    drop(right);
    let reopened = Node::open_with_authenticated_state(right_dir.path(), cfg, 1).unwrap();
    assert_eq!(reopened.active().unwrap(), prior);
    check(&reopened, tx, included, end, 8);
    assert_eq!(reopened.read_active().unwrap().2, agreed);
}
