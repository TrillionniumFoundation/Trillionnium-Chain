//! Local operator pause, fresh requests and release-specific offline reads.
#![allow(dead_code, unused_imports)]
include!("application.rs");
include!("owner.rs");
use std::io::Write;
use std::sync::atomic::Ordering;

fn emit(value: Value) {
    println!("{value}");
    io::stdout().flush().unwrap();
}
fn base(p: &Public) -> usize {
    p.plan
        .bindings()
        .iter()
        .position(|b| b.manifest().size() > MIB)
        .unwrap()
}

fn publish(change: u8) -> Value {
    let t = Instant::now();
    assert!(fs::read_dir(".").unwrap().next().is_none());
    fs::create_dir("origin").unwrap();
    let store = db("origin/source.sqlite");
    let a = Public::publish(0, &store, None);
    let mut items = vec![describe(&a)];
    if change > 0 {
        let next = Public::publish(change, &store, Some(a.snap.version().model()));
        items.push(describe(&next));
    }
    json!({"owners":items,"cache":usage(&store),"ns":now(t)})
}

fn stats(u: &CellBep52PeerUsageV1) -> [u64; 7] {
    assert_eq!(u.dht_query_attempts, 0);
    [
        u.connection_attempts,
        u.received_bytes,
        u.sent_bytes,
        u.received_messages,
        u.sent_messages,
        u.refused_connections,
        u.completed_fetches,
    ]
}

fn serve(p: &Public, partial: bool, start: Instant) -> Value {
    let limit = start + Duration::from_secs(30);
    let origin = CellStoreV1::open_read_only(Path::new("origin/source.sqlite")).unwrap();
    let index = if partial {
        vec![base(p)]
    } else {
        (0..p.plan.bindings().len()).collect()
    };
    let accepts: Vec<_> = index
        .iter()
        .map(|_| TcpListener::bind("127.0.0.1:0").unwrap())
        .collect();
    let mut sender = CellBep52ReleaseSessionV2::new(
        [if partial { 30 } else { 31 }; 32],
        &p.plan,
        p.plan.commitment(),
        &p.context(),
        p.limits(limit),
    )
    .unwrap();
    emit(
        json!({"ports":accepts.iter().map(|s|s.local_addr().unwrap().port()).collect::<Vec<_>>(),"setup":now(start)}),
    );
    let mut outcome = "normal".to_string();
    for (socket, j) in accepts.into_iter().zip(index) {
        match sender.serve_member(
            &origin,
            j,
            p.plan.commitment(),
            &p.context(),
            accept(socket, limit),
            [61; 20],
        ) {
            Ok(()) => (),
            Err(CellErrorV1::Io(e)) if partial => {
                outcome = format!("{:?}", e.kind());
            }
            Err(e) => panic!("{e}"),
        }
    }
    json!({"end":outcome,"usage":stats(sender.usage()),"ns":now(start)})
}

// An ordinary read-only observer requests cancellation only after the selected
// verified chunk is visible in the destination. Scheduling can permit overshoot.
fn pause(p: &Public, dbpath: &str, k: usize, port: u16, start: Instant) -> Value {
    assert!(matches!(k, 2 | 8 | 12));
    let end = start + Duration::from_secs(30);
    let target = db(dbpath);
    assert_eq!(usage(&target), json!([0, 0, 0]));
    let j = base(p);
    let binding = &p.plan.bindings()[j];
    let m = binding.manifest();
    let watch = m.chunks()[k - 1].sha256;
    let ctx = p.context();
    let pin = p.plan.commitment();
    let mut receiver =
        CellBep52ReleaseSessionV2::new([41; 32], &p.plan, pin, &ctx, p.limits(end)).unwrap();
    let cancel = receiver.cancellation_handle();
    let observer = CellStoreV1::open_read_only(Path::new(dbpath)).unwrap();
    let before = now(start);
    let (request, at, polls) = thread::scope(|scope| {
        let monitor = scope.spawn(move || {
            let mut count = 0;
            loop {
                count += 1;
                if let Some(bytes) = observer.chunk(watch).unwrap() {
                    assert_eq!(bytes.len(), MIB as usize);
                    cancel.store(true, Ordering::Release);
                    return (now(start), count);
                }
                assert!(Instant::now() < end);
                thread::sleep(Duration::from_micros(500));
            }
        });
        let request = receiver.fetch_member(
            &target,
            j,
            pin,
            &ctx,
            &[([127, 0, 0, 1], port).into()],
            [70; 20],
        );
        let (at, polls) = monitor.join().unwrap();
        (request, at, polls)
    });
    assert!(matches!(
        request,
        Err(CellErrorV1::Invalid("BEP52 operation cancelled"))
    ));
    assert_eq!(receiver.readback_usage().attempts, 0);
    assert_eq!(receiver.usage().completed_fetches, 0);
    json!({"goal":k,"ns":[before,at,now(start)],"usage":stats(receiver.usage()),
           "cache":usage(&target),"polls":polls,"readback_attempts":receiver.readback_usage().attempts})
}

