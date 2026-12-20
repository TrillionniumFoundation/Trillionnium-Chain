//! Opt-in byte interoperability helper for the real Hepta artifact owner test.
//! It retains a generic Cell closure and its sealed descriptor until the
//! consumer acknowledges its existing Load and Predict calls. Optional normal
//! loopback TCP delivery remains distinct from a packaged runtime or authority.
#![forbid(unsafe_code)]

#[cfg(not(target_os = "linux"))]
fn main() -> Result<(), Box<dyn std::error::Error>> {
    Err("the sealed Cell owner bridge requires Linux".into())
}

#[cfg(target_os = "linux")]
fn main() -> Result<(), Box<dyn std::error::Error>> {
    linux::run()
}

#[cfg(target_os = "linux")]
#[path = "cell_hepta_owner_bridge_v1/p2p.rs"]
mod p2p;

#[cfg(target_os = "linux")]
mod linux {
    use std::fs::File;
    use std::io::{IoSlice, Read, Seek, Write};
    use std::mem::MaybeUninit;
    use std::os::fd::AsFd;
    use std::os::unix::net::UnixStream;
    use std::path::PathBuf;
    use std::sync::atomic::AtomicBool;
    use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

    use rustix::fs::fcntl_get_seals;
    use rustix::net::{sendmsg, SendAncillaryBuffer, SendAncillaryMessage, SendFlags};
    use serde_json::{json, Value};
    use sha2::{Digest, Sha256};
    use trnm_data_availability::cell::{
        CellCacheConfigV4, CellClosureFileV1, CellContextV1, CellFileRoleV1, CellLoaderContextV1,
        CellReleaseClosureV1, CellResidencyConfigV1, CellResidencyV1, CellSealedLoaderLimitsV1,
        CellStoreV1,
    };

    type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
    const MAX_PAYLOAD: u64 = 64 * 1024 * 1024;
    const CHUNK_BYTES: u32 = 16_384;
    const MEMBER_PATH: &str = "operator.hepttb01";
    const ACK: &[u8] = b"HEPTA-CELL-LOAD-PREDICT-ACK-v1\n";
    const DATA_PROFILE_BYTES: &[u8] = b"hepta.chain-cell.published-tabular-data-profile.v1\0HEPTTB01\0parent=manifest-empty-predecessors\0tokenizer=schema-no-tokenizer\0layout=schema-compatibility-normalization\0runtime=published-declaration\0no-runtime-package\0";
    const PARENT_DOMAIN: &[u8] = b"hepta.chain-cell.empty-predecessor-declaration.v1\0";
    const CODEC_DOMAIN: &[u8] = b"hepta.chain-cell.no-tokenizer-codec-declaration.v1\0";
    const LAYOUT_DOMAIN: &[u8] = b"hepta.chain-cell.tabular-layout-declaration.v1\0";

    fn require(value: bool, message: &'static str) -> Result<()> {
        if value {
            Ok(())
        } else {
            Err(std::io::Error::other(message).into())
        }
    }

    fn remaining(deadline: Instant) -> Result<Duration> {
        deadline
            .checked_duration_since(Instant::now())
            .filter(|duration| !duration.is_zero())
            .ok_or_else(|| {
                std::io::Error::new(std::io::ErrorKind::TimedOut, "original bridge deadline").into()
            })
    }

