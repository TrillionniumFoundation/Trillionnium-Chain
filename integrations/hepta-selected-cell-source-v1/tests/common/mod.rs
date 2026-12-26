#![allow(dead_code)]
use std::{
    fs::{self, File},
    io,
    net::{SocketAddr, TcpListener, TcpStream},
    path::{Path, PathBuf},
    thread,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};
#[cfg(target_os = "linux")]
use std::{io::Read, sync::atomic::AtomicBool};

use codex_hepta_learning_artifacts::*;
use codex_hepta_types::{AuthorityPosture, Digest32, Generation, StableId};
use hepta_ed25519::{Signer, SigningKey};
#[cfg(target_os = "linux")]
use sha2::{Digest, Sha512};
use trnm_data_availability::cell::*;
use trnm_hepta_selected_cell_source_v1::*;

pub fn now() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_secs()
}
fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).unwrap()
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

/// A fixture using only real public Hepta publication APIs. No checkpoint,
/// signed-head file, snapshot codec or verified type is reproduced here.
pub struct HeptaFixture {
    pub directory: tempfile::TempDir,
    pub owner: LearningArtifactOwnerHost,
    pub registry: ArtifactRegistry,
    pub withdrawals: DatasetWithdrawalRegistry,
    pub trust: ArtifactOwnerTrustV1,
    pub selector_trust: ArtifactSelectionTrustV1,
    pub writer_lease: SignedArtifactWriterLeaseV1,
    key: SigningKey,
    selector: SigningKey,
    head_generation: u64,
}

pub struct Published {
    pub head: SignedCurrentArtifactHeadV1,
    pub payload: PathBuf,
    pub snapshot: PathBuf,
    pub selection: SignedArtifactSelectionV1,
    pub manifest: ArtifactManifest,
}

