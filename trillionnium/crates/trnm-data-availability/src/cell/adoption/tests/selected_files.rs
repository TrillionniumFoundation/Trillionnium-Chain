//! File-backed counterpart to the resident selection tests. A retained handle
//! identifies storage only. All payload reads run under the current selection.
use super::{bootstrap, execution, observe_next, setup, CellAdoptionActionV1, CellAdoptionOwnerV1};
use crate::cell::{
    version::tests::owner, version_content::tests::session, CellFileRoleV1, CellReleaseSnapshotV1,
    CellStoreV1, CellVersionContentV2, CellVersionLoaderContextV1,
};
use rustix::fs::{fcntl_getfl, OFlags};
use std::{
    fs::{self, File},
    os::unix::fs::{FileExt, MetadataExt},
};

mod process;

fn identity(file: &File) -> (u64, u64) {
    assert_eq!(fcntl_getfl(file).unwrap() & OFlags::ACCMODE, OFlags::RDONLY);
    let meta = file.metadata().unwrap();
    assert!(meta.is_file());
    (meta.dev(), meta.ino())
}

#[test]
fn read_only_handles_follow_adoption_and_rollback() {
    let mut f = setup();
    let initial = bootstrap(&mut f);
    observe_next(&mut f);
    let root = f.path.parent().unwrap();
    let cache = root.join("cache.sqlite");
    let versions = [&f.anchor, &f.candidate];
    let catalog = versions.map(|version| {
        let loader = CellVersionLoaderContextV1 {
            commitment: version.commitment(),
            model: &owner(version.model().closure(), CellFileRoleV1::Base),
            environment: &owner(version.environment(), CellFileRoleV1::Configuration),
        };
        let mut scan = session(1);
        let content =
            CellVersionContentV2::capture_cached(version, &f.store, &loader, &mut scan).unwrap();
        // This test owns a private immutable directory per complete version.
        // Only the adoption journal selects which one a new reader may open.
        let dir = root.join(hex::encode(version.commitment()));
        fs::create_dir(&dir).unwrap();
        fs::write(dir.join("content"), content.encode()).unwrap();
        let base = version.model().closure().files()[0].manifest;
        let manifest = f.store.manifest(base).unwrap().unwrap();
        f.store
            .materialize_until(&manifest, &dir.join("base.bin"), scan.deadline())
            .unwrap();
        content.commitment()
    });
    drop(f.store);
    drop(f.owner);
    let before = fs::read(&cache).unwrap();
    let mut floor = initial;
    let mut held: Vec<File> = Vec::new();
    for (step, index) in [0usize, 1, 0].into_iter().enumerate() {
        let mut reader = CellAdoptionOwnerV1::open(&f.path, &f.policy, &floor).unwrap();
        let current = reader.snapshot().unwrap();
        assert_eq!(current, floor);
        assert_eq!(current.revision(), step as u64 + 1);
        let version = versions[index];
        let selected = current.selected().unwrap();
        assert_eq!(selected, version.commitment());
        let file = reader.with_selected_guard(&current, version, &execution(), || {
            let dir = root.join(hex::encode(selected));
            let content = CellVersionContentV2::decode(&fs::read(dir.join("content"))?)?;
            let loader = CellVersionLoaderContextV1 {
                commitment: selected,
                model: &owner(version.model().closure(), CellFileRoleV1::Base),
                environment: &owner(version.environment(), CellFileRoleV1::Configuration),
            };
            let store = CellStoreV1::open_read_only(&cache)?;
            let verified = content.verify_cached(&store, &loader, catalog[index], &mut session(1))?;
            assert_eq!(verified.content().version(), version);
            let usage = verified.usage();
            assert_eq!((usage.attempted_scans, usage.reserved_payload_bytes, usage.reserved_chunks), (1, 4 * 32769, 12));
            let model = version.model().closure();
            assert_eq!(model.selected_generation(), 2 + index as u64);
            assert_eq!(version.environment(), f.anchor.environment());
            assert_eq!(version.environment().selected_generation(), 1);
            assert_eq!(model.release().context().runtime, version.environment().id());
            let base = &model.files()[0];
            assert_eq!(base.role, CellFileRoleV1::Base);
            assert_eq!(base.path, "base.bin");
            let manifest = store.manifest(base.manifest)?.unwrap();
            let pin = content.pin_for_owner(&loader, catalog[index])?;
            pin.verify_manifest(&manifest)?;
            let fresh = File::open(dir.join("base.bin"))?;
            let id = identity(&fresh);
            // Keep both old handles open. Read a previous handle again only
            // when a fresh, higher journal revision has selected it again.
            for (position, prior) in held.iter().enumerate() {
                assert_eq!(identity(prior) == id, position == index);
            }
            for file in std::iter::once(&fresh).chain(held.get(index)) {
                assert_eq!(file.metadata()?.len(), manifest.size());
                let mut offset = 0;
                for (part, chunk) in manifest.chunks().iter().enumerate() {
                    let mut bytes = vec![0; chunk.size as usize];
                    file.read_exact_at(&mut bytes, offset)?;
                    pin.verify_chunk(base.manifest, part, &bytes)?;
                    offset += u64::from(chunk.size);
                }
                assert_eq!(offset, manifest.size());
            }
            println!("ADOPTED_FILE revision={} generation={} version={} content={} runtime_generation={} runtime={} manifest={} payload={} bytes={} held={} reread={}",
                current.revision(), model.selected_generation(), hex::encode(selected),
                hex::encode(catalog[index]), version.environment().selected_generation(), hex::encode(version.environment().id()),
                hex::encode(base.manifest), hex::encode(manifest.payload_sha256()),
                manifest.size(), held.len(), held.get(index).is_some());
            Ok(fresh)
        }).unwrap();
        held.push(file);
        drop(reader);
        assert_eq!(fs::read(&cache).unwrap(), before);
        let (action, next) = match step {
            0 => (CellAdoptionActionV1::Adopt, &f.candidate),
            1 => (CellAdoptionActionV1::Rollback, &f.anchor),
            _ => break,
        };
        let mut writer = CellAdoptionOwnerV1::open(&f.path, &f.policy, &current).unwrap();
        let request = step as u8 + 2;
        floor = writer
            .decide(
                [request; 32],
                &current,
                action,
                next.commitment(),
                [70 + request; 64],
            )
            .unwrap()
            .after()
            .clone();
    }
    assert_eq!(held.len(), 3);
}

