"""V14 bounded role validation proposal: no actual replay or compiler promotion."""
from hia.platform.node_initialization_successor_v3 import admission as a
P="hia/qualification/"
MODEL=P+"chain-v10-model-contribution-owner-serde157-20261224/observation.json"
GENERIC=P+"experimental-generic-single-result-mixed-abi-20261224/observation.json"
REQUEST=P+"chain-m00-request-status-experimental-mixed-cross-target-20261224/observation.json"
def read(root,expected,n):
    raw=a.read_regular(root,n)[0]
    a.require(a.identity(raw)==expected[n],"V14 exact bounded current source differs "+n)
    return raw
def report(root,expected,n):return a.json_exact(read(root,expected,n))
def pin(root,expected,n,row):
    raw=read(root,expected,n);a.require(a.identity(raw)=={k:row[k] for k in ("bytes","sha256")},"V14 reported exact source differs "+n)
    if "git_blob" in row:a.require(a.git_blob(raw)==row["git_blob"],"V14 reported Git source differs "+n)
def historical_or_current(root,proof,expected,review,n,row,drift):
    reported={k:row[k] for k in ("bytes","sha256")}
    if n in drift:
        a.require(n in review["modified"] and n in proof["sources"] and review["modified"][n]==drift[n]
          and proof["sources"][n]==reported==drift[n]["before"] and expected[n]==drift[n]["after"],
          "V14 exact historical/current source transition differs "+n)
        read(root,expected,n)
    else:pin(root,expected,n,row)
def negatives(j,keys,label):a.require(all(j[k] is False for k in keys),label)
def verify_model(root,proof,scope,expected,review):
    j=report(root,expected,MODEL);names={MODEL}
    a.require(j["schema"]=="trnm.model-contribution-owner-current-serde157-scoped-observation.v1" and j["status"]=="PASS"
      and j["histories"]==528 and j["commands"]==35509
      and len(j["native_source_inputs"])==145 and len(j["added_explicit_contribution_sources"])==29
      and set(j["added_explicit_contribution_sources"])<=set(j["native_source_inputs"])
      and j["original_production_bodies_changed"] is False and j["original_rust_profile_overridden"] is False,"V14 prior contribution actual source scope differs")
    positives=("actual_model_evidence_admit","actual_model_evolution_admit","final_contribution_inserted","original_pin_evaluators_called","original_tag24_complete_body","public_evaluation_freeze_executed","selected_development_native_pq_disabled")
    a.require(all(j["scope"][k] is True for k in positives),"V14 prior bounded contribution observation differs")
    negatives(j["scope"],("caller_hashes_are_authority","complete_repository_scope","enabled_pq_evaluator_pinning_executed","full_model_loop_qualification","full_tag24_accepted","held_raw_restored","installed_configuration_authority","outer_transactional_atomicity","production_qualification","registered_pilot_retry","runtime_host_model_or_score_proxy","whole_ci_pass","whole_node_replacement"),"V14 prior contribution scope expanded")
    drift=scope["historical_model_contribution_exact_reviewed_current_drift"]
    a.require(set(drift)<=(set(j["native_source_inputs"])|{"trillionnium/Cargo.lock"}),"V14 unknown model source drift")
    for n,row in j["native_source_inputs"].items():historical_or_current(root,proof,expected,review,n,row,drift);names.add(n)
    for n,row in j["added_explicit_contribution_sources"].items():historical_or_current(root,proof,expected,review,n,row,drift);names.add(n)
    historical_or_current(root,proof,expected,review,"trillionnium/Cargo.lock",j["current_workspace_lock"],drift);names.add("trillionnium/Cargo.lock")
    # Only exact prior public sanitized evidence; no histories replay or original
    # broad Rust context reclassification.
    for n,row in scope["model_contribution_published_proof_files"].items():pin(root,expected,n,row);names.add(n)
    a.require(scope["model_contribution_original_broad_rust_context_current_requalified"] is False,"V14 original broad Rust context cannot be reclassified")
    return names
