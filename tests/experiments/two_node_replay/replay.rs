//! Two disposable native ledger owners, one process, in-memory packet transport.
//! Ten signed transfer batches and six confirmation blocks on the test-only
//! development profile. Times are local wall times, not WAN or production TPS.
use std::{collections::BTreeSet, time::Instant};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_pon_node::{development_public, Node, Packet, Settings};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};

fn transfers(settings: &Settings, start: u64, count: u64) -> Vec<Vec<u8>> {
    (start..start + count)
        .map(|index| {
            let account = index % 4;
            let mut payload = development_public((account + 1) % 4).unwrap().to_vec();
            payload.extend(1u64.to_le_bytes());
            let mut tx = Envelope {
                network: settings.network(),
                sender: development_public(account).unwrap(),
                nonce: 1 + index / 4,
                expiry: 1000,
                fee_limit: 1_000_000,
                tag: 1,
                payload,
                signature: [0; 64],
            };
            // Public devnet fixture keys, as in history_state_cost.rs.
            let fixture = hash(b"DEV-ONLY-KEY", &[&account.to_le_bytes()]);
            let key = signing_key_from_hex(&hex::encode(fixture)).unwrap();
            let signature = sign_hex(&key, &tx.signing_digest().unwrap());
            tx.signature = hex::decode(signature).unwrap().try_into().unwrap();
            tx.encode().unwrap()
        })
        .collect()
}

fn run(size: u64) {
    assert!((1..=256).contains(&size));
    let directory = tempfile::tempdir().unwrap();
    let settings = Settings::development(None).unwrap();
    let mut producer = Node::open(&directory.path().join("producer"), settings.clone(), 1).unwrap();
    let follower_path = directory.path().join("follower");
    let mut follower = Node::open(&follower_path, settings.clone(), 1).unwrap();
    let mut tip = settings.genesis();
    let mut batches = Vec::<Vec<(Hash, Hash)>>::new();
    let mut confirmed = BTreeSet::new();
    let start = Instant::now();
    for height in 1..=16u64 {
        let clock = settings.genesis_time() + height * 10;
        let count = if height <= 10 { size } else { 0 };
        let begin = Instant::now();
        let transactions = transfers(&settings, (height - 1) * size, count);
        let signed = Instant::now();
        let packet = producer
            .make(
                tip,
                transactions,
                development_public(77).unwrap(),
                clock,
                4096,
            )
            .unwrap();
        let made = Instant::now();
        tip = producer.admit(&packet, clock).unwrap();
        assert_eq!(producer.activate_observed(tip, clock).unwrap(), tip);
        let active = Instant::now();
        let encoded = packet.encode().unwrap();
        let received = Packet::decode(&encoded).unwrap();
        let decoded = Instant::now();
        let remote = follower.admit(&received, clock).unwrap();
        assert_eq!(remote, tip);
        let admitted = Instant::now();
        assert_eq!(follower.activate_observed(remote, clock).unwrap(), tip);
        let applied = Instant::now();
        if count > 0 {
            batches.push(
                received
                    .transactions
                    .iter()
                    .map(|tx| (hash(b"tx-id", &[tx]), tip))
                    .collect(),
            );
            assert_eq!(batches.last().unwrap().len(), count as usize);
        }
        let mut newly_confirmed = 0;
        if height >= 7 {
            let queries = &batches[height as usize - 7];
            let result = follower.confirmations(queries, clock).unwrap();
            assert_eq!(result.distinct_bodies_checked, 1);
            assert_eq!(result.ancestry_checked, height);
            assert_eq!(result.observations.len(), size as usize);
            for (row, (tx, included)) in result.observations.iter().zip(queries) {
                assert_eq!(row.depth, Some(6));
                assert!(
                    row.confirmed && !row.finalized && !row.execution_authority && !row.reorged
                );
                assert_eq!(row.transaction, hex::encode(tx));
                assert_eq!(row.included_block, hex::encode(included));
                assert!(confirmed.insert(*tx));
                newly_confirmed += 1;
            }
        }
        let end = Instant::now();
        println!(
            "{size},{height},{count},{newly_confirmed},{},{},{},{},{},{},{},{},{},{},{}",
            encoded.len(),
            packet.header.nonce + 1,
            (signed - begin).as_nanos(),
            (made - signed).as_nanos(),
            (active - made).as_nanos(),
            (decoded - active).as_nanos(),
            (admitted - decoded).as_nanos(),
            (applied - admitted).as_nanos(),
            (end - applied).as_nanos(),
            (end - start).as_nanos(),
            hex::encode(tip)
        );
    }
    assert_eq!(confirmed.len(), (size * 10) as usize);
    drop(follower);
    let reopened = Node::open(&follower_path, settings, 1).unwrap();
    assert_eq!(
        producer.read_active().unwrap(),
        reopened.read_active().unwrap()
    );
    eprintln!(
        "batch={size} confirmed={} state_equal_after_reopen=true",
        confirmed.len()
    );
}

fn main() {
    println!("batch,height,submitted,confirmed,packet_bytes,attempts,sign_ns,make_ns,local_admit_activate_ns,codec_ns,remote_admit_ns,remote_activate_ns,confirmation_and_checks_ns,elapsed_ns,tip");
    let mut args = std::env::args().skip(1).peekable();
    assert!(
        args.peek().is_some(),
        "supply at least one batch size from 1 to 256"
    );
    for arg in args {
        run(arg.parse().unwrap());
    }
}
