//! Ordinary complete-model TCA3 retention across separate finite processes.
//! The caller supplies the original CTS1/root pins and each retained receipt.
//! Qualification operation/funding labels carry no payment or use authority.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    error::Error,
    fs::{self, OpenOptions},
    io::Write,
    path::{Component, Path, PathBuf},
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

#[path = "observe.rs"]
mod observe;
type Result<T> = std::result::Result<T, Box<dyn Error>>;
const SOURCE: &str = "7d056719c2e906337c65ff17c8c95619ab7cf297";
const SNAPSHOT_PROFILE: &str = "smollm2-135m-public-cts1-dense-bf16-inference-v1";
const MODEL_PROFILE: &str = "smollm2-135m-complete-public-files-v1";
const ENVIRONMENT_PROFILE: &str = "smollm2-135m-explicit-worker-and-runtime-abi-v1";
const WEIGHT_SHA: &str = "5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c";
const FROM: u64 = 100;
const UNTIL: u64 = 200;
const MAX_BYTES: u64 = 512 << 20;
const MAX_CHUNKS: u64 = 1024;

fn check(value: bool, reason: &'static str) -> Result<()> {
    if value {
        Ok(())
    } else {
        Err(reason.into())
    }
}
fn digest(bytes: &[u8]) -> CellDigestV1 {
    Sha256::digest(bytes).into()
}
fn pin<const N: usize>(value: &str) -> Result<[u8; N]> {
    Ok(hex::decode(value)?
        .try_into()
        .map_err(|_| "exact pin length required")?)
}
fn string<'a>(value: &'a Value, name: &str) -> Result<&'a str> {
    value[name]
        .as_str()
        .ok_or_else(|| format!("missing string {name}").into())
}
fn read_json(path: &Path, limit: u64) -> Result<(Vec<u8>, Value)> {
    let meta = fs::symlink_metadata(path)?;
    check(
        meta.is_file() && meta.len() <= limit,
        "bounded ordinary JSON file",
    )?;
    let bytes = fs::read(path)?;
    check(bytes.len() as u64 == meta.len(), "unchanged JSON extent")?;
    let value = serde_json::from_slice(&bytes)?;
    Ok((bytes, value))
}
fn publish(path: &Path, value: &Value) -> Result<()> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    file.write_all(&serde_json::to_vec_pretty(value)?)?;
    file.write_all(b"\n")?;
    file.sync_all()?;
    fs::File::open(path.parent().ok_or("report parent")?)?.sync_all()?;
    Ok(())
}
fn loader(closure: &CellReleaseClosureV1, roles: Vec<CellFileRoleV1>) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: roles,
        max_payload_bytes: MAX_BYTES,
        max_chunks: MAX_CHUNKS,
    }
}
fn options() -> Result<(String, BTreeMap<String, String>)> {
    let values: Vec<_> = std::env::args().skip(1).collect();
    check(
        !values.is_empty() && (values.len() - 1).is_multiple_of(2),
        "phase and paired arguments",
    )?;
    let mut result = BTreeMap::new();
    for pair in values[1..].chunks_exact(2) {
        check(
            [
                "--metadata",
                "--snapshot",
                "--model-root",
                "--environment-root",
                "--root",
                "--cache",
                "--prior-sha256",
            ]
            .contains(&pair[0].as_str()),
            "known argument",
        )?;
        check(
            result.insert(pair[0].clone(), pair[1].clone()).is_none(),
            "unique argument",
        )?;
    }
    check(
        [
            "reserve",
            "acknowledge",
            "recover",
            "retire",
            "reopen-retired",
        ]
        .contains(&values[0].as_str()),
        "finite phase",
    )?;
    Ok((values[0].clone(), result))
}
fn arg<'a>(values: &'a BTreeMap<String, String>, name: &str) -> Result<&'a str> {
    values
        .get(name)
        .map(String::as_str)
        .ok_or_else(|| format!("missing argument {name}").into())
}