    /// A data-only TCD1 profile supplied by the actual Hepta publication owner.
    /// Canonical declarations use the versioned domains above followed by raw
    /// 32-byte fields. Parent appends manifest identity, u32be(0) predecessors,
    /// then a zero None tag. Codec appends schema identity, HEPTTB01, then a
    /// zero no-tokenizer tag. Layout appends schema, compatibility, normalization.
    /// These are declarations of absent dependencies, never dependency files.
    fn published_profile(
        wire: &str,
        payload_sha256: [u8; 32],
        payload_bytes: u64,
        generation: u64,
    ) -> Result<(CellContextV1, [u8; 32], Value)> {
        require(wire.len() <= 4096, "published data profile bound")?;
        let published: Value = serde_json::from_str(wire)?;
        require(
            published["schema"] == "hepta.chain-cell.published-tabular-data.v1"
                && published["publication_source"] == "original-hepta-owner-test-fixture"
                && published["payload_sha256"] == hex::encode(payload_sha256)
                && published["payload_bytes"] == payload_bytes
                && published["generation"] == generation
                && published["predecessor_count"] == 0_u64
                && published["rollback_predecessor_present"] == false
                && published["codec_magic"] == "HEPTTB01"
                && published["tokenizer_dependency_present"] == false,
            "published data profile declaration",
        )?;
        let digest = |key: &str| -> Result<[u8; 32]> {
            let value = published[key].as_str().ok_or("published profile digest")?;
            let value: [u8; 32] = hex::decode(value)?
                .try_into()
                .map_err(|_| "published profile digest length")?;
            require(value != [0; 32], "published profile nonzero digest")?;
            Ok(value)
        };
        let manifest = digest("manifest_sha256")?;
        digest("admission_sha256")?;
        let schema = digest("schema_profile_sha256")?;
        let compatibility = digest("compatibility_profile_sha256")?;
        let normalization = digest("normalization_profile_sha256")?;
        let runtime = digest("runtime_tuple_sha256")?;
        let parts_digest = |parts: &[&[u8]]| -> [u8; 32] {
            let mut hash = Sha256::new();
            for part in parts {
                hash.update(part);
            }
            hash.finalize().into()
        };
        let parent = parts_digest(&[PARENT_DOMAIN, &manifest, &0_u32.to_be_bytes(), &[0]]);
        let tokenizer = parts_digest(&[CODEC_DOMAIN, &schema, b"HEPTTB01", &[0]]);
        let layout = parts_digest(&[LAYOUT_DOMAIN, &schema, &compatibility, &normalization]);
        let profile: [u8; 32] = Sha256::digest(DATA_PROFILE_BYTES).into();
        let context = CellContextV1 {
            family: "hepta-tabular-published-data-v1".into(),
            base: payload_sha256,
            parent,
            tokenizer,
            layout,
            runtime,
        };
        let report = json!({
            "profile_sha256": hex::encode(profile),
            "parent_declaration_sha256": hex::encode(parent),
            "parent_identity_kind": "published-empty-predecessor-declaration-not-parent-file",
            "tokenizer_declaration_sha256": hex::encode(tokenizer),
            "tokenizer_identity_kind": "HEPTTB01-no-tokenizer-declaration-not-tokenizer-file",
            "layout_declaration_sha256": hex::encode(layout),
            "layout_identity_kind": "published-schema-compatibility-normalization-declaration",
            "runtime_identity_kind": "fixture-published-runtime-tuple-not-runtime-package",
            "published": published,
        });
        Ok((context, profile, report))
    }

