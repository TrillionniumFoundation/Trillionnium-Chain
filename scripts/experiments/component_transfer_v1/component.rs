// Temporary child of the repacking test. All network services are loopback.
use super::*;

struct Change {
    index: usize,
    id: Id,
}

struct Pins<'a> {
    release: &'a CellReleaseManifestV1,
    width: usize,
    image: Id,
}

fn range(i: usize) -> std::ops::Range<usize> {
    assert!(i < 16);
    let start = i * LEN.iter().sum::<usize>() + LEN[0];
    start..start + LEN[1]
}

fn publish(input: &Path, replicas: &[CellStoreV1], old: &Catalog, next: &[u8]) -> Vec<Change> {
    let previous = make_model(0);
    let mut updates = Vec::new();
    for i in 0..16 {
        let data = &next[range(i)];
        if data == &previous[range(i)] {
            continue;
        }
        fs::write(input, data).unwrap();
        let mut ids = Vec::new();
        for slot in [i % 3, (i + 1) % 3] {
            let m = replicas[slot]
                .pack_file(input, profile(1, old.set.id()), 16_384)
                .unwrap();
            replicas[slot].verify_complete(&m).unwrap();
            ids.push(m.id());
        }
        assert_eq!(ids[0], ids[1]);
        updates.push(Change {
            index: i,
            id: ids[0],
        });
    }
    updates
}

fn validate_and_install(db: &CellStoreV1, pins: &Pins<'_>, image: &[u8]) -> Option<Catalog> {
    if <[u8; 32]>::from(Sha256::digest(image)) != pins.image {
        return None;
    }
    let ctx = pins.release.context();
    let bodies = segments(pins.width, image);
    let manifests: Vec<_> = bodies
        .iter()
        .map(|body| {
            let sha256 = Sha256::digest(body).into();
            let chunk = CellChunkV1 {
                size: body.len() as u32,
                sha256,
            };
            CellManifestV1::new(ctx.clone(), body.len() as u64, sha256, 16_384, vec![chunk])
                .unwrap()
        })
        .collect();
    let order: Vec<_> = manifests.iter().map(CellManifestV1::id).collect();
    let set = CellReleaseManifestV1::new(ctx.clone(), order.clone()).unwrap();
    if &set != pins.release {
        return None;
    }
    for (m, data) in manifests.iter().zip(bodies) {
        db.put_chunk(&m.chunks()[0], data).unwrap();
        db.put_manifest(m.id(), &m.encode()).unwrap();
    }
    db.verify_release_complete(&set, release_limits()).unwrap();
    Some(Catalog {
        set,
        order,
        width: pins.width,
    })
}

// A local untrusted index narrows the requests. It cannot approve a release.
fn receive(
    store: &CellStoreV1,
    old: &Catalog,
    target: &Pins<'_>,
    hints: &[Change],
    addresses: &[Option<SocketAddr>; 3],
) -> (Catalog, Traffic, [usize; 3]) {
    assert_eq!(
        &profile(target.width, old.set.id()),
        target.release.context()
    );
    let mut image = read(store, old);
    let mut traffic = Traffic::default();
    let mut contacts = [0; 3];
    assert!(hints.len() <= 16 && hints.windows(2).all(|x| x[0].index < x[1].index));
    for hint in hints {
        let i = hint.index;
        let dst = range(i);
        let (slot, peer) = [i % 3, (i + 1) % 3]
            .into_iter()
            .find_map(|n| addresses[n].map(|p| (n, p)))
            .unwrap();
        let (m, r) = fetch_cell(store, hint.id, &[peer], limits()).unwrap();
        assert_eq!(m.id(), hint.id);
        assert_eq!(m.context(), &profile(1, old.set.id()));
        assert_eq!(m.size(), LEN[1] as u64);
        assert_eq!(m.chunks().len(), 1);
        assert_eq!(r.rejected_responses, 0);
        assert_eq!(r.cached_chunks, 0);
        assert_eq!(r.downloaded_chunks, 1);
        assert_eq!(r.supplying_peers.len(), 1);
        assert!(r.supplying_peers.contains(&peer));
        contacts[slot] += 1;
        traffic.attempts += r.connection_attempts;
        traffic.payload += r.downloaded_bytes;
        traffic.replies += r.received_response_bytes;
        let bytes = store.chunk(m.chunks()[0].sha256).unwrap().unwrap();
        image[dst].copy_from_slice(&bytes);
    }
    let candidate = validate_and_install(store, target, &image).unwrap();
    (candidate, traffic, contacts)
}

