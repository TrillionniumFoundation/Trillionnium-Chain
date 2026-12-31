//! Optional ordinary-command plumbing for the explicit CMR1 root.
//! Legacy paths retain their original per-cache contract. All managed numeric
//! values are required; selecting an unsupported command/profile fails closed.
use std::{
    collections::BTreeMap,
    error::Error,
    marker::PhantomData,
    ops::Deref,
    path::{Path, PathBuf},
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{CellCacheConfigV4, CellErrorV1, CellStoreV1};
#[cfg(unix)]
use trnm_data_availability::cell::{
    CellManagedCacheV1, CellManagedRootConfigV1, CellManagedRootV1,
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;

pub const USAGE: &str = "
CMR1 opt-in managed root (Unix; cooperative owner admission, not OS/global disk quota):
managed-init | managed-status | managed-release-cache | managed-release-output
  --managed-root ABSOLUTE_ROOT --managed-max-caches N --managed-max-db-bytes N
  --managed-max-output-bytes N --managed-max-owned-bytes N
  --managed-outstanding-bytes N --managed-operation-ms N
  All numeric values are required. Root limits are persisted and must match on every reopen.
  init requires an absent root under an existing trusted parent; no existing data is adopted.
  release-cache additionally requires --managed-cache ID; release-output requires --managed-output ID.
pack/fetch/verify and discovery fetch accept the same flags plus --managed-cache ID.
  --store must equal ROOT/caches/ID/cache.db. Fetch additionally requires --managed-output OPERATION_ID,
  and --output must equal ROOT/outputs/OPERATION_ID/payload. --max-bytes reserves that entire output.
  Failed/unknown outputs remain charged and cannot be retried under the same operation ID.
  Only explicit release after registered-inode checks and durable deletion frees the charge.
  Discovery metadata DB must remain outside this root; its original separate bounds still apply.
  Every cooperating user must hold the root lease; held/unlinked/external bytes are the caller's
  explicit outstanding value. Release uses a separate decrease-only lease even when admission is full.
  Deadlines are phase checks; blocking local I/O remains cooperative. Unsupported commands cannot
  select CMR1. No production/use authority.";

fn invalid(reason: &'static str) -> Box<dyn Error> {
    CellErrorV1::Invalid(reason).into()
}
fn take(args: &mut BTreeMap<String, String>, key: &'static str) -> Result<String> {
    args.remove(key).ok_or_else(|| invalid(key))
}
fn number(args: &mut BTreeMap<String, String>, key: &'static str) -> Result<u64> {
    Ok(take(args, key)?.parse()?)
}

pub struct Request {
    root: PathBuf,
    limits: [u64; 4],
    outstanding: u64,
    deadline: Instant,
    cache: Option<String>,
    output: Option<String>,
}
impl Request {
    pub fn take(args: &mut BTreeMap<String, String>) -> Result<Option<Self>> {
        let Some(root) = args.remove("--managed-root") else {
            return Ok(None);
        };
        let started = Instant::now();
        let root = PathBuf::from(root);
        if !root.is_absolute() {
            return Err(invalid("managed root absolute path"));
        }
        let limits = [
            number(args, "--managed-max-caches")?,
            number(args, "--managed-max-db-bytes")?,
            number(args, "--managed-max-output-bytes")?,
            number(args, "--managed-max-owned-bytes")?,
        ];
        let outstanding = number(args, "--managed-outstanding-bytes")?;
        let millis = number(args, "--managed-operation-ms")?;
        if !(10..=86_400_000).contains(&millis) {
            return Err(invalid("managed original operation deadline"));
        }
        let deadline = started
            .checked_add(Duration::from_millis(millis))
            .ok_or_else(|| invalid("managed original operation deadline"))?;
        Ok(Some(Self {
            root,
            limits,
            outstanding,
            deadline,
            cache: args.remove("--managed-cache"),
            output: args.remove("--managed-output"),
        }))
    }

    #[cfg(unix)]
    fn config(&self) -> CellManagedRootConfigV1 {
        CellManagedRootConfigV1 {
            max_caches: self.limits[0],
            max_database_bytes: self.limits[1],
            max_materialized_bytes: self.limits[2],
            max_owned_bytes: self.limits[3],
        }
    }

    #[cfg(unix)]
    pub fn begin(
        self,
        store: &Path,
        config: CellCacheConfigV4,
        output: Option<(&Path, u64)>,
        external_path: Option<&Path>,
    ) -> Result<Invocation> {
        let owner = CellManagedRootV1::open(
            &self.root,
            self.config(),
            Some(self.outstanding),
            self.deadline,
        )?;
        let cache = self.cache.ok_or_else(|| invalid("--managed-cache"))?;
        if store != owner.cache_path(&cache)? {
            return Err(invalid("managed store must match registered root/cache"));
        }
        let output_terms = match (self.output.as_deref(), output) {
            (Some(id), Some((path, bytes))) if path == owner.output_path(id)? => Some((id, bytes)),
            (None, None) => None,
            _ => return Err(invalid("managed output path/id must match operation")),
        };
        if let Some(path) = external_path {
            let parent = path
                .parent()
                .filter(|p| !p.as_os_str().is_empty())
                .unwrap_or(Path::new("."))
                .canonicalize()?;
            if parent.starts_with(owner.root()) {
                return Err(invalid(
                    "discovery metadata requires its separate external owner",
                ));
            }
        }
        owner.admit(&cache, config, output_terms)?;
        if let Some((id, bytes)) = output_terms {
            owner.reserve_output(id, bytes)?;
        }
        Ok(Invocation {
            owner,
            cache,
            output: self.output,
        })
    }
    #[cfg(not(unix))]
    pub fn begin(
        self,
        _store: &Path,
        _config: CellCacheConfigV4,
        _output: Option<(&Path, u64)>,
        _external_path: Option<&Path>,
    ) -> Result<Invocation> {
        Err(invalid("managed root unsupported on this platform"))
    }
}

#[cfg(unix)]
pub struct Invocation {
    owner: CellManagedRootV1,
    cache: String,
    output: Option<String>,
}
#[cfg(not(unix))]
pub struct Invocation;

pub enum OpenedCache<'a> {
    Legacy(CellStoreV1, PhantomData<&'a ()>),
    #[cfg(unix)]
    Managed(CellManagedCacheV1<'a>),
}
impl Deref for OpenedCache<'_> {
    type Target = CellStoreV1;
    fn deref(&self) -> &Self::Target {
        match self {
            Self::Legacy(store, _) => store,
            #[cfg(unix)]
            Self::Managed(store) => store,
        }
    }
}

pub fn open_cache<'a>(
    invocation: &'a Option<Invocation>,
    path: &Path,
    config: CellCacheConfigV4,
) -> Result<OpenedCache<'a>> {
    #[cfg(unix)]
    if let Some(owner) = invocation {
        return Ok(OpenedCache::Managed(
            owner.owner.open_cache(&owner.cache, config)?,
        ));
    }
    #[cfg(not(unix))]
    if invocation.is_some() {
        return Err(invalid("managed root unsupported on this platform"));
    }
    Ok(OpenedCache::Legacy(
        CellStoreV1::open(path, config)?,
        PhantomData,
    ))
}

