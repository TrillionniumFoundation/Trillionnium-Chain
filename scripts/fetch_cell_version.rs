//! Local research client for a privately staged, independently pinned TCV1.
//! Never execute, install or choose the contents of a received environment.
#![forbid(unsafe_code)]
use serde::Deserialize;
use serde_json::json;
use std::{
    env,
    error::Error,
    fs::{self, File},
    io::Read,
    net::SocketAddr,
    path::Path,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{
    digest_hex, fetch_cell_to_file, fetch_complete_version, parse_digest, CellCacheConfigV4,
    CellContextV1, CellFetchTransportV2, CellFileRoleV1, CellLoaderContextV1, CellPeerLimitsV1,
    CellReleaseFetchLimitsV1, CellReleaseFetchOptionsV2, CellReleaseLimitsV1, CellStoreV1,
    CellVersionLoaderContextV1, CellVersionManifestV1, MAX_CELL_VERSION_BYTES_V1,
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct View {
    family: String,
    base: String,
    parent: String,
    tokenizer: String,
    layout: String,
    runtime: String,
    closure: String,
    loader_profile: String,
    loader_generation: u64,
    required_roles: Vec<String>,
    max_bytes: u64,
    max_chunks: u64,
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

impl View {
    fn pins(&self) -> Result<CellLoaderContextV1> {
        Ok(CellLoaderContextV1 {
            closure_id: parse_digest(&self.closure)?,
            context: CellContextV1 {
                family: self.family.clone(),
                base: parse_digest(&self.base)?,
                parent: parse_digest(&self.parent)?,
                tokenizer: parse_digest(&self.tokenizer)?,
                layout: parse_digest(&self.layout)?,
                runtime: parse_digest(&self.runtime)?,
            },
            selected_generation: self.loader_generation,
            loader_profile: parse_digest(&self.loader_profile)?,
            required_roles: self
                .required_roles
                .iter()
                .map(|s| role(s))
                .collect::<Result<_>>()?,
            max_payload_bytes: self.max_bytes,
            max_chunks: self.max_chunks,
        })
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Plan {
    commitment_sha512: String,
    model_root: String,
    model: View,
    environment: View,
    cache_max_bytes: u64,
    cache_max_chunks: u64,
    cache_max_manifests: u64,
    cache_max_db_bytes: u64,
    max_requests: u64,
    max_requests_per_connection: u64,
    max_connections: u64,
    max_response_bytes: u64,
    overall_ms: u64,
    request_ms: u64,
}

fn bounded(path: &str, limit: usize) -> Result<Vec<u8>> {
    let mut raw = Vec::new();
    File::open(path)?
        .take(limit as u64 + 1)
        .read_to_end(&mut raw)?;
    if raw.len() > limit {
        return Err("metadata size".into());
    }
    Ok(raw)
}

fn main() -> Result<()> {
    let begin = Instant::now();
    let args: Vec<_> = env::args().skip(1).collect();
    if !(4..=12).contains(&args.len()) {
        return Err("usage: fetch_cell_version PLAN.json VERSION.tcv STORE NEW_STAGE [LOOPBACK_IP:PORT ...]".into());
    }
    let plan: Plan = serde_json::from_slice(&bounded(&args[0], 65536)?)?;
    let peers: Vec<SocketAddr> = args[4..]
        .iter()
        .map(|s| s.parse())
        .collect::<std::result::Result<_, _>>()?;
    if peers.iter().any(|a| !a.ip().is_loopback() || a.port() == 0)
        || !(10..=900000).contains(&plan.overall_ms)
    {
        return Err("finite local plan required".into());
    }
    let deadline = begin + Duration::from_millis(plan.overall_ms);
    let model = plan.model.pins()?;
    let environment = plan.environment.pins()?;
    let mut commitment = [0_u8; 64];
    if plan.commitment_sha512.len() != 128 || !plan.commitment_sha512.is_ascii() {
        return Err("commitment length".into());
    }
    commitment[..32].copy_from_slice(&parse_digest(&plan.commitment_sha512[..64])?);
    commitment[32..].copy_from_slice(&parse_digest(&plan.commitment_sha512[64..])?);
    let expected = CellVersionLoaderContextV1 {
        commitment,
        model: &model,
        environment: &environment,
    };
    let version = CellVersionManifestV1::decode(&bounded(&args[1], MAX_CELL_VERSION_BYTES_V1)?)?;
    version.verify_for_loader(&expected)?;
    version
        .model()
        .verify_for_loader(parse_digest(&plan.model_root)?, &model)?;
    let peer = CellPeerLimitsV1 {
        request_timeout: Duration::from_millis(plan.request_ms),
        overall_timeout: Duration::from_millis(plan.overall_ms),
        max_cell_bytes: version
            .manifests()
            .iter()
            .map(|m| m.size())
            .max()
            .ok_or("empty version")?,
        parallelism: 1,
        max_connections: plan.max_connections,
        max_response_bytes: if peers.is_empty() {
            0
        } else {
            plan.max_response_bytes
        },
    };
    let options = CellReleaseFetchOptionsV2 {
        limits: CellReleaseFetchLimitsV1 {
            peer,
            release: CellReleaseLimitsV1 {
                max_payload_bytes: model
                    .max_payload_bytes
                    .checked_add(environment.max_payload_bytes)
                    .ok_or("payload limit")?,
                max_chunks: model
                    .max_chunks
                    .checked_add(environment.max_chunks)
                    .ok_or("chunk limit")?,
                deadline,
            },
        },
        transport: CellFetchTransportV2::PersistentRarestFirstV3 {
            max_requests: plan.max_requests,
            max_requests_per_connection: plan.max_requests_per_connection,
        },
    };
    options.validate()?;
    let stage = Path::new(&args[3]);
    fs::create_dir(stage)?;
    let store = CellStoreV1::open(
        Path::new(&args[2]),
        CellCacheConfigV4 {
            max_logical_bytes: plan.cache_max_bytes,
            max_database_bytes: plan.cache_max_db_bytes,
            max_chunk_rows: plan.cache_max_chunks,
            max_manifest_rows: plan.cache_max_manifests,
        },
    )?;
    let observation = fetch_complete_version(&store, &version, &expected, &peers, options, None)?;
    let verified = Instant::now();
    let readback = observation.readback();
    let transport = observation.transport();
    let mut members = Vec::new();
    for (scope, closure) in [
        ("model", version.model().closure()),
        ("environment", version.environment()),
    ] {
        for (i, file) in closure.files().iter().enumerate() {
            let left = deadline.saturating_duration_since(Instant::now());
            let limits = CellPeerLimitsV1 {
                overall_timeout: left,
                request_timeout: left.min(peer.request_timeout),
                max_connections: 1,
                max_response_bytes: 0,
                max_cell_bytes: file.payload_bytes,
                ..peer
            };
            let name = format!("{scope}-{i}");
            let (m, r) =
                fetch_cell_to_file(&store, file.manifest, &[], limits, &stage.join(&name))?;
            if m.id() != file.manifest
                || m.context() != closure.release().context()
                || m.payload_sha256() != file.payload_sha256
                || m.size() != file.payload_bytes
                || r.connection_attempts != 0
                || r.received_response_bytes != 0
                || r.downloaded_bytes != 0
                || r.cached_chunks != m.chunks().len()
                || Instant::now() >= deadline
            {
                return Err("offline stage identity, traffic or deadline".into());
            }
            members.push(
                json!({"file":name,"path":file.path,"manifest":digest_hex(m.id()),
                "bytes":m.size(),"sha256":digest_hex(m.payload_sha256()),"chunks":m.chunks().len(),
                "role":file.role as u8,"dependencies":file.dependencies}),
            );
        }
    }
    println!(
        "{}",
        json!({
            "commitment_sha512":plan.commitment_sha512,"model_root":digest_hex(readback.model_root),
            "environment_closure":digest_hex(readback.environment_closure),"payload_bytes":readback.payload_bytes,
            "chunks":readback.chunks,"manifests":readback.manifests,"members":members,
            "cached_chunks":observation.cached_chunks(),"downloaded_chunks":observation.downloaded_chunks(),
            "downloaded_bytes":observation.downloaded_bytes(),"rejected_responses":observation.rejected_responses(),
            "supplying_peers":observation.supplying_peers().len(),"cache_only":observation.cache_only(),
            "received_response_bytes":transport.received_response_bytes,"request_attempts":transport.request_attempts,
            "connection_attempts":transport.connection_attempts,"verify_fetch_us":(verified-begin).as_micros(),
            "local_export_us":verified.elapsed().as_micros(),"selection_authority":false,
            "use_authority":false,"payment_authority":false
        })
    );
    Ok(())
}
