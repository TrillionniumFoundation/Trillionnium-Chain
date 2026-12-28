// Compile only as a child of the native authenticated discovery test module.
use super::*;
use crate::cell::{CellReleaseLimitsV1, CellReleaseManifestV1};
use serde_json::{json, Value};
use std::ops::Range;

type Id = [u8; 32];
const TRIPLE: usize = 7756;
const GROUP: usize = TRIPLE * 2;
const CHANGED: usize = 1028;

fn image(k: usize) -> Vec<u8> {
    (0..48)
        .flat_map(|i| {
            let tag = i + if i % 3 == 1 && i / 3 < k { 64 } else { 0 };
            std::iter::repeat_n(tag as u8, [3644, 1028, 3084][i % 3])
        })
        .collect()
}

fn profile(code: usize, parent: Id) -> CellContextV1 {
    CellContextV1 {
        family: "repack-release-v1".into(),
        base: [1; 32],
        parent,
        tokenizer: [3; 32],
        layout: [10 + code as u8; 32],
        runtime: [5; 32],
    }
}

fn release(
    db: &CellStoreV1,
    file: &Path,
    parent: Id,
    image: &[u8],
) -> (CellReleaseManifestV1, Vec<Id>) {
    assert_eq!(image.len(), GROUP * 8);
    let c = profile(6, parent);
    let mut ids = Vec::new();
    for b in image.chunks_exact(GROUP) {
        fs::write(file, b).unwrap();
        ids.push(db.pack_file(file, c.clone(), 16384).unwrap().id());
    }
    let target = CellReleaseManifestV1::new(c, ids.clone()).unwrap();
    (target, ids)
}

fn read(db: &CellStoreV1, cat: &(CellReleaseManifestV1, Vec<Id>)) -> Vec<u8> {
    let (set, ids) = cat;
    assert_eq!(
        &CellReleaseManifestV1::new(set.context().clone(), ids.clone()).unwrap(),
        set
    );
    db.verify_release_complete(
        set,
        CellReleaseLimitsV1 {
            max_payload_bytes: 1048576,
            max_chunks: 64,
            deadline: deadline(),
        },
    )
    .unwrap();
    let mut data = Vec::new();
    for id in ids {
        let m = db.manifest(*id).unwrap().unwrap();
        assert_eq!(m.id(), *id);
        assert_eq!(m.chunks().len(), 1);
        assert_eq!(m.context(), set.context());
        let b = db.chunk(m.chunks()[0].sha256).unwrap().unwrap();
        assert_eq!(<[u8; 32]>::from(Sha256::digest(&b)), m.payload_sha256());
        data.extend(b);
    }
    data
}

#[derive(Copy, Clone, Debug)]
enum Shape {
    Group,
    Component,
    Stripe,
}
impl Shape {
    fn ranges(self, k: usize) -> Vec<Vec<Range<usize>>> {
        let changed = |i: usize| {
            let start = i * TRIPLE + 3644;
            start..start + CHANGED
        };
        match self {
            Self::Group => (0..k.div_ceil(2))
                .map(|i| std::iter::once(i * GROUP..(i + 1) * GROUP).collect())
                .collect(),
            Self::Component => (0..k).map(|i| vec![changed(i)]).collect(),
            Self::Stripe => (0..k.min(3))
                .map(|i| (i..k).step_by(3).map(changed).collect())
                .collect(),
        }
    }
    fn code(self) -> usize {
        match self {
            Self::Group => 6,
            Self::Component => 1,
            Self::Stripe => 7,
        }
    }
}

struct Object {
    id: Id,
    spans: Vec<Range<usize>>,
    holders: [usize; 2],
}

fn issue(root: &Path, shape: Shape, k: usize, c: &CellContextV1, new: &[u8]) -> Vec<Object> {
    let stores: Vec<_> = (0..3)
        .map(|i| CellStoreV1::open(&root.join(format!("store-{i}")), cache()).unwrap())
        .collect();
    let file = root.join("upload");
    let mut result = Vec::new();
    for (i, spans) in shape.ranges(k).into_iter().enumerate() {
        let data: Vec<_> = spans
            .iter()
            .flat_map(|r| new[r.clone()].iter().copied())
            .collect();
        assert!(data.len() <= 16384);
        fs::write(&file, &data).unwrap();
        let holders = [i % 3, (i + 1) % 3];
        let ids = holders.map(|slot| {
            let m = stores[slot].pack_file(&file, c.clone(), 16384).unwrap();
            stores[slot].verify_complete(&m).unwrap();
            m.id()
        });
        assert_eq!(ids[0], ids[1]);
        result.push(Object {
            id: ids[0],
            spans,
            holders,
        });
    }
    fs::remove_file(file).unwrap();
    for (i, db) in stores.iter().enumerate() {
        let found = db.cache_usage().unwrap().manifest_rows as usize;
        assert_eq!(
            found,
            result
                .iter()
                .filter(|item| item.holders.contains(&i))
                .count()
        );
        if result.len() >= 3 {
            assert!(found < result.len());
        }
    }
    result
}

