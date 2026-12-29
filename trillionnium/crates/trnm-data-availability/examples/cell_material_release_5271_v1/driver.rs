//! No new wire protocol, storage format, source owner or execution authority.
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    error::Error,
    fs::{self, File, OpenOptions},
    io::{self, Read, Write},
    net::{IpAddr, Ipv4Addr, SocketAddr, TcpListener},
    os::unix::fs::{MetadataExt, OpenOptionsExt, PermissionsExt},
    path::Path,
    sync::atomic::AtomicBool,
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

#[path = "member_union.rs"]
mod member_union;
#[path = "piece_union.rs"]
mod piece_union;
#[path = "plan.rs"]
mod plan;
#[path = "run.rs"]
mod run;
#[cfg(test)]
#[path = "tests.rs"]
mod tests;

type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;
const PROFILE: &str = "smollm2-135m-base-lora-5271-material-v1";
const MODEL_PROFILE: &str = "smollm2-135m-dense-base-and-absolute-lora-5271-v1";
const ENV_PROFILE: &str = "explicit-external-cpu5271-requirements-only-v1";
const BASE_SHA: &str = "5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c";
const ADAPTER_SHA: &str = "2a1c51e820c6f3d93477e11d3d91317a2aa0addcc08696e841d5d7d120c516c4";
const CHUNK_BYTES: u32 = 4 << 20;
const MAX_PAYLOAD: u64 = 512 << 20;
const MAX_CHUNKS: u64 = 256;
const OPERATION_SECONDS: u64 = 360;

struct PhaseTimer {
    started: Instant,
    before: libc::rusage,
}
impl PhaseTimer {
    fn usage() -> Result<libc::rusage> {
        // Linux process accounting, including all threads of this process.
        let mut usage: libc::rusage = unsafe { std::mem::zeroed() };
        if unsafe { libc::getrusage(libc::RUSAGE_SELF, &mut usage) } != 0 {
            return Err(io::Error::last_os_error().into());
        }
        Ok(usage)
    }
    fn start() -> Result<Self> {
        Ok(Self {
            started: Instant::now(),
            before: Self::usage()?,
        })
    }
    fn cpu_ns(value: libc::timeval) -> Result<u64> {
        let seconds = u64::try_from(value.tv_sec)?;
        let micros = u64::try_from(value.tv_usec)?;
        seconds
            .checked_mul(1_000_000_000)
            .and_then(|v| v.checked_add(micros * 1_000))
            .ok_or_else(|| "CPU observation overflow".into())
    }
    fn finish(self, name: &str, phases: &mut Vec<Value>) -> Result<()> {
        let after = Self::usage()?;
        let row = json!({"phase":name,"wall_seconds":self.started.elapsed().as_secs_f64(),
            "user_cpu_ns":Self::cpu_ns(after.ru_utime)?.checked_sub(Self::cpu_ns(self.before.ru_utime)?).ok_or("CPU counter reversed")?,
            "system_cpu_ns":Self::cpu_ns(after.ru_stime)?.checked_sub(Self::cpu_ns(self.before.ru_stime)?).ok_or("CPU counter reversed")?,
            "block_input_operations":u64::try_from(after.ru_inblock)?.checked_sub(u64::try_from(self.before.ru_inblock)?).ok_or("input counter reversed")?,
            "block_output_operations":u64::try_from(after.ru_oublock)?.checked_sub(u64::try_from(self.before.ru_oublock)?).ok_or("output counter reversed")?,
            "process_lifetime_peak_rss_kib":after.ru_maxrss,
            "io_scope":"Linux ru_inblock/ru_oublock operations; not logical payload bytes or all filesystem reads",
            "cpu_scope":"RUSAGE_SELF process CPU; no other host jobs or children"});
        emit(&json!({"event":"material_phase_observation","observation":row}))?;
        phases.push(row);
        Ok(())
    }
}

