//! Opt-in Linux integration check. All data comes from operator-supplied files.
#![cfg(target_os = "linux")]
mod common;
mod frozen;
mod inflight;
mod meter;
mod observe;
mod reopen;
mod selection;
mod tail_v1;

use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_types::Digest32;
use common::*;
use std::{net::TcpListener, sync::atomic::AtomicBool, thread};
use trnm_data_availability::cell::*;
use trnm_hepta_selected_cell_source_v1::*;
include!("revoke.rs");

const PEN_HEADER: &[u8] =
    br#"{"weight":{"dtype":"F32","shape":[2174],"data_offsets":[0,8696]}}       "#;
fn asset<const N: usize>(key: &str) -> [u8; N] {
    use sha2::{Digest, Sha256};
    let file = std::env::var_os(key).expect("missing fixture path");
    let pin = std::env::var(format!("{key}_SHA256")).expect("missing fixture digest");
    let data = std::fs::read(file).expect("fixture read");
    assert_eq!(data.len(), N, "wrong size for {key}");
    assert_eq!(
        format!("{:x}", Sha256::digest(&data)),
        pin,
        "wrong digest for {key}"
    );
    data.try_into().unwrap_or_else(|_| unreachable!())
}
fn parent_weights() -> &'static [u8; 10664] {
    static DATA: std::sync::OnceLock<[u8; 10664]> = std::sync::OnceLock::new();
    DATA.get_or_init(|| asset("PEN_MODEL"))
}
fn first_weights() -> &'static [u8; 10664] {
    static DATA: std::sync::OnceLock<[u8; 10664]> = std::sync::OnceLock::new();
    DATA.get_or_init(|| asset("PEN_CHILD"))
}
fn second_weights() -> &'static [u8; 10664] {
    static DATA: std::sync::OnceLock<[u8; 10664]> = std::sync::OnceLock::new();
    DATA.get_or_init(|| asset("PEN_LARGE"))
}
fn examples() -> &'static [u8; 500] {
    static DATA: std::sync::OnceLock<[u8; 500]> = std::sync::OnceLock::new();
    DATA.get_or_init(|| asset("PEN_EXAMPLES"))
}
const HEAD_HEADER: &[u8] = br#"{"head":{"dtype":"F32","shape":[490],"data_offsets":[0,1960]},"tail_policy":{"dtype":"U8","shape":[40],"data_offsets":[1960,2000]}}     "#;

