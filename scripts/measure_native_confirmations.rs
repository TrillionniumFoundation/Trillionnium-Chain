//! Positive local reads only, on a new, valueless native development ledger.
//! Build using measure_native_confirmations.py from this same directory.
#![forbid(unsafe_code)]
use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
use serde_json::{json, Value};
use std::{env, fs, time::Instant};
use trnm_pon_node::{development_public, Node, Settings};
use trnm_protocol::pon_wire::{hash, Hash, HEADER_BYTES};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
type Query = (Hash, Hash);
const CLOCK: u64 = 1_800_010_000; // native_node.rs development clock
const HEADER_BATCH: u64 = 64; // store.rs HISTORY_HEADER_BATCH
const VIEWS: [(u64, bool); 6] = [
    (64, false),
    (65, false),
    (128, false),
    (129, false),
    (129, true),
    (135, false),
];
// Exact signed_transfer test helper from the pinned native_node.rs, copied at build time.
include!("fixture.rs");

fn cpu(id: ClockId) -> Result<u64> {
    let t = clock_gettime_dynamic(DynamicClockId::Known(id))?;
    Ok(u64::try_from(t.tv_sec)? * 1_000_000_000 + u64::try_from(t.tv_nsec)?)
}
fn queue() -> Result<u64> {
    Ok(fs::read_to_string("/proc/thread-self/schedstat")?
        .split_whitespace()
        .nth(1)
        .ok_or("thread schedstat unavailable")?
        .parse()?)
}
fn high_water_kib() -> Result<u64> {
    let status = fs::read_to_string("/proc/self/status")?;
    let row = status
        .lines()
        .find_map(|s| s.strip_prefix("VmHWM:"))
        .ok_or("missing VmHWM")?;
    let parts: Vec<_> = row.split_whitespace().collect();
    if parts.len() != 2 || parts[1] != "kB" {
        return Err("unknown VmHWM unit".into());
    }
    Ok(parts[0].parse()?)
}

fn append(node: &mut Node, height: u64, queries: &mut Vec<Query>) -> Result<()> {
    let mut txs = Vec::new();
    if matches!(height, 1 | 64 | 129) {
        for i in 0..4 {
            let nonce = node.next_nonce(development_public(i)?)?;
            txs.push(signed_transfer(node.settings(), i, nonce));
        }
    }
    let packet = node.make(
        node.active()?.0,
        txs,
        development_public(0)?,
        node.settings().genesis_time() + height * 10,
        4096,
    )?;
    let block = node.admit(&packet, CLOCK)?;
    assert_eq!(block, packet.id()?);
    assert_eq!(node.activate_observed(block, CLOCK)?, block);
    for raw in &packet.transactions {
        queries.push((hash(b"tx-id", &[raw]), block));
    }
    Ok(())
}

// One ready set, one owner, one observation time. All native checks stay enabled.
// Never buffer an incoming request or share results across calls or generations.
fn measure(node: &Node, queries: &[Query], width: usize, height: u64) -> Result<(Value, Value)> {
    let before = node.history_read_counters();
    let page_count = height.div_ceil(HEADER_BATCH);
    let prior_peak = high_water_kib()?;
    let q0 = queue()?;
    let p0 = cpu(ClockId::ProcessCPUTime)?;
    let c0 = cpu(ClockId::ThreadCPUTime)?;
    let t = Instant::now();
    let mut ancestry = 0u64;
    let mut bodies = 0usize;
    let mut progress_calls = 0u64;
    let mut answers = Vec::with_capacity(queries.len());
    for group in queries.chunks(width) {
        let batch = node.confirmations_with_progress(group, CLOCK, &mut |_| {
            progress_calls += 1;
            Ok(())
        })?;
        ancestry += batch.ancestry_checked;
        bodies += batch.distinct_bodies_checked;
        answers.extend(batch.observations);
    }
    let wall = t.elapsed().as_nanos();
    let caller = cpu(ClockId::ThreadCPUTime)? - c0;
    let process = cpu(ClockId::ProcessCPUTime)? - p0;
    let runnable = queue()? - q0;
    let peak = high_water_kib()?;
    let end = node.history_read_counters();
    let visits = end.header_link_queries - before.header_link_queries;
    let bytes = end.header_trace_bytes - before.header_trace_bytes;
    let groups = queries.len().div_ceil(width) as u64;
    assert_eq!(answers.len(), queries.len());
    assert_eq!(visits, page_count * groups);
    assert_eq!(ancestry, height * groups);
    assert_eq!(bytes, (HEADER_BYTES as u64 + 32) * ancestry);
    assert!(progress_calls >= visits);
    let expected: usize = queries
        .chunks(width)
        .map(|g| {
            g.iter()
                .map(|pair| pair.1)
                .collect::<std::collections::BTreeSet<_>>()
                .len()
        })
        .sum();
    assert_eq!(bodies, expected);
    let timing = json!({"wall_ns":wall,"caller_cpu_ns":caller,"process_cpu_ns":process,
        "run_queue_ns":runnable,"prior_hwm_kib":prior_peak,"end_hwm_kib":peak,
        "checked_ancestors":ancestry,"bodies":bodies,"progress_calls":progress_calls,
        "link_queries":visits,"header_trace_bytes":bytes});
    Ok((timing, serde_json::to_value(answers)?))
}

