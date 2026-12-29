use super::selection::*;
use std::{
    cell::Cell,
    io::Write,
    sync::atomic::{AtomicBool, Ordering},
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

const TASK: [u8; 32] = [81; 32];

struct Fixture {
    _dir: tempfile::TempDir,
    store: CellStoreV1,
    snapshot: CellReleaseSnapshotV1,
    content: CellVersionContentV2,
    model: CellLoaderContextV1,
    environment: CellLoaderContextV1,
}

fn context(runtime: [u8; 32]) -> CellContextV1 {
    CellContextV1 {
        family: "selected-file-functional-fixture-v1".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime,
    }
}

fn dense(value: f32) -> Vec<u8> {
    let header = br#"{"weight":{"dtype":"F32","shape":[2],"data_offsets":[0,8]}}"#;
    let mut data = (header.len() as u64).to_le_bytes().to_vec();
    data.extend(header);
    data.extend(value.to_le_bytes());
    data.extend((-value).to_le_bytes());
    data
}

fn store(path: &std::path::Path) -> CellStoreV1 {
    CellStoreV1::open(
        path,
        CellCacheConfigV4 {
            max_database_bytes: 4 << 20,
            max_logical_bytes: 1 << 20,
            max_chunk_rows: 128,
            max_manifest_rows: 64,
        },
    )
    .unwrap()
}

fn pack(
    store: &CellStoreV1,
    manifests: &mut Vec<CellManifestV1>,
    context: CellContextV1,
    bytes: &[u8],
    path: &str,
    role: CellFileRoleV1,
    dependencies: Vec<u16>,
) -> CellClosureFileV1 {
    let mut input = tempfile::NamedTempFile::new().unwrap();
    input.write_all(bytes).unwrap();
    input.flush().unwrap();
    let manifest = store.pack_file(input.path(), context, 16384).unwrap();
    let file = CellClosureFileV1 {
        path: path.into(),
        role,
        manifest: manifest.id(),
        payload_sha256: manifest.payload_sha256(),
        payload_bytes: manifest.size(),
        dependencies,
    };
    manifests.push(manifest);
    file
}

fn owner(closure: &CellReleaseClosureV1, roles: Vec<CellFileRoleV1>) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: roles,
        max_payload_bytes: 1 << 20,
        max_chunks: 128,
    }
}