#[cfg(target_os = "linux")]
fn pen_transaction(
    cells: &Cells,
    hepta: &HeptaFixture,
    published: &Published,
    op: u8,
    destination: &CellStoreV1,
    native: &[u8; 10664],
    meter: &mut meter::Meter,
) -> ((u64, u64), inflight::Loaded) {
    let listeners: Vec<Option<TcpListener>> = cells
        .plan
        .transport()
        .bindings()
        .iter()
        .map(|b| {
            assert_eq!(b.manifest().chunks().len(), 1);
            let key = b.manifest().chunks()[0].sha256;
            if destination.chunk(key).unwrap().is_some() {
                None
            } else {
                Some(TcpListener::bind("127.0.0.1:0").unwrap())
            }
        })
        .collect();
    let addresses: Vec<_> = listeners
        .iter()
        .map(|s| s.as_ref().map(|x| x.local_addr().unwrap()))
        .collect();
    let needed = addresses.iter().flatten().count() as u64;
    let plan = cells.plan.transport().clone();
    let model = cells.model.clone();
    let environment = cells.environment.clone();
    let limits = cells.limits(2).release;
    let source_path = cells.directory.path().join("source.sqlite");
    let worker = thread::spawn(move || -> CellResultV1<CellBep52PeerUsageV1> {
        let store = CellStoreV1::open_read_only(&source_path)?;
        let expected = CellVersionLoaderContextV1 {
            commitment: plan.version().commitment(),
            model: &model,
            environment: &environment,
        };
        let pin = plan.commitment();
        let mut seed = CellBep52ReleaseSessionV2::new([200; 32], &plan, pin, &expected, limits)?;
        for (index, listener) in listeners.iter().enumerate() {
            let Some(listener) = listener else { continue };
            seed.serve_member(
                &store,
                index,
                pin,
                &expected,
                accept(listener, limits.deadline)?,
                *b"-HS0001-seed-0000001",
            )?;
        }
        Ok(seed.usage().clone())
    });

    let mut owner = cells.owner([op; 32], 64, 2);
    hepta.admit(&mut owner, published).unwrap();
    assert_eq!(owner.source_usage().current_queries, 3);
    let mut downloaded = 0;
    for (index, address) in addresses.iter().enumerate() {
        let before = owner.source_usage().current_queries;
        let report = owner
            .fetch_member_parallel(destination, index, peers(address.as_slice()))
            .unwrap();
        assert_eq!(
            report.fetch.downloaded_chunks,
            usize::from(address.is_some())
        );
        assert_eq!(report.fetch.cached_chunks, usize::from(address.is_none()));
        assert_eq!(owner.source_usage().current_queries, before + 2);
        downloaded += report.fetch.downloaded_bytes;
        assert_eq!(owner.deadline(), cells.deadline);
    }
    let server_usage = worker.join().unwrap().unwrap();
    let whole = cells.plan.transport().payload_bytes();
    assert_eq!(server_usage.connection_attempts, needed);
    let transport = owner.transport_usage().unwrap();
    assert_eq!(transport.connection_attempts, needed);
    assert_eq!(transport.received_bytes, server_usage.sent_bytes);
    assert_eq!(transport.sent_bytes, server_usage.received_bytes);
    let readback = owner.verify_complete(destination).unwrap();
    assert_eq!(
        readback.observation().raw_descriptor_digest(),
        published.manifest.content_digest
    );
    assert_eq!(
        readback.observation().plan_commitment(),
        cells.plan.commitment()
    );
    let resident = prepare_resident(cells, destination);
    let sealer_limits = CellSealedLoaderLimitsV1 {
        max_snapshot_bytes: 1 << 20,
        max_files: 16,
    };
    let cancelled = AtomicBool::new(false);
    let model = resident
        .seal_declared_loader(&cells.model, sealer_limits, cells.deadline, &cancelled)
        .unwrap();
    let environment = resident
        .seal_declared_loader(
            &cells.environment,
            sealer_limits,
            cells.deadline,
            &cancelled,
        )
        .unwrap();
    let pair = owner
        .verify_sealed_version(&readback, &model, &environment)
        .unwrap();
    assert_eq!(verify_exact_fds(&pair, &cells.plan), whole);
    let received = {
        use std::io::Read;
        let bundle = pair.sealed_version().model().bundle();
        let mut file = bundle
            .file("base.safetensors", CellFileRoleV1::Base)
            .unwrap();
        let mut contents = Vec::new();
        file.read_to_end(&mut contents).unwrap();
        let n = u64::from_le_bytes(contents[..8].try_into().unwrap()) as usize;
        assert_eq!(n, PEN_HEADER.len());
        assert_eq!(&contents[8..8 + n], PEN_HEADER);
        let mut model = b"HCSNPD01".to_vec();
        model.extend_from_slice(&contents[8 + n..]);
        assert_eq!(model.len(), 8704);
        let mut extra = bundle
            .file("zz-head.safetensors", CellFileRoleV1::Adapter)
            .unwrap();
        let mut suffix = Vec::new();
        extra.read_to_end(&mut suffix).unwrap();
        let declared = u64::from_le_bytes(suffix[..8].try_into().unwrap()) as usize;
        assert_eq!(declared, HEAD_HEADER.len());
        assert_eq!(&suffix[8..8 + declared], HEAD_HEADER);
        assert_eq!(suffix.len(), 8 + declared + 1960 + tail_v1::DESCRIPTOR_LEN);
        let (head, policy) = suffix[8 + declared..].split_at(1960);
        model.extend_from_slice(head);
        assert_eq!(model.as_slice(), native.as_slice());
        let pin = Digest32::of_bytes(native);
        let recovered = frozen::HcsnPenPhaseV1::load(&model, pin).unwrap();
        let tail = tail_v1::TailV1::bind(policy, model.len(), pin.into_array()).unwrap();
        assert_eq!(tail.model_sha256(), pin.into_array());
        let direct = frozen::HcsnPenPhaseV1::load(native, pin).unwrap();
        assert_eq!(&examples()[..8], b"HCPRAW01");
        assert_eq!(u32::from_le_bytes(examples()[8..12].try_into().unwrap()), 8);
        assert_eq!(examples().len(), 500);

        use sha2::{Digest, Sha256};
        println!(
            "PEN_WIRE op={op} base={:x} head={:x}",
            Sha256::digest(&contents),
            Sha256::digest(&suffix)
        );
        let mut adjusted = Sha256::new();
        let mut scores = Sha256::new();
        let mut bare = Sha256::new();
        let mut rows = Sha256::new();
        let mut changed = 0usize;
        let prior =
            frozen::HcsnPenPhaseV1::load(parent_weights(), Digest32::of_bytes(parent_weights()))
                .unwrap();
        let samples = examples();
        for row in samples[12..].chunks_exact(61) {
            let y = recovered.predict(&row[2..18]).unwrap();
            let reference = direct.predict(&row[2..18]).unwrap();
            let old = prior.predict(&row[2..18]).unwrap();
            assert_eq!(old.spike_count, y.spike_count);
            assert_eq!(reference.spike_count, y.spike_count);
            assert_eq!(reference.class(), y.class());
            let calibrated = tail.apply(y.logits).unwrap();
            for z in calibrated {
                adjusted.update(z.to_le_bytes());
            }
            rows.update(&row[..2]);
            rows.update([y.class()]);
            bare.update([y.class()]);
            bare.update(y.spike_count.to_le_bytes());
            rows.update(y.spike_count.to_le_bytes());
            for k in 0..10 {
                assert_eq!(reference.logits[k].to_bits(), y.logits[k].to_bits());
                if old.logits[k].to_bits() != y.logits[k].to_bits() {
                    changed += 1;
                }
                scores.update(y.logits[k].to_le_bytes());
                bare.update(y.logits[k].to_le_bytes());
                rows.update(y.logits[k].to_le_bytes());
            }
        }
        println!(
            "PEN_REPLAY op={op} bytes={downloaded} connections={needed} tx={} rx={} changed={changed} scores={:x} rows={:x} bare={:x}",
            server_usage.received_bytes,
            server_usage.sent_bytes,
            scores.finalize(),
            rows.finalize(),
            bare.finalize()
        );
        println!(
            "PEN_TAIL op={op} descriptor={:x} calibrated={:x}",
            Sha256::digest(policy),
            adjusted.finalize()
        );
        inflight::Loaded {
            raw: recovered,
            tail,
        }
    };
    // Three admission queries, two per member (including cached ones),
    // then four to check the complete and sealed views.
    assert_eq!(owner.source_usage().current_queries, 3 + 2 * 10 + 4);
    println!(
        "PEN_QUERIES op={op} current={}",
        owner.source_usage().current_queries
    );
    assert_eq!(owner.source_usage().returned_sealed, 1);
    meter.record(
        cells,
        &pair,
        op,
        published.head.witness.head_digest.into_array(),
    );
    ((needed, downloaded), received)
}