// This fresh process independently checks every retained piece after both
// transport processes have exited. No network or new publication is involved.
fn examine(p: &Public, dbpath: &str, start: Instant) -> Value {
    let store = CellStoreV1::open_read_only(Path::new(dbpath)).unwrap();
    let b = &p.plan.bindings()[base(p)];
    let m = b.manifest();
    assert_eq!(&store.manifest(m.id()).unwrap().unwrap(), m);
    let mut verified = vec![];
    for (j, c) in m.chunks().iter().enumerate() {
        if let Some(bytes) = store.chunk(c.sha256).unwrap() {
            b.verify_storage_chunk(j as u32, &bytes).unwrap();
            assert_eq!(j, verified.len());
            verified.push(hex::encode(c.sha256))
        }
    }
    json!({"cache":usage(&store),"digests":verified,"ns":now(start)})
}

fn authorized(p: &Public, path: &str, tick: u64, start: Instant) -> Value {
    let begin = now(start);
    let end = start + Duration::from_secs(30);
    let store = CellStoreV1::open_read_only(Path::new(path)).unwrap();
    let doc = CellVersionContentV2::decode(&p.metadata).unwrap();
    let pins = CellPqKeyPinsV2::decode(&p.roster).unwrap();
    let auth = CellPqContentAuthorizationV4::decode(&p.statement).unwrap();
    let ctx = CellPqContentExpectationV4 {
        authority: CellPqReleaseExpectationV2 {
            network: NETWORK,
            parameters: PARAMS,
            key: pins.pins().next().unwrap(),
            sequence: 1,
            now: tick,
        },
        loader: p.context(),
        content: p.content,
    };
    let mut scan = scan(p.plan.payload_bytes(), p.plan.chunks(), end);
    let proof = auth.verify_cached_at_with_pins(&doc, &store, &ctx, &mut scan, &pins);
    let u = scan.usage();
    let cost = json!([
        u.attempted_scans,
        u.reserved_payload_bytes,
        u.reserved_chunks
    ]);
    let cp = now(start);
    let after = match proof {
        Err(CellErrorV1::Invalid("PQ content lifetime")) if tick == 170 => Value::Null,
        Ok(proof) if tick < 170 => {
            assert_eq!(proof.content_at(&ctx).unwrap().version(), p.snap.version());
            let expected = CellReleaseSnapshotLoaderContextV1 {
                snapshot: p.snap.commitment(),
                composition_profile: p.snap.composition_profile(),
                version: p.context(),
            };
            let digest = p.layout.inspect(&p.snap, &store, &expected, &p.plan, end);
            json!(digest)
        }
        _ => panic!("unexpected grant result"),
    };
    assert!(Instant::now() < end);
    json!({"tick":tick,"scan":cost,"logical":after,"cache":usage(&store),"ns":[begin,cp,now(start)]})
}

fn finish(p: &Public, path: &str, ports: &[u16], start: Instant) -> Value {
    let end = start + Duration::from_secs(30);
    let target = db(path);
    let initial = usage(&target);
    let pin = p.plan.commitment();
    let ctx = p.context();
    let mut receiver =
        CellBep52ReleaseSessionV2::new([42; 32], &p.plan, pin, &ctx, p.limits(end)).unwrap();
    let mut rows = vec![];
    assert_eq!(ports.len(), 4);
    let ready = now(start);
    for (j, port) in ports.iter().enumerate() {
        let b = &p.plan.bindings()[j];
        let r = receiver
            .fetch_member(
                &target,
                j,
                pin,
                &ctx,
                &[([127, 0, 0, 1], *port).into()],
                [71; 20],
            )
            .unwrap();
        assert_eq!(r.manifest_id, b.manifest_id());
        assert_eq!(r.mapping_id, b.mapping_id());
        assert_eq!(r.info_hash, b.info_hash());
        assert_eq!(r.supplying_peers.len(), 1);
        rows.push(json!([
            r.cached_chunks,
            r.downloaded_chunks,
            r.downloaded_bytes
        ]));
    }
    let fetched = now(start);
    let actual = receiver.verify_complete(&target, pin, &ctx).unwrap();
    assert_eq!(actual.commitment, ctx.commitment);
    let read = receiver.readback_usage();
    let done = now(start);
    drop(target);
    let access = authorized(p, path, 121, start);
    json!({"initial":initial,"rows":rows,"usage":stats(receiver.usage()),"access":access,
        "readback":[read.attempts,read.completed,read.reserved_bytes,read.reserved_chunks],
        "ns":[ready,fetched,done,now(start)]})
}

fn main() {
    let t = Instant::now();
    let a: Vec<_> = std::env::args().skip(1).collect();
    let change = a[1].parse::<u8>().unwrap();
    assert!(change <= 2);
    if a[0] == "publish" {
        emit(publish(change));
        return;
    }
    let p = load(&a[2], change);
    let k = a[3].parse::<usize>().unwrap();
    assert!(matches!(k, 0 | 2 | 8 | 12));
    let target = format!("r{k}.sqlite");
    let result = match a[0].as_str() {
        "seed" => serve(&p, false, t),
        "partial" => serve(&p, true, t),
        "pause" => pause(&p, &target, k, a[4].parse().unwrap(), t),
        "examine" => examine(&p, &target, t),
        "finish" => finish(
            &p,
            &target,
            &a[4..]
                .iter()
                .map(|s| s.parse().unwrap())
                .collect::<Vec<_>>(),
            t,
        ),
        "valid" => authorized(&p, &target, 169, t),
        "expired" => authorized(&p, &target, 170, t),
        _ => unreachable!(),
    };
    emit(result)
}