impl Fixture {
    fn new(generation: u64) -> Self {
        let dir = tempfile::tempdir().unwrap();
        let store = store(&dir.path().join("source.sqlite"));
        let mut manifests = Vec::new();
        let e = context([5; 32]);
        let environment = CellReleaseClosureV1::new(
            e.clone(),
            1,
            [6; 32],
            vec![0],
            vec![
                pack(
                    &store,
                    &mut manifests,
                    e.clone(),
                    b"fixture-runtime-only",
                    "runtime.bin",
                    CellFileRoleV1::Configuration,
                    vec![1],
                ),
                pack(
                    &store,
                    &mut manifests,
                    e,
                    b"fixture-runtime-config",
                    "settings.json",
                    CellFileRoleV1::Configuration,
                    vec![],
                ),
            ],
        )
        .unwrap();
        let m = context(environment.id());
        let files = vec![
            pack(
                &store,
                &mut manifests,
                m.clone(),
                &dense(1.25),
                "a.safetensors",
                CellFileRoleV1::Base,
                vec![3, 5],
            ),
            pack(
                &store,
                &mut manifests,
                m.clone(),
                &dense(2.5),
                "b.safetensors",
                CellFileRoleV1::Base,
                vec![3, 5],
            ),
            pack(
                &store,
                &mut manifests,
                m.clone(),
                b"fixture-composition-all-two-weights",
                "composition.json",
                CellFileRoleV1::Configuration,
                vec![0, 1, 4],
            ),
            pack(
                &store,
                &mut manifests,
                m.clone(),
                b"fixture-model-config",
                "config.json",
                CellFileRoleV1::Configuration,
                vec![],
            ),
            pack(
                &store,
                &mut manifests,
                m.clone(),
                b"fixture-extra-metadata",
                "extra.json",
                CellFileRoleV1::Configuration,
                vec![5],
            ),
            pack(
                &store,
                &mut manifests,
                m.clone(),
                b"fixture-tokenizer",
                "tokenizer.json",
                CellFileRoleV1::Tokenizer,
                vec![],
            ),
        ];
        let closure = CellReleaseClosureV1::new(m, generation, [7; 32], vec![2], files).unwrap();
        let root = CellModelReleaseRootV1::new(closure, vec![]).unwrap();
        let contract = CellTensorContractV1::new(
            root.id(),
            [0, 1]
                .into_iter()
                .map(|index| CellTensorFileV1 {
                    file_index: index,
                    tensors: vec![CellTensorSpecV1 {
                        name: "weight".into(),
                        dtype: CellTensorDTypeV1::F32,
                        shape: vec![2],
                    }],
                })
                .collect(),
        )
        .unwrap();
        let tensors = CellTensorModelManifestV1::new(root.clone(), contract).unwrap();
        manifests.sort_by_key(CellManifestV1::id);
        let version = CellVersionManifestV1::new(root, environment, manifests).unwrap();
        let snapshot = CellReleaseSnapshotV1::new(version, tensors, 2, [8; 32]).unwrap();
        let model = owner(
            snapshot.version().model().closure(),
            vec![
                CellFileRoleV1::Base,
                CellFileRoleV1::Configuration,
                CellFileRoleV1::Tokenizer,
            ],
        );
        let environment = owner(
            snapshot.version().environment(),
            vec![CellFileRoleV1::Configuration],
        );
        let expected = CellVersionLoaderContextV1 {
            commitment: snapshot.version().commitment(),
            model: &model,
            environment: &environment,
        };
        let mut session = CellContentReadSessionV2::new(
            CellReleaseLimitsV1 {
                max_payload_bytes: 1 << 20,
                max_chunks: 128,
                deadline: Instant::now() + Duration::from_secs(5),
            },
            1,
        )
        .unwrap();
        let content = CellVersionContentV2::capture_cached(
            snapshot.version(),
            &store,
            &expected,
            &mut session,
        )
        .unwrap();
        Self {
            _dir: dir,
            store,
            snapshot,
            content,
            model,
            environment,
        }
    }

    fn current(&self) -> SelectedCurrentV1<'_> {
        SelectedCurrentV1 {
            release: CellReleaseSnapshotLoaderContextV1 {
                snapshot: self.snapshot.commitment(),
                composition_profile: self.snapshot.composition_profile(),
                version: CellVersionLoaderContextV1 {
                    commitment: self.snapshot.version().commitment(),
                    model: &self.model,
                    environment: &self.environment,
                },
            },
            content_pin: self.content.commitment(),
        }
    }

    fn plan<'a>(
        &'a self,
        roots: Vec<RequestedFileV1>,
        cancelled: &'a AtomicBool,
    ) -> SelectedWholeFilePlanV1<'a> {
        SelectedWholeFilePlanV1::new(
            &self.snapshot,
            &self.content,
            &self.current(),
            roots,
            Instant::now() + Duration::from_secs(5),
            cancelled,
        )
        .unwrap()
    }

    fn chunk(&self, manifest: &CellManifestV1, index: usize) -> CellResultV1<Vec<u8>> {
        self.store
            .chunk(manifest.chunks()[index].sha256)?
            .ok_or(CellErrorV1::Unavailable)
    }
}

fn m(index: u16) -> RequestedFileV1 {
    RequestedFileV1 {
        scope: ClosureScopeV1::Model,
        file_index: index,
    }
}

fn e(index: u16) -> RequestedFileV1 {
    RequestedFileV1 {
        scope: ClosureScopeV1::Environment,
        file_index: index,
    }
}

