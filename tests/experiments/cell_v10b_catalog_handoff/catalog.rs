//! Two native TCA3 catalogs and complete six-slot CRP1 plans on one isolated test chain.
#![allow(dead_code)]
include!("accounts.rs");

fn who(slot: usize) -> u64 {
    [1, 2, 4, 5, 6, 7][slot]
}

fn balances(node: &Node) -> R<Value> {
    let tip = node.active()?.0;
    let mut r = vec![money(node)?];
    for s in 0..6 {
        r.push(
            node.growth_account(tip, public(who(s)))?
                .map_or(0, |a| a.balance),
        );
    }
    Ok(json!(r))
}
fn open_budget(node: &Node) -> R<NativeBudgetStoreV1> {
    Ok(NativeBudgetStoreV1::open(
        Path::new("./events.sqlite"),
        NativeBudgetConfigV1 {
            network: node.settings().network(),
            parameters: node.settings().parameters(),
            genesis: node.settings().genesis(),
            max_records: 256,
        },
    )?)
}
fn read_json(file: &str) -> R<Vec<Value>> {
    Ok(serde_json::from_slice(&fs::read(file)?)?)
}
fn funding_id(v: &Value) -> R<NativeFundingSourceV1> {
    Ok(NativeFundingSourceV1::Task(decode(v)?))
}
fn height(node: &mut Node, task: &Value) -> R<u64> {
    Ok(node.observe_funding(funding_id(task)?)?.anchor.height)
}
fn binding(g: &Value) -> R<CellRs46ChunkBindingV1> {
    let m = CellManifestV1::decode(&hex::decode(g["raw"].as_str().unwrap())?)?;
    Ok(CellRs46ChunkBindingV1::from_pinned_manifest(
        &m,
        decode(&g["manifest"])?,
        m.context(),
        g["index"].as_u64().unwrap() as u32,
    )?)
}
fn cap(w: u64, span: u64) -> NativeBudgetResourcesV1 {
    let bytes = w.div_ceil(PAGE) * PAGE;
    NativeBudgetResourcesV1::Storage {
        retained_bytes: bytes,
        retained_byte_blocks: bytes * span,
    }
}

type Provider = CellRs46ShardProviderV1;
type Contract = CellRs46ShardContractV1;
type Journal = NativeBudgetStoreV1;

fn dig(v: &Value) -> R<[u8; 64]> {
    let mut out = [0; 64];
    hex::decode_to_slice(v.as_str().ok_or("pin")?, &mut out)?;
    Ok(out)
}
fn context(c: &CellReleaseClosureV1, model: bool) -> CellLoaderContextV1 {
    use CellFileRoleV1::*;
    CellLoaderContextV1 {
        closure_id: c.id(),
        context: c.release().context().clone(),
        selected_generation: c.selected_generation(),
        loader_profile: c.loader_profile(),
        required_roles: if model {
            vec![Base, Tokenizer, Configuration]
        } else {
            vec![Configuration]
        },
        max_payload_bytes: 65656,
        max_chunks: 7,
    }
}
fn store(p: &str) -> R<CellStoreV1> {
    Ok(CellStoreV1::open(
        Path::new(p),
        CellCacheConfigV4 {
            max_database_bytes: 64 << 20,
            max_logical_bytes: 48 << 20,
            max_chunk_rows: 128,
            max_manifest_rows: 128,
        },
    )?)
}

use std::collections::{BTreeMap, BTreeSet};
use trnm_pon_node::{
    NativeCellRetainedShardPlanRequestV1, NativeCellRetainedShardPlanTargetsV1,
    NativeCellRetainedShardVerificationBudgetV1, NativeCellRetentionRequestV1,
    NativeCellVersionRetentionRequestV3,
};
type Catalog = CellVersionRetentionStoreV3;
type Plan = CellRetainedShardPlanFileV1;
const SIZE: usize = 87;

