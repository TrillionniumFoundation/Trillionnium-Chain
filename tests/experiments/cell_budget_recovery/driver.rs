// Local development funds and synthetic bytes only. The funding transaction
// and version constructors are appended by build.py from the pinned checkout.
use serde_json::{json, Value};
use std::{
    env, fs,
    path::Path,
    time::{Duration, Instant},
};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_data_availability::cell::*;
use trnm_mvcc_fee::continuity_v1;
use trnm_pon_node::{
    development_public, native_cell_version_repair_subject_v3, NativeCellRetentionRequestV1,
    NativeCellVersionRepairRequestV3, NativeCellVersionRetentionRequestV3, Node, Settings,
};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
use trnm_service_settlement::native_budget::*;

fn backend() -> String {
    env::args().nth(2).unwrap()
}
fn open(path: &Path) -> Node {
    let s = Settings::development_with_profiles(
        Some(1),
        "native-public-evaluation-dev-v1",
        continuity_v1::PROFILE,
    )
    .unwrap();
    match backend().as_str() {
        "authenticated" => Node::open_with_authenticated_state(path, s, 1).unwrap(),
        "growth" => Node::open_with_permanent_account_growth_v2(
            path,
            s.with_permanent_account_growth_v2("native-cell-storage-v2")
                .unwrap(),
        )
        .unwrap(),
        _ => panic!("unknown backend"),
    }
}

fn prepare(root: &Path, node: &mut Node) {
    let dir = root.join("source");
    fs::create_dir(&dir).unwrap();
    let (cache, contract) = version_material(&dir);
    let retention =
        CellVersionRetentionStoreV3::create(&root.join("owner"), version_config()).unwrap();
    let mut ids = Vec::new();
    let req = funded_version(
        &mut |amount| {
            let id = fund(node, amount);
            let NativeFundingSourceV1::Task(h) = id else {
                panic!("expected task")
            };
            ids.push(h);
            id
        },
        &retention,
        contract,
    );
    assert_eq!(ids.len(), 4);
    let (tip, height) = node.active().unwrap();
    assert_eq!(height, 4);
    fs::write("tasks.json", serde_json::to_vec(&ids).unwrap()).unwrap();
    fs::write("prefix", req.expected_catalog.encode()).unwrap();
    fs::write("plan", req.contract.version.encode()).unwrap();
    fs::write(
        "contract",
        retention.contract_commitment(&req.contract).unwrap(),
    )
    .unwrap();
    for object in &req.contract.objects {
        cache.verify_complete(&object.manifest).unwrap();
    }
    println!(
        "{}",
        json!({"tip":hex::encode(tip),"height":height,"tasks":ids.len(),
              "sizes":req.contract.objects.iter().map(|o|o.manifest.size()).collect::<Vec<_>>(),
              "commitment":hex::encode(req.claim.subject)})
    );
}

// A loader contract reconstructed with only the pinned metadata. No cache,
// provider or model payload is read while forming this request.
fn request(
    owner: &CellVersionRetentionStoreV3,
    minimum: CellVersionCatalogAnchorV3,
) -> NativeCellVersionRetentionRequestV3 {
    let version = CellVersionManifestV1::decode(&fs::read("plan").unwrap()).unwrap();
    let pin = |closure: &CellReleaseClosureV1, role| CellVersionLoaderPinV3 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: vec![role],
        max_payload_bytes: 65536,
        max_chunks: 16,
    };
    let objects = version
        .manifests()
        .iter()
        .cloned()
        .map(|manifest| {
            let index = match manifest.size() {
                200 => 0,
                217 => 1,
                234 => 2,
                _ => panic!("manifest"),
            };
            CellRetentionContractV1 {
                operation: [31 + index; 32],
                funding_operation: [41 + index; 32],
                retain_from_height: 1,
                retain_until_height: 16,
                maximum_repair_bytes: manifest.size() * 3,
                manifest,
                successor: None,
            }
        })
        .collect();
    let contract = CellVersionRetentionContractV3 {
        operation: [71; 32],
        funding_operation: [72; 32],
        responsible_owner: public(1),
        failure_domain: [81; 32],
        replica_index: 0,
        required_replicas: 2,
        retain_from_height: 1,
        retain_until_height: 12,
        repair_deadline_height: 11,
        model: pin(version.model().closure(), CellFileRoleV1::Base),
        environment: pin(version.environment(), CellFileRoleV1::Configuration),
        version,
        objects,
        tensor_model: None,
        snapshot: None,
    };
    let ids: Vec<Hash> = serde_json::from_slice(&fs::read("tasks.json").unwrap()).unwrap();
    assert_eq!(ids.len(), 4);
    let mut next = ids.into_iter();
    let mut req = funded_version(
        &mut |_| NativeFundingSourceV1::Task(next.next().unwrap()),
        owner,
        contract,
    );
    assert!(next.next().is_none());
    req.expected_catalog = minimum;
    assert_eq!(req.claim.subject.as_slice(), fs::read("contract").unwrap());
    req
}

