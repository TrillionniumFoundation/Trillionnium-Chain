use super::*;

#[derive(Default)]
pub(super) struct ReadTally {
    pub chunk_attempts: u64,
    pub returned_bytes: u64,
}

pub(super) fn preflight(
    store: &CellStoreV1,
    plan: &plan::Plan,
    budget: &mut ContentReadBudget,
    tally: &mut ReadTally,
    deadline: Instant,
) -> Result<Vec<Vec<u8>>> {
    ensure(plan.bindings.len() == 3, "three preflight members")?;
    let mut all = Vec::new();
    for (index, binding) in plan.bindings.iter().enumerate() {
        check(deadline)?;
        ensure(
            binding.manifest().chunks().len() == 1,
            "one bounded original chunk per metadata member",
        )?;
        ensure(
            tally.chunk_attempts < 3,
            "single source preflight chunk ledger",
        )?;
        tally.chunk_attempts += 1;
        let bytes = store
            .chunk(binding.manifest().chunks()[0].sha256)?
            .ok_or("preflight payload missing")?;
        tally.returned_bytes += bytes.len() as u64;
        ensure(
            tally.returned_bytes <= PAYLOAD_BYTES,
            "source preflight payload byte ledger",
        )?;
        binding.verify_storage_chunk(0, &bytes)?;
        plan.contents[index].verify_payload_bytes(&plan.claims[index], budget, &bytes)?;
        check(deadline)?;
        all.push(bytes);
    }
    Ok(all)
}

pub(super) fn materialize(
    store: &CellStoreV1,
    plan: &plan::Plan,
    output: &Path,
    budget: &mut ContentReadBudget,
    deadline: Instant,
) -> Result<Vec<Value>> {
    let directory = output.join("materialized");
    fresh_dir(&directory)?;
    fresh_dir(&directory.join("original"))?;
    let mut rows = Vec::new();
    for (index, binding) in plan.bindings.iter().enumerate() {
        check(deadline)?;
        let file = &plan.closure.files()[index];
        let readback = plan.contents[index].materialize_cached_payload(
            store,
            &plan.claims[index],
            binding.manifest(),
            budget,
            deadline,
            &directory.join(&file.path),
        )?;
        rows.push(json!({"path":file.path,"bytes":file.payload_bytes,
            "sha256":hex::encode(file.payload_sha256),"manifest_id":hex::encode(binding.manifest_id()),
            "content_manifest_claim":hex::encode(readback.manifest_claim().encode()),
            "content_payload_claim":hex::encode(readback.payload_claim().encode())}));
    }
    check(deadline)?;
    Ok(rows)
}

pub(super) fn validate_materialized(output: &Path, deadline: Instant) -> Result<Value> {
    // An explicitly separate bounded parse pass, not another CCH1 reservation.
    // Three exact files, 69,616 data bytes and three EOF probes, same deadline.
    let mut bytes = Vec::new();
    for spec in plan::specs()? {
        bytes.push(read_pinned(
            &output.join("materialized").join(&spec.path),
            pin(&spec.sha256)?,
            spec.bytes,
            deadline,
        )?);
    }
    let mut observation = plan::semantics(&bytes)?;
    observation["additional_materialized_parse_reads"] = json!(3);
    observation["additional_materialized_parse_payload_bytes"] = json!(PAYLOAD_BYTES);
    observation["additional_materialized_parse_eof_probes"] = json!(3);
    check(deadline)?;
    Ok(observation)
}

pub(super) fn record_materialization(
    output: &Path,
    plan: &plan::Plan,
    rows: Vec<Value>,
    semantics: Value,
    budget: &ContentReadBudget,
    deadline: Instant,
) -> Result<Value> {
    ensure(
        rows.len() == 3
            && budget.reads_reserved() == 6
            && budget.bytes_reserved() == plan.readback_bytes,
        "all three complete content observations under one budget",
    )?;
    check(deadline)?;
    // This is durable phase evidence only. Tail I/O, final deadline admission,
    // stdout publication or process shutdown can still fail after this write.
    // A consumer needs the same PID/plan's final success event AND the external
    // supervisor's authoritative native exit 0. This file alone never suffices.
    let marker = json!({"schema":"original-trial-metadata-supplement-materialization-phase-v2",
        "producer_pid":std::process::id(),"materialization_phase_complete":true,
        "whole_native_operation_success_asserted":false,
        "final_success_event_and_authoritative_native_exit_zero_required":true,
        "later_tail_failure_may_leave_this_phase_evidence":true,
        "plan_sha256":hex::encode(plan.sha),"context_sha256":CONTEXT_SHA,"closure_id":hex::encode(plan.closure.id()),
        "old_model_control_sha256":CONTROL_SHA,"original_model_payload_read":false,
        "old_model_directory_modified":false,"members":rows,"semantics":semantics,
        "content_reads_reserved":budget.reads_reserved(),"content_bytes_reserved":budget.bytes_reserved(),
        "filesystem_access_isolation_enforced":false,"publisher_authenticated":false,
        "runtime_wheels_included":false,"execution_authorized":false,"model_contract_rederived":false,
        "canonical_python_experiment_id_recomputed_in_this_rust_process":false,
        "operator_supplied_plan_pin_required":true});
    let path = output.join("materialization-phase.json");
    write_new(&path, &serde_json::to_vec(&marker)?)?;
    check(deadline)?;
    Ok(marker)
}
