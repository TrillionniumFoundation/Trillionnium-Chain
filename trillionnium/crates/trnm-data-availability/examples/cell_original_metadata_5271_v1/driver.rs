use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use sha2::{Digest, Sha256, Sha512};
use std::{
    collections::{BTreeMap, BTreeSet},
    error::Error,
    fs::{self, File, OpenOptions},
    io::{self, Read, Write},
    net::{IpAddr, Ipv4Addr, SocketAddr, TcpListener},
    os::unix::fs::{MetadataExt, OpenOptionsExt, PermissionsExt},
    path::Path,
    sync::atomic::Ordering,
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;
use trnm_protocol::{
    content_commitment::{
        observe_bytes, ContentClaimV1, ContentContextV1, ContentKind, ContentReadBudget,
    },
    crypto_profile::{CryptoProfile, ProfileBinding, ProfileScope},
};

#[path = "plan.rs"]
mod plan;
#[path = "run.rs"]
mod run;
#[path = "storage.rs"]
mod storage;
#[cfg(test)]
#[path = "tests.rs"]
mod tests;

type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;
type Args = BTreeMap<String, String>;
const PROFILE: &str = "original-trial-metadata-supplement-v1";
const CONTEXT_BYTES: &[u8] = include_bytes!("context_v1.json");
const CONTEXT_SHA: &str = "f084a9d42bb96036167c2cbe36e83e03b33bc2a3ac3d9979267f136b99ad84ff";
const CONTROL_SHA: &str = "22ed5087acaabac3b5d14926e7c29bf748d06c953ca8edaca3a8705372eb0752";
const EXPERIMENT: &str = "d281db4f4b309a1fcf3e199e6c87842e86a64b38c4cabccf6f6771d23d52adb3";
const CONTRACT: &str = "0a9538b0e57e5a7c40bd253b83c509161487ab4472f4fb90868f3c3300afa27a";
const ARTIFACT: &str = "334869df3f5f0436ac89ac9451eb4a129b814a50080af2fb4148e1a0c84d4d62";
const PAYLOAD_BYTES: u64 = 69_616;
const CHUNK_BYTES: u32 = 65_536;
const OPERATION_SECONDS: u64 = 120;

fn ensure(ok: bool, message: &'static str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(io::Error::other(message).into())
    }
}
fn check(deadline: Instant) -> Result<()> {
    ensure(Instant::now() < deadline, "original supplement deadline")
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
fn read_pinned(path: &Path, expected: [u8; 32], size: u64, deadline: Instant) -> Result<Vec<u8>> {
    check(deadline)?;
    ensure(size <= 1_048_576, "bounded supplement metadata")?;
    let before = fs::symlink_metadata(path)?;
    ensure(
        before.is_file() && before.len() == size && before.nlink() == 1,
        "single ordinary metadata file",
    )?;
    let mut file = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK | libc::O_CLOEXEC)
        .open(path)?;
    ensure(
        identity(&file.metadata()?) == identity(&before),
        "opened metadata identity",
    )?;
    let mut bytes = Vec::new();
    (&mut file).take(size + 1).read_to_end(&mut bytes)?;
    ensure(
        identity(&file.metadata()?) == identity(&before),
        "metadata changed while reading",
    )?;
    ensure(
        bytes.len() as u64 == size && digest(&bytes) == expected,
        "exact metadata byte pin",
    )?;
    check(deadline)?;
    Ok(bytes)
}
fn read_bounded_pinned(
    path: &Path,
    expected: [u8; 32],
    max: u64,
    deadline: Instant,
) -> Result<Vec<u8>> {
    let size = fs::symlink_metadata(path)?.len();
    ensure(size <= max, "metadata size ceiling")?;
    read_pinned(path, expected, size, deadline)
}
fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 1 << 20,
        max_logical_bytes: 1 << 19,
        max_chunk_rows: 3,
        max_manifest_rows: 3,
    }
}
fn peer_limits(deadline: Instant) -> CellBep52PeerLimitsV1 {
    CellBep52PeerLimitsV1 {
        deadline,
        request_timeout: Duration::from_secs(10),
        max_connections: 3,
        max_received_bytes: 1 << 20,
        max_sent_bytes: 1 << 20,
        max_messages: 1000,
    }
}
fn work_limits() -> CellBep52SourceWorkLimitsV1 {
    CellBep52SourceWorkLimitsV1 {
        max_chunk_loads: 12,
        max_reserved_read_bytes: 100_663_296,
        max_reserved_chunk_hash_bytes: 402_653_184,
        max_cpu_time: Duration::from_secs(5),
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
        "explicit private source or receiver address",
    )?;
    Ok(address)
}
fn operation(run: &str, plan: [u8; 32], role: &[u8]) -> Result<[u8; 32]> {
    ensure(
        !run.is_empty()
            && run.len() <= 64
            && run
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_')),
        "bounded run identity",
    )?;
    let mut input = b"TRNM/OriginalMetadata5271/operation/v1\0".to_vec();
    input.extend((run.len() as u64).to_be_bytes());
    input.extend(run.as_bytes());
    input.extend(plan);
    input.extend(role);
    Ok(digest(&input))
}

