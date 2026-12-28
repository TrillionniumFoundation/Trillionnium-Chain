//! Bounded opaque artifact transport; decoding and owner authority are separate.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    error::Error,
    fs::{self, File, OpenOptions},
    io::{self, Read, Write},
    net::{IpAddr, Ipv4Addr, SocketAddr, TcpListener, TcpStream},
    path::Path,
    process::ExitCode,
    sync::atomic::{AtomicBool, Ordering},
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

#[path = "control.rs"]
mod control;
#[cfg(test)]
#[path = "tests.rs"]
mod tests;
#[path = "transport.rs"]
mod transport;

type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;
const MAX_BYTES: u64 = 16_384;
const OPERATION_TIME: Duration = Duration::from_secs(360);

fn failure(message: &'static str) -> Box<dyn Error + Send + Sync> {
    io::Error::other(message).into()
}

fn ensure(value: bool, message: &'static str) -> Result<()> {
    if value {
        Ok(())
    } else {
        Err(failure(message))
    }
}

fn check(deadline: Instant, cancelled: &AtomicBool) -> Result<()> {
    ensure(
        !cancelled.load(Ordering::Acquire),
        "original operation cancelled",
    )?;
    ensure(Instant::now() < deadline, "original operation deadline")
}

fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 64 << 20,
        max_logical_bytes: 32 << 20,
        max_chunk_rows: 128,
        max_manifest_rows: 64,
    }
}

fn write_new(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    let parent = path
        .parent()
        .filter(|value| !value.as_os_str().is_empty())
        .unwrap_or(Path::new("."));
    File::open(parent)?.sync_all()?;
    Ok(())
}

fn emit(value: &Value) -> Result<()> {
    let mut output = io::stdout().lock();
    serde_json::to_writer(&mut output, value)?;
    output.write_all(b"\n")?;
    output.flush()?;
    Ok(())
}

fn run_id(value: &str) -> Result<()> {
    ensure(
        !value.is_empty()
            && value.len() <= 64
            && value
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'-' | b'_')),
        "bounded explicit run identity",
    )
}

fn address(value: &str) -> Result<Ipv4Addr> {
    let address: Ipv4Addr = value.parse()?;
    ensure(
        address.is_private() || address.is_loopback(),
        "explicit private or loopback interface",
    )?;
    Ok(address)
}

fn operation(id: &str, pin: [u8; 32], role: &[u8]) -> [u8; 32] {
    let mut hash = Sha256::new();
    hash.update(b"TRNM/single-artifact-byte-operation/v1\0");
    hash.update((id.len() as u64).to_be_bytes());
    hash.update(id.as_bytes());
    hash.update(pin);
    hash.update(role);
    hash.finalize().into()
}

