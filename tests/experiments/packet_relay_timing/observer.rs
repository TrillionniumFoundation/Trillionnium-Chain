//! Stop-and-wait relay. Each direction holds its frame before writing on loopback.
use std::{
    collections::{BTreeMap, BTreeSet},
    io::{Read, Write},
    net::{TcpListener, TcpStream},
    time::{Duration, Instant},
};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_pon_node::{development_public, Node, Packet, Settings};
use trnm_protocol::pon_wire::{hash, Envelope, Hash, HEADER_BYTES};
include!("transfers.rs");

fn cpu() -> u128 {
    use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
    let t = clock_gettime_dynamic(DynamicClockId::Known(ClockId::ProcessCPUTime)).unwrap();
    u128::try_from(t.tv_sec).unwrap() * 1_000_000_000 + u128::try_from(t.tv_nsec).unwrap()
}
struct Frame {
    full: Vec<u8>,
    tx: Vec<Vec<u8>>,
    id: Hash,
}
thread_local! {
    static TAP: std::cell::RefCell<Vec<[u128; 3]>> = const { std::cell::RefCell::new(Vec::new()) };
}
static RTT_MS: std::sync::OnceLock<u64> = std::sync::OnceLock::new();

fn write_frame(stream: &mut TcpStream, data: &[u8]) {
    let floor = 500_000 * RTT_MS.get().copied().unwrap() + 100 * data.len() as u64;
    let began = Instant::now();
    let delay = Duration::from_nanos(floor);
    while let Some(remaining) = delay.checked_sub(began.elapsed()) {
        std::thread::sleep(remaining);
    }
    let observed = began.elapsed().as_nanos();
    assert!(observed >= u128::from(floor));
    TAP.with(|tap| {
        tap.borrow_mut()
            .push([data.len() as u128, floor.into(), observed])
    });
    stream.write_all(data).unwrap();
}

fn take_frames() -> Vec<[u128; 3]> {
    TAP.with(|tap| std::mem::take(&mut *tap.borrow_mut()))
}

fn framed(to: &mut TcpStream, b: &[u8]) -> usize {
    assert!(!b.is_empty() && b.len() <= 1_048_576);
    let mut wire = Vec::with_capacity(4 + b.len());
    wire.extend((b.len() as u32).to_be_bytes());
    wire.extend(b);
    write_frame(to, &wire);
    wire.len()
}
fn recv(from: &mut TcpStream) -> Vec<u8> {
    let mut n = [0; 4];
    from.read_exact(&mut n).unwrap();
    let len = u32::from_be_bytes(n) as usize;
    assert!((1..=1_048_576).contains(&len));
    let mut b = vec![0; len];
    from.read_exact(&mut b).unwrap();
    b
}
fn record(q: &mut Vec<u8>, tx: &[u8]) {
    assert_eq!(tx.len(), 199);
    q.extend(199u16.to_le_bytes());
    q.extend(tx);
}
fn index(tx: &[u8]) -> Hash {
    hash(b"tx-id", &[tx])
}
fn deposit(cache: &mut BTreeMap<Hash, Vec<u8>>, body: &[u8]) -> usize {
    assert_eq!(body.len() % 201, 0);
    for row in body.chunks_exact(201) {
        assert_eq!(&row[..2], 199u16.to_le_bytes());
        let key = index(&row[2..]);
        assert!(cache.insert(key, row[2..].to_vec()).is_none());
    }
    body.len() / 201
}
fn offer(v: &Frame) -> Vec<u8> {
    let mut b = v.full[..HEADER_BYTES + 2].to_vec();
    for tx in &v.tx {
        b.extend(index(tx));
    }
    b.extend(&v.full[HEADER_BYTES + 2 + 201 * v.tx.len()..]);
    b
}
fn reconstruct(
    w: &mut TcpStream,
    cache: &mut BTreeMap<Hash, Vec<u8>>,
    b: Vec<u8>,
    n: usize,
) -> (Vec<u8>, usize) {
    let cut = HEADER_BYTES + 2;
    assert_eq!(b.len(), 49508 + n * 32);
    let keys: Vec<Hash> = b[cut..cut + n * 32]
        .chunks_exact(32)
        .map(|a| a.try_into().unwrap())
        .collect();
    let missing: Vec<_> = keys
        .iter()
        .enumerate()
        .filter_map(|(i, k)| (!cache.contains_key(k)).then_some(i))
        .collect();
    if !missing.is_empty() {
        let mut req = vec![0];
        req.extend((missing.len() as u16).to_be_bytes());
        for &pos in &missing {
            req.extend((pos as u16).to_be_bytes());
        }
        write_frame(w, &req);
        let repair = recv(w);
        assert_eq!(deposit(cache, &repair), missing.len());
    }
    let mut full = b[..cut].to_vec();
    for k in &keys {
        record(&mut full, &cache.remove(k).unwrap());
    }
    full.extend(&b[cut + n * 32..]);
    (full, missing.len())
}
fn configure(w: &TcpStream) {
    w.set_nodelay(true).unwrap();
    w.set_read_timeout(Some(Duration::from_secs(45))).unwrap();
    w.set_write_timeout(Some(Duration::from_secs(45))).unwrap();
}

