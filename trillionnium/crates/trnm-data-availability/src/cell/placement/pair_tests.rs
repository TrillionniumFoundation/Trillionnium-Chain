use super::{CellRecoveryPartV1, CellRecoveryPlacementV1};
use crate::cell::{
    version::tests::owner, version_content::tests::captured, CellFileRoleV1,
    CellRs46ManifestBindingV1, CellRs46ShardV1, CellVersionLoaderContextV1,
};
const IDS: [[u8; 32]; 2] = [[1; 32], [2; 32]];

fn oracle(available: [u8; 2]) -> Option<u32> {
    // Direct enumeration. Select four rows, then assign each to one store.
    let mut best = None;
    for rows in (0_u8..64).filter(|r| r.count_ones() == 4) {
        let mut subset = rows;
        loop {
            let other = rows ^ subset;
            if subset & !available[0] == 0 && other & !available[1] == 0 {
                let cost = subset.count_ones().max(other.count_ones());
                best = Some(best.unwrap_or(4_u32).min(cost));
            }
            if subset == 0 {
                break;
            }
            subset = (subset - 1) & rows;
        }
    }
    best
}

#[test]
fn all_pair_masks_match_minimum_peak_assignment() {
    let mut counts = [0_usize; 5];
    for a in 0_u8..64 {
        for b in 0_u8..64 {
            let expected = oracle([a, b]);
            let plan = CellRecoveryPlacementV1::plan_rs46_pair(IDS, [a, b]).unwrap();
            assert_eq!(plan.is_some(), expected.is_some());
            let Some(plan) = plan else {
                counts[0] += 1;
                continue;
            };
            assert!(plan.windows(2).all(|p| p[0].part < p[1].part));
            let mut used = 0_u8;
            let mut sent = [0_u32; 2];
            for item in plan {
                let k = IDS.iter().position(|v| *v == item.provider_id).unwrap();
                let CellRecoveryPartV1::Rs46(i) = item.part else {
                    panic!("expected a shard")
                };
                assert!(i < 6);
                let selected = 1_u8 << i;
                assert_ne!([a, b][k] & selected, 0);
                assert_eq!(used & selected, 0);
                used |= selected;
                sent[k] += 1;
            }
            assert_eq!(sent[0].max(sent[1]), expected.unwrap());
            counts[expected.unwrap() as usize] += 1;
        }
    }
    assert_eq!(counts, [694, 0, 2974, 384, 44]);
    eprintln!("PAIR_MASKS {counts:?}");
}