fn limits() -> SelectedReadLimitsV1 {
    SelectedReadLimitsV1 {
        max_payload_bytes: 1 << 20,
        max_chunks: 128,
        max_files: 16,
    }
}

#[test]
fn shared_dependencies_are_canonical_and_deduplicated_without_parent_rewrite() {
    let f = Fixture::new(2);
    let cancelled = AtomicBool::new(false);
    let plan = f.plan(vec![m(0), m(1)], &cancelled);
    assert_eq!(plan.requested_roots(), &[m(0), m(1)]);
    assert_eq!(plan.selected_files(), &[m(0), m(1), m(3), m(5)]);
    assert_eq!(plan.distinct_manifests(), 4);
    assert_eq!(plan.chunks(), 4);
    assert_eq!(plan.snapshot(), &f.snapshot);
    assert_eq!(f.snapshot.version().manifests().len(), 8);
}

#[test]
fn selected_payloads_work_with_unselected_bytes_absent_but_full_version_refuses() {
    let f = Fixture::new(2);
    let cancelled = AtomicBool::new(false);
    let plan = f.plan(vec![m(0)], &cancelled);
    let partial = store(&f._dir.path().join("partial.sqlite"));
    for key in plan.selected_files() {
        let file = &f.snapshot.version().model().closure().files()[usize::from(key.file_index)];
        let manifest = f
            .snapshot
            .version()
            .manifests()
            .iter()
            .find(|v| v.id() == file.manifest)
            .unwrap();
        partial
            .put_manifest(manifest.id(), &manifest.encode())
            .unwrap();
        for (i, chunk) in manifest.chunks().iter().enumerate() {
            partial
                .put_chunk(chunk, &f.chunk(manifest, i).unwrap())
                .unwrap();
        }
    }
    let calls = Cell::new(0usize);
    let result = SelectedReadOwnerV1::new(plan, TASK, limits())
        .unwrap()
        .read_once(&f.current(), |manifest, index| {
            calls.set(calls.get() + 1);
            partial
                .chunk(manifest.chunks()[index].sha256)?
                .ok_or(CellErrorV1::Unavailable)
        })
        .ok()
        .unwrap();
    assert_eq!(calls.get(), 3);
    result
        .with_current(TASK, &f.current(), |view| {
            assert_eq!(view.selected_files(), &[m(0), m(3), m(5)]);
            assert_eq!(view.file(m(0)).unwrap(), dense(1.25));
            assert!(view.file(m(1)).is_err());
        })
        .unwrap();
    let mut session = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: 1 << 20,
            max_chunks: 128,
            deadline: Instant::now() + Duration::from_secs(5),
        },
        1,
    )
    .unwrap();
    assert!(f
        .content
        .verify_cached(
            &partial,
            &f.current().release.version,
            f.content.commitment(),
            &mut session
        )
        .is_err());
}

#[test]
fn composition_and_environment_roots_retain_all_declared_dependencies() {
    let f = Fixture::new(2);
    let cancelled = AtomicBool::new(false);
    let plan = f.plan(vec![m(2), e(0)], &cancelled);
    assert_eq!(
        plan.selected_files(),
        &[m(0), m(1), m(2), m(3), m(4), m(5), e(0), e(1)]
    );
    let bytes = plan.payload_bytes();
    let result = SelectedReadOwnerV1::new(plan, TASK, limits())
        .unwrap()
        .read_once(&f.current(), |manifest, index| f.chunk(manifest, index))
        .ok()
        .unwrap();
    assert_eq!(result.usage().verified_chunk_bytes, bytes);
    assert_eq!(result.usage().verified_chunks, 8);
    assert_eq!(result.usage().attempts, 1);
}

#[test]
fn roots_refuse_empty_duplicates_wrong_order_and_unknown_index() {
    let f = Fixture::new(2);
    let cancelled = AtomicBool::new(false);
    for roots in [vec![], vec![m(0), m(0)], vec![e(0), m(0)], vec![m(99)]] {
        assert!(SelectedWholeFilePlanV1::new(
            &f.snapshot,
            &f.content,
            &f.current(),
            roots,
            Instant::now() + Duration::from_secs(5),
            &cancelled
        )
        .is_err());
    }
}