impl HeptaFixture {
    pub fn new(head_revoked_at: Option<u64>) -> Self {
        let directory = tempfile::tempdir().unwrap();
        let key = SigningKey::from_bytes(&[31; 32]);
        let selector = SigningKey::from_bytes(&[79; 32]);
        let clock = now();
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
            authority_domain_id: id("source-test-dataset-authority"),
            registry_id: id("source-test-withdrawals"),
            scope_id: id("source-test-scope"),
        });
        let scope = withdrawals.scope_digest().unwrap();
        let writer = TrustedArtifactSignerV1 {
            signer_id: id("source-test-publisher-key"),
            verifying_key: key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: clock - 60,
            expires_at: clock + 600,
            revoked_at: None,
        };
        let mut head_signer = writer.clone();
        head_signer.revoked_at = head_revoked_at;
        let trust = ArtifactOwnerTrustV1 {
            registry_id: id("source-test-artifacts"),
            withdrawal_scope_digest: scope,
            minimum_registry_generation: Generation::new(1).unwrap(),
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![writer],
            head_signers: vec![head_signer],
        };
        let mut lease = SignedArtifactWriterLeaseV1 {
            lease_id: id("source-test-writer-lease"),
            producer_id: id("source-test-producer"),
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: scope,
            signer_id: id("source-test-publisher-key"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: clock - 1,
            expires_at: clock + 600,
            signature: [0; 64],
        };
        lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
        let owner =
            LearningArtifactOwnerHost::open(directory.path(), trust.clone(), lease.clone(), clock)
                .unwrap();
        let selector_trust = ArtifactSelectionTrustV1 {
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: scope,
            minimum_authority_epoch: 1,
            selectors: vec![TrustedArtifactSelectorV1 {
                selector_id: id("source-test-independent-selector"),
                verifying_key: selector.verifying_key().to_bytes(),
                minimum_authority_epoch: 1,
                maximum_authority_epoch: 1,
                valid_from: clock - 60,
                expires_at: clock + 600,
                revoked_at: None,
            }],
        };
        Self {
            directory,
            owner,
            registry: ArtifactRegistry::new(),
            withdrawals,
            trust,
            selector_trust,
            writer_lease: lease,
            key,
            selector,
            head_generation: 0,
        }
    }

    pub fn publish(&mut self, name: &str, bytes: &[u8]) -> Published {
        self.publish_kind(
            name,
            bytes,
            ArtifactKind::ExternalAdapter,
            selected_cell_source_compatibility_v1(),
        )
    }

    pub fn publish_kind(
        &mut self,
        name: &str,
        bytes: &[u8],
        kind: ArtifactKind,
        compatibility: Digest32,
    ) -> Published {
        self.publish_generation(name, bytes, kind, compatibility, 1)
    }

    pub fn publish_generation(
        &mut self,
        name: &str,
        bytes: &[u8],
        kind: ArtifactKind,
        compatibility: Digest32,
        artifact_generation: u64,
    ) -> Published {
        let clock = now();
        let predecessor = self.registry.snapshot().head_digest;
        let artifact_id = id(name);
        let candidate = LearningArtifactManifestV2 {
            artifact_id: artifact_id.clone(),
            kind,
            generation: Generation::new(artifact_generation).unwrap(),
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![digest("source-test-dataset")],
            lineage_digests: vec![digest("source-test-lineage")],
            predecessor_ids: vec![],
            rollback_predecessor: None,
            bytes_digest: Digest32::of_bytes(bytes),
            encoded_size_bytes: bytes.len() as u64,
            training_code_digest: digest("source-test-code"),
            runtime_tuple_digest: digest("source-test-runtime"),
            device_profile_digest: digest("source-test-device"),
            objective_class_digest: digest("source-test-objective"),
            compatibility_digest: compatibility,
            schema_profile_digest: digest(SELECTED_CELL_SOURCE_PROFILE_V1),
            normalization_digest: digest("source-test-normalization"),
            producer_id: id("source-test-producer"),
            created_at: clock - 1,
            expires_at: clock + 600,
        };
        let admission = admit_manifest_at_withdrawal_head_v3(
            &self.withdrawals,
            self.withdrawals.head_digest(),
            candidate,
            clock,
        )
        .unwrap();
        let mut transaction = self
            .owner
            .begin_publication(
                id(&format!("publish-{name}")),
                admission,
                &self.withdrawals,
                &self.registry,
                predecessor,
                clock,
            )
            .unwrap();
        self.owner
            .stage_compatibility_registration(&transaction, &mut self.registry, clock)
            .unwrap();
        let relative_payload = self
            .owner
            .ensure_payload_durable(&mut transaction, &self.registry, bytes, clock)
            .unwrap();
        let receipt = self
            .owner
            .ensure_registry_durable(
                &mut transaction,
                &self.registry,
                &self.withdrawals,
                digest("source-test-binding"),
                clock,
            )
            .unwrap();
        self.head_generation += 1;
        let mut head = SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: self.withdrawals.scope_digest().unwrap(),
            binding: receipt.binding,
            witness: RegistryHeadWitnessV1 {
                registry_id: self.trust.registry_id.clone(),
                generation: Generation::new(self.head_generation).unwrap(),
                head_digest: receipt.head_digest,
                predecessor_head_digest: predecessor,
                authority_epoch: 1,
                signer_id: id("source-test-publisher-key"),
                signing_key_digest: Digest32::of_bytes(&self.key.verifying_key().to_bytes()),
                issued_at: clock - 1,
                expires_at: clock + 600,
            },
            signature: [0; 64],
        };
        head.signature = self.key.sign(&head.signing_bytes()).to_bytes();
        self.owner
            .ensure_witness_durable(&mut transaction, &head, &self.withdrawals, clock)
            .unwrap();
        self.owner
            .acknowledge(&mut transaction, &self.withdrawals, clock)
            .unwrap();
        let snapshot = self
            .directory
            .path()
            .join(format!("selected-{name}.snapshot"));
        assert_eq!(
            write_registry_snapshot(
                CreateOnlyArtifactFile::create(&snapshot).unwrap(),
                &self.registry,
                receipt.binding,
            )
            .unwrap(),
            receipt
        );
        let current = self.owner.current_registry_view(clock).unwrap();
        let manifest = self.registry.manifest(&artifact_id).unwrap().clone();
        let mut selection = SignedArtifactSelectionV1 {
            selection_id: id(&format!("select-{name}")),
            artifact_id,
            registry_id: self.trust.registry_id.clone(),
            withdrawal_scope_digest: self.trust.withdrawal_scope_digest,
            registry_head_digest: current.receipt().head_digest,
            current_witness_digest: current.witness_digest(),
            current_trust_digest: current.trust_digest(),
            artifact_kind: manifest.kind,
            artifact_generation: manifest.generation,
            predecessor_id: manifest.predecessor_id.clone(),
            content_digest: manifest.content_digest,
            objective_digest: manifest.objective_digest,
            support_digest: manifest.support_digest,
            compatibility_digest: manifest.compatibility_digest,
            encoded_size_bytes: manifest.encoded_size_bytes,
            selector_id: id("source-test-independent-selector"),
            selector_credential_digest: digest("source-test-selector-credential"),
            signing_key_digest: Digest32::of_bytes(&self.selector.verifying_key().to_bytes()),
            authority_epoch: 1,
            issued_at: clock - 1,
            expires_at: clock + 600,
            signature: [0; 64],
        };
        selection.signature = self.selector.sign(&selection.signing_bytes()).to_bytes();
        let read_only_selection =
            ArtifactSelectionVerifierV1::new(self.selector_trust.clone(), &self.trust)
                .unwrap()
                .verify(&selection, &current, clock)
                .unwrap();
        assert_eq!(read_only_selection.authority(), AuthorityPosture::DENY_ALL);
        Published {
            head,
            payload: self.directory.path().join(relative_payload),
            snapshot,
            selection,
            manifest,
        }
    }

    pub fn config(&self, published: &Published) -> SelectedCellSourceConfigV1 {
        SelectedCellSourceConfigV1 {
            owner_root: self.directory.path().to_owned(),
            owner_trust: self.trust.clone(),
            required_current_head: published.head.clone(),
            selector_trust: self.selector_trust.clone(),
        }
    }
    pub fn admit(
        &self,
        owner: &mut SelectedCellSourceOwnerV1<'_>,
        published: &Published,
    ) -> SourceResultV1<()> {
        owner.admit_source(
            self.config(published),
            published.selection.clone(),
            File::open(&published.snapshot).unwrap(),
            File::open(&published.payload).unwrap(),
        )
    }
}

