//! Private staging step for fetch_cell_shared.py. No release or use receipt.
#![forbid(unsafe_code)]
use std::{
    env,
    error::Error,
    fs::File,
    io::Read,
    net::SocketAddr,
    path::Path,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{
    digest_hex, fetch_cell_to_file, parse_digest, CellCacheConfigV4, CellFileRoleV1,
    CellLoaderContextV1, CellManifestV1, CellModelReleaseRootV1, CellPeerLimitsV1, CellStoreV1,
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;

fn bounded(path: &str, limit: u64) -> Result<Vec<u8>> {
    let mut bytes = Vec::new();
    File::open(path)?.take(limit + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > limit {
        return Err("metadata size".into());
    }
    Ok(bytes)
}

fn role(name: &str) -> Result<CellFileRoleV1> {
    Ok(match name {
        "base" => CellFileRoleV1::Base,
        "tokenizer" => CellFileRoleV1::Tokenizer,
        "preprocessor" => CellFileRoleV1::Preprocessor,
        "adapter" => CellFileRoleV1::Adapter,
        "router" => CellFileRoleV1::Router,
        "configuration" => CellFileRoleV1::Configuration,
        _ => return Err("unknown role".into()),
    })
}

fn main() -> Result<()> {
    let args: Vec<_> = env::args().skip(1).collect();
    // Fixed header followed by one (TCM1 file, optional address, calls, bytes) per file.
    if !(19..=271).contains(&args.len()) {
        return Err("invoke through fetch_cell_shared.py".into());
    }
    let wall: u64 = args[14].parse()?;
    if !(10..=900_000).contains(&wall) {
        return Err("finite stage deadline required".into());
    }
    let deadline = Instant::now() + Duration::from_millis(wall);
    let root = CellModelReleaseRootV1::decode(&bounded(&args[2], 2_097_152 + 565)?)?;
    let closure = root.closure();
    let expected = CellLoaderContextV1 {
        closure_id: parse_digest(&args[4])?,
        context: closure.release().context().clone(),
        loader_profile: parse_digest(&args[5])?,
        selected_generation: args[6].parse()?,
        required_roles: args[7].split(',').map(role).collect::<Result<Vec<_>>>()?,
        max_payload_bytes: args[8].parse()?,
        max_chunks: args[9].parse()?,
    };
    // The Python caller also checks the operator's six independent context fields.
    root.verify_for_loader(parse_digest(&args[3])?, &expected)?;
    let files = closure.files();
    if args.len() != 15 + 4 * files.len() {
        return Err("one route per declared file required".into());
    }
    let mut bytes = 0_u64;
    let mut chunks = 0_u64;
    let mut routes = Vec::new();
    for (file, parts) in files.iter().zip(args[15..].chunks_exact(4)) {
        let m = CellManifestV1::decode(&bounded(&parts[0], 1_048_576)?)?;
        bytes = bytes.checked_add(m.size()).ok_or("payload size")?;
        chunks = chunks
            .checked_add(m.chunks().len() as u64)
            .ok_or("positions")?;
        if m.id() != file.manifest
            || m.context() != &expected.context
            || m.payload_sha256() != file.payload_sha256
            || m.size() != file.payload_bytes
            || bytes > expected.max_payload_bytes
            || chunks > expected.max_chunks
        {
            return Err("member identity or resource bound".into());
        }
        let calls: u64 = parts[2].parse()?;
        let responses: u64 = parts[3].parse()?;
        let peers = if calls == 0 && responses == 0 && parts[1] == "-" {
            Vec::new()
        } else {
            let address: SocketAddr = parts[1].parse()?;
            if !address.ip().is_loopback() || calls == 0 || responses == 0 {
                return Err("local route with a finite allowance required".into());
            }
            vec![address]
        };
        routes.push((peers, calls, responses));
    }
    let cache = CellStoreV1::open(
        Path::new(&args[0]),
        CellCacheConfigV4 {
            max_logical_bytes: args[10].parse()?,
            max_chunk_rows: args[11].parse()?,
            max_manifest_rows: args[12].parse()?,
            max_database_bytes: args[13].parse()?,
        },
    )?;
    for (i, (file, (peers, calls, responses))) in files.iter().zip(routes).enumerate() {
        let duration = deadline.saturating_duration_since(Instant::now());
        let limits = CellPeerLimitsV1 {
            request_timeout: duration.min(Duration::from_secs(15)),
            overall_timeout: duration,
            max_cell_bytes: file.payload_bytes,
            parallelism: 1,
            max_connections: calls.max(1),
            max_response_bytes: responses,
        };
        let target = Path::new(&args[1]).join(format!("member-{i}"));
        let (m, r) = fetch_cell_to_file(&cache, file.manifest, &peers, limits, &target)?;
        if m.id() != file.manifest
            || m.context() != &expected.context
            || m.payload_sha256() != file.payload_sha256
            || m.size() != file.payload_bytes
            || r.rejected_responses != 0
            || r.connection_attempts != calls
            || r.received_response_bytes != responses
            || Instant::now() > deadline
        {
            return Err("member or transfer mismatch".into());
        }
        println!(
            concat!(
                "{{\"manifest\":\"{}\",\"bytes\":{},\"payload_sha256\":\"{}\",",
                "\"cached_chunks\":{},\"downloaded_chunks\":{},\"downloaded_bytes\":{},",
                "\"connection_attempts\":{},\"received_response_bytes\":{}}}"
            ),
            digest_hex(r.manifest_id),
            r.payload_bytes,
            digest_hex(r.payload_sha256),
            r.cached_chunks,
            r.downloaded_chunks,
            r.downloaded_bytes,
            r.connection_attempts,
            r.received_response_bytes,
        );
    }
    Ok(())
}