// Use the existing two-value dense file. The second version changes only
// element order, so the shape, schema and frozen runtime stay identical.
fn swapped_release(store: &CellStoreV1, first: &CellReleaseSnapshotV1) -> CellReleaseSnapshotV1 {
    use crate::cell::{
        adoption_boundary::tests::rewrite_payload, CellTensorContractV1, CellTensorModelManifestV1,
    };

    let parent = first.version();
    let file = &parent.model().closure().files()[0];
    let manifest = store.manifest(file.manifest).unwrap().unwrap();
    assert_eq!(manifest.chunks().len(), 1);
    let mut bytes = store.chunk(manifest.chunks()[0].sha256).unwrap().unwrap();
    let offset = bytes.len() - 8;
    bytes[offset..].rotate_left(4);
    let next = rewrite_payload(store, parent, CellFileRoleV1::Base, &bytes, |_| {});
    let model = next.model().clone();
    let contract =
        CellTensorContractV1::new(model.id(), first.tensors().contract().files().to_vec()).unwrap();
    let tensors = CellTensorModelManifestV1::new(model, contract).unwrap();
    CellReleaseSnapshotV1::new(
        next,
        tensors,
        first.composition_file(),
        first.composition_profile(),
    )
    .unwrap()
}

#[test]
fn verified_f32_files_match_adopted_resident_values_across_rollback() {
    use crate::cell::{
        adoption_boundary::tests::boundary,
        release_snapshot::tests::{expected, fixture, owners},
        CellAdoptionPolicyV1, CellAdoptionUseV1, CellCandidateEvidenceV1, CellResidencyConfigV1,
        CellResidencyV1,
    };
    use std::{os::unix::fs::PermissionsExt, sync::atomic::AtomicBool};

    let (dir, store, first) = fixture();
    let next = swapped_release(&store, &first);
    let root = dir.path().canonicalize().unwrap();
    fs::set_permissions(&root, fs::Permissions::from_mode(0o700)).unwrap();
    let db = root.join("adoption.sqlite");
    let cache = root.join("cache.sqlite");
    let policy =
        CellAdoptionPolicyV1::new([1; 32], [2; 32], [3; 32], boundary(first.version())).unwrap();
    let mut writer = CellAdoptionOwnerV1::create(&db, &policy).unwrap();
    let releases = [&first, &next];
    let catalog = releases.map(|release| {
        let version = release.version();
        let (model, env) = owners(release);
        let pins = expected(release, &model, &env);
        let mut scan = session(1);
        let content =
            CellVersionContentV2::capture_cached(version, &store, &pins.version, &mut scan)
                .unwrap();
        let path = root.join(hex::encode(version.commitment()));
        let manifest = store
            .manifest(version.model().closure().files()[0].manifest)
            .unwrap()
            .unwrap();
        store
            .materialize_until(&manifest, &path, scan.deadline())
            .unwrap();
        content
    });
    drop(store);
    let before = fs::read(&cache).unwrap();
    let limits = CellResidencyConfigV1 {
        max_resident_bytes: 1 << 20,
        max_resident_closures: 2,
        max_chunk_references: 16,
    };
    let mut held: Vec<File> = Vec::new();
    for (step, index) in [0usize, 1, 0].into_iter().enumerate() {
        let release = releases[index];
        let version = release.version();
        if step < 2 {
            let parent = (step == 1).then(|| first.version().commitment());
            writer
                .observe_candidate(version, parent, CellCandidateEvidenceV1::default())
                .unwrap();
        }
        let action = if step == 2 {
            CellAdoptionActionV1::Rollback
        } else {
            CellAdoptionActionV1::Adopt
        };
        let prior = writer.snapshot().unwrap();
        let revision = step as u8 + 1;
        let receipt = writer
            .decide(
                [revision; 32],
                &prior,
                action,
                version.commitment(),
                [70 + revision; 64],
            )
            .unwrap();
        drop(writer);
        let mut reader = CellAdoptionOwnerV1::open(&db, &policy, receipt.after()).unwrap();
        let current = reader.snapshot().unwrap();
        assert_eq!(current, *receipt.after());
        assert_eq!(current.revision(), u64::from(revision));
        assert_eq!(current.selected(), Some(version.commitment()));
        assert_eq!(version.environment(), first.version().environment());

        let task = [revision; 32];
        let running = AtomicBool::new(false);
        let (model, env) = owners(release);
        let pins = expected(release, &model, &env);
        let mut scan = session(1);
        let end = scan.deadline();
        let src = CellStoreV1::open_read_only(&cache).unwrap();
        let content = &catalog[index];
        content
            .verify_cached(&src, &pins.version, content.commitment(), &mut scan)
            .unwrap();
        let mut pool = CellResidencyV1::new(limits).unwrap();
        pool.prepare_cached_release_snapshot(&src, task, release, &pins, limits, end, &running)
            .unwrap();
        let ready = pool
            .admit_local_release_snapshot(task, release, &pins, limits, end, &running)
            .unwrap();
        drop(src);
        let choice = CellAdoptionUseV1 {
            owner: &mut reader,
            snapshot: &current,
            execution: &execution(),
        };
        let fresh = ready.with_adopted_version(task, &pins, choice, |view| {
            let selected = current.selected().unwrap();
            assert_eq!(view.version().commitment(), selected);
            let file = File::open(root.join(hex::encode(selected))).unwrap();
            let id = identity(&file);
            for (pos, old) in held.iter().enumerate() {
                assert_eq!(identity(old) == id, pos == index);
            }
            let tensor = view.tensors().tensor(0, "weight").unwrap();
            let resident = [tensor.read_f32(0).unwrap(), tensor.read_f32(1).unwrap()];
            let values = [[1.25f32, -2.0], [-2.0, 1.25]][index];
            assert_eq!(resident.map(f32::to_bits), values.map(f32::to_bits));
            let base = &version.model().closure().files()[0];
            let pin = content.pin_for_owner(&pins.version, content.commitment()).unwrap();
            for source in std::iter::once(&file).chain(held.get(index)) {
                assert_eq!(source.metadata().unwrap().len(), base.payload_bytes);
                assert!(base.payload_bytes < 128);
                let mut bytes = vec![0; base.payload_bytes as usize];
                source.read_exact_at(&mut bytes, 0).unwrap();
                pin.verify_chunk(base.manifest, 0, &bytes).unwrap();
                let decoded = release.tensors().verified_f32_values(
                    view.tensors().manifest_id(), 0, "weight", &bytes, end
                ).unwrap();
                assert_eq!(decoded.len(), 2);
                assert!(decoded.map(f32::to_bits).eq(resident.map(f32::to_bits)));
                let mut stream = source;
                let batch = release.tensors().verified_f32_batch(
                    view.tensors().manifest_id(), 0, "weight", 1..2, &mut stream, end
                ).unwrap();
                assert!(batch.map(f32::to_bits).eq([resident[1].to_bits()]));
                let grouped = release.tensors().verified_f32_batches(
                    view.tensors().manifest_id(), 0, "weight", &[0..1, 1..2], &mut stream, end
                ).unwrap();
                assert_eq!(grouped.retained_bytes(), 8);
                assert!(grouped.batches().map(|v| v.len()).eq([1, 1]));
                assert!(grouped.batches().flatten().map(f32::to_bits).eq(resident.map(f32::to_bits)));
            }
            println!("ADOPTED_F32 revision={} generation={} version={} runtime={} payload={} bytes={} old={} bits={:08x},{:08x}",
                revision, version.model().closure().selected_generation(), hex::encode(selected),
                hex::encode(version.environment().id()), hex::encode(base.payload_sha256),
                base.payload_bytes, held.get(index).is_some(), resident[0].to_bits(), resident[1].to_bits());
            file
        }).unwrap();
        held.push(fresh);
        assert_eq!(fs::read(&cache).unwrap(), before);
        writer = reader;
    }
    assert_eq!(held.len(), 3);
}