fn ensure(ok: bool, message: &'static str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(io::Error::other(message).into())
    }
}
fn check(deadline: Instant) -> Result<()> {
    ensure(
        Instant::now() < deadline,
        "original material-release deadline",
    )
}
fn digest(bytes: &[u8]) -> [u8; 32] {
    Sha256::digest(bytes).into()
}
fn pin<const N: usize>(value: &str) -> Result<[u8; N]> {
    Ok(hex::decode(value)?
        .try_into()
        .map_err(|_| "exact pin length")?)
}
fn emit(value: &Value) -> Result<()> {
    let mut out = io::stdout().lock();
    serde_json::to_writer(&mut out, value)?;
    out.write_all(b"\n")?;
    out.flush()?;
    Ok(())
}
fn write_new(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    File::open(path.parent().ok_or("output parent")?)?.sync_all()?;
    Ok(())
}
fn fresh_dir(path: &Path) -> Result<()> {
    fs::create_dir(path)?;
    fs::set_permissions(path, fs::Permissions::from_mode(0o700))?;
    Ok(())
}
fn identity(meta: &fs::Metadata) -> (u64, u64, u64, i64, i64, i64, i64) {
    (
        meta.dev(),
        meta.ino(),
        meta.len(),
        meta.mtime(),
        meta.mtime_nsec(),
        meta.ctime(),
        meta.ctime_nsec(),
    )
}
fn open_regular(path: &Path) -> Result<(File, fs::Metadata)> {
    let before = fs::symlink_metadata(path)?;
    ensure(before.is_file(), "ordinary regular input")?;
    let file = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK | libc::O_CLOEXEC)
        .open(path)?;
    let opened = file.metadata()?;
    ensure(
        opened.is_file() && identity(&before) == identity(&opened),
        "opened input identity",
    )?;
    Ok((file, opened))
}
fn unchanged(file: &File, initial: &fs::Metadata) -> Result<()> {
    let after = file.metadata()?;
    ensure(
        after.is_file() && identity(initial) == identity(&after),
        "opened input changed",
    )
}
fn bytes_pinned(path: &Path, expected: [u8; 32], max: u64) -> Result<Vec<u8>> {
    let (mut file, before) = open_regular(path)?;
    ensure(before.len() <= max, "bounded metadata file")?;
    let mut bytes = Vec::new();
    (&mut file).take(max + 1).read_to_end(&mut bytes)?;
    unchanged(&file, &before)?;
    ensure(
        bytes.len() as u64 <= max && digest(&bytes) == expected,
        "independent metadata pin",
    )?;
    Ok(bytes)
}
fn copy_pinned(
    source: &Path,
    target: &Path,
    size: u64,
    expected: [u8; 32],
    deadline: Instant,
) -> Result<()> {
    check(deadline)?;
    let (mut input, before) = open_regular(source)?;
    ensure(
        before.len() == size && size <= MAX_PAYLOAD,
        "fixed material size",
    )?;
    let mut output = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(target)?;
    let mut hash = Sha256::new();
    let mut bytes = 0u64;
    let mut buffer = vec![0; 1 << 20];
    loop {
        check(deadline)?;
        let count = input.read(&mut buffer)?;
        if count == 0 {
            break;
        }
        bytes += count as u64;
        ensure(bytes <= size, "input exceeds fixed material size")?;
        hash.update(&buffer[..count]);
        output.write_all(&buffer[..count])?;
    }
    unchanged(&input, &before)?;
    ensure(
        bytes == size && <[u8; 32]>::from(hash.finalize()) == expected,
        "fixed material digest",
    )?;
    output.sync_all()?;
    check(deadline)
}
fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 1024 << 20,
        max_logical_bytes: MAX_PAYLOAD,
        max_chunk_rows: 256,
        max_manifest_rows: 64,
    }
}
fn local_limits(deadline: Instant) -> CellReleaseLimitsV1 {
    CellReleaseLimitsV1 {
        max_payload_bytes: MAX_PAYLOAD,
        max_chunks: MAX_CHUNKS,
        deadline,
    }
}
fn limits(plan: &CellBep52ReleasePlanV2, deadline: Instant) -> CellBep52ReleaseLimitsV2 {
    CellBep52ReleaseLimitsV2 {
        deadline,
        request_timeout: Duration::from_secs(10),
        max_connections: plan.bindings().len() as u64,
        max_received_bytes: 1024 << 20,
        max_sent_bytes: 1024 << 20,
        max_messages: 100_000,
        max_readback_bytes: plan.payload_bytes(),
        max_readback_chunks: plan.chunks(),
        max_readback_attempts: 1,
    }
}
fn v3_limits(
    plan: &CellBep52ReleaseContentPlanV3,
    deadline: Instant,
) -> CellBep52ReleaseContentLimitsV3 {
    CellBep52ReleaseContentLimitsV3 {
        release: limits(plan.transport(), deadline),
        max_member_attempts: plan.transport().bindings().len() as u64,
        max_member_scan_bytes: 2 * plan.transport().payload_bytes(),
        max_member_scan_chunks: 2 * plan.transport().chunks(),
    }
}
fn wire(usage: &CellBep52PeerUsageV1) -> Value {
    json!({"connections":usage.connection_attempts,"received_bytes":usage.received_bytes,
        "sent_bytes":usage.sent_bytes,"received_messages":usage.received_messages,
        "sent_messages":usage.sent_messages,"refused_connections":usage.refused_connections,
        "completed_fetches":usage.completed_fetches,"dht_queries":usage.dht_query_attempts})
}
fn private_ip(value: &str) -> Result<Ipv4Addr> {
    let address: Ipv4Addr = value.parse()?;
    ensure(
        address.is_private() || address.is_loopback(),
        "explicit private peer address",
    )?;
    Ok(address)
}
fn operation(run: &str, control: [u8; 32], role: &[u8]) -> Result<[u8; 32]> {
    ensure(
        !run.is_empty()
            && run.len() <= 64
            && run
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_')),
        "explicit bounded run id",
    )?;
    let mut input = b"TRNM/MaterialRelease5271/operation/v1\0".to_vec();
    input.extend((run.len() as u64).to_be_bytes());
    input.extend(run.as_bytes());
    input.extend(control);
    input.extend(role);
    Ok(digest(&input))
}
fn options() -> Result<(String, BTreeMap<String, String>)> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    ensure(
        !args.is_empty() && (args.len() - 1).is_multiple_of(2),
        "mode and explicit option pairs required",
    )?;
    let mut options = BTreeMap::new();
    for pair in args[1..].chunks_exact(2) {
        ensure(
            pair[0].starts_with("--") && options.insert(pair[0].clone(), pair[1].clone()).is_none(),
            "unique named options",
        )?;
    }
    let required: &[&str] = match args[0].as_str() {
        "prepare" => &["--materials", "--runtime", "--output"],
        "warm" => &[
            "--control",
            "--control-sha256",
            "--materials",
            "--runtime",
            "--output",
        ],
        "serve" | "serve-complete" => &[
            "--control",
            "--control-sha256",
            "--root",
            "--output",
            "--bind",
            "--peer",
            "--run",
        ],
        "fetch" | "fetch-complete" => &[
            "--control",
            "--control-sha256",
            "--root",
            "--endpoints",
            "--endpoints-sha256",
            "--source",
            "--run",
        ],
        "readback" => &["--control", "--control-sha256", "--root", "--output"],
        "partition-shard" => &[
            "--control",
            "--control-sha256",
            "--union-plan",
            "--union-plan-sha256",
            "--shard",
            "--input-cache",
            "--output",
        ],
        "serve-shard" => &[
            "--control",
            "--control-sha256",
            "--union-plan",
            "--union-plan-sha256",
            "--shard",
            "--root",
            "--output",
        ],
        "fetch-union" => &[
            "--control",
            "--control-sha256",
            "--union-plan",
            "--union-plan-sha256",
            "--root",
            "--endpoints",
            "--endpoints-sha256",
        ],
        "partition-piece-union" => &[
            "--control",
            "--control-sha256",
            "--piece-plan",
            "--piece-plan-sha256",
            "--shard",
            "--input-cache",
            "--output",
        ],
        "serve-piece-union" => &[
            "--control",
            "--control-sha256",
            "--piece-plan",
            "--piece-plan-sha256",
            "--shard",
            "--root",
            "--output",
        ],
        "fetch-piece-union" => &[
            "--control",
            "--control-sha256",
            "--piece-plan",
            "--piece-plan-sha256",
            "--root",
            "--endpoints",
            "--endpoints-sha256",
        ],
        _ => return Err("only declared material-release modes exist".into()),
    };
    ensure(
        options.len() == required.len() && required.iter().all(|key| options.contains_key(*key)),
        "exact mode option set",
    )?;
    Ok((args[0].clone(), options))
}
pub(super) fn main() -> Result<()> {
    let (mode, args) = options()?;
    let deadline = Instant::now() + Duration::from_secs(OPERATION_SECONDS);
    let started = Instant::now();
    let result = match mode.as_str() {
        "prepare" => plan::prepare(&args, deadline),
        "warm" => run::warm(&args, deadline),
        "serve" => run::serve(&args, deadline),
        "fetch" => run::fetch(&args, deadline),
        "serve-complete" => run::serve_complete(&args, deadline),
        "fetch-complete" => run::fetch_complete(&args, deadline),
        "readback" => run::readback(&args, deadline),
        "partition-shard" => member_union::partition(&args, deadline),
        "serve-shard" => member_union::serve(&args, deadline),
        "fetch-union" => member_union::fetch(&args, deadline),
        "partition-piece-union" => piece_union::partition(&args, deadline),
        "serve-piece-union" => piece_union::serve(&args, deadline),
        "fetch-piece-union" => piece_union::fetch(&args, deadline),
        _ => unreachable!(),
    };
    let observation_profile = if matches!(
        mode.as_str(),
        "partition-piece-union" | "serve-piece-union" | "fetch-piece-union"
    ) {
        piece_union::PROFILE
    } else if matches!(
        mode.as_str(),
        "partition-shard" | "serve-shard" | "fetch-union"
    ) {
        member_union::PROFILE
    } else {
        PROFILE
    };
    match result {
        Ok(mut value) => {
            check(deadline)?;
            value["wall_seconds"] = json!(started.elapsed().as_secs_f64());
            value["original_deadline_seconds"] = json!(OPERATION_SECONDS);
            value["profile"] = json!(observation_profile);
            value["model_execution"] = json!(false);
            value["durable_current_or_final_use"] = json!(false);
            emit(&value)
        }
        Err(error) => {
            emit(
                &json!({"event":"material_release_failed","mode":mode,"error":error.to_string(),
            "wall_seconds":started.elapsed().as_secs_f64(),"original_deadline_seconds":OPERATION_SECONDS,
            "profile":observation_profile,"model_execution":false,"durable_current_or_final_use":false}),
            )?;
            Err(error)
        }
    }
}
