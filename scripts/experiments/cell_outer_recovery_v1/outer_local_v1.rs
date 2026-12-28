//! Synthetic, local erasure and version recovery. No protocol or publication authority.
use serde_json::json;
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeSet,
    fs,
    path::{Path, PathBuf},
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{
    CellCacheConfigV4, CellChunkDeltaV1, CellContextV1, CellManifestV1, CellReleaseLimitsV1,
    CellReleaseManifestV1, CellRs46ChunkBindingV1, CellRs46ShardV1, CellStoreV1,
};
type Id = [u8; 32];
type ReadRow = (u8, Id, Vec<u8>);
const K: usize = 65;
const A: usize = 14;
const B: usize = 16384;
fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 128 * 1024 * 1024,
        max_logical_bytes: 64 * 1024 * 1024,
        max_chunk_rows: 4096,
        max_manifest_rows: 256,
    }
}
fn limits() -> CellReleaseLimitsV1 {
    CellReleaseLimitsV1 {
        max_payload_bytes: (K * B) as u64,
        max_chunks: K as u64,
        deadline: Instant::now() + Duration::from_secs(15),
    }
}
// Interpolate equal-length blocks in the field used by CRS1. Outer row
// numbers and order are pinned by this experiment's caller, never by TCR1.
fn mul(mut a: u8, mut b: u8) -> u8 {
    let mut out = 0;
    while b > 0 {
        if b & 1 == 1 {
            out ^= a
        }
        b >>= 1;
        let carry = a & 128 != 0;
        a <<= 1;
        if carry {
            a ^= 0x1d;
        }
    }
    out
}
fn inverse(x: u8) -> u8 {
    assert_ne!(x, 0);
    let (mut a, mut b, mut c) = (x, 254u8, 1u8);
    while b > 0 {
        if b & 1 == 1 {
            c = mul(c, a);
        }
        a = mul(a, a);
        b >>= 1;
    }
    c
}
fn interpolate(rows: &[(u8, Vec<u8>)], target: u8) -> Vec<u8> {
    assert!(!rows.is_empty() && rows.len() <= K);
    let width = rows[0].1.len();
    assert!(width > 0 && width <= B);
    let mut out = vec![0; width];
    for (i, data) in rows {
        assert_eq!(data.len(), width);
        let (mut top, mut bottom) = (1, 1);
        for (j, _) in rows {
            if i != j {
                top = mul(top, target ^ j);
                bottom = mul(bottom, i ^ j);
            }
        }
        let coefficient = mul(top, inverse(bottom));
        let table: [u8; 256] = std::array::from_fn(|x| mul(x as u8, coefficient));
        for (result, &v) in out.iter_mut().zip(data) {
            *result ^= table[v as usize];
        }
    }
    out
}
fn payload(version: usize, row: usize) -> Vec<u8> {
    let mut x = 0x4f1237u64 + (row as u64) * 1009 + if row == 7 { version as u64 } else { 0 };
    (0..B)
        .map(|_| {
            x = x.wrapping_mul(6364136223846793005).wrapping_add(1);
            (x >> 56) as u8
        })
        .collect()
}
fn digest(bytes: &[u8]) -> Id {
    Sha256::digest(bytes).into()
}
struct Catalog {
    release: CellReleaseManifestV1,
    ordered: Vec<Id>,
    descriptors: Vec<Vec<u8>>,
    encoded_bytes: usize,
}
fn slot(base: &Path, peer: usize, id: Id) -> PathBuf {
    base.join(format!("slot-{peer}")).join(hex::encode(id))
}
fn publish(base: &Path, version: usize, parent: Id) -> Catalog {
    let context = CellContextV1 {
        family: "synthetic-outer-v1".into(),
        base: [1; 32],
        parent,
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    };
    let local = tempfile::tempdir().unwrap();
    let source = CellStoreV1::open(&local.path().join("source.sqlite"), config()).unwrap();
    let data: Vec<_> = (0..K).map(|i| (i as u8, payload(version, i))).collect();
    let mut ordered = Vec::new();
    let mut descriptors = Vec::new();
    let mut encoded_bytes = 0;
    for i in 0..K + A {
        let body = if i < K {
            data[i].1.clone()
        } else {
            interpolate(&data, i as u8)
        };
        let input = local.path().join("input");
        fs::write(&input, &body).unwrap();
        let manifest = source.pack_file(&input, context.clone(), B as u32).unwrap();
        let id = manifest.id();
        ordered.push(id);
        descriptors.push(manifest.encode());
        let binding =
            CellRs46ChunkBindingV1::from_pinned_manifest(&manifest, id, &context, 0).unwrap();
        for shard in binding.encode_chunk(&body).unwrap() {
            let wire = shard.encode();
            encoded_bytes += wire.len();
            let name = slot(base, shard.index() as usize, id);
            assert!(!name.exists());
            fs::write(name, wire).unwrap();
        }
    }
    assert_eq!(ordered.iter().collect::<BTreeSet<_>>().len(), K + A);
    let release = CellReleaseManifestV1::new(context, ordered[..K].to_vec()).unwrap();
    source.verify_release_complete(&release, limits()).unwrap();
    drop(source);
    local.close().unwrap();
    Catalog {
        release,
        ordered,
        descriptors,
        encoded_bytes,
    }
}
impl Catalog {
    fn open(&self, row: usize) -> CellManifestV1 {
        let manifest = CellManifestV1::decode(&self.descriptors[row]).unwrap();
        assert_eq!(manifest.id(), self.ordered[row]);
        assert_eq!(manifest.context(), self.release.context());
        assert_eq!(manifest.chunks().len(), 1);
        assert_eq!(manifest.size(), B as u64);
        manifest
    }
    fn fetch(&self, base: &Path, row: usize, bytes: &mut usize) -> Option<Vec<u8>> {
        let manifest = self.open(row);
        let id = self.ordered[row];
        let binding =
            CellRs46ChunkBindingV1::from_pinned_manifest(&manifest, id, self.release.context(), 0)
                .unwrap();
        let mut inputs = Vec::new();
        for peer in 0..6 {
            match fs::read(slot(base, peer, id)) {
                Ok(raw) => {
                    *bytes += raw.len();
                    let shard = CellRs46ShardV1::decode(&raw).unwrap();
                    assert_eq!(shard.index() as usize, peer);
                    inputs.push(shard);
                }
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
                Err(e) => panic!("{e}"),
            }
        }
        if inputs.len() < 4 {
            assert!(binding.recover_chunk(&inputs).is_err());
            return None;
        }
        let raw = binding.recover_chunk(&inputs).unwrap();
        assert_eq!(digest(&raw), manifest.payload_sha256());
        Some(raw)
    }
    fn read_rows(&self, base: &Path) -> (Vec<ReadRow>, usize) {
        let mut bytes = 0;
        let rows = (0..K + A)
            .filter_map(|i| {
                self.fetch(base, i, &mut bytes)
                    .map(|raw| (i as u8, self.ordered[i], raw))
            })
            .collect();
        (rows, bytes)
    }
    fn restore(&self, rows: &[ReadRow]) -> Option<Vec<Vec<u8>>> {
        if rows.len() < K || rows.len() > K + A || !rows.windows(2).all(|w| w[0].0 < w[1].0) {
            return None;
        }
        for (row, id, bytes) in rows {
            if *row as usize >= K + A
                || *id != self.ordered[*row as usize]
                || bytes.len() != B
                || digest(bytes) != self.open(*row as usize).payload_sha256()
            {
                return None;
            }
        }
        let known: Vec<_> = rows[..K]
            .iter()
            .map(|(i, _, raw)| (*i, raw.clone()))
            .collect();
        let mut recovered = Vec::new();
        for i in 0..K {
            let raw = match known.iter().find(|(j, _)| *j as usize == i) {
                Some((_, bytes)) => bytes.clone(),
                None => interpolate(&known[..K], i as u8),
            };
            if digest(&raw) != self.open(i).payload_sha256() {
                return None;
            }
            recovered.push(raw);
        }
        Some(recovered)
    }
    fn cold_read(&self, rows: &[Vec<u8>], version: usize) {
        let local = tempfile::tempdir().unwrap();
        let path = local.path().join("consumer.sqlite");
        let store = CellStoreV1::open(&path, config()).unwrap();
        for (i, raw) in rows.iter().enumerate() {
            let manifest = store
                .put_manifest(self.ordered[i], &self.descriptors[i])
                .unwrap();
            store.put_chunk(&manifest.chunks()[0], raw).unwrap();
        }
        store
            .verify_release_complete(&self.release, limits())
            .unwrap();
        drop(store);
        self.verify_cold(&path, version);
    }
    fn verify_cold(&self, path: &Path, version: usize) {
        let local = tempfile::tempdir().unwrap();
        let cold = CellStoreV1::open_read_only(path).unwrap();
        let release = CellReleaseManifestV1::decode(&self.release.encode()).unwrap();
        assert_eq!(release.id(), self.release.id());
        cold.verify_release_complete(&release, limits()).unwrap();
        for i in 0..K {
            let m = cold.manifest(self.ordered[i]).unwrap().unwrap();
            let name = local.path().join(format!("read-{i}"));
            cold.materialize(&m, &name).unwrap();
            assert_eq!(fs::read(name).unwrap(), payload(version, i));
        }
    }
}
fn crosscheck(base: &Path, cat: &Catalog) {
    let m = cat.open(0);
    let binding =
        CellRs46ChunkBindingV1::from_pinned_manifest(&m, m.id(), cat.release.context(), 0).unwrap();
    let all: Vec<_> = (0..6)
        .map(|n| CellRs46ShardV1::decode(&fs::read(slot(base, n, m.id())).unwrap()).unwrap())
        .collect();
    let mut seen = 0;
    for i in 0..6 {
        for j in i + 1..6 {
            let native: Vec<_> = all
                .iter()
                .enumerate()
                .filter(|(n, _)| *n != i && *n != j)
                .map(|(_, s)| s.clone())
                .collect();
            let inner: Vec<_> = native
                .iter()
                .map(|s| (s.index(), s.payload().to_vec()))
                .collect();
            assert_eq!(binding.recover_chunk(&native).unwrap(), payload(0, 0));
            for target in [i, j] {
                assert_eq!(interpolate(&inner, target as u8), all[target].payload());
            }
            seen += 1;
        }
    }
    assert_eq!(seen, 15);
}
// The target version is owner-pinned independently. Reuse bytes in the native
// CAS, never a previous shard envelope, manifest association, or release.
fn migrate(base: &Path, first: &Catalog, second: &Catalog) -> serde_json::Value {
    let temp = tempfile::tempdir().unwrap();
    let path = temp.path().join("migration.sqlite");
    let mut bytes = 0;
    let store = CellStoreV1::open(&path, config()).unwrap();
    for i in 0..K {
        let m = store
            .put_manifest(first.ordered[i], &first.descriptors[i])
            .unwrap();
        let raw = first.fetch(base, i, &mut bytes).unwrap();
        store.put_chunk(&m.chunks()[0], &raw).unwrap();
    }
    store
        .verify_release_complete(&first.release, limits())
        .unwrap();
    assert_eq!(store.cache_usage().unwrap().chunk_rows, K as u64);
    drop(store);
    first.verify_cold(&path, 0);
    let store = CellStoreV1::open(&path, config()).unwrap();
    let (mut reused, mut wire, mut recipes) = (0, 0, 0);
    let mut retained = Vec::new();
    for i in 0..K {
        let old = store.manifest(first.ordered[i]).unwrap().unwrap();
        let next = second.open(i);
        let encoded = CellChunkDeltaV1::between(&old, &next).unwrap().encode();
        recipes += encoded.len();
        let delta = CellChunkDeltaV1::decode(&encoded).unwrap();
        assert_eq!(delta.base(), first.ordered[i]);
        assert_eq!(delta.target().id(), second.ordered[i]);
        let plan = delta.verify(&old).unwrap();
        store
            .put_manifest(second.ordered[i], &second.descriptors[i])
            .unwrap();
        let want = &next.chunks()[0];
        if plan.reused_chunks == 1 {
            assert_eq!(plan.new_chunks, 0);
            let found = store.chunk(want.sha256).unwrap().unwrap();
            assert_eq!(digest(&found), next.payload_sha256());
            reused += 1;
            retained.push((i as u8, second.ordered[i], found));
        } else {
            assert_eq!(plan.new_chunks, 1);
            assert!(store.chunk(want.sha256).unwrap().is_none());
            let raw = second.fetch(base, i, &mut wire).unwrap();
            store.put_chunk(want, &raw).unwrap();
        }
    }
    let usage = store.cache_usage().unwrap();
    assert_eq!(usage.chunk_rows, (K + 1) as u64);
    assert_eq!(usage.manifest_rows, (2 * K) as u64);
    assert_eq!(reused, K - 1);
    assert_eq!(wire * K, bytes);
    drop(store);
    first.verify_cold(&path, 0);
    second.verify_cold(&path, 1);
    // Fall back to one target parity block when the direct updated row
    // cannot be assembled. Use only the CAS hits collected above.
    let changed = 7;
    let from = slot(base, 3, second.ordered[changed]);
    let parked = temp.path().join("offline-changed");
    fs::rename(&from, &parked).unwrap();
    let mut rescue = 0;
    assert!(second.fetch(base, changed, &mut rescue).is_none());
    assert_eq!(retained.len(), K - 1);
    assert!(second.restore(&retained).is_none());
    let parity = second.fetch(base, K, &mut rescue).unwrap();
    retained.push((K as u8, second.ordered[K], parity));
    let rebuilt = second.restore(&retained).unwrap();
    second.cold_read(&rebuilt, 1);
    assert_eq!(rescue * 4, wire * 7);
    fs::rename(parked, from).unwrap();
    json!({"repair_after_direct_miss_crs1":rescue,
   "repair_parity_tcm1":second.descriptors[K].len(),"initial_crs1":bytes,"delta_crs1":wire,"target_tcx1":recipes,
   "target_tcr1":second.release.encode().len(),"target_tcm1":second.descriptors[..K].iter().map(Vec::len).sum::<usize>(),
   "cas_chunks":usage.chunk_rows,"cas_manifests":usage.manifest_rows,"verified_hits":reused})
}
#[test]
fn local_two_version_round_trip() {
    let tmp = tempfile::tempdir().unwrap();
    let base = tmp.path();
    for i in 0..6 {
        fs::create_dir(base.join(format!("slot-{i}"))).unwrap();
    }
    let start = Instant::now();
    let first = publish(base, 0, [2; 32]);
    let second = publish(base, 1, first.release.id());
    let publication = start.elapsed().as_micros();
    assert_ne!(first.release.id(), second.release.id());
    let same_payload = (0..K)
        .filter(|&i| first.open(i).payload_sha256() == second.open(i).payload_sha256())
        .count();
    assert_eq!(same_payload, K - 1);
    let mut permuted = first.ordered[..K].to_vec();
    permuted.swap(0, 1);
    let ordered_again =
        CellReleaseManifestV1::new(first.release.context().clone(), permuted).unwrap();
    assert_eq!(ordered_again.id(), first.release.id());
    let shared_ids = first
        .ordered
        .iter()
        .filter(|key| second.ordered.contains(key))
        .count();
    assert_eq!(shared_ids, 0);
    crosscheck(base, &first);
    for peer in [4, 5] {
        fs::rename(
            base.join(format!("slot-{peer}")),
            base.join(format!("offline-{peer}")),
        )
        .unwrap();
    }
    let migration = migrate(base, &first, &second);
    let mut observations = Vec::new();
    for (version, catalog) in [&first, &second].into_iter().enumerate() {
        // A single block remains directly readable using four local stores.
        let mut one = 0;
        assert_eq!(
            catalog.fetch(base, K - 1, &mut one).unwrap(),
            payload(version, K - 1)
        );
        for i in 0..A {
            fs::remove_file(slot(base, 3, catalog.ordered[i])).unwrap();
        }
        let started = Instant::now();
        let (rows, bytes) = catalog.read_rows(base);
        let fetch_us = started.elapsed().as_micros();
        assert_eq!(rows.len(), K);
        let repair = Instant::now();
        let recovered = catalog.restore(&rows).unwrap();
        let repair_us = repair.elapsed().as_micros();
        catalog.cold_read(&recovered, version);
        let mut wrong = rows.clone();
        wrong[0].0 = wrong[1].0;
        assert!(catalog.restore(&wrong).is_none());
        let other = [&second, &first][version];
        assert!(other.restore(&rows).is_none());
        // Same payload at row 14, but the associated manifests describe different releases.
        let mut mixed = rows.clone();
        mixed[0].1 = other.ordered[A];
        assert_eq!(digest(&mixed[0].2), other.open(A).payload_sha256());
        assert!(catalog.restore(&mixed).is_none());
        mixed[0].1 = catalog.ordered[A];
        mixed[0].2[23] ^= 1;
        assert!(catalog.restore(&mixed).is_none());
        fs::remove_file(slot(base, 3, catalog.ordered[A])).unwrap();
        let (short, _) = catalog.read_rows(base);
        assert_eq!(short.len(), K - 1);
        assert!(catalog.restore(&short).is_none());
        observations.push(json!({"version":version,"stored_shard_bytes":catalog.encoded_bytes,"one_block_bytes":one,
  "read_shard_bytes":bytes,"read_us":fetch_us,"repair_us":repair_us,"cold_materialized":recovered.len(),
  "unreadable_with_one_more_erasure":true}));
    }
    println!(
        "OUTER{}",
        json!({"migration":migration,"versions":observations,"publish_us":publication,
 "unchanged_payloads":same_payload,"common_manifest_ids":shared_ids,"live_operators":0,"pn5_qualified":false})
    );
}
