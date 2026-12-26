//! Explicit single-invocation complete-version acquisition, without selection.
//! CBM2, TCV1 and the existing release owner retain their original meanings.

use super::{Args, Result};

pub(super) fn fetch(args: &mut Args) -> Result<()> {
    #[cfg(unix)]
    {
        unix::fetch(args)
    }
    #[cfg(not(unix))]
    {
        let _ = args;
        Err(trnm_data_availability::cell::CellErrorV1::Invalid(
            "BEP52 release CLI descriptor IO unsupported",
        )
        .into())
    }
}

#[cfg(unix)]
mod unix {
    use super::{Args, Result};
    use serde::Deserialize;
    use serde_json::json;
    use std::{
        collections::BTreeSet,
        fs::{self, File, OpenOptions},
        io::{Read, Write},
        net::SocketAddr,
        os::unix::fs::OpenOptionsExt,
        path::{Path, PathBuf},
        time::{Duration, Instant},
    };
    use trnm_data_availability::cell::{
        digest_hex, parse_digest, CellBep52ReleaseLimitsV2, CellBep52ReleaseParallelPeersV1,
        CellBep52ReleasePlanV2, CellBep52ReleaseSessionV2, CellBep52StorageBindingV2,
        CellBep52StorageParallelismV1, CellBep52StorageRequestWindowV1, CellContextV1, CellErrorV1,
        CellFileRoleV1, CellLoaderContextV1, CellStoreV1, CellVersionLoaderContextV1,
        CellVersionManifestV1, CELL_BEP52_RELEASE_PARALLEL_PROFILE_V1,
        CELL_BEP52_RELEASE_PROFILE_V2, MAX_CELL_BEP52_RELEASE_CHUNKS_V2,
        MAX_CELL_BEP52_RELEASE_PAYLOAD_V2, MAX_CELL_BEP52_STORAGE_MAPPING_BYTES_V2,
        MAX_CELL_VERSION_BYTES_V1,
    };

    const OWNER_INPUT_SCHEMA: &str = "trnm.cell.bep52.release-cli-input.v1";
    const MAX_OWNER_INPUT_BYTES: usize = 1024 * 1024;