fn window(g: u64) -> (u64, u64) {
    match g {
        7 => (20, 100),
        8 => (98, 110),
        _ => unreachable!(),
    }
}
fn ix(g: u64, k: usize) -> usize {
    SIZE * ((g - 7) as usize) + k
}
fn id(i: usize, tag: u8) -> Hash {
    let mut b = [tag; 32];
    b[1] = i as u8;
    b
}
fn provider(k: usize) -> usize {
    if k < 78 {
        k % 6
    } else {
        0
    }
}
fn conf(g: u64, s: usize) -> CellRs46ShardProviderConfigV1 {
    let mut c = cfg(s);
    c.owner_generation = g;
    c.capacity_bytes = 21 * PAGE;
    c.maximum_obligations = 13;
    c
}
fn catalog_cfg(g: u64) -> CellVersionRetentionConfigV3 {
    CellVersionRetentionConfigV3 {
        retention: CellRetentionConfigV1 {
            store_id: id(g as usize, 5),
            capacity_bytes: 37 * PAGE,
            maximum_obligations: 7,
        },
        maximum_versions: 2,
        maximum_metadata_bytes: 64 << 20,
    }
}
fn providers(g: u64, start: bool) -> R<[Provider; 6]> {
    let mut values = vec![];
    for s in 0..6 {
        let name = format!("./generation-{g}-{s}");
        let p = if start {
            Provider::create(Path::new(&name), conf(g, s))?
        } else {
            Provider::open(Path::new(&name), conf(g, s))?
        };
        values.push(p);
    }
    Ok(values.try_into().ok().unwrap())
}
fn catalog(g: u64, start: bool) -> R<Catalog> {
    let name = format!("./catalog-{g}");
    let path = Path::new(&name);
    if start {
        return Ok(Catalog::create(path, catalog_cfg(g))?);
    }
    let a = CellVersionCatalogAnchorV3::decode(&fs::read(format!("catalog-{g}.pin"))?)?;
    let c = Catalog::open(path, catalog_cfg(g), a)?;
    assert_eq!(c.anchor(Instant::now() + Duration::from_secs(30))?, a);
    Ok(c)
}
fn plan(g: u64, dl: Instant) -> R<Plan> {
    let pin = fs::read(format!("plan-{g}.pin"))?;
    Ok(Plan::open(
        &std::env::current_dir()?.join(format!("plan-{g}.crp1")),
        pin.try_into().unwrap(),
        dl,
    )?)
}
fn inventory(c: &Catalog, g: u64, h: u64, dl: Instant) -> R<Value> {
    let r = c.inventory(h, dl)?;
    let u = r.usage;
    fs::write(format!("catalog-{g}.pin"), r.anchor.encode())?;
    Ok(json!([
        g,
        hex::encode(r.anchor.encode()),
        u.historical_versions,
        u.protected_versions,
        u.pending_versions,
        u.active_versions,
        u.expired_unretired_versions,
        u.metadata_bytes,
        u.historical_objects,
        u.occupied_bytes,
        u.promised_unallocated_bytes,
        u.retired_version_occupied_bytes,
        u.initial_copy_bytes_committed,
        u.repair_bytes_committed
    ]))
}