pub fn cache_config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 64 << 20,
        max_logical_bytes: 32 << 20,
        max_chunk_rows: 128,
        max_manifest_rows: 64,
    }
}
fn context(runtime: [u8; 32]) -> CellContextV1 {
    CellContextV1 {
        family: "selected-source-v1-fixture".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime,
    }
}
fn insert_file(
    store: &CellStoreV1,
    manifests: &mut Vec<CellManifestV1>,
    ctx: &CellContextV1,
    bytes: &[u8],
    path: &str,
    role: CellFileRoleV1,
    dependencies: Vec<u16>,
) -> CellClosureFileV1 {
    let input = tempfile::NamedTempFile::new().unwrap();
    fs::write(input.path(), bytes).unwrap();
    let manifest = store.pack_file(input.path(), ctx.clone(), 16384).unwrap();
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

pub struct Cells {
    pub directory: tempfile::TempDir,
    pub store: CellStoreV1,
    pub plan: CellBep52ReleaseContentPlanV3,
    pub model: CellLoaderContextV1,
    pub environment: CellLoaderContextV1,
    pub deadline: Instant,
}
impl Cells {
    pub fn new(large_auxiliary: bool, environment_variant: u8) -> Self {
        let directory = tempfile::tempdir().unwrap();
        let store =
            CellStoreV1::open(&directory.path().join("source.sqlite"), cache_config()).unwrap();
        let mut manifests = vec![];
        let ctx = context([5; 32]);
        let environment = CellReleaseClosureV1::new(
            ctx.clone(),
            1,
            [6; 32],
            vec![0],
            vec![insert_file(
                &store,
                &mut manifests,
                &ctx,
                format!("runtime-{environment_variant}").as_bytes(),
                "runtime.bin",
                CellFileRoleV1::Configuration,
                vec![],
            )],
        )
        .unwrap();
        let ctx = context(environment.id());
        let header = br#"{"weight":{"dtype":"F32","shape":[2],"data_offsets":[0,8]}}"#;
        let mut weights = (header.len() as u64).to_le_bytes().to_vec();
        weights.extend_from_slice(header);
        weights.extend_from_slice(&1.25f32.to_le_bytes());
        weights.extend_from_slice(&(-2.0f32).to_le_bytes());
        let mut files = vec![
            insert_file(
                &store,
                &mut manifests,
                &ctx,
                &weights,
                "base.safetensors",
                CellFileRoleV1::Base,
                (1..8).collect(),
            ),
            insert_file(
                &store,
                &mut manifests,
                &ctx,
                b"{\"weights\":\"base.safetensors\"}",
                "rules.json",
                CellFileRoleV1::Configuration,
                vec![],
            ),
            insert_file(
                &store,
                &mut manifests,
                &ctx,
                b"{\"vocabulary\":[\"yes\",\"no\"]}",
                "tokenizer.json",
                CellFileRoleV1::Tokenizer,
                vec![],
            ),
        ];
        for index in 0..5 {
            let bytes = if large_auxiliary && index == 0 {
                [vec![17; 16384], vec![18; 16384]].concat()
            } else {
                format!("setting-{index}").into_bytes()
            };
            files.push(insert_file(
                &store,
                &mut manifests,
                &ctx,
                &bytes,
                &format!("z-aux-{index}.cfg"),
                CellFileRoleV1::Configuration,
                vec![],
            ));
        }
        let model_closure = CellReleaseClosureV1::new(ctx, 2, [7; 32], vec![0], files).unwrap();
        let model = loader_context(
            &model_closure,
            vec![
                CellFileRoleV1::Base,
                CellFileRoleV1::Configuration,
                CellFileRoleV1::Tokenizer,
            ],
        );
        let environment_owner = loader_context(&environment, vec![CellFileRoleV1::Configuration]);
        let root = CellModelReleaseRootV1::new(model_closure, vec![]).unwrap();
        manifests.sort_by_key(CellManifestV1::id);
        let version = CellVersionManifestV1::new(root, environment, manifests).unwrap();
        let expected = CellVersionLoaderContextV1 {
            commitment: version.commitment(),
            model: &model,
            environment: &environment_owner,
        };
        let deadline = Instant::now() + Duration::from_secs(60);
        let mut capture = CellContentReadSessionV2::new(
            CellReleaseLimitsV1 {
                max_payload_bytes: 1 << 20,
                max_chunks: 32,
                deadline,
            },
            1,
        )
        .unwrap();
        let content =
            CellVersionContentV2::capture_cached(&version, &store, &expected, &mut capture)
                .unwrap();
        let bindings = version
            .manifests()
            .iter()
            .map(|m| {
                CellBep52StorageBindingV2::from_pinned_store(
                    m,
                    m.id(),
                    m.context(),
                    &store,
                    CellReleaseLimitsV1 {
                        max_payload_bytes: m.size(),
                        max_chunks: m.chunks().len() as u64,
                        deadline,
                    },
                )
                .unwrap()
            })
            .collect();
        let plan = CellBep52ReleaseContentPlanV3::new(content, &expected, bindings).unwrap();
        assert_eq!(plan.transport().bindings().len(), 9);
        Self {
            directory,
            store,
            plan,
            model,
            environment: environment_owner,
            deadline,
        }
    }
    pub fn expected(&self) -> CellVersionLoaderContextV1<'_> {
        CellVersionLoaderContextV1 {
            commitment: self.plan.content().version().commitment(),
            model: &self.model,
            environment: &self.environment,
        }
    }
    pub fn descriptor(&self) -> Vec<u8> {
        HeptaSelectedCellSourceDescriptorV1::from_plan(&self.plan)
            .unwrap()
            .encode()
    }
    pub fn limits(&self, readbacks: u64) -> CellBep52ReleaseContentLimitsV3 {
        CellBep52ReleaseContentLimitsV3 {
            release: CellBep52ReleaseLimitsV2 {
                deadline: self.deadline,
                request_timeout: Duration::from_secs(5),
                max_connections: 18,
                max_received_bytes: 2 << 20,
                max_sent_bytes: 2 << 20,
                max_messages: 4000,
                max_readback_bytes: readbacks * self.plan.transport().payload_bytes(),
                max_readback_chunks: readbacks * self.plan.transport().chunks(),
                max_readback_attempts: readbacks,
            },
            max_member_attempts: 18,
            max_member_scan_bytes: 4 * self.plan.transport().payload_bytes(),
            max_member_scan_chunks: 4 * self.plan.transport().chunks(),
        }
    }
    pub fn owner(
        &self,
        operation: [u8; 32],
        queries: u64,
        readbacks: u64,
    ) -> SelectedCellSourceOwnerV1<'_> {
        SelectedCellSourceOwnerV1::new(
            operation,
            &self.plan,
            &self.expected(),
            self.limits(readbacks),
            SelectedCellSourceLimitsV1::new(queries).unwrap(),
        )
        .unwrap()
    }
    pub fn empty_cache(&self, name: &str) -> CellStoreV1 {
        CellStoreV1::open(&self.directory.path().join(name), cache_config()).unwrap()
    }
}
fn loader_context(
    closure: &CellReleaseClosureV1,
    required_roles: Vec<CellFileRoleV1>,
) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles,
        max_payload_bytes: 1 << 20,
        max_chunks: 32,
    }
}
pub fn peers(endpoints: &[SocketAddr]) -> CellBep52ReleaseParallelPeersV1<'_> {
    CellBep52ReleaseParallelPeersV1 {
        endpoints,
        local_peer_id: *b"-HS0001-client-00001",
        policy: CellBep52StorageParallelismV1::new(
            1,
            CellBep52StorageRequestWindowV1::new(8).unwrap(),
        )
        .unwrap(),
    }
}
pub fn copy_member(from: &CellStoreV1, to: &CellStoreV1, manifest: &CellManifestV1) {
    to.put_manifest(manifest.id(), &manifest.encode()).unwrap();
    for chunk in manifest.chunks() {
        to.put_chunk(chunk, &from.chunk(chunk.sha256).unwrap().unwrap())
            .unwrap();
    }
}
pub fn accept(listener: &TcpListener, deadline: Instant) -> io::Result<TcpStream> {
    listener.set_nonblocking(true)?;
    loop {
        match listener.accept() {
            Ok((stream, _)) => return Ok(stream),
            Err(e) if e.kind() == io::ErrorKind::WouldBlock && Instant::now() < deadline => {
                thread::sleep(Duration::from_millis(1))
            }
            Err(e) => return Err(e),
        }
    }
}
pub fn altered_content_plan(cells: &Cells, environment: bool) -> CellBep52ReleaseContentPlanV3 {
    let target = if environment {
        cells.plan.content().version().environment().files()[0].manifest
    } else {
        cells.plan.content().version().model().closure().files()[0].manifest
    };
    let mut bytes = cells.plan.content().encode();
    let metadata = u32::from_be_bytes(bytes[4..8].try_into().unwrap()) as usize;
    let mut offset = 8 + metadata + 2;
    for file in cells.plan.content().contents() {
        if file.manifest() == target {
            bytes[offset + 32] ^= 1;
            break;
        }
        offset += 32 + 64 + 4 + 64 * file.chunks_sha512().len();
    }
    CellBep52ReleaseContentPlanV3::new(
        CellVersionContentV2::decode(&bytes).unwrap(),
        &cells.expected(),
        cells.plan.transport().bindings().to_vec(),
    )
    .unwrap()
}
#[cfg(target_os = "linux")]
pub fn prepare_resident(cells: &Cells, cache: &CellStoreV1) -> CellResidencyV1 {
    let mut resident = CellResidencyV1::new(CellResidencyConfigV1 {
        max_resident_bytes: 1 << 20,
        max_resident_closures: 2,
        max_chunk_references: 32,
    })
    .unwrap();
    for (closure, owner) in [
        (
            cells.plan.content().version().model().closure(),
            &cells.model,
        ),
        (
            cells.plan.content().version().environment(),
            &cells.environment,
        ),
    ] {
        resident
            .prepare_cached(
                cache,
                closure,
                owner,
                cells.deadline,
                &AtomicBool::new(false),
            )
            .unwrap();
    }
    resident
}
#[cfg(target_os = "linux")]
pub fn verify_exact_fds(
    verified: &VerifiedSelectedCellSealedV1<'_, '_, '_>,
    plan: &CellBep52ReleaseContentPlanV3,
) -> u64 {
    use std::os::fd::AsFd;
    let mut total = 0;
    for bundle in [
        verified.sealed_version().model().bundle(),
        verified.sealed_version().environment().bundle(),
    ] {
        for declared in bundle.closure().files() {
            let mut file = bundle.file(&declared.path, declared.role).unwrap();
            let _exact_borrowed_fd = file.as_fd();
            let mut bytes = vec![];
            file.read_to_end(&mut bytes).unwrap();
            let mut hash = Sha512::new();
            hash.update(b"TRNM/Cell/PayloadContent/v2\0");
            hash.update((bytes.len() as u64).to_be_bytes());
            hash.update(&bytes);
            assert_eq!(
                <[u8; 64]>::from(hash.finalize()),
                plan.content()
                    .file(declared.manifest)
                    .unwrap()
                    .payload_sha512()
            );
            total += bytes.len() as u64;
        }
    }
    total
}
pub fn directory_files(path: &Path) -> Vec<PathBuf> {
    let mut paths: Vec<_> = fs::read_dir(path)
        .unwrap()
        .map(|e| e.unwrap().path())
        .collect();
    paths.sort();
    paths
}
