//! Read staged TCV1 members into read-only Hepta CAS manifests.
//! A local data observation has no authority to select or execute a candidate.
#![forbid(unsafe_code)]

use codex_hepta_learning_artifacts::{CasArtifactRefV1, CellArtifactManifestV1};
use codex_hepta_types::{Digest32, Digest32Builder, StableId};
use serde_json::{json, Value};
use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;
use std::fs::{self, File};
use std::io::Read;
use std::path::Path;
use trnm_data_availability::cell::{
    digest_hex, CellManifestV1, CellVersionManifestV1, MAX_CELL_VERSION_BYTES_V1,
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const PROFILE: &str = "trnm-hepta-tcv1-readback-v1";
const GROUP: usize = 16;

fn read_member(mut reader: impl Read, manifest: &CellManifestV1) -> Result<Digest32> {
    let mut buffer = vec![0; manifest.chunk_bytes() as usize];
    let mut hash = Digest32Builder::default();
    for chunk in manifest.chunks() {
        let slice = &mut buffer[..chunk.size as usize];
        reader.read_exact(slice)?;
        if Digest32::of_bytes(slice).into_array() != chunk.sha256 {
            return Err("chunk mismatch".into());
        }
        hash.update(slice);
    }
    let payload = hash.finish();
    if reader.read(&mut [0; 1])? != 0 || payload.into_array() != manifest.payload_sha256() {
        return Err("member length or digest mismatch".into());
    }
    Ok(payload)
}

fn group_entries(
    version_id: Digest32,
    entries: &[CasArtifactRefV1],
) -> Result<Vec<CellArtifactManifestV1>> {
    if entries.is_empty()
        || entries
            .windows(2)
            .any(|w| w[0].artifact_id >= w[1].artifact_id)
    {
        return Err("expected distinct ordered members".into());
    }
    let total = entries.len().div_ceil(GROUP);
    let tag = digest_hex(version_id.into_array());
    entries
        .chunks(GROUP)
        .enumerate()
        .map(|(i, members)| {
            let id = StableId::new(format!("tcv1:{tag}:{i}:{total}"))?;
            let group = CellArtifactManifestV1::from_entries(id, members.to_vec())?;
            group.validate()?;
            Ok(group)
        })
        .collect()
}

type Job<'a> = (std::path::PathBuf, &'a CellManifestV1);

fn assign(sizes: &[u64], lanes: usize) -> Vec<Vec<usize>> {
    let mut order: Vec<_> = (0..sizes.len()).collect();
    order.sort_by_key(|&i| std::cmp::Reverse(sizes[i]));
    let mut groups = vec![Vec::new(); lanes];
    let mut loads = vec![0u128; lanes];
    for i in order {
        let lane = (0..lanes)
            .min_by_key(|&j| loads[j])
            .expect("positive worker count");
        loads[lane] += u128::from(sizes[i]);
        groups[lane].push(i);
    }
    groups
}