#[test]
#[cfg(target_os = "linux")]
fn pen_phase_calibrated_on_packed_readout() {
    assert_eq!(parent_weights()[..8704], first_weights()[..8704]);
    assert_ne!(parent_weights()[8704..], first_weights()[8704..]);
    assert_eq!(parent_weights()[..8704], second_weights()[..8704]);
    assert_ne!(first_weights()[8704..], second_weights()[8704..]);
    assert_ne!(parent_weights()[8704..], second_weights()[8704..]);
    let mut registry = HeptaFixture::new(None);
    let dir = tempfile::tempdir().unwrap();
    let database = dir.path().join("received.sqlite");
    let mut totals = vec![];
    let mut previous = None;
    let mut history = Vec::new();
    let mut reader = inflight::Reader::new();
    let mut meter = meter::Meter::new();
    for (op, env, native) in [
        (1u8, 0, parent_weights()),
        (2, 0, first_weights()),
        (3, 0, second_weights()),
        (4, 0, parent_weights()),
    ] {
        let cells = Cells::from_pen(false, env, native);
        let item = registry.publish_generation(
            &format!("native-release-{op}"),
            &cells.descriptor(),
            ArtifactKind::ExternalAdapter,
            selected_cell_source_compatibility_v1(),
            u64::from(op),
        );
        if let Some(head) = previous {
            assert_eq!(item.head.witness.predecessor_head_digest, head);
        }
        previous = Some(item.head.witness.head_digest);
        assert_eq!(item.head.witness.generation.get(), u64::from(op));
        let target = CellStoreV1::open(&database, cache_config()).unwrap();
        let (current, received) =
            pen_transaction(&cells, &registry, &item, op, &target, native, &mut meter);
        let release = observe::Release {
            generation: op,
            pin: cells.plan.content().commitment(),
            head: item.head.witness.head_digest.into_array(),
        };
        reader.publish(release, received, native);
        totals.push(current);
        drop(target);
        if op == 3 {
            let independent = cells.empty_cache("independent.sqlite");
            let (cold, _) = pen_transaction(
                &cells,
                &registry,
                &item,
                12,
                &independent,
                native,
                &mut meter,
            );
            assert_eq!(cold, (10, 11031));
        }
        history.push(item);
    }
    assert_eq!(totals[0], (10, 11031));
    assert_eq!(totals[1], (1, 2144));
    assert_eq!(totals[2], (1, 2144));
    assert_eq!(totals[3], (0, 0));
    let active = history.pop().unwrap();
    let final_model = Cells::from_pen(false, 0, parent_weights());
    let reopened = CellStoreV1::open(&database, cache_config()).unwrap();
    let mut source = final_model.owner([92; 32], 16, 2);
    registry.admit(&mut source, &active).unwrap();
    let view = source.verify_complete(&reopened).unwrap();
    assert_eq!(
        view.observation().receipt().head_digest,
        active.head.witness.head_digest
    );
    reopen::observe(registry.directory.path(), &registry.trust, &active.head);
    reader.close();
    withdraw_and_reopen(&reopened, registry, active, &mut source, &history);
    reader.check_closed();
    println!("SELECT_DURABLE revoked=4 closed=1");
}
