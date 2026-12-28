//! Explicit development qualification driver for the concrete local process target.
//! Funded reservations use only the repository's development key and profile.
//! Controlled exit phases exercise real process death, never fake return values.
#[path = "support/hepta_cell_head_v1.rs"]
pub mod hepta_cell_head_v1;
#[path = "support/hepta_head_grading.rs"]
pub mod hepta_head_grading;
#[path = "support/hepta_head_target.rs"]
pub mod hepta_head_target;

#[cfg(target_os = "linux")]
mod driver {
    use super::{hepta_head_grading as grading, hepta_head_target::*};
    use retained_panel::{PanelCommitment, RetainedPanelOwner};
    use serde::{Deserialize, Serialize};
    use sha2::{Digest, Sha256};
    use std::{
        fs,
        io::{Read, Write},
        os::unix::fs::{DirBuilderExt, MetadataExt, OpenOptionsExt},
        path::Path,
    };
    use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
    use trnm_mvcc_fee::continuity_v1;
    use trnm_pon_node::{development_public, Node, Result, Settings};
    use trnm_protocol::{
        funded_service_task_v1::{FundedServiceContractV1, FundedServiceReservationV1},
        pon_wire::{hash, Envelope},
    };
    use trnm_service_settlement::native_budget::{
        task_operation_v2::{NativeTaskOperationBindingV2, NativeTaskOperationStoreV2},
        NativeBudgetConfigV1, NativeBudgetResourcesV1,
    };
    type Hash = [u8; 32];
    fn sha(raw: &[u8]) -> Hash {
        Sha256::digest(raw).into()
    }
    fn need(ok: bool, code: &'static str) -> Result<()> {
        if ok {
            Ok(())
        } else {
            Err(code.into())
        }
    }
    fn read(path: &Path) -> Result<Vec<u8>> {
        let mut f = fs::OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK | libc::O_CLOEXEC)
            .open(path)?;
        let before = f.metadata()?;
        need(
            before.is_file()
                && before.nlink() == 1
                && before.len() > 0
                && before.len() <= 1_048_576,
            "HEAD_PROBE_FILE",
        )?;
        let mut raw = Vec::new();
        std::io::Read::by_ref(&mut f)
            .take(1_048_577)
            .read_to_end(&mut raw)?;
        let after = f.metadata()?;
        let id = |m: &fs::Metadata| {
            (
                m.dev(),
                m.ino(),
                m.len(),
                m.mtime(),
                m.mtime_nsec(),
                m.ctime(),
                m.ctime_nsec(),
            )
        };
        need(
            id(&before) == id(&after) && raw.len() as u64 == before.len(),
            "HEAD_PROBE_FILE_CHANGED",
        )?;
        Ok(raw)
    }
    fn write(path: &Path, raw: &[u8]) -> Result<()> {
        let mut f = fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .custom_flags(libc::O_NOFOLLOW)
            .open(path)?;
        f.write_all(raw)?;
        f.sync_all()?;
        fs::File::open(path.parent().ok_or("HEAD_PROBE_PATH")?)?.sync_all()?;
        Ok(())
    }
    fn settings() -> Result<Settings> {
        Settings::development_with_funded_service_contract_v1(
            Some(1),
            "native-public-evaluation-dev-v1",
            continuity_v1::PROFILE,
        )
    }
    fn config() -> Result<NativeBudgetConfigV1> {
        let s = settings()?;
        Ok(NativeBudgetConfigV1 {
            network: s.network(),
            parameters: s.parameters(),
            genesis: s.genesis(),
            max_records: 32,
        })
    }
    fn public(i: u64) -> Result<Hash> {
        development_public(i)
    }
    struct Inputs {
        worker: Vec<u8>,
        pair: Vec<u8>,
        parent: Vec<u8>,
        candidate: Vec<u8>,
    }
    impl Inputs {
        fn from(root: &Path) -> Result<Self> {
            Ok(Self {
                worker: read(&root.join("worker.json"))?,
                pair: read(&root.join("pair.json"))?,
                parent: read(&root.join("parent.json"))?,
                candidate: read(&root.join("candidate.json"))?,
            })
        }
        fn borrowed(&self) -> TargetInput<'_> {
            TargetInput {
                worker: &self.worker,
                worker_sha256: sha(&self.worker),
                pair: &self.pair,
                parent: &self.parent,
                candidate: &self.candidate,
            }
        }
    }
    #[derive(Serialize, Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Record {
        profile: String,
        target_id: Hash,
        terms: FundedServiceContractV1,
        binding_hex: String,
        worker_sha256: Hash,
    }
    fn record(root: &Path) -> Result<Record> {
        let raw = read(&root.join("PROBE.json"))?;
        let value: Record = serde_json::from_slice(&raw)?;
        need(
            serde_json::to_vec(&value)? == raw && value.profile == "trnm-hepta-head-owned-probe-v1",
            "HEAD_PROBE_RECORD",
        )?;
        Ok(value)
    }
    fn prepare(root: &Path, input_root: &Path) -> Result<()> {
        need(
            root.is_absolute() && input_root.is_absolute(),
            "HEAD_PROBE_ABSOLUTE",
        )?;
        let input = Inputs::from(input_root)?;
        let admitted = grading::admit_panel_identity(
            &input.worker,
            sha(&input.worker),
            &input.pair,
            &input.parent,
            &input.candidate,
        )?;
        fs::DirBuilder::new().mode(0o700).create(root)?;
        fs::DirBuilder::new()
            .mode(0o700)
            .create(root.join("inputs"))?;
        for (name, raw) in [
            ("worker", &input.worker),
            ("pair", &input.pair),
            ("parent", &input.parent),
            ("candidate", &input.candidate),
        ] {
            write(&root.join("inputs").join(format!("{name}.json")), raw)?;
        }
        let s = settings()?;
        let mut node = Node::open_with_authenticated_state(&root.join("node"), settings()?, 1)?;
        let _operations =
            NativeTaskOperationStoreV2::open(&root.join("operation.sqlite"), config()?)
                .map_err(|e| e.to_string())?;
        let mut target = if admitted.uses_unique_maximum() {
            HeadTarget::create_unique_maximum(&root.join("target"), config()?)?
        } else {
            HeadTarget::create(&root.join("target"), config()?)?
        };
        target.install_fixed_process_owner(grading::ProcessLimits::new(1, 10_000_000_000)?)?;
        let mut terms = FundedServiceContractV1 {
            request: [81; 32],
            provider: public(1)?,
            model: [82; 32],
            input: [83; 32],
            output_spec: [84; 32],
            qualified_work: [85; 32],
            evaluation_protocol: [86; 32],
            fee_schedule: [87; 32],
            dispute_policy: [88; 32],
            arbitrator: public(2)?,
            budget: 2000,
            delivery_deadline: 12,
            dispute_deadline: 24,
        };
        target.bind_contract(&input.borrowed(), &mut terms)?;
        let task = terms.task_id(s.network(), s.parameters(), public(0)?, 1);
        let binding = NativeTaskOperationBindingV2 {
            claim: [31; 32],
            task,
            contract_digest: terms.digest(s.network(), s.parameters(), public(0)?),
            operation: [32; 32],
            beneficiary: public(1)?,
            target_scope: terms.evaluation_protocol,
            resource_cap: NativeBudgetResourcesV1::Evaluation {
                evaluation_cpu_ns: 1_000_000_000,
                evaluated_examples: admitted.row_count() as u64,
            },
        };
        let mut envelope = Envelope {
            network: s.network(),
            sender: public(0)?,
            nonce: 1,
            expiry: 2000,
            fee_limit: 1_000_000,
            tag: 2,
            payload: FundedServiceReservationV1 {
                task,
                contract: terms.clone(),
            }
            .encode()
            .map_err(|e| format!("{e:?}"))?,
            signature: [0; 64],
        };
        let key = signing_key_from_hex(&hex::encode(hash(b"DEV-ONLY-KEY", &[&0u64.to_le_bytes()])))
            .map_err(|e| e.to_string())?;
        envelope.signature = hex::decode(sign_hex(
            &key,
            &envelope.signing_digest().map_err(|e| format!("{e:?}"))?,
        ))
        .map_err(|e| e.to_string())?
        .try_into()
        .map_err(|_| "HEAD_PROBE_SIGNATURE")?;
        let packet = node.make_consensus_maintenance(
            s.genesis(),
            vec![envelope.encode().map_err(|e| format!("{e:?}"))?],
            public(3)?,
            11,
            4096,
        )?;
        let block = node.admit(&packet, 100_000)?;
        node.activate(block)?;
        let record = Record {
            profile: "trnm-hepta-head-owned-probe-v1".into(),
            target_id: target.target_id(),
            terms,
            binding_hex: hex::encode(binding.encode().map_err(|e| e.to_string())?),
            worker_sha256: sha(&input.worker),
        };
        write(&root.join("PROBE.json"), &serde_json::to_vec(&record)?)?;
        println!(
            "{}",
            serde_json::to_string(&serde_json::json!({
                "status":"PREPARED_DEVELOPMENT_TARGET","target_id":target.target_id(),"admitted_input":admitted,
                "target_checkpoint":target.checkpoint()?,"evaluation_authorization_created":false,
            }))?
        );
        Ok(())
    }
    fn assert_unsettled(
        operations: &NativeTaskOperationStoreV2,
        binding: &NativeTaskOperationBindingV2,
    ) -> Result<()> {
        let snap = operations
            .snapshot(binding.claim)
            .map_err(|e| e.to_string())?;
        need(
            snap.begun.is_some()
                && snap.costs.is_none()
                && snap.completion.is_none()
                && snap.delivery.is_none()
                && snap.payment.is_none()
                && snap.reserved.remaining == 2000
                && snap.reserved.output.is_none(),
            "HEAD_PROBE_M12_CHANGED",
        )
    }
    fn run(root: &Path, phase: &str, labels: &[String]) -> Result<()> {
        need(
            matches!(phase, "finish" | "running" | "computed" | "complete")
                && (labels.is_empty() || (phase == "finish" && labels.len() == 4)),
            "HEAD_PROBE_PHASE",
        )?;
        let r = record(root)?;
        let input = Inputs::from(&root.join("inputs"))?;
        need(sha(&input.worker) == r.worker_sha256, "HEAD_PROBE_WORKER")?;
        let binding = NativeTaskOperationBindingV2::decode(
            &hex::decode(&r.binding_hex).map_err(|e| e.to_string())?,
        )
        .map_err(|e| e.to_string())?;
        let mut node = Node::open_with_authenticated_state(&root.join("node"), settings()?, 1)?;
        let mut operations =
            NativeTaskOperationStoreV2::open(&root.join("operation.sqlite"), config()?)
                .map_err(|e| e.to_string())?;
        let mut target = HeadTarget::open_existing(&root.join("target"), config()?, r.target_id)?;
        let outcome = match target.begin_owned(
            &mut node,
            &mut operations,
            &binding,
            &r.terms,
            &input.borrowed(),
        )? {
            OwnedDispatch::Historical(h) => OwnedTargetExecution::Historical(h),
            OwnedDispatch::Pending(pending) => {
                if phase == "running" {
                    eprintln!("actual process exit after Running, before launch");
                    std::process::exit(77);
                }
                let computed = pending.compute()?;
                if phase == "computed" {
                    eprintln!("actual process exit after owned completion, before Complete");
                    std::process::exit(77);
                }
                let persisted = computed.persist()?;
                if phase == "complete" {
                    eprintln!("actual process exit after Complete, before fresh handoff");
                    std::process::exit(77);
                }
                persisted.finish()?
            }
        };
        let output = match outcome {
            OwnedTargetExecution::Fresh {
                prediction,
                observation,
                checkpoint,
            } => {
                assert_unsettled(&operations, &binding)?;
                let grade = if labels.is_empty() {
                    None
                } else {
                    Some(grading::grade_with_retained_labels(
                        &prediction,
                        &read(Path::new(&labels[0]))?,
                        trnm_pon_node::digest(&labels[1])?,
                        &read(Path::new(&labels[2]))?,
                        trnm_pon_node::digest(&labels[3])?,
                    )?)
                };
                serde_json::json!({"status":"FRESH_UNQUALIFIED_COMPUTATION","prediction":prediction,
                    "observed_process_cost":observation,"checkpoint":checkpoint,"declared_label_grade":grade,"m12_unsettled":true})
            }
            OwnedTargetExecution::Refused {
                error_sha256,
                observation,
                checkpoint,
            } => {
                assert_unsettled(&operations, &binding)?;
                serde_json::json!({"status":"REFUSED_UNSETTLED","error_sha256":error_sha256,
                    "observed_process_cost":observation,"checkpoint":checkpoint,"m12_unsettled":true})
            }
            OwnedTargetExecution::Historical(history) => {
                serde_json::json!({"status":"HISTORICAL_ONLY","history":history})
            }
        };
        println!("{}", serde_json::to_string(&output)?);
        Ok(())
    }
    fn panel_commitment(root: &Path) -> Result<PanelCommitment> {
        let raw = read(&root.join("PANEL.json"))?;
        let value: PanelCommitment = serde_json::from_slice(&raw)?;
        need(
            serde_json::to_vec(&value)? == raw,
            "HEAD_PANEL_PUBLIC_CANONICAL",
        )?;
        Ok(value)
    }
    fn panel_prepare(root: &Path, labels: &Path, exposure: &Path) -> Result<()> {
        let r = record(root)?;
        let input = Inputs::from(&root.join("inputs"))?;
        let binding = NativeTaskOperationBindingV2::decode(
            &hex::decode(&r.binding_hex).map_err(|e| e.to_string())?,
        )
        .map_err(|e| e.to_string())?;
        let target = HeadTarget::open_existing(&root.join("target"), config()?, r.target_id)?;
        let panel = RetainedPanelOwner::create(
            &root.join("retained-panel"),
            &target,
            &binding,
            &r.terms,
            &input.borrowed(),
            &read(labels)?,
            &read(exposure)?,
        )?;
        write(
            &root.join("PANEL.json"),
            &serde_json::to_vec(&panel.commitment())?,
        )?;
        println!("{}", serde_json::to_string(&panel.status()?)?);
        Ok(())
    }
    fn panel_boundary(root: &Path, requested: &str, at: &str) -> Result<()> {
        if requested == at {
            eprintln!("actual process exit after retained panel phase {at}");
            std::process::exit(77);
        }
        if requested == format!("revoke-{at}") {
            let mut other = RetainedPanelOwner::open_existing(
                &root.join("retained-panel"),
                panel_commitment(root)?,
            )?;
            other.revoke()?;
            eprintln!("actual second-connection revocation after {at}");
        }
        Ok(())
    }
    fn panel_run(root: &Path, phase: &str) -> Result<()> {
        need(
            matches!(
                phase.strip_prefix("revoke-").unwrap_or(phase),
                "finish" | "reserved" | "running" | "computed" | "complete" | "graded"
            ),
            "HEAD_PANEL_PROBE_PHASE",
        )?;
        let r = record(root)?;
        let input = Inputs::from(&root.join("inputs"))?;
        need(sha(&input.worker) == r.worker_sha256, "HEAD_PROBE_WORKER")?;
        let binding = NativeTaskOperationBindingV2::decode(
            &hex::decode(&r.binding_hex).map_err(|e| e.to_string())?,
        )
        .map_err(|e| e.to_string())?;
        let mut target = HeadTarget::open_existing(&root.join("target"), config()?, r.target_id)?;
        let mut panel = RetainedPanelOwner::open_existing(
            &root.join("retained-panel"),
            panel_commitment(root)?,
        )?;
        let reserved = panel.reserve(&target, &binding, &r.terms, &input.borrowed())?;
        panel_boundary(root, phase, "reserved")?;
        // The panel winner alone enters the original Node writer. A competing
        // request must lose at the panel fence, not acquire a writer beforehand.
        let mut node = Node::open_with_authenticated_state(&root.join("node"), settings()?, 1)?;
        let mut operations =
            NativeTaskOperationStoreV2::open(&root.join("operation.sqlite"), config()?)
                .map_err(|e| e.to_string())?;
        let pending = reserved.begin(
            &mut target,
            &mut node,
            &mut operations,
            &binding,
            &r.terms,
            &input.borrowed(),
        )?;
        // Running is durable. The private computation no longer borrows Node;
        // keep its writer out of the expensive process/grade interval.
        drop(node);
        panel_boundary(root, phase, "running")?;
        let computed = pending.compute()?;
        panel_boundary(root, phase, "computed")?;
        let completed = computed.persist()?;
        panel_boundary(root, phase, "complete")?;
        let graded = completed.grade()?;
        panel_boundary(root, phase, "graded")?;
        let observation = graded.release()?;
        assert_unsettled(&operations, &binding)?;
        println!(
            "{}",
            serde_json::to_string(&serde_json::json!({
                "status": "RETAINED_PANEL_UNQUALIFIED_OBSERVATION", "observation": observation,
                "m12_unsettled": true, "evaluation_source_permission": false,
                "independent_panel_administration": false,
            }))?
        );
        Ok(())
    }
    pub(super) fn main(a: &[String]) -> Result<()> {
        match a.first().map(String::as_str) {
            Some("panel-prepare") if a.len()==4=>panel_prepare(Path::new(&a[1]),Path::new(&a[2]),Path::new(&a[3])),
            Some("panel-run") if a.len()==3=>panel_run(Path::new(&a[1]),&a[2]),
            Some("panel-status") | Some("panel-revoke") if a.len()==2=>{
                let root=Path::new(&a[1]);
                let mut panel=RetainedPanelOwner::open_existing(&root.join("retained-panel"),panel_commitment(root)?)?;
                if a[0]=="panel-revoke" { panel.revoke()?; }
                println!("{}",serde_json::to_string(&panel.status()?)?);Ok(())
            },
            Some("prepare") if a.len()==3=>prepare(Path::new(&a[1]),Path::new(&a[2])),
            Some("run") if a.len()==3 || a.len()==7=>run(Path::new(&a[1]),&a[2],&a[3..]),
            Some("inspect") if a.len()==2=>{
                let root=Path::new(&a[1]);let r=record(root)?;
                let b=NativeTaskOperationBindingV2::decode(&hex::decode(&r.binding_hex).map_err(|e| e.to_string())?).map_err(|e|e.to_string())?;
                let target=HeadTarget::open_existing(&root.join("target"),config()?,r.target_id)?;
                println!("{}",serde_json::to_string(&target.observe(b.operation,None)?)?);Ok(())
            },
            Some("control-begin") if a.len()==2=>{
                let root=Path::new(&a[1]);let r=record(root)?;
                let b=NativeTaskOperationBindingV2::decode(&hex::decode(&r.binding_hex).map_err(|e| e.to_string())?).map_err(|e|e.to_string())?;
                let mut node=Node::open_with_authenticated_state(&root.join("node"),settings()?,1)?;
                let mut operations=NativeTaskOperationStoreV2::open(&root.join("operation.sqlite"),config()?).map_err(|e|e.to_string())?;
                operations.reserve(&mut node,b.clone()).map_err(|e|e.to_string())?;
                let replay=operations.begin(&mut node,b.claim).map_err(|e|e.to_string())?;
                println!("{{\"actual_original_node_begin\":\"{replay:?}\",\"fresh_prediction\":false}}");Ok(())
            },
            _=>Err("usage: hepta_head_owned_target prepare ROOT INPUTS | run ROOT finish|running|computed|complete [LABELS SHA EXPOSURE SHA] | inspect ROOT | control-begin ROOT | panel-prepare ROOT LABELS EXPOSURE | panel-run ROOT finish|reserved|running|computed|complete|graded|revoke-PHASE | panel-status ROOT | panel-revoke ROOT".into()),
        }
    }
}
fn main() -> trnm_pon_node::Result<()> {
    let a: Vec<_> = std::env::args().skip(1).collect();
    if a.len() == 6 && !a[0].is_empty() && a[0].bytes().all(|b| b.is_ascii_digit()) {
        return hepta_head_grading::process_entry::run(&a);
    }
    #[cfg(target_os = "linux")]
    {
        driver::main(&a)
    }
    #[cfg(not(target_os = "linux"))]
    {
        Err("HEAD_LIVE_LINUX_REQUIRED".into())
    }
}