fn count(x: &CellDiscoveryObservationV3) -> [u64; 4] {
    assert_eq!(
        (
            x.rejected_records,
            x.capacity_rejections,
            x.rejected_bootstraps,
            x.ineligible_bootstraps
        ),
        (0, 0, 0, 0)
    );
    [
        x.connection_attempts,
        x.received_response_bytes,
        x.verification_attempts() as u64,
        x.signing_attempts() as u64,
    ]
}

// One shard covers at most four objects, each with two real advertisements.
// Reuse its original directory, bootstrap keys and per-service limits.
struct Directory {
    servers: Vec<Rendezvous>,
    client: CellProviderDirectoryV3,
    policy: CellDiscoveryAddressPolicyV1,
}

impl Directory {
    fn start(
        path: &Path,
        peers: &[SocketAddr],
        keys: &CellPqKeyPinsV2,
        d: usize,
        index: usize,
    ) -> Self {
        fs::create_dir(path).unwrap();
        let servers: Vec<_> = (0..d)
            .map(|j| {
                Rendezvous::start(
                    &path.join(format!("rv-{j}")),
                    keys.clone(),
                    provider_source_roster(keys),
                    peers,
                    50 + (index * 2 + j) as u8,
                )
            })
            .collect();
        let mut all = peers.to_vec();
        all.extend(servers.iter().map(|s| s.bootstrap.endpoint));
        let pins = CellDiscoverySourcePinsV3::new(
            servers
                .iter()
                .map(|s| CellDiscoverySourcePinV3 {
                    authenticated_key_id: s.authority.key_id,
                    generation: s.authority.generation,
                    ip: s.bootstrap.endpoint.ip(),
                })
                .collect(),
        )
        .unwrap();
        let client =
            CellProviderDirectoryV3::open(&path.join("lookup"), context(), keys.clone(), pins)
                .unwrap();
        Self {
            servers,
            client,
            policy: policy(&all),
        }
    }
    fn options(&self, req: CellDiscoveryRequestV3, who: Option<usize>) -> CellDiscoveryOptionsV3 {
        let nodes: Vec<_> = self
            .servers
            .iter()
            .enumerate()
            .filter_map(|(n, s)| who.is_none_or(|x| x == n).then_some(s))
            .collect();
        CellDiscoveryOptionsV3 {
            request: req,
            bootstraps: nodes.iter().map(|s| s.bootstrap).collect(),
            bootstrap_keys: CellPqKeyPinsV2::new(
                nodes.iter().map(|s| s.authority.clone()).collect(),
            )
            .unwrap(),
            addresses: self.policy.clone(),
        }
    }
    fn finish(self) -> Vec<Value> {
        self.servers
            .into_iter()
            .map(|s| {
                let r = s.finish();
                assert_eq!(r.rejected_requests, 0);
                assert_eq!(r.rejected_records, 0);
                json!([
                    r.connections,
                    r.verification_attempts(),
                    r.signing_attempts()
                ])
            })
            .collect()
    }
}

fn lookup(item: &Object, ctx: &CellContextV1, now: u64) -> CellDiscoveryRequestV3 {
    let mut req = request(item.id, now);
    req.base.cell_context = cell_discovery_context_digest(ctx).unwrap();
    req
}

fn apply(dest: &mut [u8], item: &Object, bytes: &[u8]) {
    let mut input = bytes;
    for r in &item.spans {
        let (next, tail) = input.split_at(r.len());
        dest[r.clone()].copy_from_slice(next);
        input = tail;
    }
    assert!(input.is_empty());
}