def verify_experimental(root,proof,scope,expected,review):
    g=report(root,expected,GENERIC);r=report(root,expected,REQUEST);names={GENERIC,REQUEST}
    a.require(g["schema"]=="TRNM-HIA-EXPERIMENTAL-GENERIC-SINGLE-RESULT-MIXED-ABI-OBSERVATION-v1" and g["status"]=="PASS_SEPARATE_GENERIC_EXPERIMENTAL_MIXED_SINGLE_RESULT_ABI"
      and g["qualification_scope"]["authority"]=="HOLD" and g["qualification_scope"]["activation"] is None
      and g["actual_result"]["strict_controls"]==47 and g["actual_result"]["ordinary_positive_f0"]==512
      and g["actual_result"]["ordinary_semantic_refusal_f0"]==5 and g["actual_result"]["u8_bool_values"]==512
      and g["actual_result"]["signed_i16_comparisons"]==917504,"V14 generic experimental exact prior evidence differs")
    negatives(g["qualification_scope"],("compiler_source_published_to_upstream","optimizer_qualified","physical_arm64_qualified","pinned_toolchain_replaced","production_activation","request_status_qualified","whole_chain_qualified"),"V14 generic experimental scope expanded")
    a.require(g["qualification_scope"]["new_explicit_profile_only"] is True and g["qualification_scope"]["old_byte_only_and_stock_scalar_refusal_and_source_preserved"] is True and g["qualification_scope"]["multi_result_scalar_not_admitted"] is True,"V14 original stock refusal changed")
    a.require(len(g["new_source_only"])==6,"V14 generic experimental source roster differs")
    for name,row in g["new_source_only"].items():
        a.require("/" not in name and name in ("fixture.rs","generic.hepta","hia_program_llvm_mixed_probe.py","oracle.rs","replay.rs","test_mixed_probe.py"),"V14 unreviewed experimental source")
        n=GENERIC.removesuffix("observation.json")+"source/"+name;pin(root,expected,n,row);names.add(n)
    a.require(r["schema"]=="TRNM-HIA-EXPERIMENTAL-MIXED-REQUEST-STATUS-FULL-CROSS-TARGET-OBSERVATION-v1" and r["status"]=="PASS_SEPARATE_EXPERIMENTAL_MIXED_REQUEST_STATUS_FULL_ORIGINAL_PUBLIC_CORPUS"
      and r["qualification_scope"]["authority"]=="HOLD" and r["qualification_scope"]["activation"] is None
      and len(r["current_hia_source_identities"])==17 and len(r["current_original_rust_source_projection"])==91
      and r["actual_result"]["public_scalar_domain_pairs"]==69696 and r["actual_result"]["numeric_abi_boundary_count_each_backend"]==12
      and r["experimental_generic_predecessor"]["generic_observation_sha256"]==expected[GENERIC]["sha256"]
      and r["experimental_generic_predecessor"]["module_sha256"]==g["new_source_only"]["hia_program_llvm_mixed_probe.py"]["sha256"],"V14 experimental RequestStatus exact prior role differs")
    negatives(r["qualification_scope"],("native_ordinary_selected_consumer_qualified","optimizer_qualified","physical_arm64_qualified","pinned_toolchain_replaced","production_activation","whole_chain_qualified"),"V14 stock pinned ARM scope expanded")
    a.require(r["qualification_scope"]["stock_pinned_arm_byte_hold"] is True and r["qualification_scope"]["experimental_mixed_profile_only"] is True and r["qualification_scope"]["old_byte_only_refusal_unchanged"] is True,"V14 stock refusal changed")
    drift=scope["historical_experimental_request_status_exact_reviewed_current_drift"]
    a.require(set(drift)<=(set(r["current_hia_source_identities"])|set(r["current_original_rust_source_projection"])),"V14 unknown experimental RequestStatus current drift")
    for key in ("current_hia_source_identities","current_original_rust_source_projection"):
        for n,row in r[key].items():historical_or_current(root,proof,expected,review,n,row,drift);names.add(n)
    a.require(scope["experimental_compiler_is_current_pinned_toolchain"] is False and scope["experimental_evidence_is_physical_arm_qualification"] is False,"V14 experimental evidence cannot be current compiler/physical claim")
    return names