#[test]
fn independent_parent_content_generation_and_profiles_refuse_cross_version() {
    let f = Fixture::new(2);
    let next = Fixture::new(3);
    let cancelled = AtomicBool::new(false);
    let end = Instant::now() + Duration::from_secs(5);
    assert!(SelectedWholeFilePlanV1::new(
        &f.snapshot,
        &next.content,
        &f.current(),
        vec![m(0)],
        end,
        &cancelled
    )
    .is_err());
    assert!(SelectedWholeFilePlanV1::new(
        &f.snapshot,
        &f.content,
        &next.current(),
        vec![m(0)],
        end,
        &cancelled
    )
    .is_err());
    for field in 0..5 {
        let mut current = f.current();
        let mut model = f.model.clone();
        let mut environment = f.environment.clone();
        match field {
            0 => current.content_pin[0] ^= 1,
            1 => model.selected_generation += 1,
            2 => model.loader_profile[0] ^= 1,
            3 => environment.selected_generation += 1,
            _ => current.release.composition_profile[0] ^= 1,
        }
        current.release.version.model = &model;
        current.release.version.environment = &environment;
        assert!(SelectedWholeFilePlanV1::new(
            &f.snapshot,
            &f.content,
            &current,
            vec![m(0)],
            end,
            &cancelled
        )
        .is_err());
    }
}

#[test]
fn insufficient_aggregate_budget_refuses_before_any_reader_is_available() {
    let f = Fixture::new(2);
    let cancelled = AtomicBool::new(false);
    for field in 0..3 {
        let plan = f.plan(vec![m(0)], &cancelled);
        let mut budget = limits();
        match field {
            0 => budget.max_payload_bytes = plan.payload_bytes() - 1,
            1 => budget.max_chunks = plan.chunks() - 1,
            _ => budget.max_files = plan.selected_files().len() - 1,
        }
        assert!(SelectedReadOwnerV1::new(plan, TASK, budget).is_err());
    }
}

#[test]
fn later_missing_file_retains_full_reservation_and_returns_no_aggregate() {
    let f = Fixture::new(2);
    let cancelled = AtomicBool::new(false);
    let plan = f.plan(vec![m(0)], &cancelled);
    let reserved = plan.payload_bytes();
    let calls = Cell::new(0);
    let failure = SelectedReadOwnerV1::new(plan, TASK, limits())
        .unwrap()
        .read_once(&f.current(), |manifest, index| {
            calls.set(calls.get() + 1);
            if calls.get() == 2 {
                return Err(CellErrorV1::Unavailable);
            }
            f.chunk(manifest, index)
        })
        .err()
        .unwrap();
    assert_eq!(calls.get(), 2);
    assert_eq!(failure.usage.attempts, 1);
    assert_eq!(failure.usage.reserved_payload_bytes, reserved);
    assert_eq!(failure.usage.reserved_chunks, 3);
    assert_eq!(failure.usage.returned_chunks, 1);
    assert_eq!(failure.usage.verified_chunks, 1);
}

#[test]
fn changed_returned_chunk_is_not_an_admitted_selected_file() {
    let f = Fixture::new(2);
    let cancelled = AtomicBool::new(false);
    let plan = f.plan(vec![m(0)], &cancelled);
    let failure = SelectedReadOwnerV1::new(plan, TASK, limits())
        .unwrap()
        .read_once(&f.current(), |manifest, index| {
            let mut bytes = f.chunk(manifest, index)?;
            bytes[0] ^= 1;
            Ok(bytes)
        })
        .err()
        .unwrap();
    assert_eq!(failure.usage.attempts, 1);
    assert_eq!(failure.usage.reserved_chunks, 3);
    assert_eq!(failure.usage.returned_chunks, 1);
    assert_eq!(failure.usage.verified_chunks, 0);
}