fn view(node: &Node, jobs: &[Query], mode: &str, height: u64, reopened: bool) -> Result<Value> {
    let start = Instant::now();
    let width = match mode {
        "single" => 1,
        "body" => 4,
        "all" => jobs.len(),
        _ => return Err("unknown mode".into()),
    };
    let active = node.active()?;
    let (first, answers) = measure(node, jobs, width, height)?;
    // Independent native one-at-a-time calls check every serialized field.
    // The oracle and validation stay outside the timed windows and inside the view cost.
    let verify = Instant::now();
    let mut oracle = Vec::new();
    for (tx, block) in jobs {
        let o = node.confirmation(*tx, *block, CLOCK)?;
        assert_eq!(o.observed_height, height);
        assert_eq!(o.observed_tip, hex::encode(active.0));
        assert_eq!(o.active_generation, active.1);
        assert_eq!(o.depth, Some(height - o.included_height));
        assert_eq!(o.confirmed, height - o.included_height >= 6);
        assert!(!o.finalized && !o.execution_authority && !o.reorged);
        oracle.push(serde_json::to_value(o)?);
    }
    assert_eq!(answers, Value::Array(oracle));
    let reference = verify.elapsed().as_nanos();
    let mut warm = Vec::new();
    for _ in 0..3 {
        let (timing, repeated) = measure(node, jobs, width, height)?;
        assert_eq!(repeated, answers);
        warm.push(timing);
    }
    let state = node.stats()?;
    assert_eq!(node.active()?, active);
    assert_eq!(state["height"], height);
    assert_eq!(state["tip"], hex::encode(active.0));
    Ok(
        json!({"height":height,"reopened":reopened,"width":width,"generation":active.1,
        "tip":state["tip"],"state_root":state["state_root"],"answers":answers,
        "first":first,"reference_ns":reference,"warm":warm,"view_ns":start.elapsed().as_nanos()}),
    )
}

fn main() -> Result<()> {
    let mode = env::args().nth(1).ok_or("expected single, body or all")?;
    if !matches!(mode.as_str(), "single" | "body" | "all") {
        return Err("unknown mode".into());
    }
    let overall = Instant::now();
    let p0 = cpu(ClockId::ProcessCPUTime)?;
    let directory = tempfile::tempdir()?;
    let settings = Settings::development(None)?;
    let mut node = Node::open(directory.path(), settings.clone(), 2)?;
    let mut queries = Vec::new();
    let mut views = Vec::new();
    let mut height = 0;
    let mut boundary = overall;
    for (target, reopen) in VIEWS {
        if reopen {
            drop(node);
            node = Node::open(directory.path(), settings.clone(), 2)?;
        }
        while height < target {
            height += 1;
            append(&mut node, height, &mut queries)?;
        }
        let setup = boundary.elapsed().as_nanos();
        let mut row = view(&node, &queries, &mode, target, reopen)?;
        row["setup_ns"] = json!(setup);
        views.push(row);
        boundary = Instant::now();
    }
    drop(node);
    directory.close()?;
    let report = json!({"schema":"native-confirmation-group-cost-v1","mode":mode,"views":views,
        "clock":CLOCK,"lifecycle_ns":overall.elapsed().as_nanos(),
        "process_cpu_ns":cpu(ClockId::ProcessCPUTime)?-p0,
        "process_hwm_kib":high_water_kib()?,"production":false,"network_contact":false});
    println!("{report}");
    Ok(())
}
