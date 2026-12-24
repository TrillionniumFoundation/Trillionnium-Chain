"""Exact bounded V13 current source roles; prior actual observations not reexecuted."""
from hia.platform.node_initialization_successor_v3 import admission as a
P="hia/qualification/"
V2=P+"chain-m09-tensor-stream-bulk-v2-484ebf/observation.json"
V1=P+"chain-m09-tensor-stream-batched-v1-484ebf/observation.json"
TILE=P+"checkpoint-tile-assemble-cross-target-20261224/observation.json"
CELL=P+"cell-integer-training-backward-historical-cross-target-20261224/observation.json"
CANDIDATE=P+"chain-v10-model-candidate-owner-serde157-20261224/observation.json"
EVIDENCE=P+"chain-v10-model-evidence-admission-owner-serde157-20261224/observation.json"
BULK=P+"hia-generic-public-buffer-bulk-f33d8da-20261224/observation.json"
LE64=P+"hia-generic-public-le64-f33d8da-20261224/observation.json"
MIXED=P+"hia-reviewed-mixed-export-cross-target-hold-20261224/observation.json"
M17=P+"m17-r3-stateless-fixedpoint-component-cost-dot/observation.json"
def read(root,expected,n):
    raw=a.read_regular(root,n)[0]
    a.require(a.identity(raw)==expected[n],"V13 exact bounded current source differs "+n)
    return raw
def report(root,expected,n):return a.json_exact(read(root,expected,n))
def pin(root,expected,n,row):
    raw=read(root,expected,n)
    a.require(a.identity(raw)=={k:row[k] for k in ("bytes","sha256")},"V13 exact reported source identity differs "+n)
    if "git_blob" in row:a.require(a.git_blob(raw)==row["git_blob"],"V13 exact reported Git source identity differs "+n)
