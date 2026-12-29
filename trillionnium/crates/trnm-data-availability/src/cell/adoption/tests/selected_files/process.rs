//! Each invocation below opens its own journal, read-only cache and selected
//! file. The test owner supplies the recovery floor and pins out of band.
use super::{identity, swapped_release};
use crate::cell::{
    adoption_boundary::tests::{boundary, execution},
    release_snapshot::tests::{expected, fixture, owners},
    version_content::tests::session,
    CellAdoptionActionV1, CellAdoptionOwnerV1, CellAdoptionPolicyV1, CellAdoptionSnapshotV1,
    CellAdoptionUseV1, CellCandidateEvidenceV1, CellReleaseSnapshotV1, CellResidencyConfigV1,
    CellResidencyV1, CellStoreV1, CellVersionContentV2,
};
use std::{
    env,
    fs::{self, File},
    io::{self, Read, Seek, SeekFrom},
    os::unix::fs::PermissionsExt,
    process::Command,
    sync::atomic::{AtomicBool, Ordering},
    time::Instant,
};

const SELECTOR: &str = "cell::adoption::tests::selected_files::process::fresh_process_consumes_adjacent_batches_after_each_choice";
const FLOOR: &str = "TRNM_TEST_F32_FLOOR";

// This existing 75-byte fixture is a single TCV2 chunk. Save only the
// bytes actually returned by this descriptor for the separate TCV2 check.
struct SelectedFile {
    file: File,
    chunk: [u8; 75],
    used: usize,
}

impl Read for SelectedFile {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        let n = self.file.read(buf)?;
        self.chunk[self.used..self.used + n].copy_from_slice(&buf[..n]);
        self.used += n;
        Ok(n)
    }
}

impl Seek for SelectedFile {
    fn seek(&mut self, position: SeekFrom) -> io::Result<u64> {
        self.file.seek(position)
    }
}

fn policy(first: &CellReleaseSnapshotV1) -> CellAdoptionPolicyV1 {
    CellAdoptionPolicyV1::new([1; 32], [2; 32], [3; 32], boundary(first.version())).unwrap()
}

fn owner_pin(key: &str) -> [u8; 64] {
    hex::decode(env::var(key).unwrap())
        .unwrap()
        .try_into()
        .unwrap()
}

fn consume_in_child(floor: CellAdoptionSnapshotV1) {
    let root = env::current_dir().unwrap();
    let first = CellReleaseSnapshotV1::decode_pinned(
        &fs::read(root.join("anchor")).unwrap(),
        owner_pin("TRNM_TEST_F32_ANCHOR"),
    )
    .unwrap();
    let mut reader =
        CellAdoptionOwnerV1::open(&root.join("adoption.sqlite"), &policy(&first), &floor).unwrap();
    let current = reader.snapshot().unwrap();
    assert_eq!(current, floor);
    let selected = current.selected().unwrap();
    let dir = root.join(hex::encode(selected));
    let release = CellReleaseSnapshotV1::decode_pinned(
        &fs::read(dir.join("snapshot")).unwrap(),
        owner_pin("TRNM_TEST_F32_SNAPSHOT"),
    )
    .unwrap();
    let version = release.version();
    assert_eq!(version.commitment(), selected);
    assert_eq!(version.environment(), first.version().environment());
    let (model, environment) = owners(&release);
    let pins = expected(&release, &model, &environment);
    let content = CellVersionContentV2::decode(&fs::read(dir.join("content")).unwrap()).unwrap();
    let commitment = owner_pin("TRNM_TEST_F32_CONTENT");
    let cache = CellStoreV1::open_read_only(&root.join("cache.sqlite")).unwrap();
    let mut scan = session(1);
    let end = scan.deadline();
    let verified = content
        .verify_cached(&cache, &pins.version, commitment, &mut scan)
        .unwrap();
    assert_eq!(verified.content().version(), version);
    let usage = verified.usage();
    assert_eq!(usage.attempted_scans, 1);
    let limits = CellResidencyConfigV1 {
        max_resident_bytes: 1 << 20,
        max_resident_closures: 2,
        max_chunk_references: 16,
    };
    let task = [env::var("TRNM_TEST_F32_TASK")
        .unwrap()
        .parse::<u8>()
        .unwrap(); 32];
    let cancelled = AtomicBool::new(false);
    let mut pool = CellResidencyV1::new(limits).unwrap();
    pool.prepare_cached_release_snapshot(&cache, task, &release, &pins, limits, end, &cancelled)
        .unwrap();
    let ready = pool
        .admit_local_release_snapshot(task, &release, &pins, limits, end, &cancelled)
        .unwrap();
    drop(cache);
    let choice = CellAdoptionUseV1 {
        owner: &mut reader,
        snapshot: &current,
        execution: &execution(),
    };
    let (bits, bytes, retained) = ready
        .with_adopted_version(task, &pins, choice, |view| {
            assert_eq!(view.version().commitment(), selected);
            let base = &version.model().closure().files()[0];
            assert_eq!(base.path, "base.safetensors");
            let file = File::open(dir.join(&base.path)).unwrap();
            let (dev, ino) = identity(&file);
            assert_eq!(
                format!("{dev}-{ino}"),
                env::var("TRNM_TEST_F32_FILE").unwrap()
            );
            let mut source = SelectedFile {
                file,
                chunk: [0; 75],
                used: 0,
            };
            assert_eq!(base.payload_bytes, source.chunk.len() as u64);
            assert_eq!(source.file.metadata().unwrap().len(), base.payload_bytes);
            let pin = content.pin_for_owner(&pins.version, commitment).unwrap();
            let grouped = release
                .tensors()
                .verified_f32_batches(
                    view.tensors().manifest_id(),
                    0,
                    "weight",
                    &[0..1, 1..2],
                    &mut source,
                    end,
                )
                .unwrap();
            assert_eq!(source.used, source.chunk.len());
            pin.verify_chunk(base.manifest, 0, &source.chunk).unwrap();
            let tensor = view.tensors().tensor(0, "weight").unwrap();
            let mut output = [0; 2];
            assert_eq!(grouped.batches().len(), output.len());
            for (i, mut batch) in grouped.batches().enumerate() {
                assert!(!cancelled.load(Ordering::Acquire) && Instant::now() < end);
                assert_eq!(batch.len(), 1);
                output[i] = batch.next().unwrap().to_bits();
                assert_eq!(output[i], tensor.read_f32(i as _).unwrap().to_bits());
            }
            assert!(!cancelled.load(Ordering::Acquire) && Instant::now() < end);
            (output, source.used, grouped.retained_bytes())
        })
        .unwrap();
    assert_eq!(reader.snapshot().unwrap(), current);
    println!(
        "F32_CHILD {} revision={} generation={} version={} history={} payload={} reserved={} chunks={} read={} retained={} bits={:08x},{:08x}",
        std::process::id(), current.revision(), version.model().closure().selected_generation(),
        hex::encode(selected), hex::encode(current.history_digest()),
        hex::encode(version.model().closure().files()[0].payload_sha256),
        usage.reserved_payload_bytes, usage.reserved_chunks, bytes, retained, bits[0], bits[1]
    );
}