#[test]
fn two_store_choices_reopen_pinned_chunk_bytes() {
    let (_dir, source, content) = captured();
    let model = owner(content.version().model().closure(), CellFileRoleV1::Base);
    let environment = owner(
        content.version().environment(),
        CellFileRoleV1::Configuration,
    );
    let expected = CellVersionLoaderContextV1 {
        commitment: content.version().commitment(),
        model: &model,
        environment: &environment,
    };
    let pinned = content
        .pin_for_owner(&expected, content.commitment())
        .unwrap();
    let mut inputs = Vec::new();
    for m in content.version().manifests() {
        pinned.verify_manifest(m).unwrap();
        let binding = CellRs46ManifestBindingV1::new(m, m.id(), m.context()).unwrap();
        for (ordinal, chunk) in m.chunks().iter().enumerate() {
            let value = source.chunk(chunk.sha256).unwrap().unwrap();
            let pin = binding.chunk(ordinal as u32).unwrap();
            let frames = pin.encode_chunk(&value).unwrap().map(|s| s.encode());
            inputs.push((m.id(), ordinal, pin, frames));
        }
    }
    assert_eq!(inputs.len(), 12);
    drop(source);
    // Warm-row selection consumes the same encoded frames and decoder.
    // Counts are payload attribution, not observations from a socket.
    let mut fees = [0usize; 2];
    for cached in 0u8..64 {
        let rows = CellRecoveryPlacementV1::plan_rs46_pair_with_cache(
            IDS,
            [0b010101, 0b101010],
            [3; 32],
            cached,
        )
        .unwrap()
        .unwrap();
        for (id, ordinal, pin, frames) in &inputs {
            let mut shards = Vec::new();
            for p in rows {
                let CellRecoveryPartV1::Rs46(i) = p.part else {
                    panic!("expected shard")
                };
                let bytes = &frames[i as usize];
                let local = p.provider_id == [3; 32];
                assert_eq!(local, cached & (1 << i) != 0);
                fees[usize::from(local)] += bytes.len();
                shards.push(CellRs46ShardV1::decode(bytes).unwrap());
            }
            let bytes = pin.recover_chunk(&shards).unwrap();
            pinned.verify_chunk(*id, *ordinal, &bytes).unwrap();
        }
    }
    assert_eq!(fees, [72 * 33744, 184 * 33744]);
    eprintln!("WARM_RECOVERY 64 12 {fees:?}");

    let mut count = 0;
    let mut seen = std::collections::BTreeSet::new();
    for group in [
        &[3_u8, 12, 48][..],
        &[7, 28, 49],
        &[15, 60, 51],
        &[3, 12, 21, 48],
        &[11, 44, 21, 50],
        &[15, 60, 55, 59],
    ]
    .into_iter()
    .enumerate()
    {
        let (level, stores) = group;
        for (i, a) in stores.iter().copied().enumerate() {
            for b in stores[i + 1..].iter().copied() {
                for absent in (0_u8..64).filter(|m| m.count_ones() == (level % 3) as u32) {
                    let masks = [a & !absent, b & !absent];
                    let chosen = CellRecoveryPlacementV1::plan_rs46_pair(IDS, masks)
                        .unwrap()
                        .unwrap();
                    let mut using = 0_u8;
                    let mut carried = [0_usize; 2];
                    for (id, ordinal, pin, frames) in &inputs {
                        let mut selected = Vec::new();
                        for item in chosen {
                            let k = IDS.iter().position(|v| *v == item.provider_id).unwrap();
                            let CellRecoveryPartV1::Rs46(row) = item.part else {
                                panic!("expected a shard")
                            };
                            assert_ne!(masks[k] & (1 << row), 0);
                            let bytes = &frames[row as usize];
                            carried[k] += bytes.len();
                            selected.push(CellRs46ShardV1::decode(bytes).unwrap());
                            using |= 1 << row;
                        }
                        let value = pin.recover_chunk(&selected).unwrap();
                        pinned.verify_chunk(*id, *ordinal, &value).unwrap();
                    }
                    assert_eq!(carried, [67488, 67488]);
                    seen.insert(using);
                    count += 1;
                }
            }
        }
    }
    assert_eq!(seen.len(), 15);
    assert_eq!(count, 198);
    eprintln!("PAIR_REPLAY {count} {} {}", seen.len(), inputs.len());
}

#[test]
fn cached_pair_all_masks_match_independent_assignment_counts() {
    use sha2::{Digest, Sha256};
    let mut digest = Sha256::new();
    let local = [3; 32];
    let mut groups = [[0u32; 6]; 7];
    for cached in 0_u8..64 {
        for a in 0_u8..64 {
            for b in 0_u8..64 {
                let plan =
                    CellRecoveryPlacementV1::plan_rs46_pair_with_cache(IDS, [a, b], local, cached)
                        .unwrap();
                let group = &mut groups[cached.count_ones() as usize];
                if cached == 0 {
                    assert_eq!(
                        plan,
                        CellRecoveryPlacementV1::plan_rs46_pair(IDS, [a, b]).unwrap()
                    );
                }
                let Some(plan) = plan else {
                    assert!((cached | a | b).count_ones() < 4);
                    group[5] += 1;
                    digest.update([255u8; 3]);
                    continue;
                };
                assert!(plan.windows(2).all(|p| p[0].part < p[1].part));
                let mut counts = [0u8; 3];
                for item in plan {
                    let source = [local, IDS[0], IDS[1]]
                        .iter()
                        .position(|&k| k == item.provider_id)
                        .unwrap();
                    let CellRecoveryPartV1::Rs46(index) = item.part else {
                        panic!("expected a shard")
                    };
                    assert!(index < 6);
                    assert_ne!([cached, a, b][source] & (1 << index), 0);
                    counts[source] += 1;
                }
                let [hits, x, y] = counts;
                assert_eq!(hits, cached.count_ones().min(4) as u8);
                group[(x + y) as usize] += 1;
                digest.update([x + y, x.max(y), x]);
            }
        }
    }
    let hash = hex::encode(digest.finalize());
    assert_eq!(
        hash,
        "4c3f74b9de647f7d36db00e878401f2f997623ba9d4d0ce89dd0f5f6d4b32b08"
    );
    eprintln!("WARM_MASKS {hash} {groups:?}");
}