struct Fixture {
    versions: [CellVersionContentV2; 2],
    files: Vec<CellManifestV1>,
    owner: Value,
    terms: Vec<(u64, u64)>,
}
impl Fixture {
    fn new() -> R<Self> {
        let owner: Value = serde_json::from_slice(&fs::read("roster.json")?)?;
        let versions = [
            CellVersionContentV2::decode(&fs::read("parent")?)?,
            CellVersionContentV2::decode(&fs::read("packed")?)?,
        ];
        let mut files = BTreeMap::new();
        for (i, v) in versions.iter().enumerate() {
            let row = &owner[["parent", "child"][i]];
            assert_eq!(dig(&row["tcv2"])?, v.commitment());
            assert_eq!(dig(&row["version"])?, v.version().commitment());
            for m in v.version().manifests() {
                files.insert(m.id(), m.clone());
            }
        }
        let files: Vec<_> = files.into_values().collect();
        assert_eq!(files.len(), 7);
        let mut terms = vec![];
        for f in &files {
            for chunk in f.chunks() {
                let w = 81 + u64::from(chunk.size).div_ceil(4);
                let amt = face("balanced", w);
                let bytes = w.div_ceil(PAGE) * PAGE;
                for _ in 0..6 {
                    terms.push((amt, bytes));
                }
            }
        }
        assert_eq!(terms.len(), 78);
        for f in &files {
            terms.push((face("balanced", f.size()), f.size().div_ceil(PAGE) * PAGE));
        }
        terms.extend([(1231, 65656); 2]);
        Ok(Self {
            versions,
            files,
            owner,
            terms,
        })
    }
    fn seed(&self, cache: &CellStoreV1) -> R<()> {
        let mut index = 0;
        for f in &self.files {
            cache.put_manifest(f.id(), &f.encode())?;
            for piece in f.chunks() {
                cache.put_chunk(piece, &fs::read(format!("seeds/{index}"))?)?;
                index += 1;
            }
            cache.verify_complete(f)?;
        }
        assert_eq!((index, cache.cache_usage()?.chunk_rows), (13, 8));
        Ok(())
    }
    fn object_index(&self, m: &CellManifestV1) -> usize {
        78 + self
            .files
            .binary_search_by_key(&m.id(), CellManifestV1::id)
            .unwrap()
    }
    fn terms_for(&self, g: u64, k: usize) -> NativeBudgetResourcesV1 {
        let (lo, hi) = window(g);
        let v = self.terms[k].1;
        NativeBudgetResourcesV1::Storage {
            retained_bytes: v,
            retained_byte_blocks: v * (hi - lo),
        }
    }
    fn root(&self, g: u64, r: usize) -> CellVersionRetentionContractV3 {
        let (start, end) = window(g);
        let v = self.versions[r].version();
        let objects = v
            .manifests()
            .iter()
            .map(|m| {
                let i = ix(g, self.object_index(m));
                CellRetentionContractV1 {
                    operation: id(i, 1),
                    funding_operation: id(i, 2),
                    retain_from_height: start,
                    retain_until_height: end,
                    maximum_repair_bytes: 2 * m.size(),
                    manifest: m.clone(),
                    successor: None,
                }
            })
            .collect();
        let i = ix(g, 85 + r);
        CellVersionRetentionContractV3 {
            operation: id(i, 1),
            funding_operation: id(i, 2),
            responsible_owner: public(1),
            failure_domain: id(g as usize, 7),
            replica_index: 0,
            required_replicas: 1,
            retain_from_height: start,
            retain_until_height: end,
            repair_deadline_height: end - 1,
            version: v.clone(),
            model: CellVersionLoaderPinV3::from_context(&context(v.model().closure(), true)),
            environment: CellVersionLoaderPinV3::from_context(&context(v.environment(), false)),
            tensor_model: None,
            snapshot: None,
            objects,
        }
    }
}
struct Session {
    f: Fixture,
    tasks: Vec<Value>,
    subjects: Vec<Value>,
    payments: Vec<Value>,
    dl: Instant,
}
impl Session {
    fn new() -> R<Self> {
        let mut r = Self {
            f: Fixture::new()?,
            tasks: vec![],
            subjects: vec![Value::Null; 174],
            payments: vec![],
            dl: Instant::now() + Duration::from_secs(245),
        };
        if Path::new("tasks.json").exists() {
            r.tasks = read_json("tasks.json")?;
            r.subjects = read_json("subjects.json")?;
            r.payments = read_json("receipts.json")?;
        }
        Ok(r)
    }
    fn save(&self) -> R<()> {
        for (f, v) in [
            ("tasks", &self.tasks),
            ("subjects", &self.subjects),
            ("receipts", &self.payments),
        ] {
            fs::write(format!("{f}.json"), serde_json::to_vec(v)?)?;
        }
        Ok(())
    }
    fn claim(
        &mut self,
        g: u64,
        k: usize,
        subject: Hash,
    ) -> R<(NativeBudgetPolicyV1, NativeBudgetClaimV1)> {
        let i = ix(g, k);
        let budget = id(i, 3);
        let value = json!(hex::encode(subject));
        if self.subjects[i].is_null() {
            self.subjects[i] = value.clone();
        }
        assert_eq!(self.subjects[i], value);
        let amount = self.f.terms[k].0;
        let res = self.f.terms_for(g, k);
        Ok((
            NativeBudgetPolicyV1 {
                budget,
                source: funding_id(&self.tasks[i])?,
                monetary_cap: amount,
                deadline: window(g).1,
                resource_cap: res.clone(),
                max_inflight: 1,
            },
            NativeBudgetClaimV1 {
                claim: id(i, 2),
                budget,
                subject,
                beneficiary: public(who(provider(k))),
                monetary_reservation: amount,
                resource_reservation: res,
            },
        ))
    }
    fn roots(
        &mut self,
        node: &mut Node,
        b: &mut Journal,
        c: &mut Catalog,
        cache: &CellStoreV1,
        g: u64,
        first: bool,
    ) -> R<Value> {
        let mut rows = vec![];
        let mut seen = BTreeSet::new();
        for r in 0..2 {
            let v = self.f.root(g, r);
            let mut members = vec![];
            let mut indices = vec![];
            for m in &v.objects {
                let k = self.f.object_index(&m.manifest);
                indices.push(k);
                let (policy, claim) = self.claim(g, k, m.commitment(c.store_id()))?;
                members.push(NativeCellRetentionRequestV1 {
                    policy,
                    claim,
                    contract: m.clone(),
                });
            }
            let (policy, claim) = self.claim(g, 85 + r, c.contract_commitment(&v)?)?;
            let req = NativeCellVersionRetentionRequestV3 {
                policy,
                claim,
                contract: v,
                expected_catalog: c.anchor(self.dl)?,
                members,
            };
            let rc = node.retain_native_cell_version(b, c, cache, req, self.dl)?;
            assert_eq!(
                rc.replay,
                if first {
                    NativeBudgetReplayV1::New
                } else {
                    NativeBudgetReplayV1::Done
                }
            );
            assert_eq!(rc.target.version, self.f.versions[r].version().commitment());
            let mut logs = vec![];
            for (k, x) in indices.into_iter().zip(&rc.members) {
                let fresh = first && seen.insert(k);
                assert_eq!(
                    x.replay,
                    if fresh {
                        NativeBudgetReplayV1::New
                    } else {
                        NativeBudgetReplayV1::Done
                    }
                );
                let y = &x.target;
                assert_eq!(y.operation, id(ix(g, k), 1));
                logs.push(json!([
                    k,
                    hex::encode(x.effect),
                    format!("{:?}", x.replay),
                    y.payload_bytes,
                    y.reserved_bytes,
                    y.initial_copy_bytes_committed,
                    y.repair_bytes_committed
                ]));
            }
            rows.push(json!([
                r,
                hex::encode(rc.target.version),
                hex::encode(rc.effect),
                format!("{:?}", rc.replay),
                hex::encode(rc.target.anchor.encode()),
                logs
            ]));
        }
        Ok(json!(rows))
    }

