//! Native development Task and M12 resource reservations for individual RS slots.
use serde_json::{json, Value};
use std::{
    fs,
    path::Path,
    time::{Duration, Instant},
};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_data_availability::cell::*;
use trnm_mvcc_fee::continuity_v1;
use trnm_pon_node::{development_public, NativeCellShardRetentionRequestV1, Node, Settings};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
use trnm_service_settlement::native_budget::*;
type R<T> = Result<T, Box<dyn std::error::Error>>;
const FLAT: u64 = 1000;
const HEIGHT: u64 = 20;
const SPAN: u64 = 80;
const PAGE: u64 = 4096;

fn public(i: u64) -> Hash {
    development_public(i).unwrap()
}
include!("development_fixture.rs");

fn chain(policy: &str) -> R<Node> {
    let namespace = match policy {
        "arena" => "shard-arena-dev-v1",
        "balanced" => "shard-balanced-dev-v1",
        "payload" => "shard-payload-dev-v1",
        _ => return Err("mode".into()),
    };
    let settings = Settings::development_with_profiles(
        Some(1),
        "native-public-evaluation-dev-v1",
        continuity_v1::PROFILE,
    )?
    .with_permanent_account_growth_v2(namespace)?;
    Ok(Node::open_with_permanent_account_growth_v2_and_workers(
        Path::new("node"),
        settings,
        1,
    )?)
}
fn money(node: &Node) -> R<u64> {
    Ok(node
        .growth_account(node.active()?.0, public(0))?
        .ok_or("sponsor")?
        .balance)
}
fn mine(node: &mut Node, transactions: Vec<Vec<u8>>, height: u64) -> R<()> {
    let parent = node.active()?.0;
    let block = node.make_growth_consensus_maintenance(
        parent,
        transactions,
        public(3),
        1 + 10 * height,
        4096,
    )?;
    let tip = node.admit_growth(&block, 100000)?;
    node.activate(tip)?;
    Ok(())
}
fn decode(v: &Value) -> R<Hash> {
    let mut result = [0; 32];
    hex::decode_to_slice(v.as_str().ok_or("hash")?, &mut result)?;
    Ok(result)
}
fn face(policy: &str, w: u64) -> u64 {
    if policy != "balanced" {
        return FLAT;
    }
    if w > PAGE {
        1231
    } else {
        615
    }
}
fn funding(node: &mut Node, n: usize, policy: &str) -> R<Value> {
    let mut tasks = Vec::new();
    let jobs: Vec<Value> = serde_json::from_slice(&fs::read("pins.json")?)?;
    let mut blocks = Vec::new();
    assert_eq!(node.next_nonce(public(0))?, 1);
    for h in 1..=HEIGHT {
        let old_balance = money(node)?;
        let mut batch = Vec::new();
        let mut tx_bytes = 0;
        let start = node.next_nonce(public(0))?;
        for ix in tasks.len()..n.min(tasks.len() + 4) {
            let s = (ix % 6) as u64;
            let amount = face(policy, jobs[ix / 6]["wire"].as_u64().unwrap());
            let (task, tx) = prepare(
                node,
                public(s + 1),
                amount,
                120 + s,
                start + batch.len() as u64,
            );
            tx_bytes += tx.len();
            tasks.push(json!(hex::encode(task)));
            batch.push(tx);
        }
        let cnt = batch.len();
        mine(node, batch, h)?;
        let tip = node.active()?.0;
        let height = node
            .observe_funding(NativeFundingSourceV1::Task(decode(&tasks[0])?))?
            .anchor
            .height;
        assert_eq!(height, h);
        blocks.push(json!([
            height,
            cnt,
            tx_bytes,
            old_balance,
            money(node)?,
            node.next_nonce(public(0))?,
            hex::encode(tip)
        ]));
    }
    fs::write("tasks.json", serde_json::to_vec(&tasks)?)?;
    Ok(
        json!({"blocks":blocks,"tasks":tasks,"network":hex::encode(node.settings().network()),
              "parameters":hex::encode(node.settings().parameters()),"genesis":hex::encode(node.settings().genesis()),
              "sponsor":hex::encode(public(0)),"parties":(1..=6).map(|i|hex::encode(public(i))).collect::<Vec<_>>()}),
    )
}