#[test]
fn cancellation_during_read_keeps_cost_and_has_no_success_handle() {
    let f = Fixture::new(2);
    let cancelled = AtomicBool::new(false);
    let plan = f.plan(vec![m(0)], &cancelled);
    let failure = SelectedReadOwnerV1::new(plan, TASK, limits())
        .unwrap()
        .read_once(&f.current(), |manifest, index| {
            let bytes = f.chunk(manifest, index)?;
            cancelled.store(true, Ordering::Release);
            Ok(bytes)
        })
        .err()
        .unwrap();
    assert_eq!(failure.usage.reserved_chunks, 3);
    assert_eq!(failure.usage.returned_chunks, 1);
    assert_eq!(failure.usage.verified_chunks, 0);
}

#[test]
fn original_deadline_covers_plan_read_and_cooperative_callback_return() {
    let f = Fixture::new(2);
    let cancelled = AtomicBool::new(false);
    assert!(SelectedWholeFilePlanV1::new(
        &f.snapshot,
        &f.content,
        &f.current(),
        vec![m(0)],
        Instant::now(),
        &cancelled
    )
    .is_err());
    assert!(SelectedWholeFilePlanV1::new(
        &f.snapshot,
        &f.content,
        &f.current(),
        vec![m(0)],
        Instant::now() + Duration::from_secs(31),
        &cancelled
    )
    .is_err());
    let plan = SelectedWholeFilePlanV1::new(
        &f.snapshot,
        &f.content,
        &f.current(),
        vec![m(0)],
        Instant::now() + Duration::from_millis(200),
        &cancelled,
    )
    .unwrap();
    let failure = SelectedReadOwnerV1::new(plan, TASK, limits())
        .unwrap()
        .read_once(&f.current(), |manifest, index| {
            let bytes = f.chunk(manifest, index)?;
            std::thread::sleep(Duration::from_millis(250));
            Ok(bytes)
        })
        .err()
        .unwrap();
    assert_eq!(failure.usage.reserved_chunks, 3);
    assert_eq!(failure.usage.returned_chunks, 1);
    assert_eq!(failure.usage.verified_chunks, 0);
}

#[test]
fn changed_current_or_task_closes_hot_view_before_consumer_and_cannot_reopen() {
    let f = Fixture::new(2);
    let cancelled = AtomicBool::new(false);
    for wrong_task in [false, true] {
        let ready = SelectedReadOwnerV1::new(f.plan(vec![m(0)], &cancelled), TASK, limits())
            .unwrap()
            .read_once(&f.current(), |manifest, index| f.chunk(manifest, index))
            .ok()
            .unwrap();
        let mut wrong = f.current();
        if !wrong_task {
            wrong.content_pin[0] ^= 1;
        }
        let calls = Cell::new(0);
        assert!(ready
            .with_current(if wrong_task { [82; 32] } else { TASK }, &wrong, |_| calls
                .set(calls.get() + 1))
            .is_err());
        assert!(ready
            .with_current(TASK, &f.current(), |_| calls.set(calls.get() + 1))
            .is_err());
        assert_eq!(calls.get(), 0);
    }
}

#[test]
fn cancellation_is_latched_by_hot_view_and_resetting_flag_does_not_revive_it() {
    let f = Fixture::new(2);
    let cancelled = AtomicBool::new(false);
    let ready = SelectedReadOwnerV1::new(f.plan(vec![m(0)], &cancelled), TASK, limits())
        .unwrap()
        .read_once(&f.current(), |manifest, index| f.chunk(manifest, index))
        .ok()
        .unwrap();
    cancelled.store(true, Ordering::Release);
    let calls = Cell::new(0);
    assert!(ready
        .with_current(TASK, &f.current(), |_| calls.set(calls.get() + 1))
        .is_err());
    cancelled.store(false, Ordering::Release);
    assert!(ready
        .with_current(TASK, &f.current(), |_| calls.set(calls.get() + 1))
        .is_err());
    assert_eq!(calls.get(), 0);
}