fn wire(usage: &CellBep52PeerUsageV1) -> Value {
    json!({"connections":usage.connection_attempts, "received_bytes":usage.received_bytes,
        "sent_bytes":usage.sent_bytes, "received_messages":usage.received_messages,
        "sent_messages":usage.sent_messages, "refused_connections":usage.refused_connections,
        "completed_fetches":usage.completed_fetches,
        "dht_query_attempts":usage.dht_query_attempts,
        "refused_dht_queries":usage.refused_dht_queries})
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Expected {
    sha: [u8; 32],
    bytes: u64,
}

impl Expected {
    fn parse(sha: &str, bytes: &str) -> Result<Self> {
        let value = Self {
            sha: parse_digest(sha)?,
            bytes: bytes.parse()?,
        };
        value.validate()?;
        Ok(value)
    }

    fn validate(self) -> Result<()> {
        ensure(
            (1..=MAX_BYTES).contains(&self.bytes),
            "single-artifact byte bound",
        )
    }
}

fn artifact_context(expected: Expected) -> CellContextV1 {
    let tag = |bytes: &[u8]| <[u8; 32]>::from(Sha256::digest(bytes));
    CellContextV1 {
        family: "opaque-artifact-byte-pilot-v1".into(),
        base: expected.sha,
        parent: tag(b"opaque-artifact/no-model-parent/v1"),
        tokenizer: tag(b"opaque-artifact/no-tokenizer/v1"),
        layout: tag(b"opaque-artifact/unchanged-file-bytes/v1"),
        runtime: tag(b"opaque-artifact/external-decoder-is-separate/v1"),
    }
}

fn local_limits(deadline: Instant) -> CellReleaseLimitsV1 {
    CellReleaseLimitsV1 {
        max_payload_bytes: MAX_BYTES,
        max_chunks: 1,
        deadline,
    }
}

fn peer_owner(
    run: &str,
    pin: [u8; 32],
    role: &[u8],
    deadline: Instant,
) -> Result<CellBep52PeerSessionV1> {
    Ok(CellBep52PeerSessionV1::new(
        operation(run, pin, role),
        CellBep52PeerLimitsV1 {
            deadline,
            request_timeout: Duration::from_secs(10),
            max_connections: 1,
            max_received_bytes: 1 << 20,
            max_sent_bytes: 1 << 20,
            max_messages: 256,
        },
    )?)
}

fn read_expected(
    path: &Path,
    expected: Expected,
    deadline: Instant,
    cancelled: &AtomicBool,
) -> Result<Vec<u8>> {
    expected.validate()?;
    check(deadline, cancelled)?;
    // Refuse existing FIFOs, sockets, directories and symlinks before open.
    // This is not a defense against concurrent path replacement or a way to
    // interrupt kernel I/O; retain the check on the opened file descriptor.
    ensure(
        fs::symlink_metadata(path)?.file_type().is_file(),
        "artifact input path is a regular file",
    )?;
    let file = File::open(path)?;
    ensure(file.metadata()?.is_file(), "artifact is a regular file")?;
    let mut bytes = Vec::new();
    file.take(expected.bytes + 1).read_to_end(&mut bytes)?;
    ensure(
        bytes.len() as u64 == expected.bytes,
        "independent artifact length",
    )?;
    ensure(
        <[u8; 32]>::from(Sha256::digest(&bytes)) == expected.sha,
        "independent artifact digest",
    )?;
    check(deadline, cancelled)?;
    Ok(bytes)
}

const HELP: &str = "cell_artifact_transport_v1 prepare INPUT_FILE ARTIFACT_SHA256 ARTIFACT_BYTES NEW_SOURCE_ROOT\n\
serve SOURCE_ROOT CONTROL_SHA256 NEW_ENDPOINTS_JSON RUN_ID BIND_IPV4 ALLOWED_PEER_IPV4\n\
fetch CONTROL_JSON CONTROL_SHA256 ENDPOINTS_JSON ENDPOINTS_SHA256 RUN_ID SOURCE_IPV4 ARTIFACT_SHA256 ARTIFACT_BYTES NEW_DESTINATION_ROOT\n\
readback CONTROL_JSON CONTROL_SHA256 CACHE_SQLITE ARTIFACT_SHA256 ARTIFACT_BYTES RUN_ID NEW_OUTPUT_ROOT\n\
One opaque artifact of at most 16384 bytes; external native decoding is a separate result.";

fn run_cli(args: &[String]) -> Result<Value> {
    let deadline = Instant::now() + OPERATION_TIME;
    match args.get(1).map(String::as_str) {
        Some("prepare") if args.len() == 6 => transport::prepare(
            Path::new(&args[2]),
            Expected::parse(&args[3], &args[4])?,
            Path::new(&args[5]),
            deadline,
        ),
        Some("serve") if args.len() == 8 => transport::serve(
            transport::Serve {
                root: Path::new(&args[2]),
                pin: parse_digest(&args[3])?,
                endpoints: Path::new(&args[4]),
                run: &args[5],
                bind: address(&args[6])?,
                peer: address(&args[7])?,
            },
            deadline,
        ),
        Some("fetch") if args.len() == 11 => transport::fetch(
            transport::Fetch {
                control: Path::new(&args[2]),
                pin: parse_digest(&args[3])?,
                endpoints: Path::new(&args[4]),
                endpoints_pin: parse_digest(&args[5])?,
                run: &args[6],
                source: address(&args[7])?,
                expected: Expected::parse(&args[8], &args[9])?,
                output: Path::new(&args[10]),
            },
            deadline,
        ),
        Some("readback") if args.len() == 9 => transport::readback(
            transport::Readback {
                control: Path::new(&args[2]),
                pin: parse_digest(&args[3])?,
                cache: Path::new(&args[4]),
                expected: Expected::parse(&args[5], &args[6])?,
                run: &args[7],
                output: Path::new(&args[8]),
            },
            deadline,
        ),
        _ => Err(failure(
            "exact command and argument count required; see --help",
        )),
    }
}

pub(super) fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().collect();
    if args.len() == 1 || (args.len() == 2 && args[1] == "--help") {
        println!("{HELP}");
        return ExitCode::SUCCESS;
    }
    match run_cli(&args).and_then(|result| emit(&result)) {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("cell_artifact_transport_v1: {error}");
            ExitCode::FAILURE
        }
    }
}