struct Inputs {
    root: PathBuf,
    snapshot: CellReleaseSnapshotV1,
    model: CellLoaderContextV1,
    environment: CellLoaderContextV1,
    config: CellVersionRetentionConfigV3,
    contract: CellVersionRetentionContractV3,
    metadata_digest: CellDigestV1,
    payload_bytes: u64,
}
impl Inputs {
    fn read(values: &BTreeMap<String, String>) -> Result<Self> {
        let root = PathBuf::from(arg(values, "--root")?);
        check(
            root.is_absolute()
                && !root
                    .components()
                    .any(|p| matches!(p, Component::ParentDir | Component::CurDir)),
            "absolute task-specific output path",
        )?;
        let (bytes, metadata) = read_json(Path::new(arg(values, "--metadata")?), 8 << 20)?;
        check(
            string(&metadata, "schema")? == "smollm-complete-bep52-bundle-v1",
            "complete original metadata schema",
        )?;
        let snapshot = CellReleaseSnapshotV1::decode_pinned(
            &hex::decode(string(&metadata, "snapshot")?)?,
            pin::<64>(arg(values, "--snapshot")?)?,
        )?;
        check(
            snapshot.composition_profile() == digest(SNAPSHOT_PROFILE.as_bytes()),
            "original composition profile",
        )?;
        check(
            snapshot.version().model().id() == pin::<32>(arg(values, "--model-root")?)?
                && snapshot.version().environment().id()
                    == pin::<32>(arg(values, "--environment-root")?)?,
            "independent original roots",
        )?;
        check(
            snapshot.version().model().closure().loader_profile()
                == digest(MODEL_PROFILE.as_bytes())
                && snapshot.version().environment().loader_profile()
                    == digest(ENVIRONMENT_PROFILE.as_bytes()),
            "original loader profiles",
        )?;
        let model = loader(
            snapshot.version().model().closure(),
            vec![
                CellFileRoleV1::Base,
                CellFileRoleV1::Tokenizer,
                CellFileRoleV1::Configuration,
            ],
        );
        let environment = loader(
            snapshot.version().environment(),
            vec![CellFileRoleV1::Configuration],
        );
        snapshot
            .version()
            .verify_for_loader(&CellVersionLoaderContextV1 {
                commitment: snapshot.version().commitment(),
                model: &model,
                environment: &environment,
            })?;
        check(
            snapshot
                .version()
                .manifests()
                .iter()
                .filter(|m| {
                    hex::encode(m.payload_sha256()) == WEIGHT_SHA && m.size() == 269_060_552
                })
                .count()
                == 1,
            "exact actual pretrained weights",
        )?;
        let payload_bytes = snapshot
            .version()
            .manifests()
            .iter()
            .try_fold(0_u64, |sum, m| {
                sum.checked_add(m.size()).ok_or("payload extent overflow")
            })?;
        let reserved_bytes = snapshot
            .version()
            .manifests()
            .iter()
            .try_fold(0_u64, |sum, m| {
                sum.checked_add(m.size().div_ceil(4096) * 4096)
                    .ok_or("reserved extent overflow")
            })?;
        check(
            payload_bytes <= MAX_BYTES && reserved_bytes <= MAX_BYTES,
            "finite physical capacity",
        )?;
        let identity = format!(
            "qualification-only:no-funding:no-use:{}:{}",
            hex::encode(snapshot.commitment()),
            root.display()
        );
        let label = |name: &str| digest(format!("{identity}:{name}").as_bytes());
        let config = CellVersionRetentionConfigV3 {
            retention: CellRetentionConfigV1 {
                store_id: label("store"),
                capacity_bytes: reserved_bytes,
                maximum_obligations: 32,
            },
            maximum_versions: 4,
            maximum_metadata_bytes: 16 << 20,
        };
        let objects = snapshot
            .version()
            .manifests()
            .iter()
            .enumerate()
            .map(|(i, manifest)| CellRetentionContractV1 {
                operation: label(&format!("object-{i}")),
                funding_operation: label(&format!("unfunded-qualification-object-{i}")),
                manifest: manifest.clone(),
                retain_from_height: FROM,
                retain_until_height: UNTIL,
                maximum_repair_bytes: manifest.size(),
                successor: None,
            })
            .collect();
        let contract = CellVersionRetentionContractV3 {
            operation: label("complete-version"),
            funding_operation: label("unfunded-qualification-version"),
            responsible_owner: label("single-owned-host"),
            failure_domain: label("single-observed-host"),
            replica_index: 0,
            required_replicas: 1,
            retain_from_height: FROM,
            retain_until_height: UNTIL,
            repair_deadline_height: FROM + 1,
            version: snapshot.version().clone(),
            model: CellVersionLoaderPinV3::from_context(&model),
            environment: CellVersionLoaderPinV3::from_context(&environment),
            tensor_model: Some(snapshot.tensors().clone()),
            snapshot: None,
            objects,
        };
        contract.validate(&config)?;
        Ok(Self {
            root,
            snapshot,
            model,
            environment,
            config,
            contract,
            metadata_digest: digest(&bytes),
            payload_bytes,
        })
    }
    fn prior(
        &self,
        phase: &str,
        values: &BTreeMap<String, String>,
    ) -> Result<CellVersionCatalogAnchorV3> {
        let prior = match phase {
            "acknowledge" => "reserve",
            "recover" => "acknowledge",
            "retire" => "recover",
            "reopen-retired" => "retire",
            _ => return Err("phase has no prior".into()),
        };
        let (bytes, report) = read_json(&self.root.join(format!("{prior}.json")), 2 << 20)?;
        check(
            digest(&bytes) == pin::<32>(arg(values, "--prior-sha256")?)?,
            "independently retained prior receipt digest",
        )?;
        check(
            report["status"] == "pass"
                && report["phase"] == prior
                && report["snapshot_pin"] == hex::encode(self.snapshot.commitment())
                && report["metadata_sha256"] == hex::encode(self.metadata_digest)
                && report["contract_commitment"]
                    == hex::encode(self.contract.commitment(&self.config)?),
            "same completed phase and original input",
        )?;
        Ok(CellVersionCatalogAnchorV3::decode(&hex::decode(string(
            &report["details"],
            "anchor",
        )?)?)?)
    }
    fn run(&self, phase: &str, values: &BTreeMap<String, String>) -> Result<Value> {
        let deadline = Instant::now() + Duration::from_secs(300);
        let directory = self.root.join("tca3");
        let mut owner = if phase == "reserve" {
            CellVersionRetentionStoreV3::create(&directory, self.config.clone())?
        } else {
            CellVersionRetentionStoreV3::open(
                &directory,
                self.config.clone(),
                self.prior(phase, values)?,
            )?
        };
        let mut details = json!({});
        match phase {
            "reserve" => {
                let initial = owner.anchor(deadline)?;
                let first = owner.reserve_version(self.contract.clone(), initial, deadline)?;
                let again = owner.reserve_version(self.contract.clone(), initial, deadline)?;
                check(
                    first == again && !first.acknowledged && !first.retired,
                    "exact reservation retry",
                )?;
                let usage = owner.inventory(FROM, deadline)?.usage;
                check(
                    usage.historical_versions == 1
                        && usage.pending_versions == 1
                        && usage.protected_versions == 1
                        && usage.initial_copy_bytes_committed == 0
                        && usage.occupied_bytes == self.config.retention.capacity_bytes,
                    "actual complete pending reservation",
                )?;
                details["reservation"] = observe::readback(&first);
                details["same_identity_reservation_retry_equal"] = json!(true);
            }
            "acknowledge" => {
                let cache = CellStoreV1::open_read_only(Path::new(arg(values, "--cache")?))?;
                let first = owner.acknowledge_version(self.contract.operation, &cache, deadline)?;
                let before = owner.inventory(FROM, deadline)?.usage;
                let again = owner.acknowledge_version(self.contract.operation, &cache, deadline)?;
                let after = owner.inventory(FROM, deadline)?.usage;
                check(
                    first == again && before == after && first.acknowledged && !first.retired,
                    "exact acknowledgement retry",
                )?;
                check(
                    after.initial_copy_bytes_committed == self.payload_bytes
                        && after.repair_bytes_committed == 0,
                    "one real initial copy charge",
                )?;
                details["acknowledgement"] = observe::readback(&first);
                details["same_identity_acknowledgement_retry_equal"] = json!(true);
                details["copy_charge_unchanged_on_retry"] = json!(true);
            }
            "recover" => {
                let verified = owner.verify_version(self.contract.operation, deadline)?;
                check(
                    verified.acknowledged && verified.objects.len() == self.contract.objects.len(),
                    "complete persistent arena readback",
                )?;
                let cache_path = self.root.join("restored.sqlite");
                check(!cache_path.exists(), "fresh restored cache")?;
                let cache = CellStoreV1::open(
                    &cache_path,
                    CellCacheConfigV4 {
                        max_database_bytes: 768 << 20,
                        max_logical_bytes: MAX_BYTES,
                        max_chunk_rows: 2048,
                        max_manifest_rows: 64,
                    },
                )?;
                let empty = cache.cache_usage()?;
                check(
                    empty.chunk_rows == 0 && empty.manifest_rows == 0,
                    "restored cache starts empty",
                )?;
                let restored = owner.populate_cache(self.contract.operation, &cache, deadline)?;
                self.snapshot.version().verify_cached(
                    &cache,
                    &CellVersionLoaderContextV1 {
                        commitment: self.snapshot.version().commitment(),
                        model: &self.model,
                        environment: &self.environment,
                    },
                    CellReleaseLimitsV1 {
                        max_payload_bytes: MAX_BYTES,
                        max_chunks: MAX_CHUNKS,
                        deadline,
                    },
                )?;
                let usage = cache.cache_usage()?;
                let expired = owner.inventory(UNTIL, deadline)?.usage;
                check(
                    expired.expired_unretired_versions == 1
                        && expired.protected_versions == 1
                        && expired.occupied_bytes == self.config.retention.capacity_bytes,
                    "expiry preserves the unretired complete root",
                )?;
                details["restored"] = observe::readback(&restored);
                details["restored_cache"] = json!({"path": cache_path, "chunk_rows": usage.chunk_rows, "manifest_rows": usage.manifest_rows, "logical_bytes": usage.logical_bytes});
                details["expired_unretired"] = observe::usage(&expired);
                details["restoration_source"] = json!(
                    "original TCA3/TCR1 physical arena; no network source or original material path used by this phase"
                );
            }
            "retire" => {
                let expired = owner.inventory(UNTIL, deadline)?.usage;
                check(
                    expired.expired_unretired_versions == 1 && expired.protected_versions == 1,
                    "original unretired root before explicit retirement",
                )?;
                owner.retire_version(self.contract.operation, UNTIL, deadline)?;
                let mut objects = Vec::new();
                for object in &self.contract.objects {
                    let retired = owner.retire_object(object.operation, UNTIL, None, deadline)?;
                    check(retired.retired, "normal explicit object retirement")?;
                    objects.push(observe::object(&retired));
                }
                let before = owner.inventory(UNTIL, deadline)?.usage;
                owner.retire_version(self.contract.operation, UNTIL, deadline)?;
                for object in &self.contract.objects {
                    check(
                        owner
                            .retire_object(object.operation, UNTIL, None, deadline)?
                            .retired,
                        "exact retirement retry",
                    )?;
                }
                let after = owner.inventory(UNTIL, deadline)?.usage;
                check(
                    before == after
                        && after.protected_versions == 0
                        && after.occupied_bytes == 0
                        && after.initial_copy_bytes_committed == self.payload_bytes,
                    "retirement conserves history and releases occupied extents",
                )?;
                details["retired_objects"] = json!(objects);
                details["same_identity_retirement_retry_usage_equal"] = json!(true);
            }
            "reopen-retired" => {
                let usage = owner.inventory(UNTIL, deadline)?.usage;
                check(
                    usage.historical_versions == 1
                        && usage.historical_objects == self.contract.objects.len() as u32
                        && usage.protected_versions == 0
                        && usage.occupied_bytes == 0
                        && usage.initial_copy_bytes_committed == self.payload_bytes,
                    "separate process retains original retirement and charges",
                )?;
                details["retired_history_reopened"] = json!(true);
            }
            _ => unreachable!(),
        }
        let height = if phase == "retire" || phase == "reopen-retired" {
            UNTIL
        } else {
            FROM
        };
        details["inventory"] = observe::usage(&owner.inventory(height, deadline)?.usage);
        details["anchor"] = json!(hex::encode(owner.anchor(deadline)?.encode()));
        details["arena_file_bytes"] =
            json!(fs::metadata(directory.join("objects/payload.arena"))?.len());
        details["arena_capacity_is_preallocated_and_retained_after_retirement"] = json!(true);
        Ok(details)
    }
}

