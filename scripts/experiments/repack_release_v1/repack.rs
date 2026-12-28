// Exercise native TCR1 and one-chunk TCM1 on a disposable test export.
use super::*;
use serde_json::json;
use std::time::Instant;

type Id = [u8; 32];
const LEN: [usize; 3] = [3644, 1028, 3084];
const WHOLE: usize = 16 * (3644 + 1028 + 3084);
const WIDTHS: [usize; 3] = [1, 3, 6];

fn make_model(changes: usize) -> Vec<u8> {
    let mut all = Vec::with_capacity(WHOLE);
    for i in 0..48 {
        let changed = i % 3 == 1 && i / 3 < changes;
        let tag = (i + if changed { 64 } else { 0 }) as u8;
        all.extend(std::iter::repeat_n(tag, LEN[i % 3]));
    }
    all
}

fn profile(width: usize, parent: Id) -> CellContextV1 {
    assert!(WIDTHS.contains(&width));
    CellContextV1 {
        family: "repack-release-v1".into(),
        parent,
        layout: [10 + width as u8; 32],
        ..context()
    }
}

fn segments(width: usize, bytes: &[u8]) -> Vec<&[u8]> {
    assert_eq!(bytes.len(), WHOLE);
    assert!(WIDTHS.contains(&width));
    let mut cursor = 0;
    (0..48)
        .step_by(width)
        .map(|i| {
            let start = cursor;
            cursor += (i..i + width).map(|x| LEN[x % 3]).sum::<usize>();
            assert!(cursor - start <= 16_384);
            &bytes[start..cursor]
        })
        .collect()
}

// Order comes from a caller-supplied catalog. TCR1 itself sorts identifiers.
struct Catalog {
    set: CellReleaseManifestV1,
    order: Vec<Id>,
    width: usize,
}

fn pack(store: &CellStoreV1, input: &Path, width: usize, parent: Id, bytes: &[u8]) -> Catalog {
    let ctx = profile(width, parent);
    let mut order = Vec::new();
    for data in segments(width, bytes) {
        fs::write(input, data).unwrap();
        let cell = store.pack_file(input, ctx.clone(), 16_384).unwrap();
        assert_eq!(cell.chunks().len(), 1);
        order.push(cell.id());
    }
    let set = CellReleaseManifestV1::new(ctx, order.clone()).unwrap();
    store
        .verify_release_complete(&set, release_limits())
        .unwrap();
    Catalog { set, order, width }
}

fn read(store: &CellStoreV1, source: &Catalog) -> Vec<u8> {
    store
        .verify_release_complete(&source.set, release_limits())
        .unwrap();
    let ctx = source.set.context();
    assert_eq!(*ctx, profile(source.width, ctx.parent));
    let rebuilt = CellReleaseManifestV1::new(ctx.clone(), source.order.clone()).unwrap();
    assert_eq!(rebuilt, source.set);
    let mut bytes = Vec::with_capacity(WHOLE);
    for id in &source.order {
        let m = store.manifest(*id).unwrap().unwrap();
        assert_eq!(m.id(), *id);
        assert_eq!(m.context(), ctx);
        assert_eq!(m.chunks().len(), 1);
        let part = store.chunk(m.chunks()[0].sha256).unwrap().unwrap();
        assert_eq!(<[u8; 32]>::from(Sha256::digest(&part)), m.payload_sha256());
        bytes.extend(part);
    }
    assert_eq!(bytes.len(), WHOLE);
    bytes
}

// No target payload or ordered target catalog enters this operation.
fn seed(store: &CellStoreV1, old: &Catalog, target: &CellReleaseManifestV1, width: usize) -> usize {
    assert_eq!(target.context(), &profile(width, old.set.id()));
    let image = read(store, old);
    let mut hits = 0;
    for data in segments(width, &image) {
        let sha256 = Sha256::digest(data).into();
        let chunk = CellChunkV1 {
            size: data.len() as u32,
            sha256,
        };
        let m = CellManifestV1::new(
            target.context().clone(),
            data.len() as u64,
            sha256,
            16_384,
            vec![chunk.clone()],
        )
        .unwrap();
        let id = m.id();
        if target.cells().binary_search(&id).is_ok() {
            store.put_chunk(&chunk, data).unwrap();
            let cached = store.put_manifest(id, &m.encode()).unwrap();
            assert_eq!(cached, m);
            store.verify_complete(&cached).unwrap();
            hits += 1;
        }
    }
    hits
}

