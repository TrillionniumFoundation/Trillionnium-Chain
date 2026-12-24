//! Independent native processes exchange actual PNP2 bytes in an explicitly
//! selected development namespace. Historical CLI/packet namespaces stay distinct.
use serde_json::{json, Value};
use std::{
    collections::BTreeMap,
    io::Write,
    path::{Path, PathBuf},
    process::{Command, Output, Stdio},
};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_mvcc_fee::{continuity_v1, pon_executor::Config};
use trnm_pon_node::{development_public, GrowthPacket, Node, Settings};
use trnm_protocol::pon_wire::{hash, Envelope};

const NAMESPACE: &str = "native-growth-cli-v2";
const EVALUATION_COMMANDS: [(&str, &str, &str); 2] = [
    (
        "growth-evaluation-observe",
        "--ancestry-blocks",
        "native-evaluation-confirmed-observation-v1",
    ),
    (
        "growth-evaluation-round-observe",
        "--round-blocks",
        "native-evaluation-confirmed-round-observation-v2",
    ),
];
fn command(name: &str, store: &Path) -> Command {
    let mut cmd = Command::new(env!("CARGO_BIN_EXE_trnm-pon-node"));
    cmd.arg(name)
        .args([
            "--development",
            "--genesis-time",
            "1",
            "--growth-namespace",
            NAMESPACE,
        ])
        .arg("--store")
        .arg(store);
    cmd
}
fn accepted(output: Output) -> Value {
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    serde_json::from_slice(&output.stdout).unwrap()
}
fn rejected(output: Output, text: &str) {
    assert_eq!(output.status.code(), Some(2));
    assert!(
        String::from_utf8_lossy(&output.stderr).contains(text),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
}
fn packet_status(store: &Path, packet: &[u8]) -> Output {
    let mut child = command("growth-packet-status", store)
        .arg("--packet-stdin")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    child.stdin.take().unwrap().write_all(packet).unwrap();
    child.wait_with_output().unwrap()
}
fn settings() -> Settings {
    Settings::development_with_profiles(
        Some(1),
        "native-public-evaluation-dev-v1",
        continuity_v1::PROFILE,
    )
    .unwrap()
    .with_permanent_account_growth_v2(NAMESPACE)
    .unwrap()
}
fn signed_transaction(nonce: u64, tag: u8, payload: Vec<u8>) -> String {
    let mut envelope = Envelope {
        network: settings().network(),
        sender: development_public(0).unwrap(),
        nonce,
        expiry: 2000,
        fee_limit: 1_000_000,
        tag,
        payload,
        signature: [0; 64],
    };
    let key =
        signing_key_from_hex(&hex::encode(hash(b"DEV-ONLY-KEY", &[&0u64.to_le_bytes()]))).unwrap();
    envelope.signature = hex::decode(sign_hex(&key, &envelope.signing_digest().unwrap()))
        .unwrap()
        .try_into()
        .unwrap();
    hex::encode(envelope.encode().unwrap())
}
fn signed_transfer() -> String {
    let mut payload = development_public(9).unwrap().to_vec();
    payload.extend(10_000u64.to_le_bytes());
    signed_transaction(1, 1, payload)
}

fn signed_candidate() -> (String, String) {
    let cfg =
        Config::installed_with_profiles("native-public-evaluation-dev-v1", continuity_v1::PROFILE)
            .unwrap();
    let owner = development_public(0).unwrap();
    let candidate = hash(
        b"contribution-v3",
        &[
            &owner,
            &cfg.family,
            &[0; 32],
            &[7; 32],
            &[8; 32],
            &0_u64.to_le_bytes(),
        ],
    );
    let mut payload = Vec::new();
    for value in [candidate, cfg.family, [0; 32], [7; 32]] {
        payload.extend(value);
    }
    payload.extend(1024_u64.to_le_bytes());
    payload.extend([8; 32]);
    payload.extend(0_u64.to_le_bytes());
    (hex::encode(candidate), signed_transaction(1, 6, payload))
}

fn source_files(store: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    std::fs::read_dir(store)
        .unwrap()
        .map(|entry| {
            let entry = entry.unwrap();
            assert!(entry.file_type().unwrap().is_file());
            (
                PathBuf::from(entry.file_name()),
                std::fs::read(entry.path()).unwrap(),
            )
        })
        .collect()
}

#[test]
fn growth_evaluation_cli_observes_actual_tag6_current_generation_without_source_writes() {
    let dir = tempfile::tempdir().unwrap();
    let store = dir.path().join("growth");
    let transactions = dir.path().join("candidate.json");
    let packet_path = dir.path().join("candidate.pnp2");
    let (candidate, transaction) = signed_candidate();
    std::fs::write(&transactions, serde_json::to_vec(&[transaction]).unwrap()).unwrap();
    let admitted = accepted(
        command("growth-mine", &store)
            .arg("--transactions")
            .arg(&transactions)
            .args([
                "--timestamp",
                "11",
                "--logical-now",
                "1000",
                "--miner",
                &hex::encode(development_public(3).unwrap()),
            ])
            .arg("--output")
            .arg(&packet_path)
            .output()
            .unwrap(),
    );
    assert_eq!(admitted["result"]["admitted"], true);
    let packet = GrowthPacket::decode(&std::fs::read(&packet_path).unwrap()).unwrap();
    assert_eq!(packet.transactions.len(), 1);
    assert_eq!(Envelope::decode(&packet.transactions[0]).unwrap().tag, 6);
    let current = accepted(
        command("growth-mine", &store)
            .args([
                "--timestamp",
                "21",
                "--logical-now",
                "1000",
                "--miner",
                &hex::encode(development_public(3).unwrap()),
            ])
            .arg("--output")
            .arg(dir.path().join("successor.pnp2"))
            .output()
            .unwrap(),
    );
    assert_eq!(current["result"]["admitted"], true);
    assert_eq!(current["result"]["state"]["height"], 2);
    assert_ne!(
        current["result"]["state"]["generation"],
        admitted["result"]["state"]["generation"]
    );
    let before = source_files(&store);
    for (name, bound, schema) in EVALUATION_COMMANDS {
        let output = accepted(
            command(name, &store)
                .args([
                    "--candidate",
                    &candidate,
                    bound,
                    "8",
                    "--logical-now",
                    "1000",
                ])
                .output()
                .unwrap(),
        );
        assert_eq!(output["profile"], "permanent-account-growth-native-v2");
        let observed = &output["result"];
        assert_eq!(observed["schema"], schema);
        assert_eq!(observed["candidate"], candidate);
        assert_eq!(observed["observed_tip"], current["result"]["block"]);
        assert_eq!(observed["observed_height"], 2);
        assert_eq!(observed["observed_now"], 1000);
        assert_eq!(
            observed["active_generation"],
            current["result"]["state"]["generation"]
        );
        for field in ["network", "parameters", "genesis"] {
            assert_eq!(observed[field], current["result"]["state"][field]);
        }
        assert_eq!(
            observed["candidate_anchor"]["block"],
            admitted["result"]["block"]
        );
        assert_eq!(observed["candidate_anchor"]["height"], 1);
        assert_eq!(
            observed["candidate_anchor"]["transaction_membership_verified"],
            true
        );
        assert_eq!(observed["admitted_phase"], "candidate");
        for field in [
            "finalized",
            "adoption_authority",
            "reward_authority",
            "execution_authority",
            "independent_governance_accepted",
            "objective_model_quality",
            "public_ready",
        ] {
            assert_eq!(observed[field], false, "{name}: {field}");
        }
        if name == "growth-evaluation-round-observe" {
            assert_eq!(observed["global_confirmed_prefix"], false);
            assert_eq!(observed["global_clock_history_checked"], false);
            assert_eq!(observed["ancestry_index_sql_lookups"], 0);
        }
        assert_eq!(source_files(&store), before);
        let repeated = accepted(
            command(name, &store)
                .args(["--candidate", &candidate, "--logical-now", "1000"])
                .output()
                .unwrap(),
        );
        assert_eq!(repeated, output);
        assert_eq!(source_files(&store), before);
    }
}

#[test]
fn growth_evaluation_cli_validates_before_store_io_and_never_recovers_source() {
    let dir = tempfile::tempdir().unwrap();
    let missing = dir.path().join("never-created");
    let existing = dir.path().join("existing");
    accepted(command("growth-status", &existing).output().unwrap());
    // This source must be recovered by its original writer, never by a query.
    std::fs::write(
        existing.join("native.sqlite-journal"),
        b"pending-source-recovery",
    )
    .unwrap();
    let before = source_files(&existing);
    let candidate = hex::encode([1; 32]);
    for (name, bound, _) in EVALUATION_COMMANDS {
        for store in [&missing, &existing] {
            rejected(
                command(name, store).output().unwrap(),
                "missing --candidate",
            );
            rejected(
                command(name, store)
                    .args(["--candidate", "not-a-digest"])
                    .output()
                    .unwrap(),
                "HASH",
            );
            for invalid in ["0", "4097", "18446744073709551615"] {
                rejected(
                    command(name, store)
                        .args(["--candidate", &candidate, bound, invalid])
                        .output()
                        .unwrap(),
                    "EVALUATION_OBSERVATION_LIMIT",
                );
            }
            rejected(
                command(name, store)
                    .args(["--candidate", &candidate, bound, "not-a-number"])
                    .output()
                    .unwrap(),
                &format!("invalid {bound}"),
            );
            for invalid in ["not-a-clock", "18446744073709551616"] {
                rejected(
                    command(name, store)
                        .args(["--candidate", &candidate, "--logical-now", invalid])
                        .output()
                        .unwrap(),
                    "invalid --logical-now",
                );
            }
            for option in [
                "--evaluation-policy",
                "--task-profile",
                "--model-profile",
                "--height",
                if bound == "--ancestry-blocks" {
                    "--round-blocks"
                } else {
                    "--ancestry-blocks"
                },
            ] {
                rejected(
                    command(name, store)
                        .args(["--candidate", &candidate, option, "1"])
                        .output()
                        .unwrap(),
                    "GROWTH_OPTION",
                );
            }
            assert!(!missing.exists());
            assert_eq!(source_files(&existing), before);
        }
        rejected(
            command(name, &missing)
                .args(["--candidate", &candidate, "--logical-now", "1000"])
                .output()
                .unwrap(),
            "GROWTH_EVALUATION_EXISTING_STORE_REQUIRED",
        );
        assert!(!missing.exists());
        rejected(
            command(name, &existing)
                .args(["--candidate", &candidate, "--logical-now", "1000"])
                .output()
                .unwrap(),
            "GROWTH_OBSERVATION_RECOVERY_REQUIRED",
        );
        assert_eq!(source_files(&existing), before);
    }
}

fn assert_development_capacity_status(store: &Path, original: &Value) {
    // Original subprocess report and read-only existing observer agree on the
    // exact snapshot; no extra mining, settlement or source-store opening.
    let node = Node::open_growth_packet_observer(store, settings()).unwrap();
    let capacity = &original["mandatory_owner_capacity"];
    let mut native = [0u8; 93];
    for (key, word) in [
        "owner_limit",
        "owners",
        "escrow_owners",
        "reward_owners",
        "shared_owners",
        "unused_owner_slots_in_snapshot",
        "escrow_records",
        "reward_records",
        "next_height",
        "escrow_records_due_by_next_height",
        "reward_records_maturing_by_next_height",
    ]
    .into_iter()
    .zip(native[..88].chunks_exact_mut(8))
    {
        word.copy_from_slice(&capacity[key].as_u64().unwrap().to_le_bytes());
    }
    native[88..].copy_from_slice(&[1, 1, 1, 1, 0]);
    let selected = node
        .development_growth_capacity_status_with(original, |frame| {
            assert_eq!(&frame[..8], b"GMCRPT01");
            assert_eq!(
                u64::from_le_bytes(frame[8..16].try_into().unwrap()),
                original["height"].as_u64().unwrap()
            );
            assert_eq!(
                u64::from_le_bytes(frame[16..24].try_into().unwrap()),
                capacity["owners"].as_u64().unwrap()
            );
            let n = usize::try_from(u64::from_le_bytes(frame[24..32].try_into().unwrap())).unwrap();
            assert_eq!(
                n as u64,
                capacity["escrow_records"].as_u64().unwrap()
                    + capacity["reward_records"].as_u64().unwrap()
            );
            assert_eq!(frame.len(), 32 + 10 * n);
            Ok(native)
        })
        .unwrap();
    assert_eq!(
        serde_json::to_vec(&selected).unwrap(),
        serde_json::to_vec(original).unwrap()
    );
    let mismatch = "GROWTH_DEVELOPMENT_CAPACITY_REPORT_MISMATCH";
    let mut number = native;
    number[0] ^= 1;
    assert_eq!(
        node.development_growth_capacity_status_with(original, |_| Ok(number))
            .unwrap_err()
            .to_string(),
        mismatch
    );
    let mut authority = native;
    authority[92] = 1;
    assert_eq!(
        node.development_growth_capacity_status_with(original, |_| Ok(authority))
            .unwrap_err()
            .to_string(),
        mismatch
    );
    assert_eq!(
        node.development_growth_capacity_status_with(original, |_| Err(
            "DEVELOPMENT_CANDIDATE_REFUSED".into()
        ))
        .unwrap_err()
        .to_string(),
        "DEVELOPMENT_CANDIDATE_REFUSED"
    );
    let mut absent = original.clone();
    absent["mandatory_owner_capacity"] = Value::Null;
    assert_eq!(
        node.development_growth_capacity_status_with(&absent, |_| panic!(
            "absent report must not call candidate"
        ))
        .unwrap_err()
        .to_string(),
        mismatch
    );
    let mut stale = original.clone();
    stale["height"] = json!(original["height"].as_u64().unwrap() + 1);
    assert_eq!(
        node.development_growth_capacity_status_with(&stale, |_| panic!(
            "different original snapshot must not call candidate"
        ))
        .unwrap_err()
        .to_string(),
        mismatch
    );
}

#[test]
fn native_growth_v2_cli_signed_packet_remote_admission_and_cold_current_snapshot() {
    let dir = tempfile::tempdir().unwrap();
    let producer = dir.path().join("producer");
    let validator = dir.path().join("validator");
    let txs = dir.path().join("transactions.json");
    std::fs::write(&txs, serde_json::to_vec(&vec![signed_transfer()]).unwrap()).unwrap();
    let packet = dir.path().join("block.pnp2");
    let mined = accepted(
        command("growth-mine", &producer)
            .arg("--transactions")
            .arg(&txs)
            .args([
                "--timestamp",
                "11",
                "--logical-now",
                "1000",
                "--miner",
                &hex::encode(development_public(3).unwrap()),
            ])
            .arg("--output")
            .arg(&packet)
            .output()
            .unwrap(),
    );
    assert_eq!(mined["result"]["admitted"], true);
    assert_eq!(mined["result"]["state"]["height"], 1);
    assert_eq!(mined["result"]["state"]["permanent_accounts"], 5);
    let initial_capacity = &mined["result"]["state"]["mandatory_owner_capacity"];
    assert_eq!(initial_capacity["owners"], 1);
    assert_eq!(initial_capacity["escrow_owners"], 0);
    assert_eq!(initial_capacity["reward_owners"], 1);
    assert_eq!(initial_capacity["unused_owner_slots_in_snapshot"], 31);
    assert_development_capacity_status(&producer, &mined["result"]["state"]);
    assert_eq!(&std::fs::read(&packet).unwrap()[..4], b"PNP2");
    let received = accepted(
        command("growth-submit", &validator)
            .arg("--packet")
            .arg(&packet)
            .args(["--logical-now", "1000"])
            .output()
            .unwrap(),
    );
    assert_eq!(received["result"]["state"], mined["result"]["state"]);
    // Independent cold process lookup also handles a lost submit response;
    // the caller supplies the original bytes, never a retagged PNP1 receipt.
    let bytes = std::fs::read(&packet).unwrap();
    let observed = accepted(packet_status(&validator, &bytes));
    let observed = &observed["result"];
    assert_eq!(
        observed["schema"],
        "pon-native-exact-growth-packet-observation-v1"
    );
    assert_eq!(observed["packet_profile"], "PNP2");
    assert_eq!(
        observed["state_profile"],
        "permanent-account-growth-native-v2"
    );
    assert_eq!(observed["block"], mined["result"]["block"]);
    assert_eq!(observed["stored_exact"], true);
    assert_eq!(observed["active_chain_member"], true);
    assert_eq!(observed["active_depth"], 0);
    assert!(observed["accepted_task"].is_null());
    for field in ["network", "parameters", "genesis", "generation"] {
        assert_eq!(observed[field], received["result"]["state"][field]);
    }
    let mut changed = GrowthPacket::decode(&bytes).unwrap();
    changed.proof[0] ^= 1;
    rejected(
        packet_status(&validator, &changed.encode().unwrap()),
        "DUPLICATE_CONTENT",
    );
    let missing = dir.path().join("status-must-not-create");
    rejected(
        packet_status(&missing, &bytes),
        "GROWTH_PACKET_STATUS_EXISTING_STORE_REQUIRED",
    );
    assert!(!missing.exists());
    let mut wrong_context = Command::new(env!("CARGO_BIN_EXE_trnm-pon-node"));
    rejected(
        wrong_context
            .args([
                "growth-packet-status",
                "--development",
                "--genesis-time",
                "1",
                "--growth-namespace",
                "foreign-growth-cli-v2",
            ])
            .arg("--store")
            .arg(&validator)
            .arg("--packet")
            .arg(&packet)
            .output()
            .unwrap(),
        "STORAGE_CONTEXT",
    );
    let current = accepted(command("growth-recover", &validator).output().unwrap());
    assert_eq!(current["result"], mined["result"]["state"]);
    let account = accepted(
        command("growth-account", &validator)
            .args(["--owner", &hex::encode(development_public(9).unwrap())])
            .output()
            .unwrap(),
    );
    assert_eq!(
        account["result"]["account"],
        json!({"balance":10_000,"nonce":0})
    );
    assert_eq!(account["result"]["authenticated_absence"], false);
    let working = accepted(
        command("growth-working", &validator)
            .args(["--key", "meta:issued"])
            .output()
            .unwrap(),
    );
    assert_eq!(
        working["result"]["state_root"],
        current["result"]["state_root"]
    );
    assert!(working["result"]["rows"]["row"].as_u64().unwrap() > 0);
    let owners = dir.path().join("owners.json");
    std::fs::write(
        &owners,
        serde_json::to_vec(&vec![
            hex::encode(development_public(9).unwrap()),
            hex::encode(development_public(999).unwrap()),
        ])
        .unwrap(),
    )
    .unwrap();
    let proof = accepted(
        command("growth-witness", &validator)
            .arg("--owners")
            .arg(&owners)
            .output()
            .unwrap(),
    );
    assert_eq!(
        proof["result"]["observation"]["expanded_witnesses_allocated"],
        0
    );
    let exported = dir.path().join("exported.pnp2");
    accepted(
        command("growth-export", &validator)
            .args(["--block", current["result"]["block"].as_str().unwrap()])
            .arg("--output")
            .arg(&exported)
            .output()
            .unwrap(),
    );
    assert_eq!(
        std::fs::read(exported).unwrap(),
        std::fs::read(packet).unwrap()
    );

    // Actual signed reservation adds an escrow owner distinct from the miner.
    // Its next-height expiry is visible without predicting candidate admission.
    let settings = settings();
    let task = hash(
        b"task-instance-v3",
        &[
            &settings.network(),
            &settings.parameters(),
            &development_public(0).unwrap(),
            &2u64.to_le_bytes(),
            &development_public(1).unwrap(),
            &1000u64.to_le_bytes(),
            &3u64.to_le_bytes(),
        ],
    );
    let mut payload = task.to_vec();
    payload.extend(development_public(1).unwrap());
    payload.extend(1000u64.to_le_bytes());
    payload.extend(3u64.to_le_bytes());
    std::fs::write(
        &txs,
        serde_json::to_vec(&vec![signed_transaction(2, 2, payload)]).unwrap(),
    )
    .unwrap();
    let reserved = accepted(
        command("growth-mine", &validator)
            .arg("--transactions")
            .arg(&txs)
            .args([
                "--timestamp",
                "21",
                "--logical-now",
                "1000",
                "--miner",
                &hex::encode(development_public(3).unwrap()),
            ])
            .arg("--output")
            .arg(dir.path().join("reserve.pnp2"))
            .output()
            .unwrap(),
    );
    let capacity = &reserved["result"]["state"]["mandatory_owner_capacity"];
    assert_eq!(
        capacity["schema"],
        "native-growth-mandatory-owner-capacity-observation-v1"
    );
    assert_eq!(capacity["owners"], 2);
    assert_eq!(capacity["escrow_owners"], 1);
    assert_eq!(capacity["reward_owners"], 1);
    assert_eq!(capacity["shared_owners"], 0);
    assert_eq!(capacity["reward_records"], 2);
    assert_eq!(capacity["escrow_records_due_by_next_height"], 1);
    assert_eq!(capacity["reward_records_maturing_by_next_height"], 0);
    assert_eq!(capacity["due_record_counts_are_not_execution_counts"], true);
    assert_eq!(capacity["unused_owner_slots_in_snapshot"], 30);
    assert_eq!(capacity["same_block_execution_may_release_owners"], true);
    assert_eq!(capacity["snapshot_only"], true);
    assert_eq!(capacity["admission_authority"], false);
    assert_development_capacity_status(&validator, &reserved["result"]["state"]);
}

#[test]
fn native_growth_v2_cli_rejects_ambiguous_or_malformed_inputs_before_creating_store() {
    let dir = tempfile::tempdir().unwrap();
    let store = dir.path().join("never-created");
    rejected(
        command("growth-status", &store)
            .args(["--state-backend", "legacy-v2"])
            .output()
            .unwrap(),
        "GROWTH_OPTION",
    );
    assert!(!store.exists());
    rejected(
        command("growth-packet-status", &store)
            .args(["--state-backend", "authenticated-v1"])
            .output()
            .unwrap(),
        "GROWTH_OPTION",
    );
    assert!(!store.exists());
    rejected(
        command("growth-account", &store)
            .args(["--owner", "invalid"])
            .output()
            .unwrap(),
        "HASH",
    );
    assert!(!store.exists());
    let bad = dir.path().join("bad.packet");
    std::fs::write(&bad, b"PNP1").unwrap();
    rejected(
        command("growth-submit", &store)
            .arg("--packet")
            .arg(bad)
            .output()
            .unwrap(),
        "PACKET_LIMIT",
    );
    assert!(!store.exists());
    let occupied = dir.path().join("occupied.packet");
    std::fs::write(&occupied, b"preserved").unwrap();
    rejected(
        command("growth-make", &store)
            .args([
                "--timestamp",
                "11",
                "--miner",
                &hex::encode(development_public(3).unwrap()),
            ])
            .arg("--output")
            .arg(&occupied)
            .output()
            .unwrap(),
        "GROWTH_OUTPUT_EXISTS",
    );
    assert!(!store.exists());
    assert_eq!(std::fs::read(occupied).unwrap(), b"preserved");
    let existing = dir.path().join("existing");
    let old = Settings::development(Some(1)).unwrap();
    drop(trnm_pon_node::Node::open(&existing, old, 1).unwrap());
    let before = std::fs::read(existing.join("native.sqlite")).unwrap();
    rejected(
        command("growth-status", &existing).output().unwrap(),
        "SCHEMA",
    );
    assert_eq!(
        before,
        std::fs::read(existing.join("native.sqlite")).unwrap()
    );
}

#[test]
fn capacity_observe_refuses_complete_state_reference_before_creating_store() {
    let dir = tempfile::tempdir().unwrap();
    let store = dir.path().join("never-created");
    let output = Command::new(env!("CARGO_BIN_EXE_trnm-pon-node"))
        .args([
            "capacity-observe",
            "--development",
            "--genesis-time",
            "1",
            "--evaluation-policy",
            "native-public-evaluation-dev-v1",
            "--task-profile",
            trnm_mvcc_fee::growth_profile_v2::PROFILE,
        ])
        .arg("--store")
        .arg(&store)
        .output()
        .unwrap();
    rejected(output, "CONTINUITY_PROFILE");
    assert!(!store.exists());
}

#[test]
fn native_growth_v2_cli_current_clock_defers_future_ancestors_and_preserves_packets() {
    let directory = tempfile::tempdir().unwrap();
    let store = directory.path().join("growth");
    let settings = settings();
    let mut node =
        trnm_pon_node::Node::open_with_permanent_account_growth_v2(&store, settings.clone())
            .unwrap();
    let mut parent = settings.genesis();
    for timestamp in [11, 21, 301, 22, 23] {
        let packet = node
            .make_growth_consensus_maintenance(
                parent,
                vec![],
                development_public(3).unwrap(),
                timestamp,
                4096,
            )
            .unwrap();
        parent = node.admit_growth(&packet, 100_000).unwrap();
    }
    // This is the historical recovery state. Clock rollback does not erase it.
    node.activate(parent).unwrap();
    let active = node.active().unwrap();
    let parent_raw = node.growth_packet(parent).unwrap().encode().unwrap();
    let candidate = node
        .make_growth_consensus_maintenance(parent, vec![], development_public(3).unwrap(), 24, 4096)
        .unwrap();
    let candidate_id = candidate.id().unwrap();
    let candidate_file = directory.path().join("candidate.pnp2");
    std::fs::write(&candidate_file, candidate.encode().unwrap()).unwrap();
    drop(node);

    rejected(
        command("growth-submit", &store)
            .arg("--packet")
            .arg(&candidate_file)
            .args(["--logical-now", "24"])
            .output()
            .unwrap(),
        "TIME_DEFERRED",
    );
    let mined_file = directory.path().join("deferred.pnp2");
    rejected(
        command("growth-mine", &store)
            .args([
                "--parent",
                &hex::encode(parent),
                "--timestamp",
                "24",
                "--logical-now",
                "24",
                "--miner",
                &hex::encode(development_public(3).unwrap()),
            ])
            .arg("--output")
            .arg(&mined_file)
            .output()
            .unwrap(),
        "TIME_DEFERRED",
    );
    assert!(
        !mined_file.exists(),
        "deferred mining emitted a new proof artifact"
    );
    rejected(
        command("growth-activate", &store)
            .args(["--block", &hex::encode(parent), "--logical-now", "24"])
            .output()
            .unwrap(),
        "TIME_DEFERRED",
    );
    {
        let observed =
            trnm_pon_node::Node::open_growth_packet_observer(&store, settings.clone()).unwrap();
        assert_eq!(observed.active().unwrap(), active);
        assert_eq!(
            observed.growth_packet(parent).unwrap().encode().unwrap(),
            parent_raw
        );
        assert!(observed.parent_height(candidate_id).is_err());
    }
    let admitted = accepted(
        command("growth-submit", &store)
            .arg("--packet")
            .arg(&candidate_file)
            .args(["--logical-now", "1000"])
            .output()
            .unwrap(),
    );
    assert_eq!(admitted["result"]["block"], hex::encode(candidate_id));
    assert_eq!(admitted["result"]["active"], hex::encode(candidate_id));
    rejected(
        command("growth-activate", &store)
            .args(["--block", &hex::encode(candidate_id), "--logical-now", "24"])
            .output()
            .unwrap(),
        "TIME_DEFERRED",
    );
    let observed = trnm_pon_node::Node::open_growth_packet_observer(&store, settings).unwrap();
    assert_eq!(observed.active().unwrap().0, candidate_id);
    assert_eq!(
        observed
            .growth_packet(candidate_id)
            .unwrap()
            .encode()
            .unwrap(),
        candidate.encode().unwrap()
    );
}

#[test]
fn native_growth_v2_cli_normal_fixed_clock_mine_submit_and_activation() {
    let directory = tempfile::tempdir().unwrap();
    let producer = directory.path().join("producer");
    let follower = directory.path().join("follower");
    let transactions = directory.path().join("transactions.json");
    let packet = directory.path().join("normal.pnp2");
    std::fs::write(&transactions, b"[]").unwrap();
    let mined = accepted(
        command("growth-mine", &producer)
            .arg("--transactions")
            .arg(&transactions)
            .args([
                "--timestamp",
                "11",
                "--logical-now",
                "1000",
                "--miner",
                &hex::encode(development_public(3).unwrap()),
            ])
            .arg("--output")
            .arg(&packet)
            .output()
            .unwrap(),
    );
    assert_eq!(mined["result"]["admitted"], true);
    assert_eq!(mined["result"]["state"]["height"], 1);
    let submitted = accepted(
        command("growth-submit", &follower)
            .arg("--packet")
            .arg(&packet)
            .args(["--logical-now", "1000"])
            .output()
            .unwrap(),
    );
    let block = mined["result"]["block"].as_str().unwrap();
    assert_eq!(submitted["result"]["block"], block);
    assert_eq!(submitted["result"]["active"], block);
    let activated = accepted(
        command("growth-activate", &follower)
            .args(["--block", block, "--logical-now", "1000"])
            .output()
            .unwrap(),
    );
    assert_eq!(activated["result"]["block"], block);
    assert_eq!(activated["result"]["height"], 1);
    let observed = accepted(packet_status(&follower, &std::fs::read(packet).unwrap()));
    assert_eq!(observed["result"]["stored_exact"], true);
    assert_eq!(observed["result"]["active_chain_member"], true);
}