    pub(super) fn run() -> Result<()> {
        let arguments: Vec<_> = std::env::args_os().collect();
        require(
            arguments.len() == 7 || (arguments.len() == 8 && arguments[7] == "loopback-metered-v1"),
            "expected socket, bytes, SHA256, generation, deadline-ms, profile, optional loopback-metered-v1",
        )?;
        let use_p2p = arguments.len() == 8;
        let socket = PathBuf::from(&arguments[1]);
        let expected_bytes: u64 = arguments[2]
            .to_str()
            .ok_or("payload length encoding")?
            .parse()?;
        let expected_digest: [u8; 32] =
            hex::decode(arguments[3].to_str().ok_or("digest encoding")?)?
                .try_into()
                .map_err(|_| "expected SHA256 length")?;
        let generation: u64 = arguments[4]
            .to_str()
            .ok_or("generation encoding")?
            .parse()?;
        let deadline_ms: u128 = arguments[5].to_str().ok_or("deadline encoding")?.parse()?;
        let now_ms = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis();
        let remaining_ms = deadline_ms
            .checked_sub(now_ms)
            .ok_or("bridge already expired")?;
        require(
            remaining_ms > 0 && remaining_ms <= 30_000,
            "finite original bridge deadline",
        )?;
        let deadline = Instant::now() + Duration::from_millis(remaining_ms as u64);
        require(
            (1..=MAX_PAYLOAD).contains(&expected_bytes) && generation > 0,
            "payload admission",
        )?;

        // stdin is the owner's already-open regular payload File, not a pathname
        // chosen by this helper. Only this child reads this open description.
        let mut input = File::from(std::io::stdin().as_fd().try_clone_to_owned()?);
        let metadata = input.metadata()?;
        require(
            metadata.is_file() && metadata.len() == expected_bytes,
            "owner input descriptor",
        )?;
        input.rewind()?;
        let mut bytes = Vec::new();
        input.take(expected_bytes + 1).read_to_end(&mut bytes)?;
        require(bytes.len() as u64 == expected_bytes, "owner input length")?;
        require(
            <[u8; 32]>::from(Sha256::digest(&bytes)) == expected_digest,
            "owner input identity",
        )?;
        remaining(deadline)?;

        let directory = tempfile::tempdir()?;
        let captured = directory.path().join("captured-payload.bin");
        std::fs::write(&captured, &bytes)?;
        drop(bytes);
        let cache_config = CellCacheConfigV4 {
            max_database_bytes: (expected_bytes * 2 + (8 << 20)).div_ceil(4096) * 4096,
            max_logical_bytes: expected_bytes + (1 << 20),
            max_chunk_rows: expected_bytes.div_ceil(u64::from(CHUNK_BYTES)) + 1,
            max_manifest_rows: 2,
        };
        let producer_path = directory.path().join("cell.sqlite");
        let cache = CellStoreV1::open(&producer_path, cache_config)?;
        // Bind actual published declarations. Their fixture origin and the
        // absence of a packaged runtime remain explicit in the completion.
        let (context, profile, profile_report) = published_profile(
            arguments[6].to_str().ok_or("published profile encoding")?,
            expected_digest,
            expected_bytes,
            generation,
        )?;
        remaining(deadline)?;
        let manifest = cache.pack_file(&captured, context.clone(), CHUNK_BYTES)?;
        require(
            manifest.size() == expected_bytes && manifest.payload_sha256() == expected_digest,
            "captured Cell bytes",
        )?;
        remaining(deadline)?;
        let (delivered, p2p_report) = if use_p2p {
            let (store, report) = crate::p2p::transfer(
                &producer_path,
                &cache,
                &manifest,
                &directory.path().join("receiver.sqlite"),
                cache_config,
                deadline,
            )?;
            (Some(store), Some(report))
        } else {
            (None, None)
        };
        remaining(deadline)?;
        let loader_cache = delivered.as_ref().unwrap_or(&cache);
        let closure = CellReleaseClosureV1::new(
            context.clone(),
            generation,
            profile,
            vec![0],
            vec![CellClosureFileV1 {
                path: MEMBER_PATH.into(),
                role: CellFileRoleV1::Base,
                manifest: manifest.id(),
                payload_sha256: expected_digest,
                payload_bytes: expected_bytes,
                dependencies: vec![],
            }],
        )?;
        let expected = CellLoaderContextV1 {
            closure_id: closure.id(),
            context,
            selected_generation: generation,
            loader_profile: profile,
            required_roles: vec![CellFileRoleV1::Base],
            max_payload_bytes: expected_bytes,
            max_chunks: manifest.chunks().len() as u64,
        };
        let mut residency = CellResidencyV1::new(CellResidencyConfigV1 {
            max_resident_bytes: expected_bytes,
            max_resident_closures: 1,
            max_chunk_references: manifest.chunks().len(),
        })?;
        let cancelled = AtomicBool::new(false);
        residency.prepare_cached(loader_cache, &closure, &expected, deadline, &cancelled)?;
        let bundle = residency.seal_declared_loader(
            &expected,
            CellSealedLoaderLimitsV1 {
                max_snapshot_bytes: expected_bytes,
                max_files: 1,
            },
            deadline,
            &cancelled,
        )?;
        let member = bundle.file(MEMBER_PATH, CellFileRoleV1::Base)?;
        let seals = fcntl_get_seals(member.as_fd())?;
        let mut control = UnixStream::connect(socket)?;
        control.set_read_timeout(Some(remaining(deadline)?))?;
        control.set_write_timeout(Some(remaining(deadline)?))?;
        let descriptors = [member.as_fd()];
        let mut space = [MaybeUninit::uninit(); rustix::cmsg_space!(ScmRights(1))];
        let mut ancillary = SendAncillaryBuffer::new(&mut space);
        require(
            ancillary.push(SendAncillaryMessage::ScmRights(&descriptors)),
            "descriptor control capacity",
        )?;
        let sent = sendmsg(
            &control,
            &[IoSlice::new(b"H")],
            &mut ancillary,
            SendFlags::NOSIGNAL,
        )?;
        require(sent == 1, "complete descriptor handoff")?;

        // The resident borrow, sealed bundle, cache and capture remain owned
        // throughout the wait. ACK is a test observation, never use authority.
        control.set_read_timeout(Some(remaining(deadline)?))?;
        let mut acknowledgement = [0; ACK.len()];
        control.read_exact(&mut acknowledgement)?;
        require(
            acknowledgement.as_slice() == ACK,
            "consumer load/predict acknowledgement",
        )?;
        remaining(deadline)?;
        let usage = residency.usage();
        println!(
            "{}",
            json!({
                "schema": "trnm.hepta-owner-sealed-byte-bridge.v1",
                "payload_sha256": hex::encode(expected_digest),
                "payload_bytes": expected_bytes,
                "generation": generation,
                "closure_id": hex::encode(closure.id()),
                "manifest_id": hex::encode(manifest.id()),
                "member_path": MEMBER_PATH,
                "member_role": "Base",
                "kernel_seals": seals.bits(),
                "resident_payload_bytes_until_ack": usage.unique_payload_bytes,
                "sealed_snapshot_bytes_until_ack": bundle.snapshot_bytes(),
                "captured_input_bytes_until_ack": expected_bytes,
                "consumer_acknowledged_load_and_predict": true,
                "p2p_transfer": use_p2p,
                "p2p": p2p_report,
                "runtime_environment_packaged": false,
                "production_activation": false,
                "published_data_profile": profile_report,
                "helper_source_sha256": hex::encode(Sha256::digest(include_bytes!("cell_hepta_owner_bridge_v1.rs"))),
                "sealed_loader_source_sha256": hex::encode(Sha256::digest(include_bytes!("../src/cell/residency/sealed_loader.rs"))),
            })
        );
        std::io::stdout().flush()?;
        Ok(())
    }
}