pub(super) fn main() -> Result<()> {
    let started = Instant::now();
    let io_before = observe::process_io();
    let (phase, values) = options()?;
    let input = Inputs::read(&values)?;
    if phase == "reserve" {
        fs::create_dir(&input.root)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&input.root, fs::Permissions::from_mode(0o700))?;
        }
    }
    check(
        input.root.canonicalize()? == input.root,
        "canonical private task directory",
    )?;
    let report_path = input.root.join(format!("{phase}.json"));
    check(
        !report_path.exists(),
        "original phase report must not be overwritten",
    )?;
    let result = input.run(&phase, &values);
    let report = json!({
        "schema":"smollm-complete-retention-normal-phases-v1", "phase":phase,
        "status":if result.is_ok(){"pass"}else{"fail"}, "error":result.as_ref().err().map(ToString::to_string),
        "details":result.as_ref().ok(), "source_base_commit":SOURCE, "pid":std::process::id(),
        "example_and_executable_identity":"bound separately by the build and launch receipts",
        "metadata_sha256":hex::encode(input.metadata_digest), "snapshot_pin":hex::encode(input.snapshot.commitment()),
        "version_pin":hex::encode(input.snapshot.version().commitment()), "model_root":hex::encode(input.snapshot.version().model().id()),
        "environment_root":hex::encode(input.snapshot.version().environment().id()),
        "contract_commitment":hex::encode(input.contract.commitment(&input.config)?),
        "payload_bytes":input.payload_bytes, "physical_reserved_bytes":input.config.retention.capacity_bytes,
        "members":input.contract.objects.len(), "logical_height_interval":[FROM,UNTIL],
        "height_source":"explicit finite qualification heights; no chain finality asserted",
        "wall_ns":started.elapsed().as_nanos(), "process_io":observe::io_difference(io_before,observe::process_io()),
        "measurement_boundary":"process entry through pre-report observation; report publication and supervisor overhead are measured by the external controller",
        "peak_rss_bytes":observe::peak_rss(), "original_effects_may_have_committed_on_error":result.is_err(),
        "funding_verified":false, "hepta_final_use":false, "runtime_use_lease":false,
        "independent_operators":false, "model_quality_gain":false, "automatic_gc":false,
        "scope":"one real complete model, existing TCA3/TCR1 owners, explicit normal retirement; disposable caches and evidence retained"
    });
    publish(&report_path, &report)?;
    println!("{}", serde_json::to_string(&report)?);
    result.map(|_| ())
}