def negatives(j,keys,label):a.require(all(j[k] is False for k in keys),label)
def verify(root,proof,scope,expected,review):
    names=set()
    j=report(root,expected,V2);names.add(V2)
    a.require(j["schema"]=="trnm.hia.m09.tensor-stream-bulk-v2-standalone-qualification.v1" and j["status"]=="STANDALONE_FUNCTIONAL_PASS_PERFORMANCE_HOLD"
      and j["functional"]["complete_private_state_parity"]["old_new_full_byte_comparisons"]==208
      and j["functional"]["complete_private_state_parity"]["actual_calls"]==416
      and j["functional"]["original_private_layout"]["actual_native_calls"]==160
      and j["paired_cost"]["actual_full_digest_match"] is True
      and j["paired_cost"]["bulk_v2_p50_speedup_vs_previous_batched"]=={"direct_native":1.2413721601250483,"selfhost_native":1.2612129689536948}
      and j["reviewed_primitive_generic_public_witness"]["actual_generic_calls"]==132,"V13 M09 bulk-v2 exact scoped evidence differs")
    negatives(j,("full64GiB_read_qualified","native_tensor_owner_qualified","ordinary_caller_added","performance_acceptance","production_activation","retirement_accepted","selected_default_activation","whole_chain_native"),"V13 M09 current standalone HOLD erased")
    a.require(len(j["current_additive_source_files"])==5 and len(j["required_retained_batched_v1"]["source_files"])==5,"V13 M09 exact leaf roster differs")
    for n,row in j["current_additive_source_files"].items():pin(root,expected,n,row);a.require(n in review["admitted"],"V13 M09 candidate not independently admitted");names.add(n)
    for n,row in j["required_retained_batched_v1"]["source_files"].items():pin(root,expected,n,row);a.require(expected[n]==proof["sources"][n],"V13 retained batched V1 source differs");names.add(n)
    row=j["required_retained_batched_v1"]["observation"];a.require(row["path"]==V1,"V13 retained v1 observation path differs");pin(root,expected,V1,row);names.add(V1)
    for n,k in (("hia/components.json","global_components_unchanged"),("hia/src/crypto/sha256_stream.hepta","shared_sha_source_unchanged"),("trillionnium/Cargo.lock","workspace_lock")):pin(root,expected,n,j["source_transformation"][k]);names.add(n)
    pin(root,expected,BULK,j["reviewed_primitive_generic_public_witness"]["sanitized_capability_observation"]);names.add(BULK)
    for n,key,count,schema,status in (
        (TILE,"source_identities",12,"TRNM-HIA-CHECKPOINT-TILE-ASSEMBLY-CROSS-TARGET-OBSERVATION-v1","PASS_EXACT_ORIGINAL_FINITE_TILE_ASSEMBLY_AND_GUARDS"),
        (CELL,"current_hia_source_identities",10,"TRNM-HIA-HISTORICAL-CELL-INTEGER-TRAINING-BACKWARD-CROSS-TARGET-OBSERVATION-v1","PASS_EXACT_HISTORICAL_CELL_TRAINING_BACKWARD_NUMERICAL_PROJECTION_CROSS_TARGET")):
        j=report(root,expected,n);names.add(n)
        a.require(j["schema"]==schema and j["status"]==status and len(j[key])==count and j["qualification_scope"]["authority"]=="HOLD" and j["qualification_scope"]["activation"] is None,"V13 bounded cross-target source scope differs")
        negatives(j["qualification_scope"],("native_selected_consumer_qualified","physical_arm64_qualified","production_activation","stock_arm64_byte_gate_changed","whole_chain_qualified"),"V13 cross-target authority scope differs")
        for p,row in j[key].items():pin(root,expected,p,row);names.add(p)
        if n==TILE:negatives(j["qualification_scope"],("full_checkpoint_io_or_owner_constructed","full_original_cargo_owner_build_executed"),"V13 tile assembly is only pure numerical witness")
        else:negatives(j["qualification_scope"],("active_current_lock_substituted","full_current_training_cell_qualified","owner_invoked"),"V13 historical Cell current-owner boundary differs")
    for n,count,added,added_count,histories,commands,schema in (
       (CANDIDATE,81,"added_explicit_candidate_sources",17,280,10530,"trnm.model-candidate-owner-current-serde157-scoped-observation.v1"),
       (EVIDENCE,116,"added_explicit_evidence_sources",35,396,22316,"trnm.model-evidence-admission-owner-current-serde157-scoped-observation.v1")):
        j=report(root,expected,n);names.add(n)
        a.require(j["schema"]==schema and j["status"]=="PASS" and j["histories"]==histories and j["commands"]==commands
          and len(j["native_source_inputs"])==count and len(j[added])==added_count and set(j[added])<=set(j["native_source_inputs"])
          and j["original_production_bodies_changed"] is False and j["original_rust_profile_overridden"] is False,
          "V13 prior bounded model actual source scope differs")
        negatives(j["scope"],("complete_repository_scope","full_model_loop_qualification","full_tag24_accepted","held_raw_restored","outer_transactional_atomicity","pq_evaluator_pinning_executed","production_qualification","registered_pilot_retry"),"V13 prior model owner boundary differs")
        for p,row in j["native_source_inputs"].items():pin(root,expected,p,row);names.add(p)
        for p,row in j[added].items():pin(root,expected,p,row);names.add(p)
        pin(root,expected,"trillionnium/Cargo.lock",j["current_workspace_lock"]);names.add("trillionnium/Cargo.lock")
    # Scope is evidence only for the generic capability and shared compiler
    # mixed-export refusal. Unpublished diagnostic Core sources are not admitted.
    j=report(root,expected,BULK);names.add(BULK);a.require(j["schema"]=="trnm.hia.generic-public-buffer-copy-range-capability-observation.v1","V13 generic bulk public witness differs");negatives(j,("chain_consumer_qualified","native_transfer_timing_measured","production_activation","security_or_hash_behavior_probed"),"V13 generic bulk qualification expanded")
    j=report(root,expected,LE64);names.add(LE64);a.require(j["schema"]=="trnm.hia.generic-public-le64-capability.observation.v1" and j["status"]=="PASS_GENERIC_FUNCTIONAL_ONLY","V13 generic LE64 scoped evidence differs")
    j=report(root,expected,MIXED);names.add(MIXED);a.require(j["schema"]=="TRNM-HIA-SCALAR-BORROWED-MIXED-EXPORT-COMPILER-BLOCKER-v1" and j["status"]=="HOLD_NO_REVIEWED_MIXED_SCALAR_BORROWED_BYTE_ABI" and j["physical_arm64_qualified"] is False and j["whole_current_optimizer_qualified"] is False,"V13 compiler mixed-export HOLD differs")
    j=report(root,expected,M17);names.add(M17);a.require(j["schema"]=="trnm.m17.r3.stateless-fixedpoint-component-cost-diagnostic.v1" and j["status"]=="PASS_EXACT_BYTE_PARITY_COMPONENT_COST_ONLY_RESIDUAL_HOLD"
      and j["actual_exact_parity_comparisons"]==9984 and j["actual_matched_groups"]==624 and j["actual_distinct_workloads"]==26
      and j["authority"]=="HOLD","V13 prior pure component diagnostic differs")
    negatives(j,("original_guard_removed_or_weakened","default_activation_changed","owner_filesystem_or_clock_behavior_tested","production_qualification","full_report_cost_blocker_closed","whole_chain_native"),"V13 pure component diagnostic expanded")
    for row in scope["new_role_reports"]:
        n=row["path"];raw=read(root,expected,n);j=a.json_exact(raw)
        a.require(a.identity(raw)==row["identity"] and all(j.get(k)==v for k,v in row["fields"].items()),"V13 exact bounded role report differs");names.add(n)
    for n,row in scope["additional_exact_source_pins"].items():
        a.require(a.full_identity(read(root,expected,n))==row,"V13 exact reviewed independent source differs "+n);names.add(n)
    return names