M06=P+"chain-v10-m06-named-model-readback-serde157-20261224/observation.json"
def verify_m06_report_only(root,proof,scope,expected,review):
    j=report(root,expected,M06);names={M06}
    a.require(j["schema"]=="trnm.m06.current-named-immutable-model-readback-observation.v1"
      and j["status"]=="PASS_FOUR_ORDINARY_NAMED_TESTS"
      and len(j["added_public_test_and_adapter_sources"])==74 and j["handoff_original_fixed_fixture_histories"]==24
      and j["snapshot_named_native_calls"]==119 and j["snapshot_original_deterministic_panel_rows"]==122
      and j["snapshot_original_outside_private_abi_rows"]==3,"V14 historical M06 public ordinary observation differs")
    negatives(j["source_scope"],("direct_named_installability","held_raw_restored","independent_model_loop_qualification","ordinary_installed_cold_recovery","production_installation","registered_trial_retry","sealed_descriptor_qualification","whole_node_qualification"),"V14 historical M06 report-only scope expanded")
    overlap=set(j["added_public_test_and_adapter_sources"])&set(proof["sources"])
    a.require(len(overlap)==17 and scope["historical_m06_exact_prior_source_intersection"]==sorted(overlap)
      and len(set(j["added_public_test_and_adapter_sources"])-overlap)==57,"V14 historical M06 exact prior source intersection differs")
    for n in overlap:
        row=j["added_public_test_and_adapter_sources"][n]
        a.require(proof["sources"][n]=={k:row[k] for k in ("bytes","sha256")} and expected[n]==proof["sources"][n],"V14 historical M06 prior source changed")
        pin(root,expected,n,row);names.add(n)
    pin(root,expected,"trillionnium/Cargo.lock",j["current_workspace_lock"]);names.add("trillionnium/Cargo.lock")
    a.require(scope["historical_m06_unbound_original_source_count"]==57 and scope["historical_m06_original_broad_context_current_requalified"] is False and scope["historical_m06_sealed_descriptor_qualified"] is False,"V14 other M06 scope cannot be promoted")
    return names

M12=P+"m12-node-development-payment-report-facade-current-v1-20261224/observation.json"
def verify_m12(root,proof,scope,expected,review):
    j=report(root,expected,M12);names={M12}
    a.require(j["schema"]=="trnm.hia.m12-native-task-evidence-development-report-facade-current-v1"
      and j["source_patch_sha256"]=="edb9a33b7bacdf0c1481e3cc77aca839acc89ea9e5cf3ffc36b3df0eb3a4545e"
      and j["actual"]["result"]=="PASS" and j["actual"]["cargo_exit"]==0 and j["actual"]["test_passed"]==2
      and j["actual"]["test_failed"]==0 and j["actual"]["full_original_report_byte_comparisons"]==9
      and j["actual"]["immutable_identity_checks"]==9 and j["actual"]["selected_present_typed_callbacks"]==6
      and j["actual"]["absent_null_callbacks_not_invoked"]==3 and j["actual"]["selected_refusal_checks"]==12,
      "V14 M12 prior actual scoped development report differs")
    negatives(j["remaining"],("global_components_changed","node_integration_complete","ordinary_default_native_selected","owner_authority","production_activation","retirement_accepted"),"V14 M12 report development role expanded")
    a.require(j["remaining"]["outer_development_facade_qualified"] is True,"V14 outer development report qualification absent")
    a.require(set(j["source_pins"])=={"trillionnium/crates/trnm-pon-node/src/store/demand_evidence.rs","trillionnium/crates/trnm-pon-node/tests/native_demand_evidence.rs"},"V14 exact M12 source roster differs")
    for n,row in j["source_pins"].items():
        a.require(n in review["modified"] and proof["sources"][n]==review["modified"][n]["before"] and proof["sources"][n]["sha256"]==row["original_sha256"]
          and proof["tree"][n][2]==row["original_git_blob"] and expected[n]==review["modified"][n]["after"]
          and expected[n]["sha256"]==row["candidate_sha256"] and a.git_blob(read(root,expected,n))==row["candidate_git_blob"],"V14 exact M12 source patch prior/current differs "+n);names.add(n)
    n="trillionnium/Cargo.lock";a.require(expected[n]["sha256"]==j["dependencies"]["current_workspace_lock_sha256"],"V14 M12 original lock differs");read(root,expected,n);names.add(n)
    # This report is the prior actual synthetic fixture with three explicit
    # typed callback backend selections, never an actual owner mutation.
    return names

TYPED_LE64=P+"hia-generic-public-le64-f33d8da-20261224/future-typed-le64-capability-blocker.json"
def verify_typed_le64_hold(root,expected):
    j=report(root,expected,TYPED_LE64)
    a.require(j["schema"]=="trnm.hia.future-typed-le64-buffer-capability-blocker.v1" and j["status"]=="HOLD_REQUIRES_SEPARATE_REVIEWED_CORE_AND_COMPILER_LINEAGE","V14 future typed LE64 HOLD differs")
    negatives(j,("actual_new_implementation","actual_new_opcode","actual_new_backend","compiler_or_guard_changed","pinned_compiler_replaced","upstream_branch_changed","production_activation","performance_acceptance","whole_chain_native"),"V14 typed LE64 capability is not current implementation")
    return {TYPED_LE64}

