//! File-backed counterpart to the resident selection tests. A retained handle
//! identifies storage only. All payload reads run under the current selection.
use super::{bootstrap, execution, observe_next, setup, CellAdoptionActionV1, CellAdoptionOwnerV1};
use crate::cell::{
    version::tests::owner, version_content::tests::session, CellFileRoleV1, CellStoreV1,
    CellVersionContentV2, CellVersionLoaderContextV1,
};
use rustix::fs::{fcntl_getfl, OFlags};
use std::{
    fs::{self, File},
    os::unix::fs::{FileExt, MetadataExt},
};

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