    // Bounded local CLI views of existing owner inputs, not peer protocol,
    // signatures, adoption policy or use authority.
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct OwnerInput {
        schema: String,
        model: LoaderInput,
        environment: LoaderInput,
        members: Vec<MemberInput>,
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct LoaderInput {
        closure_id: String,
        context: ContextInput,
        selected_generation: u64,
        loader_profile: String,
        required_roles: Vec<String>,
        max_payload_bytes: u64,
        max_chunks: u64,
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct ContextInput {
        family: String,
        base: String,
        parent: String,
        tokenizer: String,
        layout: String,
        runtime: String,
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct MemberInput {
        manifest: String,
        mapping: String,
        mapping_file: PathBuf,
        peers: Vec<String>,
    }

    impl LoaderInput {
        fn decode(self) -> Result<CellLoaderContextV1> {
            let roles = self
                .required_roles
                .iter()
                .map(|role| match role.as_str() {
                    "base" => Ok(CellFileRoleV1::Base),
                    "tokenizer" => Ok(CellFileRoleV1::Tokenizer),
                    "preprocessor" => Ok(CellFileRoleV1::Preprocessor),
                    "adapter" => Ok(CellFileRoleV1::Adapter),
                    "router" => Ok(CellFileRoleV1::Router),
                    "configuration" => Ok(CellFileRoleV1::Configuration),
                    _ => Err(CellErrorV1::Invalid("BEP52 release required role")),
                })
                .collect::<std::result::Result<Vec<_>, _>>()?;
            Ok(CellLoaderContextV1 {
                closure_id: parse_digest(&self.closure_id)?,
                context: CellContextV1 {
                    family: self.context.family,
                    base: parse_digest(&self.context.base)?,
                    parent: parse_digest(&self.context.parent)?,
                    tokenizer: parse_digest(&self.context.tokenizer)?,
                    layout: parse_digest(&self.context.layout)?,
                    runtime: parse_digest(&self.context.runtime)?,
                },
                selected_generation: self.selected_generation,
                loader_profile: parse_digest(&self.loader_profile)?,
                required_roles: roles,
                max_payload_bytes: self.max_payload_bytes,
                max_chunks: self.max_chunks,
            })
        }
    }

    struct Parallel {
        policy: CellBep52StorageParallelismV1,
        max_peers: usize,
        window: usize,
    }

    impl Parallel {
        fn parse(args: &mut Args) -> Result<Option<Self>> {
            let Some(profile) = args.0.remove("--member-profile") else {
                return Ok(None);
            };
            if profile != CELL_BEP52_RELEASE_PARALLEL_PROFILE_V1 {
                return Err(CellErrorV1::Invalid("BEP52 release member profile").into());
            }
            let max_peers = args.take("--max-peers")?.parse()?;
            let window = args.take("--request-window")?.parse()?;
            let policy = CellBep52StorageParallelismV1::new(
                max_peers,
                CellBep52StorageRequestWindowV1::new(window)?,
            )?;
            Ok(Some(Self {
                policy,
                max_peers,
                window,
            }))
        }
    }

    pub(super) fn fetch(args: &mut Args) -> Result<()> {
        let started = Instant::now();
        if args.take("--experimental-profile")? != CELL_BEP52_RELEASE_PROFILE_V2 {
            return Err(CellErrorV1::Invalid("BEP52 release experimental profile").into());
        }
        let version_path = PathBuf::from(args.take("--version-file")?);
        let version_pin = hex_array::<64>(&args.take("--version")?)?;
        let plan_pin = hex_array::<64>(&args.take("--plan")?)?;
        let owner_path = PathBuf::from(args.take("--owner-file")?);
        let operation = parse_digest(&args.take("--operation")?)?;
        let peer_id = hex_array::<20>(&args.take("--peer-id")?)?;
        let store_path = PathBuf::from(args.take("--store")?);
        let output = PathBuf::from(args.take("--output")?);
        if store_path == output {
            return Err(CellErrorV1::Invalid("BEP52 release cache/output path alias").into());
        }
        let cache_config = args.cache_config()?;
        let timeout = args.fetch_timeout()?;
        if timeout.is_zero() || timeout > Duration::from_secs(86_400) {
            return Err(CellErrorV1::Invalid("BEP52 release original deadline").into());
        }
        let deadline = started
            .checked_add(timeout)
            .ok_or(CellErrorV1::Invalid("BEP52 release deadline overflow"))?;
        let limits = CellBep52ReleaseLimitsV2 {
            deadline,
            request_timeout: Duration::from_millis(args.take("--request-ms")?.parse()?),
            max_connections: args.take("--max-connections")?.parse()?,
            max_received_bytes: args.take("--max-received-bytes")?.parse()?,
            max_sent_bytes: args.take("--max-sent-bytes")?.parse()?,
            max_messages: args.take("--max-messages")?.parse()?,
            max_readback_bytes: args.take("--max-readback-bytes")?.parse()?,
            max_readback_chunks: args.take("--max-readback-chunks")?.parse()?,
            max_readback_attempts: 1,
        };
        let parallel = Parallel::parse(args)?;
        args.finish()?;
        let store_path = destination(&store_path, deadline)?;
        let output = destination(&output, deadline)?;
        for suffix in ["", "-wal", "-shm", "-journal"] {
            let mut reserved = store_path.as_os_str().to_owned();
            reserved.push(suffix);
            if output.as_path() == Path::new(&reserved) {
                return Err(CellErrorV1::Invalid("BEP52 release cache/output path alias").into());
            }
        }
        absent_output(&output)?;
        let owner: OwnerInput =
            serde_json::from_slice(&read_file(&owner_path, MAX_OWNER_INPUT_BYTES, deadline)?)?;
        if owner.schema != OWNER_INPUT_SCHEMA {
            return Err(CellErrorV1::Invalid("BEP52 release owner input schema").into());
        }
        let model = owner.model.decode()?;
        let environment = owner.environment.decode()?;
        let expected = CellVersionLoaderContextV1 {
            commitment: version_pin,
            model: &model,
            environment: &environment,
        };
        let wire = read_file(&version_path, MAX_CELL_VERSION_BYTES_V1, deadline)?;
        let version = CellVersionManifestV1::decode(&wire)?;
        version.verify_for_loader(&expected)?;
        if owner.members.len() != version.manifests().len() {
            return Err(CellErrorV1::Invalid("BEP52 release complete member count").into());
        }
        let payload_bytes: u64 = version.manifests().iter().map(|m| m.size()).sum();
        let chunks: u64 = version
            .manifests()
            .iter()
            .map(|m| m.chunks().len() as u64)
            .sum();
        if payload_bytes > MAX_CELL_BEP52_RELEASE_PAYLOAD_V2
            || chunks > MAX_CELL_BEP52_RELEASE_CHUNKS_V2
        {
            return Err(CellErrorV1::Invalid("BEP52 complete release profile bound").into());
        }
        let mut bindings = Vec::with_capacity(owner.members.len());
        let mut endpoints = Vec::with_capacity(owner.members.len());
        for (member, manifest) in owner.members.iter().zip(version.manifests()) {
            check_deadline(deadline)?;
            let manifest_pin = parse_digest(&member.manifest)?;
            if manifest_pin != manifest.id() || !member.mapping_file.is_absolute() {
                return Err(CellErrorV1::Invalid("BEP52 release member identity/path").into());
            }
            let peers = parse_peers(&member.peers)?;
            if parallel
                .as_ref()
                .is_some_and(|schedule| peers.len() > schedule.max_peers)
            {
                return Err(CellErrorV1::Invalid("BEP52 release member peer budget").into());
            }
            let mapping_pin = parse_digest(&member.mapping)?;
            let mapping = read_file(
                &member.mapping_file,
                MAX_CELL_BEP52_STORAGE_MAPPING_BYTES_V2,
                deadline,
            )?;
            // The complete version already checked both independent contexts.
            // Never learn owner pins from peer metadata or a computed digest.
            let context = if version
                .model()
                .closure()
                .release()
                .cells()
                .binary_search(&manifest_pin)
                .is_ok()
            {
                &model.context
            } else {
                &environment.context
            };
            bindings.push(CellBep52StorageBindingV2::from_pinned_mapping(
                manifest,
                manifest_pin,
                context,
                mapping_pin,
                &mapping,
            )?);
            endpoints.push(peers);
        }
        let plan = CellBep52ReleasePlanV2::new(version, &expected, bindings)?;
        // Exactly one owner, before writable cache open or network access.
        // A new invocation is a new reservation, even for the same operation.
        let mut session =
            CellBep52ReleaseSessionV2::new(operation, &plan, plan_pin, &expected, limits)?;
        let mut members = Vec::new();
        let mut stage = "cache-open";
        let mut failed_member = None;
        let mut marker_linked = false;
        let outcome: Result<()> = (|| {
            check_deadline(deadline)?;
            let store = CellStoreV1::open(&store_path, cache_config)?;
            stage = "fetch-member";
            for (index, peers) in endpoints.iter().enumerate() {
                failed_member = Some(index);
                let (fetched, stats) = if let Some(schedule) = &parallel {
                    let result = session.fetch_member_parallel(
                        &store,
                        index,
                        plan_pin,
                        &expected,
                        CellBep52ReleaseParallelPeersV1 {
                            endpoints: peers,
                            local_peer_id: peer_id,
                            policy: schedule.policy,
                        },
                    )?;
                    let stats = json!({
                        "peak_active_peers": result.peak_active_peers,
                        "peak_staged_payload_bytes": result.peak_staged_payload_bytes,
                        "supplying_endpoints": result.fetch.supplying_peers.len(),
                    });
                    (result.fetch, Some(stats))
                } else {
                    (
                        session.fetch_member(&store, index, plan_pin, &expected, peers, peer_id)?,
                        None,
                    )
                };
                let mut member = json!({
                    "manifest": digest_hex(fetched.manifest_id),
                    "cached_chunks": fetched.cached_chunks,
                    "downloaded_chunks": fetched.downloaded_chunks,
                    "downloaded_bytes": fetched.downloaded_bytes,
                });
                if let Some(stats) = stats {
                    member["parallel"] = stats;
                }
                members.push(member);
            }
            failed_member = None;
            stage = "complete-readback";
            session.verify_complete(&store, plan_pin, &expected)?;
            stage = "marker-publication";
            publish_marker(&wire, &output, deadline, &mut marker_linked)?;
            stage = "complete";
            Ok(())
        })();
        let usage = session.usage();
        let readback = session.readback_usage();
        let mut report = json!({
            "schema": "trnm.cell.bep52.release-fetch.v1",
            "profile": CELL_BEP52_RELEASE_PROFILE_V2,
            "experimental": true,
            "reservation_scope": "single-invocation",
            "operation": digest_hex(session.operation_id()),
            "version": hex(&version_pin),
            "plan": hex(&plan_pin),
            "success": outcome.is_ok(),
            "stage": stage,
            "error": outcome.as_ref().err().map(ToString::to_string),
            "failed_member": failed_member,
            "members": members,
            "payload_bytes": plan.payload_bytes(),
            "chunks": plan.chunks(),
            "elapsed_ms": started.elapsed().as_millis(),
            "usage": {
                "connection_attempts": usage.connection_attempts,
                "dht_query_attempts": usage.dht_query_attempts,
                "received_bytes": usage.received_bytes,
                "sent_bytes": usage.sent_bytes,
                "received_messages": usage.received_messages,
                "sent_messages": usage.sent_messages,
                "refused_connections": usage.refused_connections,
                "refused_dht_queries": usage.refused_dht_queries,
                "completed_fetches": usage.completed_fetches,
            },
            "readback": {
                "reserved_bytes": readback.reserved_bytes,
                "reserved_chunks": readback.reserved_chunks,
                "attempts": readback.attempts,
                "completed": readback.completed,
            },
            "refusals": session.refusals().iter().map(|(peer, error)| {
                json!({"peer": peer.to_string(), "error": error})
            }).collect::<Vec<_>>(),
            "content_verified": readback.completed == 1,
            "marker_linked": marker_linked,
            "selection_authority": false,
            "typed_load_authority": false,
            "use_authority": false,
            "funding_authority": false,
            "production_activation": false,
        });
        if let Some(schedule) = parallel {
            report["schema"] = json!("trnm.cell.bep52.release-fetch-parallel.v1");
            report["member_profile"] = json!(CELL_BEP52_RELEASE_PARALLEL_PROFILE_V1);
            report["max_peers"] = json!(schedule.max_peers);
            report["request_window"] = json!(schedule.window);
        }
        let mut stdout = std::io::stdout().lock();
        serde_json::to_writer(&mut stdout, &report)?;
        writeln!(stdout)?;
        outcome
    }

    fn parse_peers(values: &[String]) -> Result<Vec<SocketAddr>> {
        if values.len() > 8 {
            return Err(CellErrorV1::Invalid("BEP52 storage endpoint count/duplicates").into());
        }
        let peers = values
            .iter()
            .map(|value| value.parse::<SocketAddr>())
            .collect::<std::result::Result<Vec<_>, _>>()?;
        if peers.iter().collect::<BTreeSet<_>>().len() != peers.len()
            || peers.iter().any(|peer| {
                peer.port() == 0 || peer.ip().is_unspecified() || peer.ip().is_multicast()
            })
        {
            return Err(CellErrorV1::Invalid("BEP52 storage explicit endpoint").into());
        }
        Ok(peers)
    }

    fn hex_array<const N: usize>(value: &str) -> Result<[u8; N]> {
        if value.len() != 2 * N || !value.bytes().all(|byte| byte.is_ascii_hexdigit()) {
            return Err(CellErrorV1::Invalid("BEP52 release hexadecimal input").into());
        }
        let mut out = [0; N];
        for (index, byte) in out.iter_mut().enumerate() {
            *byte = u8::from_str_radix(&value[2 * index..2 * index + 2], 16)?;
        }
        Ok(out)
    }

    fn hex(value: &[u8]) -> String {
        const DIGITS: &[u8; 16] = b"0123456789abcdef";
        let mut out = String::with_capacity(value.len() * 2);
        for byte in value {
            out.push(DIGITS[(byte >> 4) as usize] as char);
            out.push(DIGITS[(byte & 15) as usize] as char);
        }
        out
    }

    fn check_deadline(deadline: Instant) -> Result<()> {
        if Instant::now() >= deadline {
            Err(CellErrorV1::Invalid("BEP52 release CLI original deadline").into())
        } else {
            Ok(())
        }
    }

    fn read_file(path: &Path, maximum: usize, deadline: Instant) -> Result<Vec<u8>> {
        check_deadline(deadline)?;
        let file = OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
            .open(path)?;
        let metadata = file.metadata()?;
        if !metadata.is_file() || metadata.len() == 0 || metadata.len() > maximum as u64 {
            return Err(CellErrorV1::Invalid("BEP52 release input size/type").into());
        }
        let mut bytes = Vec::new();
        file.take(maximum as u64 + 1).read_to_end(&mut bytes)?;
        check_deadline(deadline)?;
        if bytes.len() as u64 != metadata.len() {
            return Err(CellErrorV1::Invalid("BEP52 release input changed length").into());
        }
        Ok(bytes)
    }

    fn absent_output(path: &Path) -> Result<()> {
        match fs::symlink_metadata(path) {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
            Err(error) => Err(error.into()),
            Ok(_) => Err(CellErrorV1::Invalid("BEP52 release output already exists").into()),
        }
    }

    fn destination(path: &Path, deadline: Instant) -> Result<PathBuf> {
        check_deadline(deadline)?;
        let text = path
            .to_str()
            .ok_or(CellErrorV1::Invalid("BEP52 release destination UTF-8"))?;
        let leaf = text.rsplit('/').next().unwrap_or("");
        if leaf.is_empty() || leaf == "." || leaf == ".." {
            return Err(CellErrorV1::Invalid("BEP52 release destination filename").into());
        }
        let filename = path
            .file_name()
            .ok_or(CellErrorV1::Invalid("BEP52 release destination filename"))?;
        let parent = path
            .parent()
            .filter(|parent| !parent.as_os_str().is_empty())
            .unwrap_or(Path::new("."))
            .canonicalize()?;
        check_deadline(deadline)?;
        if !parent.is_dir() {
            return Err(CellErrorV1::Invalid("BEP52 release destination parent").into());
        }
        let destination = parent.join(filename);
        match fs::symlink_metadata(&destination) {
            Ok(metadata) if !metadata.is_file() => {
                return Err(CellErrorV1::Invalid("BEP52 release destination type").into());
            }
            Ok(_) => {}
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(error.into()),
        }
        check_deadline(deadline)?;
        // The trusted parent must remain stable; this is not a descriptor-
        // anchored defense against concurrent parent/name replacement.
        Ok(destination)
    }

    fn publish_marker(
        wire: &[u8],
        output: &Path,
        deadline: Instant,
        linked: &mut bool,
    ) -> Result<()> {
        // The caller controls this trusted parent directory. Path-based
        // publication does not defend against arbitrary concurrent renames or
        // replacement of the directory or our private temporary name.
        check_deadline(deadline)?;
        let parent = output
            .parent()
            .filter(|path| !path.as_os_str().is_empty())
            .unwrap_or(Path::new("."));
        let temporary = parent.join(format!(
            ".trnm-bep52-release-{}.partial",
            std::process::id()
        ));
        if output.file_name() == temporary.file_name() {
            return Err(CellErrorV1::Invalid("BEP52 release output is temporary name").into());
        }
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temporary)?;
        let result: Result<()> = (|| {
            file.write_all(wire)?;
            file.sync_all()?;
            check_deadline(deadline)?;
            fs::hard_link(&temporary, output)?;
            *linked = true;
            File::open(parent)?.sync_all()?;
            Ok(())
        })();
        drop(file);
        let cleanup = fs::remove_file(&temporary);
        result?;
        cleanup?;
        // A late failure cannot erase an already published exact marker.
        // Local filesystem calls are cooperative, not hard real-time I/O.
        check_deadline(deadline)
    }
}
