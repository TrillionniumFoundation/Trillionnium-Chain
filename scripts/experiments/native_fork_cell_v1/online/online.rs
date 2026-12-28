//! Resolve a current snapshot immediately before every local classification.
//! Catalog placement is known to the test. These are deterministic omissions,
//! not a WAN availability or directory service.
use super::*;

fn replicate(target: &Version, peers: &[CellStoreV1]) -> u64 {
    assert_eq!(peers.len(), 3);
    let mut copied = 0;
    for m in target.version.manifests() {
        let chunk = &m.chunks()[0];
        let holders: Vec<_> = peers
            .iter()
            .enumerate()
            .filter_map(|(i, s)| s.chunk(chunk.sha256).unwrap().map(|bytes| (i, bytes)))
            .collect();
        match &holders[..] {
            [(i, bytes)] => {
                peers[(i + 1) % 3].put_chunk(chunk, bytes).unwrap();
                copied += bytes.len() as u64;
            }
            [(_, a), (_, b)] => assert_eq!(a, b),
            _ => panic!("unexpected placement"),
        }
    }
    copied
}

// Count actual missing bytes, independently of the peer addresses later used.
fn coverage(target: &Version, peers: &[CellStoreV1]) -> Vec<usize> {
    (0..8)
        .map(|mask| {
            target
                .version
                .manifests()
                .iter()
                .flat_map(CellManifestV1::chunks)
                .filter(|piece| {
                    !peers.iter().enumerate().any(|(i, s)| {
                        mask & (1 << i) != 0 && s.chunk(piece.sha256).unwrap().is_some()
                    })
                })
                .map(|piece| piece.size as usize)
                .sum()
        })
        .collect()
}

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
struct Selection {
    tip: Hash,
    generation: u64,
    release: Hash,
    artifact: Hash,
    version: CellVersionCommitmentV1,
}

fn current(node: &Node, choices: &[&Version]) -> Option<Selection> {
    let view = node.read_active().unwrap();
    let mut candidates = choices.iter().filter(|v| v.matches(&view));
    let version = candidates.next()?;
    if candidates.next().is_some() {
        return None;
    }
    Some(Selection {
        tip: view.0,
        generation: view.1,
        release: version.release,
        artifact: version.artifact,
        version: version.commitment,
    })
}

// Only the local serialized owner holds this Node. Release the read database
// and validate the node again before consuming the resident version.
fn consume(
    cfg: &Config,
    node: &Node,
    choices: &[&Version],
    pinned: Selection,
    path: &Path,
) -> Option<Value> {
    if current(node, choices) != Some(pinned) {
        return None;
    }
    let v = choices.iter().find(|v| v.commitment == pinned.version)?;
    let deadline = Instant::now() + Duration::from_secs(10);
    let stop = AtomicBool::new(false);
    let cap = CellResidencyConfigV1 {
        max_resident_bytes: 16384,
        max_resident_closures: 2,
        max_chunk_references: 4,
    };
    let input = CellStoreV1::open_read_only(path).unwrap();
    v.version
        .verify_cached(&input, &v.expected(), limits(deadline))
        .unwrap();
    let mut ram = CellResidencyV1::new(cap).unwrap();
    ram.prepare_cached(&input, v.version.environment(), &v.env, deadline, &stop)
        .unwrap();
    ram.prepare_cached(
        &input,
        v.version.model().closure(),
        &v.model,
        deadline,
        &stop,
    )
    .unwrap();
    drop(input);
    let task = hash(
        b"experiment-v6-current-generation-read-v1",
        &[
            &pinned.tip,
            &pinned.generation.to_le_bytes(),
            &pinned.version,
        ],
    );
    let local = ram
        .admit_local_version(task, &v.version, &v.expected(), cap, deadline, &stop)
        .unwrap();
    if current(node, choices) != Some(pinned) {
        return None;
    }
    let predictions = local
        .with_local(task, &v.expected(), |view| classify(view, cfg, v))
        .unwrap();
    let after = node.read_active().unwrap();
    assert_eq!(after.0, pinned.tip);
    assert_eq!(after.1, pinned.generation);
    assert!(v.matches(&after));
    Some(
        json!({"tip":hex::encode(pinned.tip),"generation":pinned.generation,
            "release":hex::encode(pinned.release),"artifact":hex::encode(pinned.artifact),
            "version":hex::encode(pinned.version),"predictions":predictions,
            "state_root":hex::encode(pon_executor::root(&after.2).unwrap())}),
    )
}