fn state(node: &Node, budgets: &NativeBudgetStoreV1, owner: &CellVersionRetentionStoreV3) -> Value {
    let (tip, h) = node.active().unwrap();
    let inv = owner.inventory(h, deadline()).unwrap();
    let u = inv.usage;
    let report = budgets.report().unwrap();
    assert_eq!(report["authorizes_native_payment"], false);
    assert_eq!(report["production_activation"], false);
    let rows = report["budgets"].as_array().unwrap();
    let mut money = 0;
    let mut pending = 0;
    let mut logical_bytes = 0;
    let mut byte_blocks = 0;
    let mut repair_bytes = 0;
    for b in rows {
        assert_eq!(b["historically_observed_native_gross_debit"], 0);
        assert_eq!(b["historically_observed_beneficiary_credit"], 0);
        let held = b["committed_units"].as_u64().unwrap();
        assert_eq!(
            held + b["unallocated_units"].as_u64().unwrap(),
            b["cap"].as_u64().unwrap()
        );
        money += held;
        pending += b["pending_effects"].as_u64().unwrap();
        let r = &b["resource_charge"];
        match b["lane"].as_str().unwrap() {
            "Storage" => {
                logical_bytes += r[0].as_u64().unwrap();
                byte_blocks += r[1].as_u64().unwrap();
            }
            "Repair" => {
                repair_bytes += r[1].as_u64().unwrap();
            }
            _ => panic!("unexpected lane"),
        }
    }
    json!({"height":h,"tip":hex::encode(tip),"journal":report["journal_root"],"sequence":report["sequence"],
      "budgets":rows.len(),"claims":report["claim_count"],"money":money,"pending":pending,
      "storage":logical_bytes,"byte_blocks":byte_blocks,"repair_limit":repair_bytes,
      "catalog":inv.anchor.generation(),"active":u.active_versions,"incomplete":u.pending_versions,
      "slots":u.occupied_bytes,"copied":u.initial_copy_bytes_committed,"repaired":u.repair_bytes_committed})
}

// This development-only sponsor must first observe an absent target for the
// declared immutable data. A distinct funding task pays the repair reservation.
fn repair_missing(
    node: &mut Node,
    budgets: &mut NativeBudgetStoreV1,
    owner: &mut CellVersionRetentionStoreV3,
    cache: &CellStoreV1,
    req: &NativeCellVersionRetentionRequestV3,
) -> Vec<u64> {
    let mut replaced = Vec::new();
    for (i, object) in req.contract.objects.iter().enumerate() {
        let root = req.contract.operation;
        match owner.reconcile_member(root, object.operation, deadline()) {
            Ok(target) => {
                assert!(target.acknowledged && !target.retired);
                continue;
            }
            Err(CellErrorV1::Invalid("chunk digest")) => {}
            Err(e) => panic!("unexpected target state {e:?}"),
        }
        cache.verify_complete(&object.manifest).unwrap();
        let operation = [101 + i as u8; 32];
        let claim = [111 + i as u8; 32];
        let budget = [121 + i as u8; 32];
        let resources = NativeBudgetResourcesV1::Repair {
            cpu_ns: 1_000_000_000,
            download_bytes: object.manifest.size(),
            upload_bytes: 0,
            attempts: 1,
        };
        let subject = native_cell_version_repair_subject_v3(
            owner,
            &req.contract,
            object.operation,
            operation,
            claim,
        )
        .unwrap();
        let task = fund(node, 200);
        let plan = NativeCellVersionRepairRequestV3 {
            policy: NativeBudgetPolicyV1 {
                budget,
                source: task,
                monetary_cap: 200,
                deadline: 40,
                resource_cap: resources.clone(),
                max_inflight: 1,
            },
            claim: NativeBudgetClaimV1 {
                claim,
                budget,
                subject,
                beneficiary: public(1),
                monetary_reservation: 200,
                resource_reservation: resources,
            },
            version_operation: root,
            object_operation: object.operation,
            repair_operation: operation,
        };
        let first = node
            .repair_native_cell_version_member(budgets, owner, cache, plan.clone(), deadline())
            .unwrap();
        assert!(first.target.acknowledged && !first.target.retired);
        assert_eq!(first.replay, NativeBudgetReplayV1::New);
        let post = state(node, budgets, owner);
        let second = node
            .repair_native_cell_version_member(budgets, owner, cache, plan, deadline())
            .unwrap();
        assert_eq!(second.replay, NativeBudgetReplayV1::Done);
        assert_eq!(first.target_receipt, second.target_receipt);
        assert_eq!(post, state(node, budgets, owner));
        replaced.push(object.manifest.size());
    }
    assert!(!replaced.is_empty());
    replaced
}

