use trnm_data_availability::cell::discovery::{
    cell_discovery_context_digest, pq::*, CellDiscoveryAddressPolicyV1, CellDiscoveryContextV1,
    CellDiscoveryRequestV1,
};
use trnm_protocol::pq_frame::ML_DSA_65_SIGNATURE_BYTES;

fn temporary_identity(now: u64) -> (PqNativeSigningKey, CellPqKeyPinV2) {
    let mut seed = Zeroizing::new([0u8; 32]);
    getrandom::getrandom(&mut seed[..]).unwrap();
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let key_id = ml_dsa_65_key_id_from_spki(&spki).unwrap();
    let key = PqNativeSigningKey::from_owned_seed(seed, key_id).unwrap();
    (
        key,
        CellPqKeyPinV2 {
            key_id,
            generation: 1,
            spki,
            not_before: now - 1,
            expires_at: now + 180,
            revoked_at: None,
        },
    )
}

fn request_for(
    m: &CellManifestV1,
    context: CellDiscoveryContextV1,
    now: u64,
) -> CellDiscoveryRequestV3 {
    CellDiscoveryRequestV3 {
        base: CellDiscoveryRequestV1 {
            context,
            cell_context: cell_discovery_context_digest(m.context()).unwrap(),
            manifest: m.id(),
        },
        epoch: CellDiscoveryRequestV3::epoch_at(now),
    }
}

fn signed_location(
    request: CellDiscoveryRequestV3,
    endpoint: SocketAddr,
    key: &PqNativeSigningKey,
    now: u64,
) -> CellProviderRecordV3 {
    CellProviderRecordV3::sign(
        CellProviderStatementV3 {
            request,
            owner: key.public_key_id(),
            owner_generation: 1,
            endpoint,
            sequence: 1,
            issued_unix_seconds: now,
            expires_unix_seconds: (now + 120).min(request.epoch_bounds().unwrap().1),
            withdrawn: false,
        },
        key,
    )
    .unwrap()
}

