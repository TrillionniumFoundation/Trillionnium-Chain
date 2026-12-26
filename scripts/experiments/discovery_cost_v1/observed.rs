// This is compiled only inside a disposable copy of M09's native test module.
use super::*;
use crate::cell::{fetch_cell_to_file, CellFetchReportV1};
use serde_json::{json, Value};

fn costs(x: &CellDiscoveryObservationV3) -> Value {
    assert_eq!(x.rejected_records, 0);
    assert_eq!(x.capacity_rejections, 0);
    assert_eq!(x.rejected_bootstraps, 0);
    assert_eq!(x.ineligible_bootstraps, 0);
    json!([
        x.connection_attempts,
        x.received_response_bytes,
        x.verification_attempts(),
        x.signing_attempts()
    ])
}

fn received(x: &CellFetchReportV1) -> Value {
    assert_eq!(x.rejected_responses, 0);
    json!([
        x.connection_attempts,
        x.received_response_bytes,
        x.downloaded_bytes,
        x.cached_chunks,
        x.downloaded_chunks,
        x.supplying_peers.len()
    ])
}

fn arm(size: usize, sources: u8, rep: usize, position: usize) {
    let now = epoch_now();
    let tmp = tempfile::tempdir().unwrap();
    let path = tmp.path();
    let bytes: Vec<u8> = (0..size).map(|i| (i % 251) as u8).collect();
    let input = path.join("input");
    fs::write(&input, &bytes).unwrap();
    let origin_path = path.join("origin");
    let origin = CellStoreV1::open(&origin_path, cache()).unwrap();
    let manifest = origin.pack_file(&input, cell_context(), 16_384).unwrap();
    drop(origin);
    let cells = Cells::start(&origin_path);
    let store = CellStoreV1::open(&path.join("client-cache"), cache()).unwrap();
    let request = request(manifest.id(), now);
    let mut servers = Vec::new();
    let mut announcements = Vec::new();
    let discovery = if sources == 0 {
        None
    } else {
        let (provider_key, provider_pin) = key_and_pin(41);
        let provider_keys = CellPqKeyPinsV2::new(vec![provider_pin.clone()]).unwrap();
        let advert = record(request, cells.address, 1, now, &provider_key, false);
        for i in 0..sources {
            let rv = Rendezvous::start(
                &path.join(format!("directory-{i}")),
                provider_keys.clone(),
                provider_sources(&provider_pin),
                &[cells.address],
                42 + i,
            );
            let single = CellDiscoveryOptionsV3 {
                request,
                bootstraps: vec![rv.bootstrap],
                bootstrap_keys: CellPqKeyPinsV2::new(vec![rv.authority.clone()]).unwrap(),
                addresses: policy(&[cells.address, rv.bootstrap.endpoint]),
            };
            let start = Instant::now();
            let counted = announce_authenticated_cell_provider_pq(
                &advert,
                &provider_key,
                &provider_keys,
                &single,
                limits(),
                deadline(),
            )
            .unwrap();
            let us = start.elapsed().as_micros() as u64;
            announcements.push(json!([costs(&counted), us]));
            servers.push(rv);
        }
        let mut addresses = vec![cells.address];
        addresses.extend(servers.iter().map(|s| s.bootstrap.endpoint));
        let options = CellDiscoveryOptionsV3 {
            request,
            bootstraps: servers.iter().map(|s| s.bootstrap).collect(),
            bootstrap_keys: CellPqKeyPinsV2::new(
                servers.iter().map(|s| s.authority.clone()).collect(),
            )
            .unwrap(),
            addresses: policy(&addresses),
        };
        let directory = CellProviderDirectoryV3::open(
            &path.join("client-directory"),
            context(),
            provider_keys,
            options.source_pins().unwrap(),
        )
        .unwrap();
        Some((directory, options))
    };
    let mut reads = Vec::new();
    for warm in [false, true] {
        let output = path.join(if warm { "second" } else { "first" });
        let start = Instant::now();
        let (elapsed, fetched, total, details) = if let Some((dir, options)) = &discovery {
            let (m, report) = fetch_authenticated_discovered_cell_to_file_pq(
                &store,
                dir,
                options,
                limits(),
                deadline(),
                &output,
            )
            .unwrap();
            let elapsed = start.elapsed();
            assert_eq!(report.discovered_providers, vec![cells.address]);
            assert_eq!(report.manifest_initial_cache_hit, warm);
            (elapsed, m, report.fetch, report.discovery)
        } else {
            let (m, report) =
                fetch_cell_to_file(&store, manifest.id(), &[cells.address], limits(), &output)
                    .unwrap();
            (
                start.elapsed(),
                m,
                report,
                CellDiscoveryObservationV3::default(),
            )
        };
        assert_eq!(fetched.id(), manifest.id());
        assert_eq!(total.manifest_id, manifest.id());
        assert_eq!(total.payload_bytes, size as u64);
        assert_eq!(fs::read(output).unwrap(), bytes);
        reads.push(json!([
            received(&total),
            costs(&details),
            elapsed.as_micros() as u64
        ]));
    }
    let mut service = Vec::new();
    for rv in servers {
        let s = rv.finish();
        assert_eq!(s.rejected_requests, 0);
        assert_eq!(s.rejected_records, 0);
        service.push(json!([
            s.connections,
            s.verification_attempts(),
            s.signing_attempts()
        ]));
    }
    println!(
        "DISCOST{}",
        json!({"size":size,"sources":sources,"rep":rep,"position":position,
        "manifest":hex::encode(manifest.id()),"announce":announcements,"reads":reads,"service":service})
    );
}

#[test]
fn matched_discovery_cost_over_loopback() {
    let arms = [0, 1, 2, 4];
    for rep in 0..4 {
        for (idx, size) in [52, 1028, 3084, 3644, 7756, 16384, 70000, 524288]
            .into_iter()
            .enumerate()
        {
            for position in 0..4 {
                let sources = arms[(idx + rep + position) % arms.len()];
                arm(size, sources, rep, position);
            }
        }
    }
}