fn read_complete(
    owner: &mut CellVersionRetentionStoreV3,
    req: &NativeCellVersionRetentionRequestV3,
) {
    let c = &req.contract;
    let dir = tempfile::tempdir().unwrap();
    let dest = CellStoreV1::open(&dir.path().join("verified.sqlite"), cache_config()).unwrap();
    let read = owner
        .populate_cache(c.operation, &dest, deadline())
        .unwrap();
    assert!(read.acknowledged && !read.retired);
    let m = c.model.loader_context();
    let e = c.environment.loader_context();
    let pins = CellVersionLoaderContextV1 {
        commitment: c.version.commitment(),
        model: &m,
        environment: &e,
    };
    let result = c
        .version
        .verify_cached(
            &dest,
            &pins,
            CellReleaseLimitsV1 {
                max_payload_bytes: 651,
                max_chunks: 3,
                deadline: deadline(),
            },
        )
        .unwrap();
    assert_eq!(
        (result.payload_bytes, result.manifests, result.chunks),
        (651, 3, 3)
    );
    for manifest in c.version.manifests() {
        let byte = match manifest.size() {
            200 => 17,
            217 => 18,
            234 => 19,
            _ => panic!("size"),
        };
        assert_eq!(
            dest.chunk(manifest.payload_sha256()).unwrap().unwrap(),
            vec![byte; manifest.size() as usize]
        );
    }
}

fn main() {
    let command = env::args().nth(1).unwrap();
    let root = env::current_dir().unwrap();
    let mut node = open(&root.join("node"));
    if command == "prepare" {
        return prepare(&root, &mut node);
    }
    let minimum = CellVersionCatalogAnchorV3::decode(&fs::read("prefix").unwrap()).unwrap();
    let mut owner =
        CellVersionRetentionStoreV3::open(&root.join("owner"), version_config(), minimum).unwrap();
    let req = request(&owner, minimum);
    let mut budgets =
        NativeBudgetStoreV1::open(&root.join("journal.sqlite"), config(&node)).unwrap();
    let before = state(&node, &budgets, &owner);
    let src = root.join("source/version-cache.sqlite");
    let cache = if src.is_file() {
        CellStoreV1::open_read_only(&src).unwrap()
    } else {
        assert!(!root.join("source").exists());
        CellStoreV1::open(&root.join("empty.sqlite"), cache_config()).unwrap()
    };
    let repairs = if command == "repair" {
        repair_missing(&mut node, &mut budgets, &mut owner, &cache, &req)
    } else {
        assert!(matches!(command.as_str(), "attempt" | "retry" | "offline"));
        vec![]
    };
    let raw =
        node.retain_native_cell_version(&mut budgets, &mut owner, &cache, req.clone(), deadline());
    let after = state(&node, &budgets, &owner);
    let outcome = match raw {
        Ok(r) => {
            assert!(r.target.acknowledged && !r.target.retired);
            assert_eq!(r.effect, req.claim.subject);
            assert_eq!(r.members.len(), 3);
            assert!(r
                .members
                .iter()
                .all(|m| m.target.acknowledged && !m.target.retired));
            read_complete(&mut owner, &req);
            assert_eq!(state(&node, &budgets, &owner), after);
            json!({"replay":format!("{:?}",r.replay),"receipt":hex::encode(r.target_receipt),"read":651})
        }
        Err(err) => {
            assert_eq!(command, "retry");
            assert!(owner
                .verify_version(req.contract.operation, deadline())
                .is_err());
            json!({"error":err.to_string(),"read":0})
        }
    };
    println!(
        "{}",
        json!({"before":before,"after":after,"outcome":outcome,
        "repairs":repairs,"source":src.is_file()})
    );
}