#[derive(Default)]
struct Traffic {
    attempts: u64,
    replies: u64,
    payload: u64,
    cached: usize,
    pulled: usize,
}

fn acquire(store: &CellStoreV1, target: &CellReleaseManifestV1, peer: SocketAddr) -> Traffic {
    let mut sum = Traffic::default();
    for id in target.cells() {
        let (m, r) = fetch_cell(store, *id, &[peer], limits()).unwrap();
        assert_eq!(m.context(), target.context());
        assert_eq!(m.id(), *id);
        assert_eq!(r.manifest_id, *id);
        assert_eq!(r.rejected_responses, 0);
        assert_eq!(r.downloaded_chunks + r.cached_chunks, 1);
        sum.attempts += r.connection_attempts;
        sum.replies += r.received_response_bytes;
        sum.payload += r.downloaded_bytes;
        sum.cached += r.cached_chunks;
        sum.pulled += r.downloaded_chunks;
    }
    store
        .verify_release_complete(target, release_limits())
        .unwrap();
    sum
}

fn compare(old_width: usize, width: usize, changes: usize) {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path();
    let src = path.join("source");
    let input = path.join("input");
    let origin = CellStoreV1::open(&src, cache_config()).unwrap();
    let before = make_model(0);
    let after = make_model(changes);
    let old = pack(&origin, &input, old_width, [2; 32], &before);
    let next = pack(&origin, &input, width, old.set.id(), &after);
    drop(origin);
    fs::remove_file(&input).unwrap();
    let peer = Peer::start(&src);
    let wire = next.set.encode();
    let target = CellReleaseManifestV1::decode(&wire).unwrap();
    assert_eq!(target.id(), next.set.id());
    for local in [false, true] {
        let db = path.join(if local { "local" } else { "plain" });
        let warm = CellStoreV1::open(&db, cache_config()).unwrap();
        let first = acquire(&warm, &old.set, peer.address);
        assert_eq!(first.payload, WHOLE as u64);
        assert_eq!(first.cached, 0);
        assert_eq!(read(&warm, &old), before);
        drop(warm);
        let store = CellStoreV1::open(&db, cache_config()).unwrap();
        let t = Instant::now();
        let hits = if local {
            seed(&store, &old, &target, width)
        } else {
            0
        };
        let prep = t.elapsed().as_nanos() as u64;
        let fetch = Instant::now();
        let stats = acquire(&store, &target, peer.address);
        let took = fetch.elapsed().as_nanos() as u64;
        let again = acquire(&store, &target, peer.address);
        assert_eq!((again.attempts, again.replies, again.payload), (0, 0, 0));
        let usage = store.cache_usage().unwrap();
        drop(store);
        let cold = CellStoreV1::open(&db, cache_config()).unwrap();
        assert_eq!(cold.cache_usage().unwrap(), usage);
        assert_eq!(read(&cold, &old), before);
        assert_eq!(read(&cold, &next), after);
        println!(
            "REPACK{}",
            json!({
                "from":old_width,"to":width,"changes":changes,"local":local,"hits":hits,
                "previous":hex::encode(old.set.id()),"target":hex::encode(target.id()),
                "catalog":wire.len(),"first":[first.attempts,first.replies,first.payload],
                "tcp":[stats.attempts,stats.replies,stats.payload,stats.cached,stats.pulled],
                "storage":[usage.logical_bytes,usage.chunk_rows,usage.manifest_rows],
                "clock_ns":[prep,took]
            })
        );
    }
    peer.stop();
}

#[test]
fn reassemble_only_exact_target_members() {
    for a in WIDTHS {
        for b in WIDTHS {
            for updates in [0, 1, 16] {
                compare(a, b, updates);
            }
        }
    }
}