// The publisher signs only this run's local development endpoints.
// The resulting small descriptor is itself an ordinary pinned Cell.
fn bootstrap(req: &Value, r: &Release, deadline: Instant) -> (Vec<SocketAddr>, Instant, Value) {
    let now = CellDiscoveryTimeV3::sample().unwrap().unix_seconds();
    assert!(300 - now % 300 > 30);
    let mut namespace = [0u8; 32];
    getrandom::getrandom(&mut namespace).unwrap();
    let ctx = CellDiscoveryContextV1 {
        namespace,
        network: [8; 32],
        parameters: [9; 32],
        genesis: [4; 32],
    };
    let assignments = req["assignment"].as_array().unwrap();
    assert!((1..=8).contains(&assignments.len()));
    let mut payload = vec![];
    let mut allowed = vec![];
    let mut keys = vec![];
    for entry in assignments {
        let role = entry[0].as_u64().unwrap() as usize;
        let key = temporary_identity(now);
        let endpoint = SocketAddr::V4(SocketAddrV4::new(
            Ipv4Addr::LOCALHOST,
            u16::try_from(entry[1].as_u64().unwrap()).unwrap(),
        ));
        let request = request_for(item(r, &req["owner"], role), ctx, now);
        allowed.push(endpoint.port());
        payload.extend(signed_location(request, endpoint, &key.0, now).encode());
        keys.push(key.1);
    }
    let roster = CellPqKeyPinsV2::new(keys).unwrap();
    let addresses = CellDiscoveryAddressPolicyV1::LoopbackDevOnly { ports: allowed };
    addresses.validate().unwrap();
    fs::create_dir("location").unwrap();
    fs::create_dir("query").unwrap();
    fs::write("location/list", &payload).unwrap();
    let mut context = r.model.context.clone();
    context.family = "local-provider-roster".to_owned();
    let m = db("location")
        .pack_file(Path::new("location/list"), context, 16384)
        .unwrap();
    let request = request_for(&m, ctx, now);
    let (pk, pin) = temporary_identity(now);
    let (bk, bpin) = temporary_identity(now);
    let provider_keys = CellPqKeyPinsV2::new(vec![pin.clone()]).unwrap();
    let origin = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
    let directory = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
    let endpoint = origin.local_addr().unwrap();
    let root = CellBootstrapPinV3 {
        endpoint: directory.local_addr().unwrap(),
        key_id: bpin.key_id,
        generation: bpin.generation,
    };
    let options = CellDiscoveryOptionsV3 {
        request,
        bootstraps: vec![root],
        bootstrap_keys: CellPqKeyPinsV2::new(vec![bpin.clone()]).unwrap(),
        addresses: CellDiscoveryAddressPolicyV1::LoopbackDevOnly {
            ports: vec![endpoint.port(), root.endpoint.port()],
        },
    };
    let local_dir = CellProviderDirectoryV3::open(
        Path::new("location/catalog.sqlite"),
        ctx,
        provider_keys.clone(),
        CellDiscoverySourcePinsV3::new(vec![CellDiscoverySourcePinV3 {
            authenticated_key_id: pin.key_id,
            generation: 1,
            ip: endpoint.ip(),
        }])
        .unwrap(),
    )
    .unwrap();
    let client_dir = CellProviderDirectoryV3::open(
        Path::new("query/lookup.sqlite"),
        ctx,
        provider_keys.clone(),
        options.source_pins().unwrap(),
    )
    .unwrap();
    let limits = CellPeerLimitsV1 {
        request_timeout: Duration::from_secs(3),
        overall_timeout: Duration::from_secs(10),
        max_cell_bytes: 65536,
        parallelism: 1,
        max_connections: 8,
        max_response_bytes: 131072,
    };
    let timeout = Duration::from_secs(10);
    let quit = AtomicBool::new(false);
    let location_record = signed_location(request, endpoint, &pk, now);
    let (publication, lookup, service, catalog) = std::thread::scope(|scope| {
        let advertised = scope.spawn(|| {
            let identity = CellRendezvousIdentityV3 {
                bootstrap: root,
                key: &bk,
                authority: &bpin,
            };
            serve_authenticated_cell_rendezvous_pq(
                &directory,
                &local_dir,
                &options.addresses,
                &identity,
                &quit,
                CellRendezvousLimitsV2 {
                    request_timeout: limits.request_timeout,
                    lifetime: timeout,
                    max_connections: 4,
                },
            )
            .unwrap()
        });
        let sender = scope.spawn(|| {
            serve_cells_bounded(
                &origin,
                Path::new("location/cas.sqlite"),
                &quit,
                CellServeLimitsV1 {
                    request_timeout: limits.request_timeout,
                    overall_timeout: timeout,
                    max_workers: 2,
                    max_connections: 4,
                    max_response_bytes: 65536,
                },
            )
            .unwrap()
        });
        let announced = announce_authenticated_cell_provider_pq_observed(
            &location_record,
            &pk,
            &provider_keys,
            &options,
            limits,
            deadline,
        )
        .unwrap();
        let (actual, report) = fetch_authenticated_discovered_cell_to_file_pq_observed(
            &db("query"),
            &client_dir,
            &options,
            limits,
            deadline,
            Path::new("query/result"),
        )
        .unwrap();
        quit.store(true, std::sync::atomic::Ordering::Release);
        assert_eq!(actual, m);
        assert_eq!(report.discovered_providers, vec![endpoint]);
        assert!(!report.manifest_initial_cache_hit);
        (
            announced,
            report,
            sender.join().unwrap(),
            advertised.join().unwrap(),
        )
    });
    let received = fs::read("query/result").unwrap();
    assert_eq!(
        received.len(),
        assignments.len() * CELL_PROVIDER_RECORD_BYTES_V3
    );
    let mut verified = vec![];
    let mut identifiers = vec![];
    let mut expires = deadline;
    for wire in received.chunks_exact(CELL_PROVIDER_RECORD_BYTES_V3) {
        let record = CellProviderRecordV3::decode(wire).unwrap();
        let m = r
            .content
            .version()
            .manifests()
            .iter()
            .find(|m| m.id() == record.statement().request.base.manifest)
            .unwrap();
        let receipt = record
            .verify_at(
                request_for(m, ctx, now),
                CellDiscoveryTimeV3::sample().unwrap(),
                &addresses,
                &roster,
            )
            .unwrap();
        let statement = receipt.record().statement();
        assert!(
            !statement.withdrawn
                && statement.sequence == 1
                && !verified.contains(&statement.endpoint)
        );
        expires = expires.min(receipt.monotonic_expiry());
        verified.push(statement.endpoint);
        identifiers.push(hex::encode(m.id()));
    }
    assert!(Instant::now() < expires);
    let obs = &lookup.discovery;
    let wire = json!({"size":received.len(),"records":verified.len(),"manifest":m.encode().len(),
       "pieces":m.chunks().len(),"members":identifiers,"ports":verified.iter().map(|p|p.port()).collect::<Vec<_>>(),
       "roster":[roster.encode().len(),provider_keys.encode().len(),options.bootstrap_keys.encode().len()],
       "signature_bytes":ML_DSA_65_SIGNATURE_BYTES,
       "announcement":[publication.connection_attempts,publication.received_response_bytes,publication.verification_attempts()],
       "lookup":[obs.connection_attempts,obs.received_response_bytes,obs.verification_attempts(),
                 obs.rejected_records,obs.rejected_bootstraps,obs.capacity_rejections],
       "fetch":[lookup.fetch.connection_attempts,lookup.fetch.received_response_bytes,
              lookup.fetch.downloaded_chunks,lookup.fetch.downloaded_bytes,lookup.fetch.rejected_responses],
       "catalog":[catalog.connections,catalog.rejected_requests,catalog.rejected_records,
               catalog.verification_attempts()],
       "server":[service.accepted_connections,service.completed_requests,service.sent_response_bytes,
                service.overloaded_connections]});
    (verified, expires, wire)
}