GRAPH=P+"current-cargo-graph-v55/observation.json"
def verify_graph(root,proof,scope,expected,review):
    j=report(root,expected,GRAPH);names={GRAPH}
    a.require(j["schema"]=="trnm.current-cargo-graph-observation.v55"
      and j["status"]=="CURRENT_V55_WORKSPACE_AND_FUZZ_LOCKED_METADATA_PASS_NOT_NATIVE_QUALIFICATION"
      and j["mode"]=="local" and j["hosted_interval"] is None
      and len(j["graphs"])==8 and sum(j["target_files_bound"].values())==3580 and len(j["registry_archives"]["union"])==165,
      "V14 current V55 graph-only qualification differs")
    negatives(j,("native_execution_qualified","fuzz_execution_qualified","physical_arm64_qualified","production_activation","whole_chain_native","security_native_parity_qualified_by_this_metadata_report"),"V14 V55 metadata is not runtime qualification")
    delta=j["target_transition"];n="trillionnium/crates/trnm-pon-node/tests/native_demand_evidence.rs"
    a.require(set(delta)=={n} and expected[n]=={k:delta[n]["current"][k] for k in ("bytes","sha256")}
      and proof["sources"][n]=={k:delta[n]["old"][k] for k in ("bytes","sha256")},"V14 V55 exact sole target source transition differs")
    a.require(j["source_binding"]["current"]==j["source_binding"]["historical"] and len(j["source_binding"]["current"])==34 and len(j["source_binding"]["runners"])==5,"V14 V55 exact unchanged manifest/lock documents or runner roster differs")
    # V55 actual raw metadata observation supplies the exact five current
    # runners, 34 unchanged documents and sole target-byte transition. The
    # preceding V54 public projection supplies the retained target/source
    # byte map, with the exact byte-preserving workflow relocation.
    oldpath=P+"current-cargo-graph-v54/observation.json"
    old=report(root,expected,oldpath);names.add(oldpath)
    oldrows=old["isolated_tracked_source_projection"]["identities"]
    a.require(len(oldrows)==556,"V14 prior exact V54 source projection differs")
    rows={p:{k:v[k] for k in ("bytes","sha256","git_blob")} for p,v in oldrows.items()}
    former=".github/workflows/hia-current-cargo-graph-v54.yml"
    archived=P+"current-cargo-graph-v54/historical-workflow.yml"
    a.require(former in rows and archived not in rows,"V14 V54 exact historical relocation absent")
    rows[archived]=rows.pop(former);rows[n]=delta[n]["current"]
    for p,v in j["source_binding"]["current"].items():a.require(rows[p]==v,"V14 V55 unchanged source document differs")
    for p,v in j["source_binding"]["runners"].items():
        a.require(p not in rows,"V14 V55 runner already present in prior projection");rows[p]=v
    a.require(rows==scope["v55_exact_current_graph_source_pins"] and len(rows)==scope["v55_exact_current_graph_source_count"],"V14 exact current V55 retained/changed source union differs")
    for p,row in rows.items():pin(root,expected,p,row);names.add(p)
    return names
def verify(root,proof,scope,expected,review):
    names=verify_model(root,proof,scope,expected,review)
    names.update(verify_experimental(root,proof,scope,expected,review))
    names.update(verify_m06_report_only(root,proof,scope,expected,review))
    names.update(verify_m12(root,proof,scope,expected,review))
    names.update(verify_typed_le64_hold(root,expected))
    names.update(verify_graph(root,proof,scope,expected,review))
    for row in scope["new_role_reports"]:
        n=row["path"];raw=read(root,expected,n);j=a.json_exact(raw)
        a.require(a.identity(raw)==row["identity"] and all(j.get(k)==v for k,v in row["fields"].items()),"V14 exact bounded role report differs");names.add(n)
    for n,row in scope["additional_exact_source_pins"].items():
        a.require(a.full_identity(read(root,expected,n))==row,"V14 exact reviewed independent source differs "+n);names.add(n)
    return names