fn verify_members(jobs: &[Job<'_>], workers: usize) -> Result<()> {
    let check = |i: usize| -> Result<()> {
        let (path, manifest) = &jobs[i];
        read_member(File::open(path)?, manifest)?;
        Ok(())
    };
    if workers == 1 {
        return (0..jobs.len()).try_for_each(check);
    }
    let sizes: Vec<_> = jobs.iter().map(|(_, m)| m.size()).collect();
    std::thread::scope(|scope| -> Result<()> {
        let mut handles = Vec::new();
        for lane in assign(&sizes, workers.min(jobs.len())) {
            let handle = std::thread::Builder::new().spawn_scoped(scope, move || {
                lane.into_iter()
                    .try_for_each(check)
                    .map_err(|e| e.to_string())
            })?;
            handles.push(handle);
        }
        for task in handles {
            task.join().map_err(|_| "worker panic")??;
        }
        Ok(())
    })
}

fn observe(raw: &[u8], expected: &str, stage: &Path, workers: usize) -> Result<Value> {
    let version = CellVersionManifestV1::decode(raw)?;
    let commitment = version.commitment();
    let actual = format!(
        "{}{}",
        digest_hex(commitment[..32].try_into()?),
        digest_hex(commitment[32..].try_into()?)
    );
    if actual != expected || version.encode() != raw {
        return Err("expected a canonical pinned TCV1".into());
    }
    let manifests: BTreeMap<_, _> = version.manifests().iter().map(|m| (m.id(), m)).collect();
    let mut index = BTreeMap::new();
    let mut jobs = Vec::new();
    let mut names = BTreeSet::new();
    let mut bytes = 0u64;
    let mut chunks = 0u64;
    for (scope, closure) in [
        ("model", version.model().closure()),
        ("environment", version.environment()),
    ] {
        for (i, f) in closure.files().iter().enumerate() {
            let name = format!("{scope}-{i}");
            let path = stage.join(&name);
            let manifest = manifests.get(&f.manifest).ok_or("unknown manifest")?;
            let meta = fs::symlink_metadata(&path)?;
            if !meta.is_file() || meta.len() != manifest.size() {
                return Err("expected staged regular member of declared size".into());
            }
            jobs.push((path, *manifest));
            let entry = CasArtifactRefV1 {
                artifact_id: StableId::new(format!("artifact:tcm1:{}", digest_hex(f.manifest)))?,
                content_digest: Digest32::from_array(manifest.payload_sha256()),
                manifest_digest: Digest32::of_bytes(&manifest.encode()),
                compatibility_digest: Digest32::of_bytes(PROFILE.as_bytes()),
                encoded_size_bytes: manifest.size(),
            };
            index.insert(f.manifest, entry);
            names.insert(name);
            bytes = bytes.checked_add(manifest.size()).ok_or("bytes overflow")?;
            chunks += manifest.chunks().len() as u64;
        }
    }
    for file in fs::read_dir(stage)? {
        if !names.remove(file?.file_name().to_str().ok_or("member name")?) {
            return Err("unexpected staged file".into());
        }
    }
    if !names.is_empty() || index.len() != manifests.len() {
        return Err("incomplete coverage".into());
    }
    verify_members(&jobs, workers)?;
    let raw_digest = Digest32::of_bytes(raw);
    let entries: Vec<_> = index.into_values().collect();
    let manifests = group_entries(raw_digest, &entries)?;
    let groups: Vec<_> = manifests
        .iter()
        .map(|g| {
            json!({
                "id":g.manifest_id.as_str(), "entries":g.entries.len(),
                "cas_root":digest_hex(g.cas_root_digest.into_array()),
                "manifest_digest":digest_hex(g.manifest_digest.into_array()),
            })
        })
        .collect();
    Ok(json!({
        "profile":PROFILE, "commitment_sha512":actual,
        "model_root":digest_hex(version.model().id()),
        "environment_closure":digest_hex(version.environment().id()),
        "tcv1_sha256":digest_hex(raw_digest.into_array()),
        "manifests":entries.len(), "bytes_read":bytes,"chunks_read":chunks,
        "groups":groups, "model_executed":false, "selection_authority":false,
        "production_activation":false, "qualification":"HOLD_NO_GO"
    }))
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let [pin, path, stage, extra @ ..] = args.as_slice() else {
        return Err(
            "usage: hepta-tcv1-readback OWNER_COMMITMENT_HEX VERSION.tcv STAGE [WORKERS]".into(),
        );
    };
    let workers = match extra {
        [] => 1,
        [n] => n.to_str().ok_or("worker count")?.parse::<usize>()?,
        _ => return Err("too many arguments".into()),
    };
    if !(1..=4).contains(&workers) {
        return Err("choose 1 through 4 workers".into());
    }
    let mut raw = Vec::new();
    File::open(path)?
        .take(MAX_CELL_VERSION_BYTES_V1 as u64 + 1)
        .read_to_end(&mut raw)?;
    let report = observe(
        &raw,
        pin.to_str().ok_or("commitment encoding")?,
        Path::new(stage),
        workers,
    )?;
    println!("{report}");
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_member_is_assigned_once_with_bounded_largest_load() {
        for n in 1..=64 {
            let sizes: Vec<_> = (0..n).map(|i| 1 + (i * 37) % 23).collect();
            for lanes in 1..=4 {
                let groups = assign(&sizes, lanes);
                let mut order: Vec<_> = groups.iter().flatten().copied().collect();
                order.sort_unstable();
                assert_eq!(order, (0..sizes.len()).collect::<Vec<_>>());
                let peak = groups
                    .iter()
                    .map(|g| g.iter().map(|&i| sizes[i]).sum::<u64>())
                    .max()
                    .unwrap();
                let w = lanes as u64;
                assert!(
                    w * peak <= sizes.iter().sum::<u64>() + (w - 1) * sizes.iter().max().unwrap()
                );
            }
        }
    }

    #[test]
    fn native_groups_preserve_the_entire_ordered_sequence() -> Result<()> {
        let entries: Vec<_> = (0..512)
            .map(|i| CasArtifactRefV1 {
                artifact_id: StableId::new(format!("artifact:test:{i:03}")).unwrap(),
                content_digest: Digest32::of_bytes(format!("member{i}").as_bytes()),
                manifest_digest: Digest32::of_bytes(format!("manifest{i}").as_bytes()),
                compatibility_digest: Digest32::of_bytes(PROFILE.as_bytes()),
                encoded_size_bytes: 1 + i,
            })
            .collect();
        for count in [1, 13, 15, 16, 17, 31, 32, 33, 511, 512] {
            let groups = group_entries(Digest32::of_bytes(b"version"), &entries[..count])?;
            assert_eq!(groups.len(), count.div_ceil(GROUP));
            assert_eq!(
                groups
                    .into_iter()
                    .flat_map(|g| g.entries)
                    .collect::<Vec<_>>(),
                entries[..count]
            );
        }
        Ok(())
    }
}