fn cfg(s: usize) -> CellRs46ShardProviderConfigV1 {
    let tag = s as u8;
    CellRs46ShardProviderConfigV1 {
        placement: CellRs46ShardPlacementV1 {
            provider_id: [10 + tag; 32],
            responsible_owner: public(s as u64 + 1),
            administrator: [30 + tag; 32],
            failure_domain: [40 + tag; 32],
            domain_evidence: [50 + tag; 32],
            repair_owner: public(s as u64 + 1),
        },
        owner_generation: 7,
        capacity_bytes: 13 * PAGE,
        maximum_obligations: 8,
    }
}
fn material(
    g: &Value,
    job: usize,
    s: usize,
    b: &CellRs46ChunkBindingV1,
    m: &CellManifestV1,
    cache: &CellStoreV1,
    dl: Instant,
) -> R<CellRs46ShardContractV1> {
    let data = fs::read(format!("seeds/{job}"))?;
    let cw = CellRs46CodewordV1::from_verified_chunk(b, &data)?;
    assert_eq!(hex::encode(cw.id()), g["code"]);
    let shards = b.encode_chunk(&data)?;
    let piece = &shards[s];
    assert_eq!(hex::encode(piece.id()), g["ids"][s]);
    let wire = piece.encode();
    let policy = CellRs46PlacementPolicyV1 {
        codeword: cw.id(),
        placements: std::array::from_fn(|i| cfg(i).placement),
    };
    let owner = CellRs46ShardOwnerV1 {
        original_operation: [80 + job as u8; 32],
        provider_store: cfg(s).store_id()?,
        owner_generation: 7,
        funding_operation: [100 + (job * 6 + s) as u8; 32],
        codeword: cw.id(),
        placement: policy.id()?,
        slot: s as u8,
        context: m.context().clone(),
        retain_from_height: HEIGHT,
        retain_until_height: HEIGHT + SPAN,
        maximum_repair_bytes: 2 * wire.len() as u64,
    };
    let c = CellRs46ShardContractV1::from_verified_shard(owner, b, &cw, &policy, &wire)?;
    CellRs46ShardProviderV1::cache_shard(&c, c.operation(), &wire, cache, dl)?;
    Ok(c)
}
fn exercise(node: &mut Node, policy: &str, reopen: bool) -> R<Value> {
    assert_eq!(Path::new("seeds").exists(), !reopen);
    let tasks: Vec<Value> = serde_json::from_slice(&fs::read("tasks.json")?)?;
    let jobs: Vec<Value> = serde_json::from_slice(&fs::read("pins.json")?)?;
    let mut journal = NativeBudgetStoreV1::open(
        Path::new("./events.sqlite"),
        NativeBudgetConfigV1 {
            network: node.settings().network(),
            parameters: node.settings().parameters(),
            genesis: node.settings().genesis(),
            max_records: 256,
        },
    )?;
    let before = journal.report()?;
    let mut ops: Vec<Value> = if reopen {
        serde_json::from_slice(&fs::read("ops.json")?)?
    } else {
        vec![]
    };
    let mut reports = Vec::new();
    let mut providers = Vec::new();
    let (tip, generation) = node.active()?;
    let height = node
        .observe_funding(NativeFundingSourceV1::Task(decode(&tasks[0])?))?
        .anchor
        .height;
    assert_eq!(height, HEIGHT);
    let initial = money(node)?;
    for s in 0..6 {
        let p = format!("./provider-{s}");
        let item = if reopen {
            CellRs46ShardProviderV1::open(Path::new(&p), cfg(s))?
        } else {
            CellRs46ShardProviderV1::create(Path::new(&p), cfg(s))?
        };
        providers.push(item);
    }
    let dl = Instant::now() + Duration::from_secs(75);
    for (j, g) in jobs.iter().enumerate() {
        let id = decode(&g["manifest"])?;
        let m = CellManifestV1::decode(&hex::decode(g["raw"].as_str().unwrap())?)?;
        let b = CellRs46ChunkBindingV1::from_pinned_manifest(
            &m,
            id,
            m.context(),
            g["index"].as_u64().unwrap() as u32,
        )?;
        let staging = if reopen {
            "./empty.sqlite".into()
        } else {
            format!("seeds/stage-{j}.sqlite")
        };
        let cache = CellStoreV1::open(
            Path::new(&staging),
            CellCacheConfigV4 {
                max_database_bytes: 64 << 20,
                max_logical_bytes: 48 << 20,
                max_chunk_rows: 128,
                max_manifest_rows: 32,
            },
        )?;
        assert_eq!(cache.cache_usage()?.chunk_rows, 0);
        for (s, provider) in providers.iter_mut().enumerate() {
            let i = j * 6 + s;
            let c = if reopen {
                provider.descriptor(&b, decode(&ops[i])?, dl)?
            } else {
                let c = material(g, j, s, &b, &m, &cache, dl)?;
                ops.push(json!(hex::encode(c.operation())));
                c
            };
            let task = NativeFundingSourceV1::Task(decode(&tasks[i])?);
            let original = node.observe_funding(task)?;
            assert_eq!(original.anchor.height, HEIGHT);
            let account = original.row.ok_or("missing task")?;
            assert_eq!(
                account["provider"],
                hex::encode(cfg(s).placement.responsible_owner)
            );
            assert_eq!(account["deadline"], 120 + s);
            let w = c.manifest().size();
            let amount = face(policy, w);
            assert_eq!(account["remaining"], amount);
            let requested = if policy != "payload" {
                w.div_ceil(PAGE) * PAGE
            } else {
                w
            };
            let resource = NativeBudgetResourcesV1::Storage {
                retained_bytes: requested,
                retained_byte_blocks: requested * SPAN,
            };
            let budget = [160 + i as u8; 32];
            let req = NativeCellShardRetentionRequestV1 {
                policy: NativeBudgetPolicyV1 {
                    budget,
                    source: task,
                    monetary_cap: amount,
                    deadline: 100,
                    resource_cap: resource.clone(),
                    max_inflight: 1,
                },
                claim: NativeBudgetClaimV1 {
                    claim: c.owner().funding_operation,
                    budget,
                    subject: c.retention_contract().commitment(provider.store_id()),
                    beneficiary: c.placement().placements[s].responsible_owner,
                    monetary_reservation: amount,
                    resource_reservation: resource,
                },
                contract: c.clone(),
            };
            let result = node.retain_native_cell_shard(&mut journal, provider, &cache, req, dl)?;
            let ack = &result.native.target;
            assert!(ack.acknowledged && !ack.retired);
            assert_eq!(ack.operation, c.operation());
            assert_eq!(result.stored.operation(), ack.operation);
            assert_eq!(result.stored.codeword(), decode(&g["code"])?);
            assert_eq!(hex::encode(result.stored.shard().id()), g["ids"][s]);
            assert_eq!(
                result.native.replay,
                if reopen {
                    NativeBudgetReplayV1::Done
                } else {
                    NativeBudgetReplayV1::New
                }
            );
            reports.push(json!([
                j,
                s,
                hex::encode(c.operation()),
                hex::encode(ack.store_id),
                hex::encode(result.stored.shard().id()),
                hex::encode(result.native.effect),
                ack.payload_bytes,
                ack.reserved_bytes,
                ack.physical_arena_bytes,
                ack.initial_copy_bytes_committed,
                ack.repair_bytes_committed,
                requested,
                requested * SPAN,
                account["remaining"],
                format!("{:?}", result.native.replay)
            ]));
        }
        assert_eq!(cache.cache_usage()?.chunk_rows, if reopen { 0 } else { 6 });
    }
    if !reopen {
        fs::write("ops.json", serde_json::to_vec(&ops)?)?;
    }
    let report = journal.report()?;
    if reopen {
        assert_eq!(report, before);
    }
    assert_eq!(money(node)?, initial);
    assert_eq!(node.active()?, (tip, generation));
    Ok(
        json!({"tip":hex::encode(tip),"balance":initial,"height":height,"ledger":report,"rows":reports}),
    )
}
fn main() -> R<()> {
    let a: Vec<String> = std::env::args().collect();
    let policy = &a[1];
    let mut node = chain(policy)?;
    let row = match a[2].as_str() {
        "fund" => funding(&mut node, a[3].parse::<usize>()? * 6, policy)?,
        "store" => exercise(&mut node, policy, false)?,
        "reopen" => exercise(&mut node, policy, true)?,
        _ => return Err("test phase".into()),
    };
    println!("{row}");
    Ok(())
}
