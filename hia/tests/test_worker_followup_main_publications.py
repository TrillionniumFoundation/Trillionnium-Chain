"""Combined roots and retained native production controls; no native qualification."""
from __future__ import annotations
import ast,copy,hashlib,json,os,re,shutil,subprocess,tempfile,types,unittest
from pathlib import Path
from hia.platform.executor_profile_source_v1 import publish as original_core
from hia.platform.node_integrated_source_v4 import publish as original_node
ROOT=Path(__file__).resolve().parents[2]
PREFIX="hia/platform/worker_followup_main_profile_source_v1/"
OLD_PREFIX="hia/platform/worker_followup_combined_profile_source_v1/"
D_HEAD="73dd84052af66917fa35d9e193fc95a748272200"
D_TREE="38c23052dad9aa621c67b777946bfa5b6c8c141f"
SOURCE_ORIGINAL_HEAD="059d803645cc4d5c5c185d654ce031dcdb662e48"
SOURCE_ORIGINAL_TREE='487a13061c8cecfd96cdad5b86c4937c5debf906'
BRANCHES=("bounded_root","arm_child_root","subreaper_parent_root","node_parent_root","predecessor_root")
def encoded(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def need(ok,message):
 if not ok:raise ValueError(message)
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def functions(raw):return {n.name:n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
def source(name):return (ROOT/PREFIX/name).read_bytes()
def old_source(name):
 root=Path(os.environ.get("HIA_MAIN_NATIVE_ORIGINAL_ROOT",str(ROOT)))
 env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
 env.update(GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0")
 def git(*args):return subprocess.run(["git","--no-replace-objects","--no-lazy-fetch","-C",str(root),*args],env=env,capture_output=True,check=True,timeout=60).stdout
 need(git("rev-parse",SOURCE_ORIGINAL_HEAD+"^{tree}").decode().strip()==SOURCE_ORIGINAL_TREE,"actual original predecessor tree")
 return git("show",SOURCE_ORIGINAL_HEAD+":"+OLD_PREFIX+name)
def definitions(name,extra=None):
 path=ROOT/PREFIX/name
 scope={"__file__":str(path),"__name__":"finite_combined_control","Path":Path,
        "json":json,"copy":copy,"need":need,"identity":identity,"encoded":encoded,
        "ROOT":ROOT,"PREFIX":PREFIX,"SELF":PREFIX+name}
 scope.update(extra or {})
 exec(compile(ast.Module(body=list(functions(path.read_bytes()).values()),type_ignores=[]),str(path),"exec",dont_inherit=True),scope)
 return scope
def history_fixture():
 path=Path(os.environ.get("HIA_MAIN_HISTORY_SOURCE",str(ROOT/PREFIX/"source_history.py")))
 raw=path.read_bytes();fs=functions(raw)
 names=("canonical","independent_roots","legacy_execution_binding","legacy_contract_binding",
        "legacy_record_binding","predecessor_execution_binding","contract_binding","verify_record")
 assignments={}
 for n in ast.parse(raw).body:
  if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
   try:assignments[n.targets[0].id]=ast.literal_eval(n.value)
   except (ValueError,TypeError):pass
 scope={"Path":Path,"copy":copy,"re":re,"os":os,"need":need,"encoded":encoded,"identity":identity}
 for name in ("HISTORICAL_ORDER","ROLE_ORDER","ORIGINAL_ROLE_ORDER","PREDECESSOR","PREDECESSOR_PROGRAM",
              "LEGACY_VIEW_SCHEMA","LEGACY_CHECK_SCHEMA","LEGACY_TRANSITION","VIEW_SCHEMA",
              "CONTRACT_IDENTITY","ANCHORS","CALLERS"):
  scope[name]=assignments[name]
 exec(compile(ast.Module(body=[fs[n] for n in names],type_ignores=[]),str(path),"exec",dont_inherit=True),scope)
 return scope
def publisher_fixture():
 h=history_fixture()
 p=definitions("publish.py",{"history":types.SimpleNamespace(**h),"BRANCH_KEYS":BRANCHES,
  "portable":original_core.portable,"core":types.SimpleNamespace(fresh=lambda target,*roots:target)})
 return p,h
def observation(h):
 # Explicit source-only typed fixture; none of these temporary paths is executed.
 d_receipt={"argv":["/usr/bin/python3","-I","-B","-S","-X","pycache_prefix=/tmp/trnm-combined-history-pycache-abcdefgh","-c","original","/tmp/D",D_HEAD,"/tmp/C1","/tmp/F","/tmp/E","/tmp/P","/tmp/V"],
 "cwd":"/tmp/D","returncode":0,"stdout":identity(b"fixture"),"stderr":identity(b""),
 "native_execution_repeated":False,"isolated_bytecode_cache":dict.fromkeys(("created_fresh","empty_before","empty_after","removed_after"),True)}
 rows={n:{"bytes":1,"sha256":identity(b"x")["sha256"],"mode":0o644} for n in h["CALLERS"]}
 ordinary={"base_commit":"92bb1ffc7bae2567ec53fc2da89fb618e920a473","base_tree":"e80f77025317dffda2c9063089aa94f8569b5d76","current":copy.deepcopy(rows),
 "default_operation_bodies_unchanged":True,"original_deadline_placement_unchanged":True,"ordinary_runtime_qualified":False}
 genuine_d={"expected_head":D_HEAD,"source_tree":D_TREE,"committed_source_verified":True,
            "file_projection_performed":False,"ordinary_source_relation":ordinary}
 transition=json.loads(old_source("source-transition.json"))
 need(identity(encoded(transition))==h["LEGACY_TRANSITION"]["identity"],"genuine original transition fixture")
 legacy={"schema":h["LEGACY_CHECK_SCHEMA"],"root":"/tmp/predecessor",
 "expected_head":h["PREDECESSOR"]["commit"],"source_tree":h["PREDECESSOR"]["tree"],
 "transition":transition,"transition_identity":h["LEGACY_TRANSITION"]["identity"],
 "committed_source_verified":True,"all_four_source_ancestors_verified":True,"file_projection_performed":False,
 "current_sources":copy.deepcopy(rows),"historical_executions":[copy.deepcopy(d_receipt),copy.deepcopy(d_receipt)],
 "genuine_D_source_contract":copy.deepcopy(genuine_d)}
 stable_legacy=h["legacy_contract_binding"](legacy)
 legacy_record={"actual_source_contract_observation":legacy,"view":{"schema":h["LEGACY_VIEW_SCHEMA"],
 "source_contract":stable_legacy,"historical_root":"/tmp/C1","file_projection_performed":False}}
 receipt={"argv":["/usr/bin/python3","-I","-B","-S","-X",
 "pycache_prefix=/tmp/trnm-main-predecessor-pycache-abcdefgh","-c",h["PREDECESSOR_PROGRAM"],
 "/tmp/predecessor",h["PREDECESSOR"]["commit"],"/tmp/C1","/tmp/F","/tmp/E","/tmp/P","/tmp/V",
 "/tmp/T","/tmp/S","/tmp/D","/tmp/N"],"cwd":"/tmp/predecessor","returncode":0,
 "stdout":identity(encoded(legacy_record)),"stderr":identity(b""),"native_execution_repeated":False,
 "isolated_bytecode_cache":dict.fromkeys(("created_fresh","empty_before","empty_after","removed_after"),True)}
 actual={"root":"/tmp/current","expected_head":"c"*40,"transition_identity":h["CONTRACT_IDENTITY"],
 "committed_source_verified":True,"all_four_source_ancestors_verified":True,"file_projection_performed":False,
 "genuine_predecessor_verified":True,"actual_main_ancestor_verified":True,"genuine_task_directory_ancestor_verified":True,
 "roots":{"predecessor":"/tmp/predecessor"},"predecessor_sources":copy.deepcopy(rows),
 "genuine_predecessor_observations":[copy.deepcopy(legacy_record),copy.deepcopy(legacy_record)],
 "genuine_predecessor_source_contract":copy.deepcopy(stable_legacy),
 "historical_executions":[copy.deepcopy(receipt),copy.deepcopy(receipt)],"current_sources":rows,
 "genuine_D_source_contract":copy.deepcopy(genuine_d)}
 return {"actual_source_contract_observation":actual,"view":{"schema":h["VIEW_SCHEMA"],
 "source_contract":h["contract_binding"](actual),"historical_root":"/tmp/C1","file_projection_performed":False}}
node=types.SimpleNamespace(**definitions("node.py",{"core":original_core,"retained":original_node,"GROUPS":original_node.prior.GROUPS}))


T_NAMES=tuple(["AGENTS.md","config/portability-inventory-v1.json","docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md","hia/components.json","hia/platform/worker_bounded_read_consumer_v1/CONTRACT.md","hia/platform/worker_bounded_read_consumer_v1/__init__.py","hia/platform/worker_bounded_read_consumer_v1/publish.py","hia/platform/worker_bounded_read_consumer_v1/qualify.py","hia/platform/worker_bounded_read_exact_v1/CONTRACT.md","hia/platform/worker_bounded_read_exact_v1/__init__.py","hia/platform/worker_bounded_read_exact_v1/adapter.rs","hia/platform/worker_bounded_read_exact_v1/fixtures/Cargo.toml.in","hia/platform/worker_bounded_read_exact_v1/fixtures/allocation.rs","hia/platform/worker_bounded_read_exact_v1/fixtures/build.rs","hia/platform/worker_bounded_read_exact_v1/fixtures/observations.c","hia/platform/worker_bounded_read_exact_v1/fixtures/original.rs","hia/platform/worker_bounded_read_exact_v1/fixtures/tests.rs","hia/platform/worker_bounded_read_exact_v1/linux_x64.S","hia/platform/worker_bounded_read_exact_v1/native_build.py","hia/platform/worker_bounded_read_exact_v1/qualify.py","hia/platform/worker_bounded_read_exact_v1/step.hepta","hia/tests/test_worker_bounded_read_consumer.py","hia/tests/test_worker_bounded_read_exact_source.py","hia/toolchain.lock.json","hia/tools/toolchain.py","rust-toolchain.toml","scripts/project-preflight.sh","trillionnium/Cargo.lock","trillionnium/Cargo.toml","trillionnium/crates/trnm-worker-agent/Cargo.toml","trillionnium/crates/trnm-worker-agent/build.rs","trillionnium/crates/trnm-worker-agent/build_worker_bounded_read.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_hia.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_tests.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs","trillionnium/crates/trnm-worker-agent/src/main.rs"])
def additional_fixture():
 history_path=Path(os.environ.get("HIA_MAIN_HISTORY_SOURCE",str(ROOT/PREFIX/"source_history.py")))
 actual=functions(history_path.read_bytes())
 assignments={t.id:n.value for n in ast.parse(history_path.read_bytes()).body if isinstance(n,ast.Assign) for t in n.targets if isinstance(t,ast.Name)}
 contract_path=Path(os.environ.get("HIA_MAIN_SOURCE_TRANSITION",str(ROOT/PREFIX/"source-transition.json")))
 raw=contract_path.read_bytes()
 need(identity(raw)==ast.literal_eval(assignments["CONTRACT_IDENTITY"]),"actual source epoch fixture bytes")
 contract=json.loads(raw)
 # Retained v2 data obligation: exact original 274 names; current v3 is tested separately.
 s_names=('.github/workflows/hia-worker-proc-children-v1.yml', 'AGENTS.md', 'config/hia-migration-additions-v2.json', 'config/hia-migration-worker-children-merged-v1.json', 'config/hia-migration-worker-children-v1.json', 'config/hia-migration-worker-subreaper-merged-v1.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'config/portability-inventory-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'hia/components.json', 'hia/platform/bench/main_build.py', 'hia/platform/build.py', 'hia/platform/executor_profile_arm_source_v1/native_components.py', 'hia/platform/executor_profile_arm_source_v1/publish.py', 'hia/platform/executor_profile_source_v1/profile-components-origin.json', 'hia/platform/executor_profile_source_v1/profile-dispatch-origin.json', 'hia/platform/executor_profile_source_v1/publish.py', 'hia/platform/executor_profile_source_v1/source-transition.json', 'hia/platform/executor_profile_source_v1/source_history.py', 'hia/platform/executor_schedule_arm_source_v1/publish.py', 'hia/platform/executor_schedule_source_v1/publish.py', 'hia/platform/executor_schedule_source_v1/source-transition.json', 'hia/platform/executor_schedule_source_v1/source_history.py', 'hia/platform/mempool_durable_node_v1/publish.py', 'hia/platform/node_current_snapshot_v1/README.md', 'hia/platform/node_current_snapshot_v1/qualification_controller.py', 'hia/platform/node_integrated_source_v1/publish.py', 'hia/platform/node_integrated_source_v2/publish.py', 'hia/platform/node_integrated_source_v3/publish.py', 'hia/platform/node_integrated_source_v4/publish.py', 'hia/platform/node_integrated_source_v5/publish.py', 'hia/platform/worker_bounded_read_consumer_v1/CONTRACT.md', 'hia/platform/worker_bounded_read_consumer_v1/__init__.py', 'hia/platform/worker_bounded_read_consumer_v1/publish.py', 'hia/platform/worker_bounded_read_consumer_v1/qualify.py', 'hia/platform/worker_bounded_read_exact_v1/CONTRACT.md', 'hia/platform/worker_bounded_read_exact_v1/__init__.py', 'hia/platform/worker_bounded_read_exact_v1/adapter.rs', 'hia/platform/worker_bounded_read_exact_v1/fixtures/Cargo.toml.in', 'hia/platform/worker_bounded_read_exact_v1/fixtures/allocation.rs', 'hia/platform/worker_bounded_read_exact_v1/fixtures/build.rs', 'hia/platform/worker_bounded_read_exact_v1/fixtures/observations.c', 'hia/platform/worker_bounded_read_exact_v1/fixtures/original.rs', 'hia/platform/worker_bounded_read_exact_v1/fixtures/tests.rs', 'hia/platform/worker_bounded_read_exact_v1/linux_x64.S', 'hia/platform/worker_bounded_read_exact_v1/native_build.py', 'hia/platform/worker_bounded_read_exact_v1/qualify.py', 'hia/platform/worker_bounded_read_exact_v1/step.hepta', 'hia/platform/worker_collector_source_v1/publish.py', 'hia/platform/worker_collector_v1/static_build.py', 'hia/platform/worker_followup_combined_profile_source_v1/README.md', 'hia/platform/worker_followup_combined_profile_source_v1/__init__.py', 'hia/platform/worker_followup_combined_profile_source_v1/arm.py', 'hia/platform/worker_followup_combined_profile_source_v1/node.py', 'hia/platform/worker_followup_combined_profile_source_v1/publish.py', 'hia/platform/worker_followup_combined_profile_source_v1/qualify_subreaper.py', 'hia/platform/worker_followup_combined_profile_source_v1/source-transition.json', 'hia/platform/worker_followup_combined_profile_source_v1/source_history.py', 'hia/platform/worker_followup_combined_profile_source_v1/subreaper.py', 'hia/platform/worker_followup_main_profile_source_v1/README.md', 'hia/platform/worker_followup_main_profile_source_v1/__init__.py', 'hia/platform/worker_followup_main_profile_source_v1/arm.py', 'hia/platform/worker_followup_main_profile_source_v1/node.py', 'hia/platform/worker_followup_main_profile_source_v1/publish.py', 'hia/platform/worker_followup_main_profile_source_v1/qualify_subreaper.py', 'hia/platform/worker_followup_main_profile_source_v1/source-transition.json', 'hia/platform/worker_followup_main_profile_source_v1/source_history.py', 'hia/platform/worker_followup_main_profile_source_v1/subreaper.py', 'hia/platform/worker_group_signal_v1/static_build.py', 'hia/platform/worker_journal_read_framing/static_build.py', 'hia/platform/worker_pidfd_v1/CONTRACT.md', 'hia/platform/worker_pidfd_v1/abi_check.c', 'hia/platform/worker_pidfd_v1/linux_x64.S', 'hia/platform/worker_pidfd_v1/static_build.py', 'hia/platform/worker_pidfd_v1/step.hepta', 'hia/platform/worker_pipe_borrowed_v1/static_build.py', 'hia/platform/worker_pipe_drain/contract.py', 'hia/platform/worker_pipe_drain/original.py', 'hia/platform/worker_proc_arm_source_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_combined_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_combined_v1/source_roster.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_consumer_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_main_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_main_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_main_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_main_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_main_v1/source_roster.py', 'hia/platform/worker_proc_children_aarch64_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_v1/abi_linux_aarch64.S', 'hia/platform/worker_proc_children_aarch64_v1/abi_probe.c', 'hia/platform/worker_proc_children_aarch64_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_v1/static_build.py', 'hia/platform/worker_proc_children_callable_v1/CONTRACT.md', 'hia/platform/worker_proc_children_callable_v1/binding.rs', 'hia/platform/worker_proc_children_callable_v1/static_build.py', 'hia/platform/worker_proc_children_callable_v1/worker_proc_children.h', 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_consumer_v1/binding.rs', 'hia/platform/worker_proc_children_consumer_v1/coexist.py', 'hia/platform/worker_proc_children_consumer_v1/publish.py', 'hia/platform/worker_proc_children_consumer_v1/qualify.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/README.md', 'hia/platform/worker_proc_children_merged_profile_source_v1/__init__.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/arm.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/node.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/publish.py', 'hia/platform/worker_proc_children_merged_profile_source_v1/source-transition.json', 'hia/platform/worker_proc_children_merged_profile_source_v1/source_history.py', 'hia/platform/worker_proc_children_profile_source_v1/README.md', 'hia/platform/worker_proc_children_profile_source_v1/__init__.py', 'hia/platform/worker_proc_children_profile_source_v1/arm.py', 'hia/platform/worker_proc_children_profile_source_v1/node.py', 'hia/platform/worker_proc_children_profile_source_v1/publish.py', 'hia/platform/worker_proc_children_profile_source_v1/source-transition.json', 'hia/platform/worker_proc_children_profile_source_v1/source_history.py', 'hia/platform/worker_proc_children_source_v1/CONTRACT.md', 'hia/platform/worker_proc_children_source_v1/arm-source-additions.json', 'hia/platform/worker_proc_children_source_v1/source-transition.json', 'hia/platform/worker_proc_children_source_v1/source_history.py', 'hia/platform/worker_proc_identity/abi.json', 'hia/platform/worker_proc_identity/adapter_linux_x64.S', 'hia/platform/worker_proc_identity/authoring/generate_emitter.py', 'hia/platform/worker_proc_identity/build.py', 'hia/platform/worker_proc_identity/emitter.hepta', 'hia/platform/worker_proc_identity_consumer_v1/publish.py', 'hia/platform/worker_proc_source_v1/publish.py', 'hia/platform/worker_proc_source_v1/source-transition.json', 'hia/platform/worker_proc_source_v1/source_history.py', 'hia/platform/worker_process_aarch64_v1/elf_binding.py', 'hia/platform/worker_process_aarch64_v1/static_build.py', 'hia/platform/worker_profiles_dual_arch_v1/rebind.py', 'hia/platform/worker_profiles_successor_v6/rebind.py', 'hia/platform/worker_shell_leaf_v1/static_build.py', 'hia/platform/worker_subreaper_consumer_v1/CONTRACT.md', 'hia/platform/worker_subreaper_consumer_v1/authoring.py', 'hia/platform/worker_subreaper_consumer_v1/binding.rs', 'hia/platform/worker_subreaper_consumer_v1/constructor.py', 'hia/platform/worker_subreaper_consumer_v1/controls.py', 'hia/platform/worker_subreaper_consumer_v1/emitter.hepta', 'hia/platform/worker_subreaper_consumer_v1/libc_profile.py', 'hia/platform/worker_subreaper_consumer_v1/oracle.py', 'hia/platform/worker_subreaper_consumer_v1/pidfd_callback_linux_x64.S', 'hia/platform/worker_subreaper_consumer_v1/provenance.py', 'hia/platform/worker_subreaper_consumer_v1/publish.py', 'hia/platform/worker_subreaper_consumer_v1/qualify.py', 'hia/platform/worker_subreaper_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_subreaper_consumer_v1/rust_boundary.rs', 'hia/platform/worker_subreaper_consumer_v1/source_contract.py', 'hia/platform/worker_subreaper_consumer_v1/unwind_return_linux_x64.S', 'hia/platform/worker_subreaper_consumer_v1/verification.py', 'hia/platform/worker_subreaper_install/README.md', 'hia/platform/worker_subreaper_install/abi.json', 'hia/platform/worker_subreaper_install/adapter_linux_x64.S', 'hia/platform/worker_subreaper_install/authoring/generate_emitter.py', 'hia/platform/worker_subreaper_install/build.py', 'hia/platform/worker_subreaper_install/emitter.hepta', 'hia/platform/worker_subreaper_install/libc_profile.py', 'hia/platform/worker_subreaper_install/original.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/README.md', 'hia/platform/worker_subreaper_merged_profile_source_v1/__init__.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/arm.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/coexist.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/node.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/publish.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/qualify_ordinary.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/qualify_subreaper.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/source-transition.json', 'hia/platform/worker_subreaper_merged_profile_source_v1/source_history.py', 'hia/platform/worker_subreaper_merged_profile_source_v1/subreaper.py', 'hia/platform/worker_subreaper_shared/README.md', 'hia/platform/worker_subreaper_shared/adapter_linux_x64.S', 'hia/platform/worker_subreaper_shared/authoring/generate_emitter.py', 'hia/platform/worker_subreaper_shared/build.py', 'hia/platform/worker_subreaper_shared/contract.py', 'hia/platform/worker_subreaper_shared/controls.py', 'hia/platform/worker_subreaper_shared/emitter.hepta', 'hia/platform/worker_subreaper_shared/normal.py', 'hia/platform/worker_subreaper_shared/original.py', 'hia/platform/worker_subreaper_shared/qualify.py', 'hia/platform/worker_subreaper_shared/rust_reference.rs', 'hia/platform/worker_subreaper_shared/verification.py', 'hia/platform/worker_subreaper_shared/worker_subreaper_shared.h', 'hia/platform/worker_waitid_v1/static_build.py', 'hia/qualification/compiler-binding.json', 'hia/src/codec/json_primitives.hepta', 'hia/src/worker_agent/audit_metadata_normalize.hepta', 'hia/src/worker_agent/proc_children.hepta', 'hia/src/worker_agent/proc_identity.hepta', 'hia/tests/__init__.py', 'hia/tests/c_worker_proc_children_callable.c', 'hia/tests/native_support.py', 'hia/tests/node_init_current_test_fixtures.py', 'hia/tests/rust_worker_proc_children.rs', 'hia/tests/rust_worker_proc_children_callable.rs', 'hia/tests/test_bench_emitter_capacity.py', 'hia/tests/test_executor_profile_arm_source_publication.py', 'hia/tests/test_executor_profile_source_epoch.py', 'hia/tests/test_executor_profile_source_publication.py', 'hia/tests/test_migration_external_worker_children_witness_paths.py', 'hia/tests/test_migration_external_worker_subreaper_witness_paths.py', 'hia/tests/test_node_current_snapshot_qualification.py', 'hia/tests/test_node_init_current_test_fixtures.py', 'hia/tests/test_node_integrated_publication_v5.py', 'hia/tests/test_node_merged_rust_binding.py', 'hia/tests/test_subreaper_merged_rust_binding.py', 'hia/tests/test_worker_bounded_read_consumer.py', 'hia/tests/test_worker_bounded_read_exact_source.py', 'hia/tests/test_worker_children_merged_migration_v1.py', 'hia/tests/test_worker_children_migration_v1.py', 'hia/tests/test_worker_followup_combined_profile_source.py', 'hia/tests/test_worker_followup_combined_publications.py', 'hia/tests/test_worker_followup_main_profile_source.py', 'hia/tests/test_worker_followup_main_publications.py', 'hia/tests/test_worker_proc_children.py', 'hia/tests/test_worker_proc_children_aarch64_combined.py', 'hia/tests/test_worker_proc_children_aarch64_consumer.py', 'hia/tests/test_worker_proc_children_aarch64_main.py', 'hia/tests/test_worker_proc_children_callable.py', 'hia/tests/test_worker_proc_children_coexist.py', 'hia/tests/test_worker_proc_children_consumer.py', 'hia/tests/test_worker_proc_children_merged_profile_source.py', 'hia/tests/test_worker_proc_children_profile_source.py', 'hia/tests/test_worker_proc_children_source_history.py', 'hia/tests/test_worker_proc_identity.py', 'hia/tests/test_worker_subreaper_consumer.py', 'hia/tests/test_worker_subreaper_merged_migration_v1.py', 'hia/tests/test_worker_subreaper_merged_profile_source.py', 'hia/toolchain-targets.lock.json', 'hia/toolchain.lock.json', 'hia/tools/check_migration.py', 'hia/tools/direct_target.py', 'hia/tools/ml_dsa_original.py', 'hia/tools/toolchain.py', 'hia/tools/worker_children_merged_migration_v1.py', 'hia/tools/worker_children_migration_v1.py', 'hia/tools/worker_followup_combined_migration_v1.py', 'hia/tools/worker_followup_main_migration_v1.py', 'hia/tools/worker_subreaper_merged_migration_v1.py', 'rust-toolchain.toml', 'scripts/project-preflight.sh', 'trillionnium/Cargo.lock', 'trillionnium/Cargo.toml', 'trillionnium/crates/trnm-executor/Cargo.toml', 'trillionnium/crates/trnm-executor/build.rs', 'trillionnium/crates/trnm-executor/build_profile_native.rs', 'trillionnium/crates/trnm-executor/src/lib.rs', 'trillionnium/crates/trnm-executor/src/profile_native.rs', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_bounded_read.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_pidfd.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64_combined.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64_main.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/main.rs')
 s_modes={n:(contract["source_rules"][n]["current"]["mode"] if n in contract["source_rules"] and contract["source_rules"][n]["current"] is not None else 0o644) for n in s_names}
 t_modes={n:(0o755 if n=="scripts/project-preflight.sh" else 0o644) for n in T_NAMES}
 archive={"bytes":27300,"sha256":"e83ba5d137e7200c0154771fe8d305cc6157bd9ab5257530279dc3d7a4a02bfb"}
 base="trillionnium/crates/trnm-worker-agent/native/"
 t=types.SimpleNamespace(SOURCES=T_NAMES,SOURCE_MODES=t_modes,OUTPUTS=(base+"worker_bounded_read_exact_selfhost.manifest",base+"worker_bounded_read_exact_selfhost.hex"),ARCHIVE=archive)
 s=types.SimpleNamespace(SOURCES=s_names,SOURCE_MODES=s_modes,OUTPUTS=(base+"worker_proc_children_aarch64_combined_direct.manifest",base+"worker_proc_children_aarch64_combined_direct.hex"))
 p=definitions("publish.py",{"bounded":t,"arm_child":s,"pin_shape":original_core.pin_shape,"identities":original_core.identities})
 def rows(module):
  return {n:{**identity(n.encode()),"mode":module.SOURCE_MODES.get(n,0o644)} for n in (*module.SOURCES,*module.OUTPUTS)}
 tr,sr=rows(t),rows(s);head="a"*40
 ti={"source":{"head":head,"tree":"b"*40,"index":identity(b"index"),"flags":identity(b"flags"),"sources":copy.deepcopy(tr)},
  "archive":archive.copy(),"outputs":original_core.identities({n:tr[n] for n in t.OUTPUTS})}
 si={"head":head,"sources":original_core.identities({n:sr[n] for n in s.SOURCES}),"source_modes":s_modes.copy(),
  "outputs":original_core.identities({n:sr[n] for n in s.OUTPUTS}),"output_modes":dict.fromkeys(s.OUTPUTS,0o644),
  "native":{"archive":identity(b"explicit native data fixture")},"committed_sources_verified":True,
  "committed_outputs_verified":True,"native_execution_repeated_by_this_verifier":False,"ordinary_worker_execution_claimed":False}
 return p,head,t,s,tr,sr,ti,si,contract

class CombinedNativeRoutingControls(unittest.TestCase):
 def test_every_public_native_signature_and_call_requires_four_branch_roots(self):
  public={"publish.py":("fresh","admission","snapshot","verify_existing","build"),
   "arm.py":("snapshot","verify_existing","build"),"node.py":("current_dependencies","snapshot","verify_existing","build"),
   "subreaper.py":("snapshot","verify_existing","build"),"qualify_subreaper.py":("arguments","run")}
  calls={"admission","snapshot","current_dependencies","fresh","build","arguments","core.admission","core.fresh",
   "core.verify_existing","arm_epoch.verify_existing","subreaper_epoch.verify_existing","qualification.arguments",
   "history.independent_roots","history.prepare_record","history.verify_record","core.history.verify_record"}
  for file,names in public.items():
   fs=functions(source(file))
   for name in names:
    args=fs[name].args;defaults={a.arg:d for a,d in zip(args.kwonlyargs,args.kw_defaults)}
    self.assertTrue(set(BRANCHES)<=set(defaults),(file,name))
    self.assertTrue(all(defaults[k] is None for k in BRANCHES))
   for fn in fs.values():
    for n in ast.walk(fn):
     if not isinstance(n,ast.Call) or ast.unparse(n.func) not in calls or any(isinstance(a,ast.Starred) for a in n.args):continue
     if file=="publish.py" and fn.name=="fresh" and ast.unparse(n.func)=="core.fresh":
      original=[c for c in ast.walk(functions(old_source(file))["fresh"]) if isinstance(c,ast.Call) and ast.unparse(c.func)=="core.fresh"]
      self.assertEqual(len(original),1)
      class CurrentRootKeys(ast.NodeTransformer):
       def visit_Subscript(self,item):
        item=self.generic_visit(item)
        if isinstance(item.value,ast.Name) and item.value.id=="roots" and isinstance(item.slice,ast.Constant) and type(item.slice.value) is int and item.slice.value in (0,1):item.slice=ast.Constant(value=("current","baseline")[item.slice.value])
        return item
      expected=CurrentRootKeys().visit(copy.deepcopy(original[0]))
      self.assertEqual(ast.dump(n,include_attributes=False),ast.dump(expected,include_attributes=False))
      continue
     actual={k.arg:ast.unparse(k.value) for k in n.keywords if k.arg in BRANCHES}
     prefix="args." if fn.name=="main" else ""
     self.assertEqual(actual,{k:prefix+k for k in BRANCHES},(file,fn.name,ast.unparse(n.func)))
 def test_original_machine_renderer_and_callback_functions_are_retained(self):
  selected={"publish.py":("current_source_modes","current_publication","current_inputs","extra_names","envelope","render_files"),
   "arm.py":("render_files",),"node.py":("rust_binding","render_files","rust_binding_v2","render_files_v2","same_sources"),
   "subreaper.py":("render_files",),"qualify_subreaper.py":("compile_pidfd_fixture",)}
  for file,names in selected.items():
   before,after=functions(old_source(file)),functions(source(file))
   for name in names:self.assertEqual(ast.dump(before[name],include_attributes=False),ast.dump(after[name],include_attributes=False),(file,name))
 def test_actual_original_native_commands_and_all_budgets_are_retained(self):
  for file in ("publish.py","arm.py","node.py","qualify_subreaper.py"):
   name="run" if file=="qualify_subreaper.py" else "build"
   def commands(raw):
    return [ast.dump(n,include_attributes=False) for n in ast.walk(functions(raw)[name]) if isinstance(n,ast.Call)
     and ast.unparse(n.func) in {"command","core.command","execute","original.prepare_dependencies","original.constructor.build","original.compile_fixtures","original.run_concurrency","original.run_typed","compile_pidfd_fixture"}]
   self.assertEqual(commands(old_source(file)),commands(source(file)),file)
 def test_node_current_routes_are_v2_and_subreaper_uses_new_physical_admission(self):
  fs=functions(source("node.py"))
  for name in ("build","verify_existing"):
   calls={ast.unparse(n.func) for n in ast.walk(fs[name]) if isinstance(n,ast.Call)}
   self.assertIn("render_files_v2",calls);self.assertNotIn("render_files",calls)
  for file in ("subreaper.py","qualify_subreaper.py"):
   calls={ast.unparse(n.func) for n in ast.walk(ast.parse(source(file))) if isinstance(n,ast.Call)}
   self.assertNotIn("retained._verify_candidate",calls);self.assertNotIn("source_contract.verify",calls)
  raw=source("arm.py").decode();self.assertNotIn("history.BASELINE_",raw)
  self.assertIn('core.history.HISTORICAL_ROOTS["baseline"]["commit"]',raw)
  self.assertIn('core.history.HISTORICAL_ROOTS["baseline"]["tree"]',raw)
 def test_context_forwards_every_root_and_rejects_aliases_and_overrides(self):
  p,h=publisher_fixture()
  with tempfile.TemporaryDirectory(prefix="trnm-combined-roots-") as temp:
   roots=tuple(Path(temp)/str(i) for i in range(11))
   for root in roots:root.mkdir()
   kw=dict(zip(BRANCHES,roots[6:]))
   ctx=p["context_arguments"](roots[0],"c"*40,*roots[1:6],**kw)
   self.assertEqual(p["context_call"](lambda *a,**k:(a,k),ctx,"output",workers=2),(ctx[:7]+("output",),{**kw,"workers":2}))
   with self.assertRaises(ValueError):p["context_call"](lambda *a,**k:None,ctx,bounded_root=roots[6])
   with self.assertRaises(ValueError):p["context_arguments"](roots[0],"c"*40,*roots[1:6],**{**kw,"bounded_root":roots[0]})
   nested=roots[0]/"nested";nested.mkdir()
   with self.assertRaises(ValueError):p["context_arguments"](roots[0],"c"*40,*roots[1:6],**{**kw,"bounded_root":nested})
 def test_native_output_is_refused_inside_all_ten_roots(self):
  p,h=publisher_fixture()
  with tempfile.TemporaryDirectory(prefix="trnm-combined-roots-") as temp:
   roots=tuple(Path(temp)/str(i) for i in range(11))
   for root in roots:root.mkdir()
   kw=dict(zip(BRANCHES,roots[6:]))
   for root in roots:
    with self.subTest(root=root),self.assertRaises(ValueError):p["fresh"](root/"output",roots[0],*roots[1:6],**kw)
   target=Path(temp)/"external";self.assertEqual(p["fresh"](target,roots[0],*roots[1:6],**kw),target)

 def test_complete_observation_and_typed_source_interval_are_required(self):
  p,h=publisher_fixture();r=observation(h)
  self.assertEqual(p["record_contract"](r),r["view"]["source_contract"])
  h["prepare_record"]=lambda *a,**k:copy.deepcopy(r)
  self.assertEqual(h["verify_record"](record=r),r)
  for key,value in (("committed_source_verified",1),("all_four_source_ancestors_verified",1),("genuine_predecessor_verified",1),("actual_main_ancestor_verified",1),("genuine_task_directory_ancestor_verified",1)):
   bad=copy.deepcopy(r);bad["actual_source_contract_observation"][key]=value
   bad["view"]["source_contract"]=h["contract_binding"](bad["actual_source_contract_observation"])
   with self.subTest(key=key),self.assertRaises(ValueError):p["record_contract"](bad)
  for key,value in (("physical",{"st_ino":37}),("source_tree","d"*40)):
   bad=copy.deepcopy(r);bad["actual_source_contract_observation"][key]=value
   bad["view"]["source_contract"]=h["contract_binding"](bad["actual_source_contract_observation"])
   h["prepare_record"]=lambda *a,_bad=bad,**k:copy.deepcopy(_bad)
   with self.subTest(key=key),self.assertRaises(ValueError):h["verify_record"](record=r)
 def test_ordinary_relation_binds_genuine_D_and_exact_current_callers(self):
  p,h=publisher_fixture();r=observation(h);ctx=(Path("/tmp/current"),"c"*40)
  captured={name:(b"x",{"bytes":1,"sha256":identity(b"x")["sha256"],"mode":0o644}) for name in h["CALLERS"]}
  good=p["ordinary_relationship"](ctx,r,captured)
  self.assertEqual(good["genuine_D_commit"],D_HEAD);self.assertFalse(good["ordinary_runtime_qualified"])
  self.assertFalse(good["old_D_physical_guard_executed_on_current"])
  changed=copy.deepcopy(captured);changed[h["CALLERS"][0]][1]["sha256"]="e"*64
  with self.assertRaises(ValueError):p["ordinary_relationship"](ctx,r,changed)
  for key,value in (("base_commit","f"*40),("ordinary_runtime_qualified",0),("default_operation_bodies_unchanged",1)):
   bad=copy.deepcopy(r);bad["actual_source_contract_observation"]["genuine_D_source_contract"]["ordinary_source_relation"][key]=value
   bad["view"]["source_contract"]=h["contract_binding"](bad["actual_source_contract_observation"])
   with self.subTest(key=key),self.assertRaises(ValueError):p["ordinary_relationship"](ctx,bad,captured)


class CombinedNodeRustBindingControls(unittest.TestCase):
    manifest = b'{"serializer_fixture":true}\n'
    archive = b"serializer-only archive bytes; no native execution\n"
    sources = {
        "hia/platform/worker_followup_main_profile_source_v1/node.py":
            {"bytes": 17, "sha256": "a" * 64, "mode": 0o644},
        "hia/tests/test_worker_followup_main_publications.py":
            {"bytes": 23, "sha256": "b" * 64, "mode": 0o644},
    }

    def binding(self, group, sources=None):
        return node.rust_binding_v2(
            group, self.manifest, self.archive.hex().encode() + b"\n",
            self.sources if sources is None else sources,
        )

    def test_exact_single_constant_transition_in_all_six_groups(self):
        self.assertEqual(len(node.GROUPS), 6)
        digest = hashlib.sha256(self.archive).hexdigest()
        old = ('pub const ARCHIVE_SHA256: &str =\n    "' + digest + '";').encode()
        new = ('pub const ARCHIVE_SHA256: &str = "' + digest + '";').encode()
        for group, _, _, _ in node.GROUPS:
            with self.subTest(group=group):
                previous = node.rust_binding(
                    group, self.manifest, self.archive.hex().encode() + b"\n", self.sources
                )
                current = self.binding(group)
                self.assertEqual(previous.count(old), 1)
                self.assertEqual(current.count(new), 1)
                self.assertEqual(current, previous.replace(old, new, 1))
                self.assertEqual(current.replace(new, old, 1), previous)

    def test_all_abi_values_and_complete_source_rows_preserved(self):
        for group, _, _, _ in node.GROUPS:
            with self.subTest(group=group):
                raw = self.binding(group).decode("ascii")
                for name, body in (
                    ("MANIFEST", self.manifest),
                    ("ARCHIVE", self.archive),
                    ("ARCHIVE_HEX", self.archive.hex().encode() + b"\n"),
                ):
                    self.assertIn(f"pub const {name}_BYTES: usize = {len(body)};", raw)
                    match = re.search(
                        rf'pub const {name}_SHA256: &str =\s*"([0-9a-f]{{64}})";',
                        raw,
                    )
                    self.assertIsNotNone(match)
                    self.assertEqual(match.group(1), hashlib.sha256(body).hexdigest())
                for path, pin in self.sources.items():
                    self.assertEqual(raw.count('"' + path + '"'), 1)
                    self.assertIn('"' + pin["sha256"] + '"', raw)
                self.assertEqual("pub const TOOLCHAIN_COMMIT:" in raw, group == "initialization")

    def test_input_source_order_is_canonical(self):
        reverse = dict(reversed(tuple(self.sources.items())))
        for group, _, _, _ in node.GROUPS:
            with self.subTest(group=group):
                self.assertEqual(self.binding(group), self.binding(group, reverse))

    def test_unknown_group_is_refused(self):
        with self.assertRaises(ValueError):
            self.binding("unowned-archive")

    def test_invalid_source_path_and_identity_are_refused(self):
        group = node.GROUPS[0][0]
        for value in (
            {"../escape.rs": {"bytes": 1, "sha256": "a" * 64, "mode": 0o644}},
            {"/absolute.rs": {"bytes": 1, "sha256": "a" * 64, "mode": 0o644}},
            {"hia/tests/fixture.rs": {"bytes": True, "sha256": "a" * 64, "mode": 0o644}},
            {"hia/tests/fixture.rs": {"bytes": 1, "sha256": "A" * 64, "mode": 0o644}},
            {"hia/tests/fixture.rs": {"bytes": 1, "sha256": "a" * 64, "mode": "0644"}},
            {"hia/tests/fixture.rs": {"bytes": 1, "sha256": "a" * 64, "mode": 0o1000}},
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.binding(group, value)

    def test_original_rustfmt_accepts_all_six_current_bindings(self):
        tool = shutil.which("rustfmt")
        self.assertIsNotNone(tool, "the qualified Rust toolchain must provide rustfmt")
        version = subprocess.run(
            [tool, "--version"], check=False, capture_output=True, timeout=60
        )
        self.assertEqual(version.returncode, 0, version.stderr.decode(errors="replace"))
        with tempfile.TemporaryDirectory(prefix="trnm-node-binding-format-") as temporary:
            paths = []
            for group, _, _, _ in node.GROUPS:
                path = Path(temporary) / (group + ".rs")
                path.write_bytes(self.binding(group))
                paths.append(str(path))
            checked = subprocess.run(
                [tool, "--edition", "2021", "--config", "skip_children=true", "--check", *paths],
                check=False, capture_output=True, timeout=120,
            )
            self.assertEqual(
                checked.returncode, 0,
                (checked.stdout + checked.stderr).decode(errors="replace"),
            )



class CombinedUpstreamPublicationControls(unittest.TestCase):
 def test_all_current_native_snapshots_use_the_explicit_T_S_dependencies(self):
  for file,name,target in (("publish.py","snapshot","current_inputs_v3"),("arm.py","snapshot","core.current_inputs_v3"),("node.py","current_dependencies","core.current_inputs_v3")):
   calls={ast.unparse(n.func) for n in ast.walk(functions(source(file))[name]) if isinstance(n,ast.Call)}
   self.assertIn(target,calls);self.assertNotIn(target.replace("_v3",""),calls)
  raw=source("publish.py").decode()
  for needle in ('bounded.verify_existing(root, head)','context_call(arm_child.verify_existing, context)',
                 'bounded.capture(root, head, True)','module.SOURCE_EPOCH','set(history.SOURCE_NAMES) | set(history.OWN)'):
   self.assertIn(needle,raw)
  for role in ("bounded_read",):
   self.assertIn('upstream.additional_publication("'+role+'", context)',source("coexist.py").decode())
  for role in ("aarch64_child","task_directory_arm","task_directory","children"):
   self.assertIn('upstream.main_current_publication("'+role+'", context)',source("coexist.py").decode())

 def test_complete_actual_source_denominators_and_two_product_protocols(self):
  p,head,t,s,tr,sr,ti,si,contract=additional_fixture()
  self.assertEqual(len(t.SOURCES),36);self.assertEqual(len(s.SOURCES),274)
  for role,result,rows,module in (("bounded_read",ti,tr,t),("aarch64_child",si,sr,s)):
   got=p["additional_publication_rows"](role,result,head,rows)
   self.assertEqual(set(got["sources"]),set(module.SOURCES))
   self.assertEqual(set(got["outputs"]),set(module.OUTPUTS))
   for name in module.OUTPUTS:
    self.assertNotIn(name,contract["source_rules"])
    self.assertNotIn(name,contract["own_paths"])

 def test_T_complete_outputs_head_and_integer_modes_are_required(self):
  p,head,t,s,tr,sr,ti,si,_=additional_fixture()
  edits=(lambda v:v["outputs"].pop(t.OUTPUTS[0]),
   lambda v:v["source"].update(head="b"*40),
   lambda v:v["source"]["sources"].pop(t.SOURCES[0]),
   lambda v:v["source"]["sources"][t.SOURCES[0]].update(mode=True),
   lambda v:v["source"]["sources"][t.SOURCES[0]].update(mode="0644"),
   lambda v:v["archive"].update(bytes=True))
  for edit in edits:
   value=copy.deepcopy(ti);edit(value)
   with self.assertRaises(ValueError):p["additional_publication_rows"]("bounded_read",value,head,tr)

 def test_S_complete_sources_modes_products_and_static_scope_are_required(self):
  p,head,t,s,tr,sr,ti,si,_=additional_fixture()
  edits=(lambda v:v["sources"].pop(s.SOURCES[0]),
   lambda v:v["source_modes"].pop(s.SOURCES[0]),
   lambda v:v["outputs"].pop(s.OUTPUTS[0]),
   lambda v:v["output_modes"].update({s.OUTPUTS[0]:"0644"}),
   lambda v:v["source_modes"].update({s.SOURCES[0]:True}),
   lambda v:v.update(committed_sources_verified=1),
   lambda v:v.update(committed_outputs_verified=False),
   lambda v:v.update(native_execution_repeated_by_this_verifier=True),
   lambda v:v.update(ordinary_worker_execution_claimed=True),
   lambda v:v.update(head="b"*40))
  for edit in edits:
   value=copy.deepcopy(si);edit(value)
   with self.assertRaises(ValueError):p["additional_publication_rows"]("aarch64_child",value,head,sr)

 def test_new_dependency_calls_keep_all_old_roles_and_do_not_swallow_failure(self):
  p,head,t,s,tr,sr,ti,si,_=additional_fixture()
  old={"existing":{"source":"untouched"}};called=[]
  p["context_keywords"]=lambda context:{}
  p["current_inputs"]=lambda root:copy.deepcopy(old)
  def new(role,context):
   called.append((role,context));return {"role":role}
  p["additional_publication"]=new
  context=(Path("/actual/future"),head)
  value=p["current_inputs_v2"](context)
  self.assertEqual(value["existing"],old["existing"])
  self.assertEqual(called,[("bounded_read",context),("aarch64_child",context)])
  self.assertEqual(set(value),{"existing","bounded_read","aarch64_child"})
  def reject(*args):raise ValueError("original provider refusal")
  p["additional_publication"]=reject
  with self.assertRaisesRegex(ValueError,"original provider refusal"):p["current_inputs_v2"](context)


class CurrentMainCompleteUpstreamControls(unittest.TestCase):
 def fixture(self,role):
  names=tuple("hia/control%03d.py"%n for n in range(346))
  count={"aarch64_child":2,"task_directory_arm":6,"task_directory":3,"children":2}[role]
  outputs=tuple("native/"+role+str(n) for n in range(count))
  rows={name:{**identity(b"x"),"mode":0o644} for name in (*names,*outputs)}
  epoch={"bytes":123,"sha256":"a"*64};head="b"*40
  p=definitions("publish.py",{"history":types.SimpleNamespace(CURRENT_SOURCE_COUNT=346,CONTRACT_IDENTITY=epoch),
    "pin_shape":original_core.pin_shape,"identities":lambda values:{n:{k:r[k] for k in ("bytes","sha256")} for n,r in values.items()}})
  value={"head":head,"committed_sources_verified":True,"committed_outputs_verified":True,
   "native_execution_repeated_by_this_verifier":False,"ordinary_worker_execution_claimed":False,
   "sources":{n:identity(b"x") for n in names},"source_modes":dict.fromkeys(names,0o644),
   "outputs":{n:identity(b"x") for n in outputs},"output_modes":dict.fromkeys(outputs,0o644),
   "source_epoch":epoch,"main_source_epoch":epoch,"native":{},"archive":{},"source_state":{},
   "native_archive_count":2 if role=="task_directory_arm" else 1,"file_count":count,
   "whole_worker_qualified":False,"production_activation":False,"genuine_task_directory_ancestor_verified":True}
  return p,value,head,names,outputs,rows

 def test_all_four_main_publications_bind_346_sources_and_full_products(self):
  for role in ("aarch64_child","task_directory_arm","task_directory","children"):
   p,v,head,names,outputs,rows=self.fixture(role)
   with self.subTest(role=role):
    actual=p["main_publication_rows"](role,v,head,names,outputs,rows)
    self.assertEqual(set(actual["sources"]),set(names));self.assertEqual(set(actual["outputs"]),set(outputs))

 def test_source_output_modes_scope_and_complete_roster_refuse(self):
  for role in ("aarch64_child","task_directory_arm","task_directory","children"):
   p,v,head,names,outputs,rows=self.fixture(role)
   for edit in (lambda x:x["sources"].pop(names[0]),lambda x:x["outputs"].pop(outputs[0]),
     lambda x:x["source_modes"].update({names[0]:True}),lambda x:x["output_modes"].update({outputs[0]:"0644"}),
     lambda x:x.update(committed_sources_verified=1),lambda x:x.update(native_execution_repeated_by_this_verifier=True),
     lambda x:x.update(ordinary_worker_execution_claimed=True),lambda x:x.update(head="f"*40)):
    bad=copy.deepcopy(v);edit(bad)
    with self.subTest(role=role),self.assertRaises(ValueError):p["main_publication_rows"](role,bad,head,names,outputs,rows)

 def test_main_epoch_and_archive_counts_are_typed(self):
  for role in ("aarch64_child","task_directory_arm","task_directory","children"):
   p,v,head,names,outputs,rows=self.fixture(role)
   key="main_source_epoch" if role=="task_directory_arm" else "source_epoch"
   bad=copy.deepcopy(v);bad[key]["bytes"]=True
   with self.assertRaises(ValueError):p["main_publication_rows"](role,bad,head,names,outputs,rows)
   if role.startswith("task_directory"):
    for field in ("native_archive_count","file_count","whole_worker_qualified","production_activation"):
     bad=copy.deepcopy(v);bad[field]=True
     with self.subTest(role=role,field=field),self.assertRaises(ValueError):p["main_publication_rows"](role,bad,head,names,outputs,rows)

 def test_source_output_denominators_cannot_be_truncated_or_aliased(self):
  p,v,head,names,outputs,rows=self.fixture("task_directory_arm")
  for ns,outs in ((names[:-1],outputs),(names,outputs[:-1]),(names,(names[0],*outputs[1:]))):
   with self.assertRaises(ValueError):p["main_publication_rows"]("task_directory_arm",v,head,ns,outs,rows)

 def test_actual_v3_inputs_keep_original_three_and_all_new_edges(self):
  p=definitions("publish.py");calls=[];ctx=(Path("/fixture"),"a"*40)
  p["context_keywords"]=lambda context:{}
  p["core"]=types.SimpleNamespace(current_inputs=lambda root:{k:{"retained":k} for k in ("executor","proc","profile")})
  p["additional_publication"]=lambda role,context:calls.append((role,context)) or {"role":role}
  p["main_current_publication"]=lambda role,context:calls.append((role,context)) or {"role":role}
  actual=p["current_inputs_v3"](ctx)
  self.assertEqual(set(actual),{"executor","proc","profile","bounded_read","children","aarch64_child","task_directory_arm","task_directory"})
  self.assertEqual([r[0] for r in calls],["bounded_read","children","aarch64_child","task_directory_arm","task_directory"])
  self.assertTrue(all(context is ctx for role,context in calls))

 def test_actual_v3_propagates_real_provider_refusal(self):
  p=definitions("publish.py");p["context_keywords"]=lambda context:{}
  p["core"]=types.SimpleNamespace(current_inputs=lambda root:{k:{} for k in ("executor","proc","profile")})
  p["additional_publication"]=lambda role,context:{}
  def denied(*args):raise ValueError("actual current provider refusal")
  p["main_current_publication"]=denied
  with self.assertRaisesRegex(ValueError,"actual current provider refusal"):p["current_inputs_v3"]((Path("/fixture"),"a"*40))


if __name__ == "__main__":
    unittest.main()