fn run_case(a: usize, b: usize, k: usize) {
    let shared = tempfile::tempdir().unwrap();
    let root = shared.path();
    let holders: Vec<_> = (0..3).map(|i| root.join(format!("holder-{i}"))).collect();
    let old_bytes = make_model(0);
    let next_bytes = make_model(k);
    let (source, target_wire, target_id, updates, counts) = {
        let scratch = tempfile::tempdir().unwrap();
        let file = scratch.path().join("part");
        let publisher =
            CellStoreV1::open(&scratch.path().join("publisher"), cache_config()).unwrap();
        let source = pack(&publisher, &file, a, [2; 32], &old_bytes);
        let next = pack(&publisher, &file, b, source.set.id(), &next_bytes);
        let replicas: Vec<_> = holders
            .iter()
            .map(|p| CellStoreV1::open(p, cache_config()).unwrap())
            .collect();
        let changes = publish(&file, &replicas, &source, &next_bytes);
        let counts: Vec<_> = replicas
            .iter()
            .map(|r| r.cache_usage().unwrap().manifest_rows)
            .collect();
        assert_eq!(counts.iter().sum::<u64>(), 2 * k as u64);
        if k >= 4 {
            assert!(counts.iter().all(|&v| v < k as u64));
        }
        drop(replicas);
        drop(publisher);
        scratch.close().unwrap();
        (source, next.set.encode(), next.set.id(), changes, counts)
    };
    let target = CellReleaseManifestV1::decode(&target_wire).unwrap();
    assert_eq!(target.id(), target_id);
    let pins = Pins {
        release: &target,
        width: b,
        image: Sha256::digest(&next_bytes).into(),
    };
    for gone in 0..3 {
        let file = root.join("old");
        let db = root.join(format!("receiver-{gone}"));
        let previous = CellStoreV1::open(&db, cache_config()).unwrap();
        let local = pack(&previous, &file, a, [2; 32], &old_bytes);
        assert_eq!(local.set, source.set);
        fs::remove_file(&file).unwrap();
        let prior = previous.cache_usage().unwrap();
        assert!(validate_and_install(&previous, &pins, &old_bytes).is_none());
        assert_eq!(previous.cache_usage().unwrap(), prior);
        drop(previous);
        let mut peers = Vec::new();
        let addresses = std::array::from_fn(|i| {
            if i == gone {
                return None;
            }
            let peer = Peer::start(&holders[i]);
            let addr = peer.address;
            peers.push(peer);
            Some(addr)
        });
        let store = CellStoreV1::open(&db, cache_config()).unwrap();
        let start = Instant::now();
        let (installed, t, contacts) = receive(&store, &local, &pins, &updates, &addresses);
        let ns = start.elapsed().as_nanos() as u64;
        assert_eq!(contacts[gone], 0);
        assert_eq!(contacts.iter().sum::<usize>(), k);
        let usage = store.cache_usage().unwrap();
        drop(store);
        for peer in peers {
            peer.stop();
        }
        let reopened = CellStoreV1::open(&db, cache_config()).unwrap();
        assert_eq!(reopened.cache_usage().unwrap(), usage);
        assert_eq!(read(&reopened, &local), old_bytes);
        assert_eq!(read(&reopened, &installed), next_bytes);
        println!(
            "PIECES{}",
            json!({
                "from":a,"to":b,"changes":k,"omitted":gone,"holders":counts,"contacts":contacts,
                "target":hex::encode(target_id),"catalog":target_wire.len(),"image":hex::encode(pins.image),
                "ids":updates.iter().map(|x|hex::encode(x.id)).collect::<Vec<_>>(),
                "tcp":[t.attempts,t.replies,t.payload],"elapsed_ns":ns,
                "storage":[usage.logical_bytes,usage.chunk_rows,usage.manifest_rows]
            })
        );
    }
}

#[test]
fn reassemble_grouped_release_from_component_peers() {
    for a in WIDTHS {
        for b in WIDTHS {
            for changes in [1, 4, 16] {
                run_case(a, b, changes);
            }
        }
    }
}