fn main() {
    let a: Vec<_> = std::env::args().collect();
    let rtt = a[1].parse::<u64>().unwrap();
    let size = 256usize;
    RTT_MS.set(rtt).unwrap();
    let round = a[2].parse::<usize>().unwrap();
    assert!([1, 8].contains(&rtt) && round < 6);
    let dir = tempfile::tempdir().unwrap();
    let cfg = Settings::development(None).unwrap();
    let mut source = Node::open(&dir.path().join("source"), cfg.clone(), 1).unwrap();
    let mut frames = Vec::new();
    let mut tip = cfg.genesis();
    for h in 1..=16u64 {
        let now = cfg.genesis_time() + 10 * h;
        let tx = transfers(
            &cfg,
            (h - 1) * size as u64,
            if h <= 10 { size as u64 } else { 0 },
        );
        let b = source
            .make(tip, tx, development_public(77).unwrap(), now, 4096)
            .unwrap();
        tip = source.admit(&b, now).unwrap();
        assert_eq!(source.activate_observed(tip, now).unwrap(), tip);
        let full = b.encode().unwrap();
        assert_eq!(full.len(), 49508 + b.transactions.len() * 201);
        frames.push(Frame {
            full,
            tx: b.transactions,
            id: tip,
        });
    }
    let expected = source.read_active().unwrap();
    drop(source);
    let ids: Vec<_> = frames.iter().map(|f| hex::encode(f.id)).collect();
    let mut reports = Vec::new();
    for shift in [0, 1, 5, 2, 4, 3] {
        let mode = (round + shift) % 6;
        let compact = [1, 3, 5].contains(&mode);
        let hits = [0, 0, 240, 240, size, size][mode];
        let path = dir.path().join(mode.to_string());
        let listener = TcpListener::bind(("127.0.0.1", 0)).unwrap();
        let rx = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
        let (mut tx, addr) = listener.accept().unwrap();
        assert!(addr.ip().is_loopback());
        drop(listener);
        configure(&tx);
        configure(&rx);
        let output = std::thread::scope(|s| {
            let (ready_tx, ready_rx) = std::sync::mpsc::sync_channel(0);
            let moved = &frames;
            let p = &path;
            let child = s.spawn(move || {
                let mut w = rx;
                let cfg = Settings::development(None).unwrap();
                let mut store = Node::open(p, cfg.clone(), 1).unwrap();
                let mut cache = BTreeMap::new();
                let mut total = 0;
                let mut batches = Vec::<Vec<(Hash, Hash)>>::new();
                let mut done = BTreeSet::new();
                ready_tx.send(()).unwrap();
                if hits > 0 {
                    let count = deposit(&mut cache, &recv(&mut w));
                    assert_eq!(count, 10 * hits);
                    write_frame(&mut w, &(count as u64).to_be_bytes());
                }
                let mut heights = Vec::new();
                for (i, f) in moved.iter().enumerate() {
                    let h = (i + 1) as u64;
                    let now = cfg.genesis_time() + 10 * h;
                    let n = if h <= 10 { size } else { 0 };
                    let body = recv(&mut w);
                    let (b, miss) = if compact {
                        reconstruct(&mut w, &mut cache, body, n)
                    } else {
                        (body, 0)
                    };
                    assert_eq!(b, f.full);
                    let packet = Packet::decode(&b).unwrap();
                    assert_eq!(packet.transactions.len(), n);
                    let id = store.admit(&packet, now).unwrap();
                    assert_eq!(id, f.id);
                    assert_eq!(store.activate_observed(id, now).unwrap(), id);
                    if n > 0 {
                        batches.push(
                            packet
                                .transactions
                                .iter()
                                .map(|tx| (index(tx), id))
                                .collect(),
                        );
                    }
                    if h >= 7 {
                        let ask = &batches[i - 6];
                        let observations = store.confirmations(ask, now).unwrap();
                        assert_eq!(observations.ancestry_checked, h);
                        assert_eq!(observations.distinct_bodies_checked, 1);
                        assert_eq!(observations.observations.len(), size);
                        for (a, (key, block)) in observations.observations.iter().zip(ask) {
                            assert_eq!(a.transaction, hex::encode(key));
                            assert_eq!(a.included_block, hex::encode(block));
                            assert_eq!(a.observed_tip, hex::encode(id));
                            assert_eq!(a.included_height, h - 6);
                            assert_eq!(a.observed_height, h);
                            assert_eq!(a.observed_now, now);
                            assert_eq!(a.depth, Some(6));
                            assert_eq!(a.work_delta.as_ref().unwrap(), &a.required_work_delta);
                            assert_eq!(a.required_work_delta, format!("{:0128x}", 12));
                            assert!(
                                a.confirmed && !a.finalized && !a.execution_authority && !a.reorged
                            );
                            assert!(done.insert(*key));
                        }
                    }
                    heights.push([miss, done.len()]);
                    total += b.len();
                    let mut ack = vec![1];
                    ack.extend(id);
                    ack.extend((done.len() as u64).to_be_bytes());
                    write_frame(&mut w, &ack);
                }
                assert_eq!(done.len(), size * 10);
                assert_eq!(cache.len(), if !compact { 10 * hits } else { 0 });
                drop(store);
                (total, heights, take_frames())
            });
            ready_rx.recv().unwrap();
            let begin = Instant::now();
            let c0 = cpu();
            let mut first = 0;
            if hits > 0 {
                let mut pre = Vec::new();
                for f in &frames {
                    for e in f.tx.iter().take(hits) {
                        record(&mut pre, e);
                    }
                }
                first = framed(&mut tx, &pre);
                let mut ack = [0; 8];
                tx.read_exact(&mut ack).unwrap();
                assert_eq!(u64::from_be_bytes(ack) as usize, 10 * hits);
                first += 8;
            }
            let stage = begin.elapsed().as_nanos();
            let c1 = cpu();
            let mut log = Vec::new();
            for (i, f) in frames.iter().enumerate() {
                let start = begin.elapsed().as_nanos();
                let bytes = if compact {
                    framed(&mut tx, &offer(f))
                } else {
                    framed(&mut tx, &f.full)
                };
                let mut mark = [0];
                tx.read_exact(&mut mark).unwrap();
                let mut req = 0;
                let mut response = 0;
                if mark[0] == 0 {
                    assert!(compact);
                    let mut len = [0; 2];
                    tx.read_exact(&mut len).unwrap();
                    let count = u16::from_be_bytes(len) as usize;
                    assert_eq!(count, size - hits);
                    assert!(count > 0);
                    let mut v = vec![0; count * 2];
                    tx.read_exact(&mut v).unwrap();
                    let mut resend = Vec::new();
                    for (k, item) in v.chunks_exact(2).enumerate() {
                        let ix = u16::from_be_bytes(item.try_into().unwrap()) as usize;
                        assert_eq!(ix, hits + k);
                        record(&mut resend, &f.tx[ix]);
                    }
                    req = 3 + v.len();
                    response = framed(&mut tx, &resend);
                    tx.read_exact(&mut mark).unwrap();
                }
                assert_eq!(mark[0], 1);
                let mut ack = [0; 40];
                tx.read_exact(&mut ack).unwrap();
                assert_eq!(&ack[..32], f.id);
                assert_eq!(
                    u64::from_be_bytes(ack[32..].try_into().unwrap()) as usize,
                    (i + 1).saturating_sub(6) * size
                );
                log.push([
                    bytes as u128,
                    req as u128,
                    response as u128,
                    41,
                    begin.elapsed().as_nanos() - start,
                ]);
            }
            let c2 = cpu();
            let end = begin.elapsed().as_nanos();
            let (total, heights, returning) = child.join().unwrap();
            (
                mode,
                first,
                stage,
                c1 - c0,
                end - stage,
                c2 - c1,
                total,
                heights,
                log,
                take_frames(),
                returning,
            )
        });
        let reopened = Node::open(&path, cfg.clone(), 1).unwrap();
        assert_eq!(reopened.read_active().unwrap(), expected);
        reports.push(output);
    }
    println!("[{rtt},{round},{:?},[", ids);
    for (i, (mode, first, stage, cp, wall, cw, total, heights, log, out, incoming)) in
        reports.iter().enumerate()
    {
        println!(
            "[{mode},{first},{stage},{cp},{wall},{cw},{total},{heights:?},{log:?},{out:?},{incoming:?}]{}",
            if i < 5 { "," } else { "" }
        );
    }
    println!("]]");
}