pub fn finish(invocation: &Option<Invocation>) -> Result<()> {
    #[cfg(unix)]
    if let Some(owner) = invocation {
        if let Some(id) = &owner.output {
            owner.owner.finish_output(id)?;
        }
        owner.owner.usage()?;
    }
    #[cfg(not(unix))]
    if invocation.is_some() {
        return Err(invalid("managed root unsupported on this platform"));
    }
    Ok(())
}

#[cfg(unix)]
pub fn control(command: &str, args: &mut BTreeMap<String, String>) -> Result<()> {
    let request = Request::take(args)?.ok_or_else(|| invalid("--managed-root"))?;
    if !args.is_empty() {
        return Err(invalid("unknown managed argument"));
    }
    let config = request.config();
    config.validate()?;
    let (cache, output) = (request.cache.as_deref(), request.output.as_deref());
    let valid = match command {
        "managed-init" | "managed-status" => cache.is_none() && output.is_none(),
        "managed-release-cache" => cache.is_some() && output.is_none(),
        "managed-release-output" => cache.is_none() && output.is_some(),
        _ => false,
    };
    if !valid {
        return Err(invalid("managed control command/name"));
    }
    let (root, usage, released) = match (command, cache, output) {
        ("managed-release-cache", Some(id), None) | ("managed-release-output", None, Some(id)) => {
            let mut owner = CellManagedRootV1::open_for_release(
                &request.root,
                config,
                Some(request.outstanding),
                request.deadline,
            )?;
            let released = if command == "managed-release-cache" {
                owner.release_cache(id)?
            } else {
                owner.release_output(id)?
            };
            (owner.root().to_owned(), owner.usage()?, Some(released))
        }
        _ => {
            let owner = if command == "managed-init" {
                CellManagedRootV1::create(
                    &request.root,
                    config,
                    Some(request.outstanding),
                    request.deadline,
                )?
            } else {
                CellManagedRootV1::open(
                    &request.root,
                    config,
                    Some(request.outstanding),
                    request.deadline,
                )?
            };
            (owner.root().to_owned(), owner.usage()?, None)
        }
    };
    println!(
        "{}",
        serde_json::json!({
            "schema":"trnm.cell.managed-root.observation.v1",
            "command":command,"root":root,"released":released,
            "registered_caches":usage.registered_caches,
            "reserved_database_bytes":usage.reserved_database_bytes,
            "reserved_materialized_bytes":usage.reserved_materialized_bytes,
            "census_bytes":usage.census_bytes,
            "outstanding_owned_bytes":usage.outstanding_owned_bytes,
            "projected_peak_bytes":usage.projected_peak_bytes,
            "within_configured_limits":usage.within_configured_limits,
            "os_quota":false,"global_operator_quota":false,"use_authority":false,
            "production_qualification":false
        })
    );
    Ok(())
}
#[cfg(not(unix))]
pub fn control(_command: &str, _args: &mut BTreeMap<String, String>) -> Result<()> {
    Err(invalid("managed root unsupported on this platform"))
}
