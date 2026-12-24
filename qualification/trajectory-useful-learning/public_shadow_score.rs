//! Offline Q24 arithmetic on already projected public simulations.
//! No network, owner, model installation, external effect, or authority API.
//! A trusted local controller provides the expected snapshot and both clocks.
//! This process compares exact bytes. It cannot attest to their common origin.
use std::fs::File;
use std::io::{self, Read, Write};
use std::path::Path;
use std::process::ExitCode;

type Check<T> = Result<T, &'static str>;
const LIMIT: i64 = 8 << 24;
const MAX_SNAPSHOT: usize = 16384;
const MODELS: [&str; 3] = [
    "857277ad77e2584a877128cb11c1b8ff486fdfcee1d9c66a22c74c734a329dd4",
    "90d3cb6e3cfc4c05e62a6606d013bc2d07e62608afb2c86f13283ad332b22767",
    "c37717388ee41346e72cbde27910b0f3c74cebfa76d826f093731e2d652172c3",
];
const ENCODERS: [&str; 2] = [
    "4e5369b5e5bb4b04bab41d79bc77998ef38b3cf822d29a0b7be15a4342023f6b",
    "a3e5d5f0fd4f2bd7972fcb73a79aa346c2a3ad131e4149d08d1f6c991d303166",
];
const FEATURES: [&str; 2] = [
    "1308043686f1af4c572ffb46e2a70a6ecf980c5a19a70fafc1a8b7d9096bf4ed",
    "bbcbb2d0a30fbdca552eade20ef41217f9fe51dd75f178f244a1a0dc508be503",
];
const AIRLINE: &str = "reply book_reservation calculate cancel_reservation get_flight_status \
    get_reservation_details get_user_details list_all_airports search_direct_flight \
    search_onestop_flight send_certificate transfer_to_human_agents \
    update_reservation_baggages update_reservation_flights update_reservation_passengers";
const RETAIL: &str = "reply calculate cancel_pending_order exchange_delivered_order_items \
    find_user_id_by_email find_user_id_by_name_zip get_order_details get_product_details \
    get_user_details list_all_product_types modify_pending_order_address \
    modify_pending_order_items modify_pending_order_payment modify_user_address \
    return_delivered_order_items transfer_to_human_agents";

fn ensure(ok: bool, why: &'static str) -> Check<()> {
    if ok {
        Ok(())
    } else {
        Err(why)
    }
}

fn take<const N: usize>(r: &mut impl Read) -> Check<[u8; N]> {
    let mut out = [0; N];
    r.read_exact(&mut out).map_err(|_| "truncated")?;
    Ok(out)
}

fn clock(r: &mut impl Read) -> Check<u64> {
    Ok(u64::from_le_bytes(take(r)?))
}

fn snapshot(path: &Path) -> Check<Vec<u8>> {
    let file = File::open(path).map_err(|_| "missing")?;
    let mut buf = Vec::new();
    file.take((MAX_SNAPSHOT + 1) as u64)
        .read_to_end(&mut buf)
        .map_err(|_| "read")?;
    ensure(buf.len() <= MAX_SNAPSHOT, "size")?;
    Ok(buf)
}

type Head = Vec<[i32; 65]>;

struct Model {
    heads: Vec<Head>,
    until: u64,
}

fn open(raw: &[u8], request: &[u8; 75], now: u64) -> Check<Model> {
    let mut r = raw;
    ensure(take::<4>(&mut r)? == *b"HQA1", "format")?;
    let binding: [u8; 75] = take(&mut r)?;
    ensure(&binding == request, "binding")?;
    let domain = usize::from(binding[0]);
    let role = usize::from(binding[1]);
    ensure(domain < 2 && role < 3 && binding[2] == 1, "profile")?;
    ensure(binding[3..11] != [0; 8], "revision")?;
    ensure(&binding[11..] == MODELS[role].as_bytes(), "model")?;
    let since = clock(&mut r)?;
    let until = clock(&mut r)?;
    ensure(since <= now && now < until, "window")?;
    ensure(take::<1>(&mut r)? == [0], "revoked")?;
    ensure(
        take::<64>(&mut r)? == ENCODERS[domain].as_bytes(),
        "encoder",
    )?;
    ensure(
        take::<64>(&mut r)? == FEATURES[domain].as_bytes(),
        "features",
    )?;
    let vocab = [AIRLINE, RETAIL][domain].as_bytes();
    ensure(r.starts_with(vocab), "vocabulary")?;
    r = &r[vocab.len()..];
    let order: &[u8] = [b"p".as_slice(), b"r", b"ut"][role];
    ensure(take::<1>(&mut r)? == [order.len() as u8], "head count")?;
    let mut heads = Vec::new();
    for name in order {
        let width = 15 + binding[0];
        ensure(take::<3>(&mut r)? == [*name, width, 65], "head")?;
        let mut head = Vec::new();
        for _ in 0..width {
            let mut row = [0; 65];
            for x in &mut row {
                *x = i32::from_le_bytes(take(&mut r)?);
                ensure(i64::from(*x).abs() <= LIMIT, "coefficient")?;
            }
            head.push(row);
        }
        heads.push(head);
    }
    ensure(r.is_empty(), "trailing snapshot")?;
    Ok(Model { heads, until })
}