struct Timer {
    start: Instant,
    usage: libc::rusage,
}
impl Timer {
    fn usage() -> Result<libc::rusage> {
        let mut value: libc::rusage = unsafe { std::mem::zeroed() };
        if unsafe { libc::getrusage(libc::RUSAGE_SELF, &mut value) } != 0 {
            return Err(io::Error::last_os_error().into());
        }
        Ok(value)
    }
    fn start() -> Result<Self> {
        Ok(Self {
            start: Instant::now(),
            usage: Self::usage()?,
        })
    }
    fn cpu(value: libc::timeval) -> u64 {
        value.tv_sec as u64 * 1_000_000_000 + value.tv_usec as u64 * 1000
    }
    fn finish(self) -> Result<Value> {
        let after = Self::usage()?;
        Ok(json!({"wall_seconds":self.start.elapsed().as_secs_f64(),
            "user_cpu_ns":Self::cpu(after.ru_utime).checked_sub(Self::cpu(self.usage.ru_utime)).ok_or("CPU reversed")?,
            "system_cpu_ns":Self::cpu(after.ru_stime).checked_sub(Self::cpu(self.usage.ru_stime)).ok_or("CPU reversed")?,
            "process_lifetime_peak_rss_kib":after.ru_maxrss,
            "block_input_operations":after.ru_inblock-self.usage.ru_inblock,
            "block_output_operations":after.ru_oublock-self.usage.ru_oublock,
            "scope":"RUSAGE_SELF; block counts are kernel operations, not logical bytes"}))
    }
}
fn parse(args: &[String]) -> Result<(String, Args)> {
    ensure(
        !args.is_empty() && (args.len() - 1).is_multiple_of(2),
        "mode and option pairs",
    )?;
    let mut options = Args::new();
    for pair in args[1..].chunks_exact(2) {
        ensure(
            pair[0].starts_with("--") && options.insert(pair[0].clone(), pair[1].clone()).is_none(),
            "unique options",
        )?;
    }
    let required: &[&str] = match args[0].as_str() {
        "prepare" => &["--original-control", "--inputs", "--output"],
        "serve" => &[
            "--original-control",
            "--plan",
            "--plan-sha256",
            "--cache",
            "--output",
            "--bind",
            "--peer",
            "--run",
        ],
        "fetch" => &[
            "--original-control",
            "--plan",
            "--plan-sha256",
            "--output",
            "--endpoints",
            "--endpoints-sha256",
            "--source",
            "--run",
        ],
        "reopen" => &[
            "--original-control",
            "--plan",
            "--plan-sha256",
            "--cache",
            "--output",
        ],
        _ => return Err("only declared original-metadata supplement modes exist".into()),
    };
    ensure(
        options.len() == required.len() && required.iter().all(|k| options.contains_key(*k)),
        "exact option set",
    )?;
    Ok((args[0].clone(), options))
}
pub(super) fn main() -> Result<()> {
    let timer = Timer::start()?;
    let deadline = Instant::now() + Duration::from_secs(OPERATION_SECONDS);
    let (mode, args) = parse(&std::env::args().skip(1).collect::<Vec<_>>())?;
    let result = match mode.as_str() {
        "prepare" => plan::prepare(&args, deadline),
        "serve" => run::serve(&args, deadline),
        "fetch" => run::fetch(&args, deadline),
        "reopen" => run::reopen(&args, deadline),
        _ => unreachable!(),
    };
    let costs = timer.finish()?;
    let final_result = result.and_then(|value| {
        check(deadline)?;
        Ok(value)
    });
    match final_result {
        Ok(mut value) => {
            value["profile"] = json!(PROFILE);
            value["costs"] = costs;
            value["original_deadline_seconds"] = json!(OPERATION_SECONDS);
            value["producer_pid"] = json!(std::process::id());
            value["whole_native_operation_success_asserted"] = json!(true);
            value["authoritative_native_exit_zero_still_required"] = json!(true);
            value["model_execution"] = json!(false);
            value["publisher_authenticated"] = json!(false);
            value["filesystem_access_isolation_enforced"] = json!(false);
            value["final_use_authorized"] = json!(false);
            emit(&value)
        }
        Err(error) => {
            emit(
                &json!({"event":"metadata_supplement_failed","mode":mode,"profile":PROFILE,
                "costs":costs,"original_deadline_seconds":OPERATION_SECONDS,"error":error.to_string(),
                "producer_pid":std::process::id(),"whole_native_operation_success_asserted":false}),
            )?;
            Err(error)
        }
    }
}
