//! External caller of unchanged M09 public APIs. All configured endpoints are loopback.
use serde_json::{json, Value};
use std::{
    io::{self, Write},
    net::{Ipv4Addr, SocketAddr, SocketAddrV4, TcpListener},
    path::Path,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

fn bytes<const N: usize>(v: &Value) -> [u8; N] {
    hex::decode(v.as_str().unwrap())
        .unwrap()
        .try_into()
        .unwrap()
}

fn addr(port: &Value) -> SocketAddrV4 {
    let port = u16::try_from(port.as_u64().unwrap()).unwrap();
    assert_ne!(port, 0);
    SocketAddrV4::new(Ipv4Addr::LOCALHOST, port)
}

fn db() -> CellStoreV1 {
    CellStoreV1::open(
        Path::new("cas.sqlite"),
        CellCacheConfigV4 {
            max_database_bytes: 64 << 20,
            max_logical_bytes: 32 << 20,
            max_chunk_rows: 64,
            max_manifest_rows: 16,
        },
    )
    .unwrap()
}

fn state(store: &CellStoreV1) -> Value {
    let u = store.cache_usage().unwrap();
    json!({"files":u.manifest_rows, "chunks":u.chunk_rows, "logical":u.logical_bytes})
}

fn session(key: CellDigestV1, deadline: Instant, attempts: u64) -> CellBep52PeerSessionV1 {
    CellBep52PeerSessionV1::new(
        key,
        CellBep52PeerLimitsV1 {
            deadline,
            request_timeout: Duration::from_secs(3),
            max_connections: attempts,
            max_received_bytes: 1 << 20,
            max_sent_bytes: 1 << 20,
            max_messages: 256,
        },
    )
    .unwrap()
}

fn usage(s: &CellBep52PeerSessionV1) -> Value {
    let u = s.usage();
    assert!(s.refusals().is_empty());
    assert_eq!(u.refused_connections + u.refused_dht_queries, 0);
    json!({"udp":u.dht_query_attempts, "tcp":u.connection_attempts,
        "rx":u.received_bytes, "tx":u.sent_bytes, "rx_msg":u.received_messages,
        "tx_msg":u.sent_messages, "complete":u.completed_fetches})
}

fn serve(input: Value) {
    let store = db();
    let manifest =
        CellManifestV1::decode(&hex::decode(input["manifest"].as_str().unwrap()).unwrap()).unwrap();
    let data = hex::decode(input["payload"].as_str().unwrap()).unwrap();
    store
        .put_manifest(manifest.id(), &manifest.encode())
        .unwrap();
    for (chunk, part) in manifest.chunks().iter().zip(data.chunks(16384)) {
        store.put_chunk(chunk, part).unwrap();
    }
    drop(input);
    drop(data);
    let binding =
        CellBep52BindingV1::from_pinned_manifest(&manifest, manifest.id(), manifest.context())
            .unwrap();
    let deadline = Instant::now() + Duration::from_secs(30);
    let seed = CellBep52SeedV1::prepare(&store, &binding, deadline).unwrap();
    let mut s = session(manifest.id(), deadline, 1);
    let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
    println!(
        "{}",
        json!({"port": listener.local_addr().unwrap().port(),
        "magnet":binding.magnet().encode(), "id":hex::encode(manifest.id()), "cas":state(&store)})
    );
    io::stdout().flush().unwrap();
    let (stream, from) = listener.accept().unwrap();
    assert_eq!(from.ip(), Ipv4Addr::LOCALHOST);
    let mut peer_id = [0; 20];
    peer_id.copy_from_slice(&manifest.id()[..20]);
    seed.serve_connection(stream, peer_id, &mut s).unwrap();
    println!("{}", usage(&s));
}

fn loader(
    key: CellDigestV1,
    generation: u64,
    model: bool,
    runtime: CellDigestV1,
) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: key,
        context: CellContextV1 {
            family: "local-cell-retrieval".into(),
            base: [1; 32],
            parent: [2; 32],
            tokenizer: [3; 32],
            layout: [4; 32],
            runtime,
        },
        selected_generation: generation,
        loader_profile: [if model { 7 } else { 6 }; 32],
        required_roles: vec![if model {
            CellFileRoleV1::Base
        } else {
            CellFileRoleV1::Configuration
        }],
        max_payload_bytes: 32769,
        max_chunks: 3,
    }
}