impl Model {
    fn scores(&self, bits: &[u8; 64], out: &mut Vec<u8>) -> Check<()> {
        ensure(bits.iter().all(|&bit| bit <= 1), "nonbinary")?;
        let edge = if self.heads.len() == 1 { 0 } else { bits[0] };
        let head = &self.heads[usize::from(edge)];
        let mut best = i64::MIN;
        let mut winner = 255;
        let mut logits = [0_i32; 16];
        for (i, row) in head.iter().enumerate() {
            // Q24 features are exactly 0 or 2^24. The common factor cancels.
            // |sum| <= 65 * 2^27, strictly within an i64.
            let mut sum = i64::from(row[64]);
            for j in 0..64 {
                if bits[j] == 1 {
                    sum += i64::from(row[j]);
                }
            }
            ensure(sum.abs() <= LIMIT, "output range")?;
            logits[i] = sum as i32;
            if sum > best {
                best = sum;
                winner = i as u8;
            } else if sum == best {
                winner = 255;
            }
        }
        out.extend_from_slice(&[edge, winner]);
        for logit in &logits[..head.len()] {
            out.extend_from_slice(&logit.to_le_bytes());
        }
        Ok(())
    }
}

fn run() -> Check<()> {
    let args: Vec<_> = std::env::args_os().collect();
    ensure(args.len() == 3 && args[1] != args[2], "paths")?;
    let local = Path::new(&args[1]);
    let controller = Path::new(&args[2]);
    let mut input = io::stdin().lock();
    ensure(take::<4>(&mut input)? == *b"HQS1", "request")?;
    let request = take(&mut input)?;
    let start = clock(&mut input)?;
    let count = u32::from_le_bytes(take(&mut input)?);
    ensure((1..=16384).contains(&count), "batch")?;
    let expected = snapshot(controller)?;
    ensure(snapshot(local)? == expected, "mismatch")?;
    let model = open(&expected, &request, start)?;
    let mut result = Vec::new();
    for _ in 0..count {
        model.scores(&take(&mut input)?, &mut result)?;
    }
    // The synchronization marker contains no scores. Do not emit partial batches.
    let mut output = io::stdout().lock();
    output
        .write_all(b"READY\n")
        .and_then(|_| output.flush())
        .map_err(|_| "output")?;
    let finish = clock(&mut input)?;
    ensure(
        input.read(&mut [0]).map_err(|_| "read")? == 0,
        "trailing request",
    )?;
    ensure(start <= finish && finish < model.until, "end clock")?;
    ensure(
        snapshot(local)? == expected && snapshot(controller)? == expected,
        "changed",
    )?;
    output
        .write_all(&result)
        .and_then(|_| output.flush())
        .map_err(|_| "output")
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(why) => {
            eprintln!("{why}");
            ExitCode::from(2)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ties_abstain_per_row_and_a_later_maximum_wins() {
        for width in [15, 16] {
            let mut head = vec![[0; 65]; width];
            head[width - 1][1] = 1;
            let model = Model {
                heads: vec![head],
                until: 10,
            };
            let mut bits = [0; 64];
            let mut bytes = Vec::new();
            model.scores(&bits, &mut bytes).unwrap();
            let pos = bytes.len();
            bits[1] = 1;
            model.scores(&bits, &mut bytes).unwrap();
            assert_eq!((bytes[1], bytes[pos + 1]), (255, (width - 1) as u8));
        }
    }

    #[test]
    fn signed_endpoints_and_accumulation_do_not_wrap() {
        for sign in [-1, 1] {
            let mut head = vec![[0; 65]; 15];
            head[0] = [sign * LIMIT as i32; 65];
            let model = Model {
                heads: vec![head],
                until: 10,
            };
            let mut out = Vec::new();
            model.scores(&[0; 64], &mut out).unwrap();
            let prior = out.clone();
            assert_eq!(model.scores(&[1; 64], &mut out), Err("output range"));
            assert_eq!(out, prior);
            assert_eq!(model.scores(&[2; 64], &mut out), Err("nonbinary"));
        }
    }
}