fn partial_paths(dbs: &[PathBuf], absent: usize) -> Vec<PathBuf> {
    dbs.iter()
        .enumerate()
        .filter(|(i, _)| *i != absent)
        .map(|(_, p)| p.clone())
        .collect()
}

#[test]
fn live_restart_omissions_and_exact_selection() {
    let cfg = Config::installed_with_model_profiles(
        evaluation::QUORUM_PROFILE,
        continuity_v1::PROFILE,
        composition::PROFILE,
    )
    .unwrap();
    let settings = Settings::development_with_model_profiles(
        None,
        evaluation::QUORUM_PROFILE,
        continuity_v1::PROFILE,
        composition::PROFILE,
    )
    .unwrap();
    let dir = tempfile::tempdir().unwrap();
    let mut node = Node::open(dir.path(), settings.clone(), 4).unwrap();
    let owner = tempfile::tempdir().unwrap();
    let receivers = tempfile::tempdir().unwrap();
    let dbs: Vec<_> = (0..3)
        .map(|i| owner.path().join(format!("p{i}.db")))
        .collect();
    let dest: Vec<_> = (0..3)
        .map(|i| receivers.path().join(format!("r{i}.db")))
        .collect();
    let a = trained(0, 10);
    let b = trained(16, 10);
    let parent = add(&a, &b);
    let target = add(&trained(0, 25), &trained(1, 25));
    let f = Fixture::new(
        &node.read_active().unwrap().2,
        &cfg,
        0,
        &[a, b],
        &parent,
        &[1, 1],
    );
    let first = generation(&mut node, &cfg, 0, &f);
    node = reopen(node, dir.path(), &settings, &first.view);
    let peers: Vec<_> = dbs.iter().map(|p| cache(p)).collect();
    let v1 = package(&cfg, &first, None, &peers);
    let single = coverage(&v1, &peers);
    let extra1 = replicate(&v1, &peers);
    let doubled = coverage(&v1, &peers);
    assert_eq!(single.iter().filter(|x| **x == 0).count(), 1);
    assert_eq!(doubled.iter().filter(|x| **x == 0).count(), 4);
    drop(peers);
    let pinned1 = current(&node, &[&v1]).unwrap();
    assert!(current(&node, &[]).is_none());
    assert!(current(&node, &[&v1, &v1]).is_none());
    let mut reports = vec![];
    for (absent, path) in dest.iter().enumerate() {
        let transfer = fetch(&v1, &cache(path), &partial_paths(&dbs, absent));
        assert_eq!(transfer["suppliers"], 2);
        let selected = consume(&cfg, &node, &[&v1], pinned1, path).unwrap();
        reports.push(json!({"absent":absent,"first_transfer":transfer,"first":selected}));
    }
    let mut tip = first.view.0;
    for h in 77..=128 {
        tip = append(&mut node, tip, h, vec![]);
    }
    let prior = node.read_active().unwrap();
    assert_eq!(prior.0, tip);
    let unchanged = current(&node, &[&v1]).unwrap();
    assert_ne!(unchanged, pinned1);
    assert_eq!(unchanged.version, pinned1.version);
    assert!(consume(&cfg, &node, &[&v1], pinned1, &dest[0]).is_none());
    let same = consume(&cfg, &node, &[&v1], unchanged, &dest[0]).unwrap();
    let mut z = vec![0_i16; 2 * FEATURES];
    z[FEATURES - 1] = -32;
    let parts = [add(&parent, &z), subtract(&target, &z)];
    let deltas = parts.map(|x| subtract(&x, &parent));
    let next = Fixture::new(
        &prior.2,
        &cfg,
        1,
        &deltas,
        &subtract(&target, &parent),
        &[1, 1],
    );
    assert_eq!(next.bundle.parent_ref, first.release);
    let second = generation(&mut node, &cfg, 1, &next);
    node = reopen(node, dir.path(), &settings, &second.view);
    assert!(current(&node, &[&v1]).is_none());
    let peers: Vec<_> = dbs.iter().map(|p| cache(p)).collect();
    let v2 = package(&cfg, &second, Some(&v1), &peers);
    let extra2 = replicate(&v2, &peers);
    assert_eq!(extra1, (RUNTIME.len() + factor::MODEL_BYTES) as u64);
    assert_eq!(extra2, (END - SPLIT) as u64);
    assert_eq!(doubled, coverage(&v2, &peers));
    let changed: Vec<_> = v2
        .version
        .manifests()
        .iter()
        .flat_map(CellManifestV1::chunks)
        .filter(|p| {
            !v1.version
                .manifests()
                .iter()
                .flat_map(CellManifestV1::chunks)
                .any(|x| x.sha256 == p.sha256)
        })
        .collect();
    assert_eq!(changed.len(), 1);
    let donors: Vec<_> = peers
        .iter()
        .enumerate()
        .filter(|(_, db)| db.chunk(changed[0].sha256).unwrap().is_some())
        .map(|(i, _)| i)
        .collect();
    assert_eq!(donors.len(), 2);
    drop(peers);
    let catalog = [&v1, &v2];
    let pinned2 = current(&node, &catalog).unwrap();
    assert_eq!(pinned2.version, v2.commitment);
    assert!(consume(&cfg, &node, &catalog, unchanged, &dest[0]).is_none());
    for absent in 0..3 {
        let provider = *donors.iter().find(|p| **p != absent).unwrap();
        let transfer = fetch(
            &v2,
            &cache(&dest[absent]),
            std::slice::from_ref(&dbs[provider]),
        );
        assert_eq!(transfer["accepts"], 1);
        assert_eq!(transfer["cached"], 3);
        assert_eq!(transfer["payload"], 1028);
        let selected = consume(&cfg, &node, &catalog, pinned2, &dest[absent]).unwrap();
        let cold_path = receivers.path().join(format!("new-{absent}.db"));
        let cold = fetch(&v2, &cache(&cold_path), &partial_paths(&dbs, absent));
        assert_eq!(cold["suppliers"], 2);
        assert_eq!(
            consume(&cfg, &node, &catalog, pinned2, &cold_path).unwrap(),
            selected
        );
        reports[absent]["warm_supplier"] = json!(provider);
        reports[absent]["second_transfer"] = transfer;
        reports[absent]["cold_second_transfer"] = cold;
        reports[absent]["second"] = selected;
    }
    owner.close().unwrap();
    let mut fork = second.fork_point;
    for height in 184..=204 {
        fork = append(&mut node, fork, height, vec![]);
    }
    assert_eq!(current(&node, &catalog), Some(pinned2));
    let equal = consume(&cfg, &node, &catalog, pinned2, &dest[0]).unwrap();
    assert_eq!(equal, reports[0]["second"]);
    fork = append(&mut node, fork, 205, vec![]);
    let now = node.read_active().unwrap();
    assert_eq!(now.0, fork);
    node = reopen(node, dir.path(), &settings, &now);
    let selected = current(&node, &catalog).unwrap();
    assert_ne!(selected, pinned1);
    assert_eq!(selected.version, pinned1.version);
    assert!(current(&node, &[&v2]).is_none());
    for (path, r) in dest.iter().zip(&mut reports) {
        assert!(consume(&cfg, &node, &catalog, pinned1, path).is_none());
        assert!(consume(&cfg, &node, &catalog, pinned2, path).is_none());
        let active = consume(&cfg, &node, &catalog, selected, path).unwrap();
        assert_eq!(active["predictions"], r["first"]["predictions"]);
        r["surviving"] = active;
    }
    eprintln!(
        "LIVECELL{}",
        json!({"schema":"native-fork-live-control-v1","single_missing":single,"double_missing":doubled,"replication_payload":[extra1,extra2],"unchanged":same,"equal":equal,"reports":reports,"provider_discovery":false,"wan":false,"current_hepta_use":false,"production_activation":false})
    );
}