fn retrieve(request: Value) {
    let start = Instant::now();
    let deadline = start + Duration::from_secs(10);
    let spec = &request["owner"];
    let record =
        CellVersionContentV2::decode(&hex::decode(spec["content"].as_str().unwrap()).unwrap())
            .unwrap();
    let version = record.version();
    let model = loader(
        bytes(&spec["model"]),
        spec["generation"].as_u64().unwrap(),
        true,
        bytes(&spec["environment"]),
    );
    let env = loader(bytes(&spec["environment"]), 1, false, [5; 32]);
    let expected = CellVersionLoaderContextV1 {
        commitment: bytes(&spec["tcv1"]),
        model: &model,
        environment: &env,
    };
    let pin = bytes(&spec["tcv2"]);
    let content = record.pin_for_owner(&expected, pin).unwrap();
    let store = db();
    let before = state(&store);
    let mut s = session(bytes(&request["operation"]), deadline, 6);
    let mut members = Vec::new();
    for (i, manifest) in version.manifests().iter().enumerate() {
        let id = hex::encode(manifest.id());
        let context = if spec["roles"][&id] == "env" {
            &env.context
        } else {
            &model.context
        };
        let binding =
            CellBep52BindingV1::from_pinned_manifest(manifest, manifest.id(), context).unwrap();
        let uri = spec["magnets"][&id].as_str().unwrap();
        binding.verify_magnet(uri).unwrap();
        assert_eq!(
            CellBep52MagnetV1::parse(uri).unwrap().info_hash(),
            binding.info_hash()
        );
        content.verify_manifest(manifest).unwrap();
        // A cached chunk is revalidated by fetch and again by the full version scan.
        let missing = manifest
            .chunks()
            .iter()
            .any(|c| store.chunk(c.sha256).unwrap().is_none());
        let mut route = Vec::new();
        let mut peers = Vec::new();
        let step = Instant::now();
        if missing {
            let scope: Vec<_> = request["scope"]
                .as_array()
                .unwrap()
                .iter()
                .map(addr)
                .collect();
            let policy = CellBep52DhtEndpointPolicyV1::explicit(&scope).unwrap();
            let transactions = [
                bytes(&request["transactions"][2 * i]),
                bytes(&request["transactions"][2 * i + 1]),
            ];
            let found = lookup_cell_bep52_dht_peers(
                &binding,
                &[addr(&request["bootstrap"])],
                [99; 20],
                &transactions,
                &policy,
                &mut s,
            )
            .unwrap();
            assert_eq!(found.operation_id, s.operation_id());
            assert_eq!(found.info_hash, binding.info_hash());
            assert_eq!(found.stop, CellBep52DhtLookupStopV1::FrontierExhausted);
            assert_eq!(found.successful_queries, 2);
            assert_eq!(found.duplicate_candidates + found.rejected_candidates, 0);
            assert_eq!(found.peer_candidates.len(), 1);
            route.extend(found.queried_endpoints.iter().map(|p| p.port()));
            for candidate in found.peer_candidates {
                assert!(scope.contains(&candidate) && *candidate.ip() == Ipv4Addr::LOCALHOST);
                peers.push(SocketAddr::V4(candidate));
            }
        }
        let lookup_ns = step.elapsed().as_nanos() as u64;
        let report =
            fetch_cell_bep52_with_content(&store, &binding, &content, &peers, [77; 20], &mut s)
                .unwrap();
        assert_eq!(report.manifest_id, manifest.id());
        assert_eq!(report.info_hash, binding.info_hash());
        assert_eq!(report.payload_sha256, manifest.payload_sha256());
        assert_eq!(
            report.supplying_peers.iter().copied().collect::<Vec<_>>(),
            peers
        );
        members.push(
            json!({"id":id,"role":spec["roles"][&id],"uri":uri,"route":route,
            "supplier":report.supplying_peers.iter().next().map(|p|p.port()),
            "cached":report.cached_chunks,"downloaded":report.downloaded_chunks,
            "payload":report.downloaded_bytes,"lookup_ns":lookup_ns}),
        );
    }
    let mut reads = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            deadline,
            max_payload_bytes: 49170,
            max_chunks: 5,
        },
        1,
    )
    .unwrap();
    let readback = record
        .verify_cached(&store, &expected, pin, &mut reads)
        .unwrap();
    assert_eq!(readback.content(), &record);
    let scan = readback.usage();
    let after = state(&store);
    assert!(Instant::now() < deadline);
    println!(
        "{}",
        json!({"tcv1":hex::encode(version.commitment()),
        "tcv2":hex::encode(readback.content().commitment()),"before":before,
        "after":after,"members":members,"usage":usage(&s),
        "scan":{"attempts":scan.attempted_scans,"bytes":scan.reserved_payload_bytes,
                "chunks":scan.reserved_chunks},"elapsed_ns":start.elapsed().as_nanos() as u64})
    );
}

fn main() {
    let input: Value = serde_json::from_reader(io::stdin().lock()).unwrap();
    match std::env::args().nth(1).as_deref() {
        Some("serve") => serve(input),
        Some("retrieve") => retrieve(input),
        _ => panic!("expected serve or retrieve"),
    }
}