    fn create_plan(&self, c: &mut Catalog, stage: &CellStoreV1, g: u64) -> R<Plan> {
        let (start, end) = window(g);
        let req = CellRetainedShardPlanRequestV1 {
            operation: id(g as usize, 6),
            expected_catalog: c.anchor(self.dl)?,
            current_height: start,
            required_until_height: end,
            providers: std::array::from_fn(|s| conf(g, s)),
            maximum_repairs_per_slot: 2,
            funding_operations: (0..13)
                .map(|k| std::array::from_fn(|s| id(ix(g, 6 * k + s), 2)))
                .collect(),
        };

        let file = Plan::create(
            &std::env::current_dir()?.join(format!("plan-{g}.crp1")),
            c,
            stage,
            req,
            self.dl,
        )?;
        fs::write(format!("plan-{g}.pin"), file.commitment())?;
        Ok(file)
    }
    fn requests(&mut self, g: u64, file: &Plan) -> R<Vec<NativeCellShardRetentionRequestV1>> {
        let mut all = vec![];
        for (j, chunk) in file.plan().chunks().iter().enumerate() {
            for (s, c) in chunk.slots().iter().enumerate() {
                let k = 6 * j + s;
                assert_eq!(c.codeword().id(), decode(&self.f.owner["codes"][j][0])?);
                assert_eq!(
                    c.manifest().size(),
                    self.f.owner["codes"][j][2].as_u64().unwrap()
                );
                let (policy, claim) = self.claim(
                    g,
                    k,
                    c.retention_contract().commitment(c.owner().provider_store),
                )?;
                all.push(NativeCellShardRetentionRequestV1 {
                    policy,
                    claim,
                    contract: c.clone(),
                });
            }
        }
        assert_eq!(all.len(), 78);
        Ok(all)
    }
    fn apply(
        &mut self,
        node: &mut Node,
        b: &mut Journal,
        p: &mut Platform,
        cache: &CellStoreV1,
        prefix: usize,
    ) -> R<Value> {
        let g = p.g;
        let h = height(node, &self.tasks[0])?;
        let slots = self.requests(g, &p.file)?;
        let (w, r) = p.usage();
        let targets = NativeCellRetainedShardPlanTargetsV1 {
            catalog: &p.catalog,
            plan_file: &p.file,
            providers: &mut p.providers,
            cache,
        };
        let mut limit = NativeCellRetainedShardVerificationBudgetV1::new(self.dl, 13, w, r);
        let ack = node.retain_native_cell_shard_plan(
            b,
            targets,
            NativeCellRetainedShardPlanRequestV1 { slots },
            &mut limit,
        )?;
        assert_eq!(ack.plan, p.file.commitment());
        assert_eq!(ack.catalog, p.file.plan().catalog_anchor());
        assert_eq!(ack.observed_at.height, h);
        assert_eq!(ack.observed_at.block, node.active()?.0);
        assert_eq!(ack.retained, dig(&self.f.owner["windows"][g.to_string()])?);
        let mut rows = vec![];
        for (k, slot) in ack.slots.iter().enumerate() {
            let c = &p.file.plan().chunks()[k / 6].slots()[k % 6];
            assert_eq!(slot.operation, c.operation());
            assert_eq!(slot.provider_store, c.owner().provider_store);
            assert_eq!(slot.shard, decode(&self.f.owner["codes"][k / 6][1][k % 6])?);
            assert_eq!(
                slot.native.replay,
                if k < prefix {
                    NativeBudgetReplayV1::Done
                } else {
                    NativeBudgetReplayV1::New
                }
            );
            let t = &slot.native.target;
            assert!(t.acknowledged && !t.retired);
            assert_eq!(hex::encode(slot.native.effect), self.subjects[ix(g, k)]);
            rows.push(json!([
                k,
                hex::encode(slot.operation),
                hex::encode(slot.native.effect),
                format!("{:?}", slot.native.replay),
                t.payload_bytes,
                t.reserved_bytes,
                t.physical_arena_bytes,
                t.initial_copy_bytes_committed,
                t.repair_bytes_committed
            ]));
        }
        let units = |x: CellRs46RepairUsageV1| {
            json!([
                x.attempts_committed,
                x.input_bytes_committed,
                x.reconstruction_bytes_committed,
                x.cache_bytes_committed
            ])
        };
        Ok(
            json!({"generation":g,"height":h,"tip":hex::encode(ack.observed_at.block),
                  "plan":hex::encode(ack.plan),"catalog":hex::encode(ack.catalog.encode()),
                  "retained":hex::encode(ack.retained),"admission":units(ack.verification_usage),
                  "codec":units(ack.codec_usage),"rows":rows}),
        )
    }
    fn prepare(
        &mut self,
        node: &mut Node,
        b: &mut Journal,
        g: u64,
        source: &CellStoreV1,
        partial: bool,
    ) -> R<Value> {
        let mut c = catalog(g, true)?;
        assert_eq!(height(node, &self.tasks[0])?, window(g).0);
        let roots = self.roots(node, b, &mut c, source, g, true)?;
        let stage = store(&format!("scratch/build-{g}.sqlite"))?;
        let file = self.create_plan(&mut c, &stage, g)?;
        let mut p = Platform {
            g,
            catalog: c,
            providers: providers(g, true)?,
            file,
        };
        let usage = stage.cache_usage()?;
        let mut v = json!({"roots":roots,"inventory":inventory(&p.catalog,g,window(g).0,self.dl)?,
                         "plan":hex::encode(p.file.commitment()),"size":fs::metadata(format!("plan-{g}.crp1"))?.len(),
                         "stage":[usage.logical_bytes,usage.chunk_rows,usage.manifest_rows]});
        if partial {
            let mut rows = vec![];
            for (k, req) in self.requests(g, &p.file)?.into_iter().take(36).enumerate() {
                let a = node.retain_native_cell_shard(
                    b,
                    &mut p.providers[k % 6],
                    &stage,
                    req,
                    self.dl,
                )?;
                let t = &a.native.target;
                assert_eq!(a.native.replay, NativeBudgetReplayV1::New);
                rows.push(json!([
                    k,
                    hex::encode(t.operation),
                    hex::encode(a.native.effect),
                    "New",
                    t.payload_bytes,
                    t.reserved_bytes,
                    t.physical_arena_bytes,
                    t.initial_copy_bytes_committed,
                    t.repair_bytes_committed
                ]));
            }
            v["prefix"] = json!(rows);
        } else {
            v["ack"] = self.apply(node, b, &mut p, &stage, 0)?;
        }
        Ok(v)
    }
    fn replay(
        &mut self,
        node: &mut Node,
        b: &mut Journal,
        p: &mut Platform,
        restage: bool,
    ) -> R<Value> {
        let g = p.g;
        let h = height(node, &self.tasks[0])?;
        let cache = store(&format!("scratch/replay-{g}.sqlite"))?;
        assert_eq!(cache.cache_usage()?.chunk_rows, 0);
        let roots = self.roots(node, b, &mut p.catalog, &cache, g, false)?;
        if restage {
            p.file
                .plan()
                .stage_from_catalog(&mut p.catalog, &cache, h, self.dl)?;
        }
        let ack = self.apply(node, b, p, &cache, if restage { 36 } else { 78 })?;
        let u = cache.cache_usage()?;
        if !restage {
            assert_eq!(u.chunk_rows, 0);
        }
        Ok(
            json!({"roots":roots,"inventory":inventory(&p.catalog,g,h,self.dl)?,
                  "ack":ack,"stage":[u.logical_bytes,u.chunk_rows,u.manifest_rows]}),
        )
    }
    fn serve(&self, node: &mut Node, p: &mut Platform, h: u64, keep: bool) -> R<Value> {
        let g = p.g;
        let (start, end) = window(g);
        let tip = node.active()?.0;
        assert!((start..end).contains(&h));
        assert_eq!(height(node, &self.tasks[0])?, h);
        let owner = &self.f.owner;
        let mut versions = self.f.versions.clone();
        let models = versions
            .each_ref()
            .map(|x| context(x.version().model().closure(), true));
        let envs = versions
            .each_ref()
            .map(|x| context(x.version().environment(), false));
        let keys = ["parent", "child"];
        let contexts: [CellVersionLoaderContextV1<'_>; 2] =
            std::array::from_fn(|i| CellVersionLoaderContextV1 {
                commitment: dig(&owner[keys[i]]["version"]).unwrap(),
                model: &models[i],
                environment: &envs[i],
            });
        let dir = format!("scratch/request-{g}-{h}");
        fs::create_dir(&dir)?;
        let name = format!("{dir}/content.sqlite");
        let dst = store(&name)?;
        assert_eq!(dst.cache_usage()?.chunk_rows, 0);
        for m in &self.f.files {
            dst.put_manifest(m.id(), &m.encode())?;
        }
        let (w, r) = p.usage();
        let mut budget = CellRs46RepairBudgetV1::new_with_cache(self.dl, 13, w, r, 2 * (r - w));
        let mut raw = 0;
        let roster = p.catalog.service_set(h, end, self.dl)?;
        assert_eq!(roster.commitment(), p.file.plan().retained_commitment());
        assert_eq!(p.catalog.anchor(self.dl)?, p.file.plan().catalog_anchor());
        for (j, chunk) in p.file.plan().chunks().iter().enumerate() {
            let b = chunk.binding();
            let mut strands = vec![];
            for (s, source) in p.providers.iter_mut().enumerate() {
                let op = chunk.slots()[s].operation();
                let item = source.read(b, op, self.dl, &mut || Ok(()))?;
                assert_eq!(item.operation(), op);
                assert_eq!(item.provider_store(), source.store_id());
                assert_eq!(item.shard().id(), decode(&owner["codes"][j][1][s])?);
                strands.push(item.shard().encode());
            }
            let c = &chunk.slots()[0];
            let inputs: Vec<_> = strands
                .iter()
                .enumerate()
                .map(|(s, x)| CellRs46ShardInputV1 {
                    index: s as u8,
                    wire: x,
                })
                .collect();
            let k = usize::from(
                !versions[0]
                    .version()
                    .manifests()
                    .iter()
                    .any(|m| m.id() == chunk.manifest()),
            );
            let pin = versions[k].pin_for_owner(&contexts[k], dig(&owner[keys[k]]["tcv2"])?)?;
            let target = CellRs46CacheTargetV1 {
                store: &dst,
                content: &pin,
            };
            let observed = c.codeword().repair_chunk_to_cache(
                b,
                decode(&owner["codes"][j][0])?,
                &inputs,
                target,
                &mut budget,
            )?;
            assert!(observed.cache_readback_observed() && observed.rejected_slots().is_empty());
            assert_eq!(observed.verified_slots(), &[0, 1, 2, 3, 4, 5]);
            assert!(observed.repaired_shards().is_empty());
            raw += observed.source().len();
        }
        drop(dst);
        let dst = CellStoreV1::open_read_only(Path::new(&name))?;
        let cache = dst.cache_usage()?;
        let mut order = [0usize, 1];
        order.sort_by_key(|&i| contexts[i].commitment);
        let views = order.map(|i| CellVersionLoaderContextV1 {
            commitment: contexts[i].commitment,
            model: &models[i],
            environment: &envs[i],
        });
        let current = CellRetainedSetOwnerV1 {
            commitment: dig(&owner["windows"][g.to_string()])?,
            epoch: 4,
            current_height: h,
            required_until_height: end,
            versions: &views,
        };
        versions.sort_by_key(CellVersionContentV2::commitment);
        let graph = CellVersionContentClosureV3::new(
            vec![owner["proof"]["child_slot"].as_u64().unwrap() as u16],
            versions.into(),
        )?;
        let roots = [dig(&owner["proof"]["root"])?];
        let lineage = CellContentLineagePinV3 {
            commitment: dig(&owner["proof"]["commitment"])?,
            roots: &roots,
        };
        let mut session = CellContentReadSessionV2::new(
            CellReleaseLimitsV1 {
                deadline: self.dl,
                max_payload_bytes: 131312,
                max_chunks: 14,
            },
            2,
        )?;
        let receipt =
            roster.verify_content_lineage_cached(&graph, &dst, &current, &lineage, &mut session)?;
        let u = receipt.usage();
        let readback = json!([
            receipt.epoch(),
            receipt.current_height(),
            hex::encode(receipt.retained_commitment()),
            hex::encode(receipt.content().commitment()),
            u.attempted_scans,
            u.reserved_chunks,
            u.reserved_payload_bytes
        ]);
        drop(dst);
        if !keep {
            fs::remove_dir_all(dir)?;
        }
        assert_eq!(tip, node.active()?.0);
        let u = budget.usage();
        Ok(json!([
            g,
            h,
            hex::encode(tip),
            78,
            raw,
            u.attempts_committed,
            u.input_bytes_committed,
            u.reconstruction_bytes_committed,
            u.cache_bytes_committed,
            cache.chunk_rows,
            cache.manifest_rows,
            cache.logical_bytes,
            readback
        ]))
    }

    fn advance(&mut self, node: &mut Node, h: u64) -> R<Value> {
        let mut txs = vec![];
        let nonce = node.next_nonce(public(0))?;
        let target = if h <= 15 {
            87
        } else if (80..=94).contains(&h) {
            174
        } else {
            self.tasks.len()
        };
        for i in self.tasks.len()..target.min(self.tasks.len() + 6) {
            let k = i % 87;
            let s = provider(k);
            let expiry = (if i < 87 { 125 } else { 140 }) + if k < 78 { s as u64 } else { 6 };
            let amt = self.f.terms[k].0;
            let (task, tx) = prepare(node, public(who(s)), amt, expiry, nonce + txs.len() as u64);
            assert_eq!(239, tx.len());
            txs.push(tx);
            self.tasks.push(json!(hex::encode(task)));
        }
        if h == 16 {
            for s in 2..6 {
                let mut payload = public(who(s)).to_vec();
                payload.extend(4096u64.to_le_bytes());
                let tx = signed(node.settings(), 0, nonce + txs.len() as u64, 1, payload);
                assert_eq!(199, tx.len());
                txs.push(tx);
            }
        }
        if (101..=130).contains(&h) {
            let limit = if h <= 115 { 87 } else { 174 };
            let mut offsets = [0u64; 6];
            for i in self.payments.len()..limit.min(self.payments.len() + 6) {
                let s = provider(i % 87);
                let mut body = decode(&self.tasks[i])?.to_vec();
                body.extend(decode(&self.subjects[i])?);
                let proof = signed(
                    node.settings(),
                    who(s),
                    node.next_nonce(public(who(s)))? + offsets[s],
                    4,
                    body.clone(),
                );
                offsets[s] += 1;
                let accept = signed(node.settings(), 0, nonce + txs.len() as u64 / 2, 5, body);
                assert_eq!((proof.len(), accept.len()), (223, 223));
                self.payments.push(json!([
                    i,
                    h,
                    hex::encode(hash(b"tx-id", &[&proof])),
                    hex::encode(hash(b"tx-id", &[&accept]))
                ]));
                txs.extend([proof, accept]);
            }
        }
        let size = txs.len();
        mine(node, txs, h)?;
        assert_eq!(height(node, &self.tasks[0])?, h);
        Ok(json!([
            h,
            size,
            balances(node)?,
            hex::encode(node.active()?.0)
        ]))
    }
}
struct Platform {
    g: u64,
    catalog: Catalog,
    providers: [Provider; 6],
    file: Plan,
}
impl Platform {
    fn open(g: u64, dl: Instant) -> R<Self> {
        Ok(Self {
            g,
            catalog: catalog(g, false)?,
            providers: providers(g, false)?,
            file: plan(g, dl)?,
        })
    }
    fn usage(&self) -> (u64, u64) {
        let mut w = 0;
        let mut raw = 0;
        for chunk in self.file.plan().chunks() {
            raw += u64::from(chunk.binding().source_bytes());
            for piece in chunk.slots() {
                w += piece.manifest().size();
            }
        }
        (w, w + raw)
    }
}

impl Session {
    fn retire(&mut self, node: &mut Node, b: &mut Journal, g: u64, repeat: bool) -> R<Value> {
        let h = height(node, &self.tasks[0])?;
        let mut p = Platform::open(g, self.dl)?;
        assert!(h == window(g).1 || repeat);
        let before = inventory(&p.catalog, g, h, self.dl)?;
        let mut shards = vec![];
        let mut files = vec![];
        for (j, chunk) in p.file.plan().chunks().iter().enumerate() {
            for (s, c) in chunk.slots().iter().enumerate() {
                let i = ix(g, j * 6 + s);
                let ack = node.retire_native_cell_shard(
                    b,
                    &mut p.providers[s],
                    chunk.binding(),
                    c.operation(),
                    self.dl,
                )?;
                assert!(ack.retired);
                assert_eq!(ack.funding_operation, id(i, 2));
                shards.push(json!([
                    i,
                    ack.reserved_bytes,
                    ack.initial_copy_bytes_committed,
                    ack.repair_bytes_committed
                ]));
            }
        }
        let mut versions = vec![];
        for r in 0..2 {
            let v = self.f.root(g, r);
            let ack = node.retire_native_cell_version(b, &mut p.catalog, v.operation, self.dl)?;
            assert_eq!(ack.version, v.version.commitment());
            assert_eq!(ack.observed_at.height, h);
            versions.push(json!([
                ix(g, 85 + r),
                hex::encode(ack.version),
                hex::encode(ack.contract_commitment)
            ]));
        }
        let after = inventory(&p.catalog, g, h, self.dl)?;
        for (j, m) in self.f.files.iter().enumerate() {
            let i = ix(g, 78 + j);
            let r = usize::from(
                !self.f.versions[0]
                    .version()
                    .manifests()
                    .iter()
                    .any(|f| f.id() == m.id()),
            );
            let ack = node.retire_native_cell_version_member(
                b,
                &mut p.catalog,
                id(ix(g, 85 + r), 1),
                id(i, 1),
                None,
                self.dl,
            )?;
            assert!(ack.retired);
            assert_eq!(ack.funding_operation, id(i, 2));
            files.push(json!([
                i,
                r,
                ack.reserved_bytes,
                ack.initial_copy_bytes_committed,
                ack.repair_bytes_committed
            ]));
        }
        if !repeat {
            for k in 0..87 {
                let status = b.record_resources(
                    id(ix(g, k), 2),
                    NativeResourceOutcomeV1::Positive,
                    Some(self.f.terms_for(g, k)),
                )?;
                assert_eq!(status, NativeBudgetReplayV1::New);
            }
        }
        Ok(
            json!({"before":before,"shards":shards,"versions":versions,"after":after,"members":files,
            "final":inventory(&p.catalog,g,h,self.dl)?}),
        )
    }
    fn step(&mut self, node: &mut Node, b: &mut Journal, h: u64) -> R<Value> {
        let from = self.payments.len();
        let rec = self.advance(node, h)?;
        for i in from..self.payments.len() {
            let op = decode(&self.payments[i][3])?;
            assert_eq!(
                b.record_native_payment(node, id(i, 2), op)?,
                NativeBudgetReplayV1::New
            );
        }
        Ok(rec)
    }
    fn close(&self, node: &mut Node, b: &mut Journal, repeat: bool) -> R<Value> {
        assert_eq!(self.payments.len(), 174);
        let mut report = vec![];
        for (i, tx) in self.payments.iter().enumerate() {
            let result = b.reobserve_native_payment(node, id(i, 2))?.observed;
            assert_eq!(result.subject, decode(&self.subjects[i])?);
            assert_eq!(result.operation, decode(&tx[3])?);
            assert_eq!(result.source, funding_id(&self.tasks[i])?);
            assert_eq!(
                b.record_native_payment(node, id(i, 2), result.operation)?,
                NativeBudgetReplayV1::Done
            );
            assert_eq!(
                b.close_expired(node, id(i, 3))?,
                if repeat {
                    NativeBudgetReplayV1::Done
                } else {
                    NativeBudgetReplayV1::New
                }
            );
            report.push(json!([
                i,
                hex::encode(result.operation),
                result.anchor.height,
                hex::encode(result.anchor.block),
                result.gross_escrow_debit,
                result.beneficiary_credit
            ]));
        }
        Ok(json!(report))
    }
    fn point(&self, node: &mut Node, j: &Journal) -> R<Value> {
        let mut count = 0;
        let mut amount = 0;
        let tip = node.active()?.0;
        let h = if self.tasks.is_empty() {
            0
        } else {
            height(node, &self.tasks[0])?
        };
        for (i, t) in self.tasks.iter().enumerate() {
            let k = i % 87;
            let s = provider(k);
            let obs = node.observe_funding(funding_id(t)?)?;
            assert_eq!(obs.anchor.height, h);
            assert_eq!(obs.anchor.block, tip);
            if let Some(row) = obs.row {
                count += 1;
                amount += row["remaining"].as_u64().ok_or("amount")?;
                assert_eq!(row["provider"], hex::encode(public(who(s))));
                assert_eq!(
                    row["deadline"],
                    (if i < 87 { 125 } else { 140 }) + if k < 78 { s } else { 6 }
                );
            }
        }
        let r = j.report()?;
        let mut totals = [0u64; 7];
        for v in r["budgets"].as_array().unwrap() {
            for (i, k) in [
                "committed_units",
                "historically_observed_beneficiary_credit",
                "historically_observed_native_gross_debit",
                "pending_effects",
            ]
            .iter()
            .enumerate()
            {
                totals[i] += v[k].as_u64().unwrap();
            }
            totals[4] += v["resource_charge"][0].as_u64().unwrap();
            totals[5] += v["resource_charge"][1].as_u64().unwrap();
            totals[6] += u64::from(v["closed"].as_bool().unwrap());
        }
        Ok(json!([
            h,
            hex::encode(tip),
            balances(node)?,
            count,
            amount,
            r["sequence"],
            r["claim_count"],
            totals
        ]))
    }
}

fn main() -> R<()> {
    let a = std::env::args().nth(1).unwrap();
    let mut node = chain("six")?;
    let mut j = open_budget(&node)?;
    let mut s = Session::new()?;
    assert_eq!(
        Path::new("seeds").exists(),
        matches!(a.as_str(), "fund" | "store")
    );
    let mut out = json!({"start":s.point(&mut node,&j)?});
    let mut blocks = vec![];
    let mut reads = vec![];
    let mut checks = vec![];
    match a.as_str() {
        "fund" => {
            for h in 1..=20 {
                blocks.push(s.advance(&mut node, h)?);
            }
            out["chain"] = json!({"network":hex::encode(node.settings().network()),"parameters":hex::encode(node.settings().parameters()),
                "genesis":hex::encode(node.settings().genesis()),"sponsor":hex::encode(public(0)),
                "parties":(0..6).map(|s|hex::encode(public(who(s)))).collect::<Vec<_>>()});
            out["tasks"] = json!(s.tasks);
        }
        "store" => {
            let src = store("scratch/seed.sqlite")?;
            s.f.seed(&src)?;
            out["original"] = s.prepare(&mut node, &mut j, 7, &src, false)?;
        }
        "pilot" | "old" => {
            let mut p = Platform::open(7, s.dl)?;
            checks.push(s.replay(&mut node, &mut j, &mut p, false)?);
            for h in 20..if a == "pilot" { 21 } else { 98 } {
                reads.push(s.serve(&mut node, &mut p, h, false)?);
                if a != "pilot" {
                    blocks.push(s.step(&mut node, &mut j, h + 1)?);
                }
            }
            out["tasks"] = json!(s.tasks);
        }
        "handoff" => {
            let mut p = Platform::open(7, s.dl)?;
            reads.push(s.serve(&mut node, &mut p, 98, true)?);
            drop(p);
            let src =
                CellStoreV1::open_read_only(Path::new("scratch/request-7-98/content.sqlite"))?;
            out["next"] = s.prepare(&mut node, &mut j, 8, &src, true)?;
            out["ledger"] = j.report()?;
        }
        "resume" => {
            let mut p = Platform::open(8, s.dl)?;
            checks.push(s.replay(&mut node, &mut j, &mut p, true)?);
            reads.push(s.serve(&mut node, &mut p, 98, false)?);
            blocks.push(s.step(&mut node, &mut j, 99)?);
            out["ledger"] = j.report()?;
        }
        "both" => {
            for g in [7, 8] {
                let mut p = Platform::open(g, s.dl)?;
                checks.push(s.replay(&mut node, &mut j, &mut p, false)?);
                reads.push(s.serve(&mut node, &mut p, 99, false)?);
            }
            blocks.push(s.step(&mut node, &mut j, 100)?);
        }
        "switch" | "active" => {
            let mut p = Platform::open(8, s.dl)?;
            checks.push(s.replay(&mut node, &mut j, &mut p, false)?);
            if a == "switch" {
                out["original_retired"] = s.retire(&mut node, &mut j, 7, false)?;
            }
            let (start, end) = if a == "switch" {
                (100, 105)
            } else {
                (105, 110)
            };
            for h in start..end {
                reads.push(s.serve(&mut node, &mut p, h, false)?);
                blocks.push(s.step(&mut node, &mut j, h + 1)?);
            }
        }
        "retire" => {
            out["replacement_retired"] = s.retire(&mut node, &mut j, 8, false)?;
            for h in 111..=115 {
                blocks.push(s.step(&mut node, &mut j, h)?);
            }
        }
        "pay" => {
            for h in 116..=130 {
                blocks.push(s.step(&mut node, &mut j, h)?);
            }
            out["transactions"] = json!(s.payments);
        }
        "final" | "reopen" => {
            let repeat = a == "reopen";
            if !repeat {
                for h in 131..=150 {
                    blocks.push(s.step(&mut node, &mut j, h)?);
                }
            }
            if repeat {
                out["original_retired"] = s.retire(&mut node, &mut j, 7, true)?;
                out["replacement_retired"] = s.retire(&mut node, &mut j, 8, true)?;
            }
            out["observations"] = s.close(&mut node, &mut j, repeat)?;
            out["ledger"] = j.report()?;
        }
        _ => return Err("stage".into()),
    }
    out["end"] = s.point(&mut node, &j)?;
    out["blocks"] = json!(blocks);
    out["reads"] = json!(reads);
    out["checks"] = json!(checks);
    s.save()?;
    println!("{out}");
    Ok(())
}