#[test]
fn fresh_process_consumes_adjacent_batches_after_each_choice() {
    if let Ok(bytes) = env::var(FLOOR) {
        return consume_in_child(
            CellAdoptionSnapshotV1::decode(&hex::decode(bytes).unwrap()).unwrap(),
        );
    }
    let (dir, store, first) = fixture();
    let next = swapped_release(&store, &first);
    let root = dir.path().canonicalize().unwrap();
    fs::set_permissions(&root, fs::Permissions::from_mode(0o700)).unwrap();
    fs::write(root.join("anchor"), first.encode()).unwrap();
    let releases = [&first, &next];
    let catalog = releases.map(|release| {
        let version = release.version();
        let (model, env) = owners(release);
        let pins = expected(release, &model, &env);
        let mut scan = session(1);
        let content =
            CellVersionContentV2::capture_cached(version, &store, &pins.version, &mut scan)
                .unwrap();
        let folder = root.join(hex::encode(version.commitment()));
        fs::create_dir(&folder).unwrap();
        fs::write(folder.join("snapshot"), release.encode()).unwrap();
        fs::write(folder.join("content"), content.encode()).unwrap();
        let base = &version.model().closure().files()[0];
        let path = folder.join(&base.path);
        let manifest = store.manifest(base.manifest).unwrap().unwrap();
        assert_eq!(manifest.chunks().len(), 1);
        store
            .materialize_until(&manifest, &path, scan.deadline())
            .unwrap();
        (content.commitment(), identity(&File::open(path).unwrap()))
    });
    drop(store);
    let cache = root.join("cache.sqlite");
    let before = fs::read(&cache).unwrap();
    let db = root.join("adoption.sqlite");
    let policy = policy(&first);
    let mut writer = CellAdoptionOwnerV1::create(&db, &policy).unwrap();
    for (step, index) in [0usize, 1, 0, 1].into_iter().enumerate() {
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
        let floor = receipt.after();
        assert_eq!(floor.revision(), u64::from(revision));
        assert_eq!(floor.selected(), Some(version.commitment()));
        drop(writer);
        // A second independent task after rollback uses the same persisted
        // revision. Only the subsequent explicit adoption may advance it.
        for pass in 0..=u8::from(step == 2) {
            let task = 2 * revision + pass;
            let (commitment, (dev, ino)) = catalog[index];
            let child = Command::new(env::current_exe().unwrap())
                .args([SELECTOR, "--exact", "--nocapture", "--test-threads=1"])
                .current_dir(&root)
                .env(FLOOR, hex::encode(floor.encode()))
                .env("TRNM_TEST_F32_ANCHOR", hex::encode(first.commitment()))
                .env("TRNM_TEST_F32_SNAPSHOT", hex::encode(release.commitment()))
                .env("TRNM_TEST_F32_CONTENT", hex::encode(commitment))
                .env("TRNM_TEST_F32_FILE", format!("{dev}-{ino}"))
                .env("TRNM_TEST_F32_TASK", task.to_string())
                .stdout(std::process::Stdio::piped())
                .spawn()
                .unwrap();
            let pid = child.id();
            assert_ne!(pid, std::process::id());
            let output = child.wait_with_output().unwrap();
            assert!(output.status.success());
            let log = String::from_utf8(output.stdout).unwrap();
            assert!(log.contains("test result: ok. 1 passed; 0 failed;"));
            assert_eq!(log.matches("F32_CHILD ").count(), 1);
            let row = log
                .split_once(&format!("F32_CHILD {pid} "))
                .unwrap()
                .1
                .lines()
                .next()
                .unwrap();
            let expected_bits = ["3fa00000,c0000000", "c0000000,3fa00000"][index];
            assert!(row.starts_with(&format!("revision={revision} generation={} ", index + 2)));
            assert!(row.ends_with(&format!("read=75 retained=8 bits={expected_bits}")));
            println!("F32_COLD task={task} {row}");
            assert_eq!(fs::read(&cache).unwrap(), before);
        }
        writer = CellAdoptionOwnerV1::open(&db, &policy, floor).unwrap();
        assert_eq!(&writer.snapshot().unwrap(), floor);
    }
}