fn trial(shape: Shape, k: usize, d: usize, rep: usize, pos: usize) {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    let file = root.join("input");
    let previous = image(0);
    let expected = image(k);
    let cache_path = root.join("receiver");
    let store = CellStoreV1::open(&cache_path, cache()).unwrap();
    let local = release(&store, &file, [2; 32], &previous);
    let old = local.0.id();
    let (pinned, pin) = {
        let temp = tempfile::tempdir().unwrap();
        let publisher = CellStoreV1::open(&temp.path().join("pub"), cache()).unwrap();
        let target = release(&publisher, &file, old, &expected);
        assert_eq!(read(&publisher, &target), expected);
        drop(publisher);
        temp.close().unwrap();
        (target.0, <[u8; 32]>::from(Sha256::digest(&expected)))
    };
    fs::remove_file(&file).unwrap();
    let ctx = profile(shape.code(), old);
    let objects = issue(root, shape, k, &ctx, &expected);
    let signers: Vec<_> = (31..34).map(key_and_pin).collect();
    let keys = CellPqKeyPinsV2::new(signers.iter().map(|(_, p)| p.clone()).collect()).unwrap();
    let now = epoch_now();
    let servers: Vec<_> = (0..3)
        .map(|i| Cells::start(&root.join(format!("store-{i}"))))
        .collect();
    let peers: Vec<_> = servers.iter().map(|s| s.address).collect();
    let dirs: Vec<_> = (0..objects.len().div_ceil(4))
        .map(|i| Directory::start(&root.join(format!("shard-{i}")), &peers, &keys, d, i))
        .collect();
    let mut announcements = Vec::new();
    let mut reads = Vec::new();
    let start = Instant::now();
    for (i, item) in objects.iter().enumerate() {
        let req = lookup(item, &ctx, now);
        let dir = &dirs[i / 4];
        for slot in item.holders {
            let key = &signers[slot].0;
            let advert = record(req, peers[slot], 1, now, key, false);
            for j in 0..d {
                let note = announce_authenticated_cell_provider_pq(
                    &advert,
                    key,
                    &keys,
                    &dir.options(req, Some(j)),
                    limits(),
                    deadline(),
                )
                .unwrap();
                announcements.push(count(&note));
            }
        }
    }
    let announce_ns = start.elapsed().as_nanos() as u64;
    let mut copies = Vec::new();
    for warm in [false, true] {
        let clock = Instant::now();
        let mut result = read(&store, &local);
        let mut calls = Vec::new();
        let bound = deadline();
        for (i, item) in objects.iter().enumerate() {
            let dir = &dirs[i / 4];
            let options = dir.options(lookup(item, &ctx, now), None);
            let output = root.join(format!("item-{i}-{warm}"));
            let (m, report) = fetch_authenticated_discovered_cell_to_file_pq(
                &store,
                &dir.client,
                &options,
                limits(),
                bound,
                &output,
            )
            .unwrap();
            assert_eq!(m.id(), item.id);
            assert_eq!(m.context(), &ctx);
            assert_eq!(report.discovered_providers.len(), 2);
            assert!(item
                .holders
                .iter()
                .all(|&n| report.discovered_providers.contains(&peers[n])));
            assert_eq!(report.manifest_initial_cache_hit, warm);
            let t = report.fetch;
            assert_eq!(t.rejected_responses, 0);
            let bytes = fs::read(&output).unwrap();
            assert_eq!(bytes.len() as u64, m.size());
            assert_eq!(<[u8; 32]>::from(Sha256::digest(&bytes)), m.payload_sha256());
            apply(&mut result, item, &bytes);
            calls.push(json!([
                hex::encode(item.id),
                count(&report.discovery),
                [
                    t.connection_attempts,
                    t.received_response_bytes,
                    t.downloaded_bytes,
                    t.cached_chunks,
                    t.downloaded_chunks,
                    t.supplying_peers.len()
                ]
            ]));
        }
        assert!(Instant::now() < bound);
        assert_eq!(<[u8; 32]>::from(Sha256::digest(&result)), pin);
        let saved = release(&store, &file, old, &result);
        assert_eq!(saved.0, pinned);
        assert_eq!(read(&store, &saved), expected);
        reads.push(json!({"warm":warm,"ns":clock.elapsed().as_nanos() as u64,"calls":calls}));
        copies.push(saved);
    }
    let service: Vec<_> = dirs.into_iter().map(Directory::finish).collect();
    drop(servers);
    let usage = store.cache_usage().unwrap();
    drop(store);
    fs::remove_file(&file).unwrap();
    let check = CellStoreV1::open(&cache_path, cache()).unwrap();
    assert_eq!(check.cache_usage().unwrap(), usage);
    assert_eq!(read(&check, &local), previous);
    for saved in copies {
        assert_eq!(read(&check, &saved), expected);
    }
    println!(
        "SHARDS{}",
        json!({"shape":format!("{shape:?}"),"k":k,"d":d,"rep":rep,"pos":pos,"previous":hex::encode(old),"target":hex::encode(pinned.id()),"image":hex::encode(pin),"announce":announcements,"announce_ns":announce_ns,"reads":reads,"service":service,
    "cache":[usage.logical_bytes,usage.chunk_rows,usage.manifest_rows]})
    );
}

#[test]
fn authenticated_group_component_and_stripe_updates() {
    let shapes = [Shape::Group, Shape::Component, Shape::Stripe];
    for rep in 0..3 {
        for k in [1, 4, 16] {
            for d in [1, 2] {
                for pos in 0..3 {
                    trial(shapes[(rep + pos) % 3], k, d, rep, pos);
                }
            }
        }
    }
}
