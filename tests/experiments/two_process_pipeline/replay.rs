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

use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::Path;
use std::process::Command;
use std::time::Duration;

fn configure(stream: &TcpStream) {
    let limit = Some(Duration::from_secs(30));
    stream.set_read_timeout(limit).unwrap();
    stream.set_write_timeout(limit).unwrap();
    stream.set_nodelay(true).unwrap();
}

// Only benchmark traffic on a fresh loopback socket. This is not the node transport.
fn follow(port: u16, path: &Path, size: u64) {
    let settings = Settings::development(None).unwrap();
    let mut node = Node::open(path, settings.clone(), 1).unwrap();
    let mut wire = TcpStream::connect(("127.0.0.1", port)).unwrap();
    configure(&wire);
    let mut batches = Vec::<Vec<(Hash, Hash)>>::new();
    let mut confirmed = BTreeSet::new();
    let mut tip = settings.genesis();
    for height in 1..=16u64 {
        let clock = settings.genesis_time() + height * 10;
        let mut len = [0; 4];
        wire.read_exact(&mut len).unwrap();
        let bytes = u32::from_be_bytes(len) as usize;
        assert!((1..=131072).contains(&bytes));
        let mut payload = vec![0; bytes];
        wire.read_exact(&mut payload).unwrap();
        let packet = Packet::decode(&payload).unwrap();
        let count = if height <= 10 { size } else { 0 };
        assert_eq!(packet.transactions.len(), count as usize);
        tip = node.admit(&packet, clock).unwrap();
        assert_eq!(node.activate_observed(tip, clock).unwrap(), tip);
        if count > 0 {
            batches.push(
                packet
                    .transactions
                    .iter()
                    .map(|tx| (hash(b"tx-id", &[tx]), tip))
                    .collect(),
            );
        }
        if height >= 7 {
            let queries = &batches[height as usize - 7];
            let rows = node.confirmations(queries, clock).unwrap();
            assert_eq!(rows.ancestry_checked, height);
            assert_eq!(rows.distinct_bodies_checked, 1);
            assert_eq!(rows.observations.len(), size as usize);
            for (row, (tx, block)) in rows.observations.iter().zip(queries) {
                assert_eq!(row.transaction, hex::encode(tx));
                assert_eq!(row.included_block, hex::encode(block));
                assert_eq!(row.depth, Some(6));
                assert!(
                    row.confirmed && !row.finalized && !row.execution_authority && !row.reorged
                );
                assert!(confirmed.insert(*tx));
            }
        }
        let mut reply = [0; 40];
        reply[..32].copy_from_slice(&tip);
        reply[32..].copy_from_slice(&(confirmed.len() as u64).to_be_bytes());
        wire.write_all(&reply).unwrap();
    }
    assert_eq!(confirmed.len() as u64, 10 * size);
    let (last, height, _) = node.read_active().unwrap();
    assert_eq!((last, height), (tip, 16));
}

fn run(size: u64, window: usize) {
    let tmp = tempfile::tempdir().unwrap();
    let path = tmp.path().join("receiver");
    let settings = Settings::development(None).unwrap();
    let mut producer = Node::open(&tmp.path().join("producer"), settings.clone(), 1).unwrap();
    let listener = TcpListener::bind(("127.0.0.1", 0)).unwrap();
    listener.set_nonblocking(true).unwrap();
    let mut child = Command::new(std::env::current_exe().unwrap())
        .arg(size.to_string())
        .arg("receive")
        .arg(listener.local_addr().unwrap().port().to_string())
        .arg(&path)
        .spawn()
        .unwrap();
    let launch = Instant::now();
    let mut wire = loop {
        match listener.accept() {
            Ok((wire, _)) => break wire,
            Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => {
                assert!(child.try_wait().unwrap().is_none());
                if launch.elapsed() > Duration::from_secs(30) {
                    let _ = child.kill();
                    let _ = child.wait();
                    panic!("follower launch timeout")
                }
                std::thread::sleep(Duration::from_millis(2));
            }
            Err(e) => panic!("{e}"),
        }
    };
    drop(listener);
    configure(&wire);
    let mut tip = settings.genesis();
    let mut receipts = Vec::new();
    let mut replied: usize = 0;
    let mut send = Vec::new();
    let nonce = development_public(77).unwrap();
    let start = Instant::now();
    for height in 1..=16u64 {
        let clock = settings.genesis_time() + height * 10;
        let count = if height <= 10 { size } else { 0 };
        let transactions = transfers(&settings, (height - 1) * size, count);
        let block = producer
            .make(tip, transactions, nonce, clock, 4096)
            .unwrap();
        tip = producer.admit(&block, clock).unwrap();
        assert_eq!(producer.activate_observed(tip, clock).unwrap(), tip);
        let payload = block.encode().unwrap();
        wire.write_all(&(payload.len() as u32).to_be_bytes())
            .unwrap();
        wire.write_all(&payload).unwrap();
        send.push((tip, payload.len(), start.elapsed().as_nanos()));
        while replied < send.len() && (height == 16 || send.len() - replied >= window) {
            let mut reply = [0; 40];
            wire.read_exact(&mut reply).unwrap();
            let elapsed = start.elapsed().as_nanos();
            let (expected, bytes, posted) = send[replied];
            replied += 1;
            assert_eq!(&reply[..32], &expected);
            let confirmed = u64::from_be_bytes(reply[32..].try_into().unwrap());
            assert_eq!(confirmed, (replied as u64).saturating_sub(6) * size);
            receipts.push((replied, bytes, posted, elapsed, confirmed, expected));
        }
    }
    assert_eq!(replied, 16);
    assert!(child.wait().unwrap().success());
    drop(producer);
    let producer = Node::open(&tmp.path().join("producer"), settings.clone(), 1).unwrap();
    let receiver = Node::open(&path, settings, 1).unwrap();
    let state = producer.read_active().unwrap();
    assert_eq!((state.0, state.1), (tip, 16));
    assert_eq!(state, receiver.read_active().unwrap());
    for (height, bytes, posted, elapsed, total, block) in receipts {
        println!(
            "{size},{window},{height},{bytes},{posted},{elapsed},{total},{}",
            hex::encode(block)
        );
    }
    eprintln!("verified height=16 both_reopened=true");
}
fn main() {
    let a: Vec<_> = std::env::args().collect();
    let size = a[1].parse().unwrap();
    assert!(matches!(size, 64 | 256));
    if a[2] == "receive" {
        follow(a[3].parse().unwrap(), Path::new(&a[4]), size);
    } else {
        let window = a[2].parse().unwrap();
        assert!(matches!(window, 1 | 4));
        run(size, window);
    }
}
