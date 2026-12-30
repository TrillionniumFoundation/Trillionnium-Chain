"""Actual main TaskDirectory source admission; old K/J readers remain unchanged."""
from __future__ import annotations
import ast,hashlib,json,os,re,stat,subprocess,sys,types,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
PREFIX="hia/platform/worker_task_directory_aarch64_consumer_v1/"
NATIVE_PREFIX="hia/platform/worker_task_directory_aarch64_v1/"
OLD_PREFIX="hia/platform/worker_task_directory_consumer_v1/"
CHILD_PREFIX="hia/platform/worker_proc_children_aarch64_v1/"
CRATE="trillionnium/crates/trnm-worker-agent/"
PARENT="196c6d24f0e1ff1520eb36b8b65d4f0fb9a37e6a"
PARENT_TREE="33a22a002571b5fe72554c18e383d6ae03aabcf0"
BACKEND="d21bd17a3d06a4d94c2ef3208afa6227aaae0d56e62f0d7325ca3b333ef3d95c"
PARENT_CONTRACT={"bytes":14834,"sha256":"711b07d4ea938558e00d71bebe14c9983845bd1c976608095c9298510dfb7c52"}
DIRECTORY_ARCHIVE={"bytes":80732,"sha256":"ed44c755c02f84ef2d41bbd9b9efdd18acfa6e5717bd77267dfae5afd0d4090c"}
DIRECTORY_MEMBERS={"td-arm-step.o":{"bytes":74696,"sha256":"89a4c4f2214b49ab8472df7842373e35a8f8677ef9fec93d34dbbefef3a23359"},"td-arm-abi.o":{"bytes":1768,"sha256":"c8e2888d2ebc9f69b2e5ad5e05e815c3f6b17a2e2ff0a6824a94143af4fa6d80"},"td-arm-sys.o":{"bytes":3872,"sha256":"3e11b846e08698f7352dd11ffdf085d7605847a9a3cc4aadf82fae10f250a080"}}
CHILD_ARCHIVE={"bytes":65424,"sha256":"b9a2f583fb32d8871c8244b2ccd61fda0cd7a4a890f86958058432af76e71720"}
CHILD_MEMBERS={"child-arm.o":{"bytes":64048,"sha256":"7659a042c50523d6bdd460e089ad6a0d0b1b81f8082d79a2b8b6f4f8f0d71a80"},"child-abi.o":{"bytes":1096,"sha256":"b75b1e8dc1024017c5ae9fed23d528438b3781a4c999957f372949ecf980c5c3"}}
PUBLIC="trnm_worker_task_directory_aarch64_hia_v1"
STEP="trnm_worker_task_directory_aarch64_step_v1"
BORROWED="trnm_worker_task_directory_aarch64_borrowed_v1"
CHILD_PUBLIC="trnm_worker_proc_children_hia_v1"
CHILD_BORROWED="trnm_worker_proc_children_borrowed_aarch64_v1"
PROOF="hia/platform/worker_process_aarch64_v1/elf_binding.py"
ARCHIVES="hia/platform/worker_process_aarch64_v1/static_build.py"
OUTPUT_GROUPS={
 "directory":(CRATE+"native/worker_task_directory_aarch64_current.hex",CRATE+"native/worker_task_directory_aarch64_current.manifest",CRATE+"native/worker_task_directory_aarch64_current_binding.rs"),
 "child":(CRATE+"native/worker_task_directory_child_aarch64_current.hex",CRATE+"native/worker_task_directory_child_aarch64_current.manifest",CRATE+"native/worker_task_directory_child_aarch64_current_binding.rs")}
OUTPUTS=tuple(name for group in OUTPUT_GROUPS.values() for name in group)
PHYSICAL=("st_dev","st_ino","st_mode","st_nlink","st_uid","st_gid","st_size","st_mtime_ns","st_ctime_ns")
MAIN_PREFIX='hia/platform/worker_task_directory_aarch64_main_v1/'
OWN=('hia/platform/worker_task_directory_aarch64_main_v1/README.md', 'hia/platform/worker_task_directory_aarch64_main_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_main_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_main_v1/publish.py', 'hia/platform/worker_task_directory_aarch64_main_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_aarch64_main_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_main_v1/test_source.py', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64_main.rs')
K_HEAD='9a6b6b2cd2525c99b25f5790d045c342e989b948'
K_TREE='1aa33831888021f613f8946bcce2d5b24e682388'
EPOCH_PATH='hia/platform/worker_followup_main_profile_source_v1/source-transition.json'
HISTORY_PATH='hia/platform/worker_followup_main_profile_source_v1/source_history.py'
LEGACY_SOURCES=('.github/workflows/hia-worker-proc-children-v1.yml', 'AGENTS.md', 'config/portability-inventory-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'hia/components.json', 'hia/platform/node_directory_names_v1/CONTRACT.md', 'hia/platform/node_directory_names_v1/linux_x64.S', 'hia/platform/node_directory_names_v1/step.hepta', 'hia/platform/worker_proc_children_aarch64_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_consumer_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_v1/abi_linux_aarch64.S', 'hia/platform/worker_proc_children_aarch64_v1/abi_probe.c', 'hia/platform/worker_proc_children_aarch64_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_v1/static_build.py', 'hia/platform/worker_proc_children_callable_v1/CONTRACT.md', 'hia/platform/worker_proc_children_callable_v1/binding.rs', 'hia/platform/worker_proc_children_callable_v1/static_build.py', 'hia/platform/worker_proc_children_callable_v1/worker_proc_children.h', 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_consumer_v1/binding.rs', 'hia/platform/worker_proc_children_consumer_v1/coexist.py', 'hia/platform/worker_proc_children_consumer_v1/publish.py', 'hia/platform/worker_proc_children_consumer_v1/qualify.py', 'hia/platform/worker_process_aarch64_v1/elf_binding.py', 'hia/platform/worker_process_aarch64_v1/static_build.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_consumer_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/directory.rs', 'hia/platform/worker_task_directory_aarch64_consumer_v1/ordinary_support.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/publish.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_consumer_v1/test_source.py', 'hia/platform/worker_task_directory_aarch64_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_v1/abi_probe.c', 'hia/platform/worker_task_directory_aarch64_v1/abi_protocol.c', 'hia/platform/worker_task_directory_aarch64_v1/compiler_entry.py', 'hia/platform/worker_task_directory_aarch64_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_v1/elf_controls.py', 'hia/platform/worker_task_directory_aarch64_v1/extent_probe.c', 'hia/platform/worker_task_directory_aarch64_v1/generate_segmented.py', 'hia/platform/worker_task_directory_aarch64_v1/linux_aarch64.S', 'hia/platform/worker_task_directory_aarch64_v1/qualify.py', 'hia/platform/worker_task_directory_aarch64_v1/segmented_step.hepta', 'hia/platform/worker_task_directory_aarch64_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_v1/static_build.py', 'hia/platform/worker_task_directory_aarch64_v1/step_abi_aarch64.S', 'hia/platform/worker_task_directory_aarch64_v1/test_source.py', 'hia/platform/worker_task_directory_consumer_v1/CONTRACT.md', 'hia/platform/worker_task_directory_consumer_v1/__init__.py', 'hia/platform/worker_task_directory_consumer_v1/coexist.py', 'hia/platform/worker_task_directory_consumer_v1/contract.py', 'hia/platform/worker_task_directory_consumer_v1/directory.rs', 'hia/platform/worker_task_directory_consumer_v1/fixtures/adapter_native.rs', 'hia/platform/worker_task_directory_consumer_v1/native_build.py', 'hia/platform/worker_task_directory_consumer_v1/publish.py', 'hia/platform/worker_task_directory_consumer_v1/qualify.py', 'hia/platform/worker_task_directory_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_consumer_v1/source-transition.json', 'hia/src/codec/json_primitives.hepta', 'hia/src/worker_agent/audit_metadata_normalize.hepta', 'hia/src/worker_agent/proc_children.hepta', 'hia/src/worker_agent/proc_identity.hepta', 'hia/tests/__init__.py', 'hia/tests/c_worker_proc_children_callable.c', 'hia/tests/native_support.py', 'hia/tests/node_directory_names_native.rs', 'hia/tests/node_directory_names_step.c', 'hia/tests/node_directory_names_transport.c', 'hia/tests/node_directory_names_wrapper.rs', 'hia/tests/rust_worker_proc_children.rs', 'hia/tests/rust_worker_proc_children_callable.rs', 'hia/tests/test_worker_proc_children.py', 'hia/tests/test_worker_proc_children_aarch64_consumer.py', 'hia/tests/test_worker_proc_children_callable.py', 'hia/tests/test_worker_proc_children_coexist.py', 'hia/tests/test_worker_proc_children_consumer.py', 'hia/tests/test_worker_proc_identity.py', 'hia/tests/test_worker_task_directory_consumer.py', 'hia/toolchain-targets.lock.json', 'hia/toolchain.lock.json', 'hia/tools/direct_target.py', 'hia/tools/toolchain.py', 'rust-toolchain.toml', 'scripts/project-preflight.sh', 'trillionnium/Cargo.lock', 'trillionnium/Cargo.toml', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_aarch64_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/main.rs')
LEGACY_SOURCE_MODES={'.github/workflows/hia-worker-proc-children-v1.yml': 420, 'AGENTS.md': 420, 'config/portability-inventory-v1.json': 420, 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md': 420, 'hia/components.json': 420, 'hia/platform/node_directory_names_v1/CONTRACT.md': 420, 'hia/platform/node_directory_names_v1/linux_x64.S': 420, 'hia/platform/node_directory_names_v1/step.hepta': 420, 'hia/platform/worker_proc_children_aarch64_consumer_v1/CONTRACT.md': 420, 'hia/platform/worker_proc_children_aarch64_consumer_v1/__init__.py': 420, 'hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py': 420, 'hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py': 420, 'hia/platform/worker_proc_children_aarch64_v1/CONTRACT.md': 420, 'hia/platform/worker_proc_children_aarch64_v1/__init__.py': 420, 'hia/platform/worker_proc_children_aarch64_v1/abi_linux_aarch64.S': 420, 'hia/platform/worker_proc_children_aarch64_v1/abi_probe.c': 420, 'hia/platform/worker_proc_children_aarch64_v1/qualify.py': 420, 'hia/platform/worker_proc_children_aarch64_v1/static_build.py': 420, 'hia/platform/worker_proc_children_callable_v1/CONTRACT.md': 420, 'hia/platform/worker_proc_children_callable_v1/binding.rs': 420, 'hia/platform/worker_proc_children_callable_v1/static_build.py': 420, 'hia/platform/worker_proc_children_callable_v1/worker_proc_children.h': 420, 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md': 420, 'hia/platform/worker_proc_children_consumer_v1/binding.rs': 420, 'hia/platform/worker_proc_children_consumer_v1/coexist.py': 420, 'hia/platform/worker_proc_children_consumer_v1/publish.py': 420, 'hia/platform/worker_proc_children_consumer_v1/qualify.py': 420, 'hia/platform/worker_process_aarch64_v1/elf_binding.py': 420, 'hia/platform/worker_process_aarch64_v1/static_build.py': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/CONTRACT.md': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/__init__.py': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/contract.py': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/directory.rs': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/ordinary_support.py': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/publish.py': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/qualify_ordinary.py': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/source-transition.json': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/test_source.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/CONTRACT.md': 420, 'hia/platform/worker_task_directory_aarch64_v1/__init__.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/abi_probe.c': 420, 'hia/platform/worker_task_directory_aarch64_v1/abi_protocol.c': 420, 'hia/platform/worker_task_directory_aarch64_v1/compiler_entry.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/contract.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/elf_controls.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/extent_probe.c': 420, 'hia/platform/worker_task_directory_aarch64_v1/generate_segmented.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/linux_aarch64.S': 420, 'hia/platform/worker_task_directory_aarch64_v1/qualify.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/segmented_step.hepta': 420, 'hia/platform/worker_task_directory_aarch64_v1/source-transition.json': 420, 'hia/platform/worker_task_directory_aarch64_v1/static_build.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/step_abi_aarch64.S': 420, 'hia/platform/worker_task_directory_aarch64_v1/test_source.py': 420, 'hia/platform/worker_task_directory_consumer_v1/CONTRACT.md': 420, 'hia/platform/worker_task_directory_consumer_v1/__init__.py': 420, 'hia/platform/worker_task_directory_consumer_v1/coexist.py': 420, 'hia/platform/worker_task_directory_consumer_v1/contract.py': 420, 'hia/platform/worker_task_directory_consumer_v1/directory.rs': 420, 'hia/platform/worker_task_directory_consumer_v1/fixtures/adapter_native.rs': 420, 'hia/platform/worker_task_directory_consumer_v1/native_build.py': 420, 'hia/platform/worker_task_directory_consumer_v1/publish.py': 420, 'hia/platform/worker_task_directory_consumer_v1/qualify.py': 420, 'hia/platform/worker_task_directory_consumer_v1/qualify_ordinary.py': 420, 'hia/platform/worker_task_directory_consumer_v1/source-transition.json': 420, 'hia/src/codec/json_primitives.hepta': 420, 'hia/src/worker_agent/audit_metadata_normalize.hepta': 420, 'hia/src/worker_agent/proc_children.hepta': 420, 'hia/src/worker_agent/proc_identity.hepta': 420, 'hia/tests/__init__.py': 420, 'hia/tests/c_worker_proc_children_callable.c': 420, 'hia/tests/native_support.py': 420, 'hia/tests/node_directory_names_native.rs': 420, 'hia/tests/node_directory_names_step.c': 420, 'hia/tests/node_directory_names_transport.c': 420, 'hia/tests/node_directory_names_wrapper.rs': 420, 'hia/tests/rust_worker_proc_children.rs': 420, 'hia/tests/rust_worker_proc_children_callable.rs': 420, 'hia/tests/test_worker_proc_children.py': 420, 'hia/tests/test_worker_proc_children_aarch64_consumer.py': 420, 'hia/tests/test_worker_proc_children_callable.py': 420, 'hia/tests/test_worker_proc_children_coexist.py': 420, 'hia/tests/test_worker_proc_children_consumer.py': 420, 'hia/tests/test_worker_proc_identity.py': 420, 'hia/tests/test_worker_task_directory_consumer.py': 420, 'hia/toolchain-targets.lock.json': 420, 'hia/toolchain.lock.json': 420, 'hia/tools/direct_target.py': 420, 'hia/tools/toolchain.py': 420, 'rust-toolchain.toml': 420, 'scripts/project-preflight.sh': 493, 'trillionnium/Cargo.lock': 420, 'trillionnium/Cargo.toml': 420, 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs': 420, 'trillionnium/crates/trnm-worker-agent/Cargo.toml': 420, 'trillionnium/crates/trnm-worker-agent/build.rs': 420, 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs': 420, 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs': 420, 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory.rs': 420, 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_aarch64_hia.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_tests.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/main.rs': 420}
LEGACY_ADDED=('hia/platform/worker_task_directory_aarch64_consumer_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_consumer_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/directory.rs', 'hia/platform/worker_task_directory_aarch64_consumer_v1/ordinary_support.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/publish.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_consumer_v1/test_source.py', 'hia/platform/worker_task_directory_aarch64_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_v1/abi_probe.c', 'hia/platform/worker_task_directory_aarch64_v1/abi_protocol.c', 'hia/platform/worker_task_directory_aarch64_v1/compiler_entry.py', 'hia/platform/worker_task_directory_aarch64_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_v1/elf_controls.py', 'hia/platform/worker_task_directory_aarch64_v1/extent_probe.c', 'hia/platform/worker_task_directory_aarch64_v1/generate_segmented.py', 'hia/platform/worker_task_directory_aarch64_v1/linux_aarch64.S', 'hia/platform/worker_task_directory_aarch64_v1/qualify.py', 'hia/platform/worker_task_directory_aarch64_v1/segmented_step.hepta', 'hia/platform/worker_task_directory_aarch64_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_v1/static_build.py', 'hia/platform/worker_task_directory_aarch64_v1/step_abi_aarch64.S', 'hia/platform/worker_task_directory_aarch64_v1/test_source.py', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_aarch64_hia.rs')
ADDED=OWN
OWNER_PATHS=(CRATE+'Cargo.toml',CRATE+'build.rs',CRATE+'src/command_runtime_exec.rs')
SCOPE={'whole_worker_qualified': False, 'production_activation': False, 'ordinary_worker_execution_claimed': False, 'native_execution_repeated_by_static_verifier': False}
BRANCH_KEYS=('bounded_root','arm_child_root','subreaper_parent_root','node_parent_root','predecessor_root')
CLI_KEYS=('root','head','baseline-root','source-parent-root','incoming-root','publication-parent-root','subreaper-root','bounded-root','arm-child-root','subreaper-parent-root','node-parent-root','predecessor-root')
_CONFIGURATION=json.loads((Path(__file__).resolve().parent/'source-transition.json').read_bytes())
SOURCES=tuple(_CONFIGURATION['sources'])
SOURCE_MODES=dict(_CONFIGURATION['source_modes'])

def require(ok,message):
 if not ok:raise ValueError("Worker ARM task-directory current: "+message)

def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def encoded(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def state(value):return [getattr(value,name) for name in PHYSICAL]

def read(path,maximum=32<<20):
 path=Path(path)
 require(path.is_absolute() and path.resolve(strict=True)==path,"canonical source file")
 before=path.lstat();held=state(before)
 require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=maximum,"bounded single source inode")
 with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC),"rb") as stream:
  require(state(os.fstat(stream.fileno()))==held,"source changed before read")
  raw=stream.read(maximum+1)
  require(len(raw)==before.st_size and state(os.fstat(stream.fileno()))==held,"source changed during read")
 require(state(path.lstat())==held and path.resolve(strict=True)==path,"source path changed during read")
 return raw,{**identity(raw),"mode":stat.S_IMODE(before.st_mode),"physical":held}

def save(path,raw):
 path=Path(path)
 with path.open("xb") as stream:
  stream.write(raw);stream.flush();os.fchmod(stream.fileno(),0o644);os.fsync(stream.fileno())
 require(read(path)[0]==raw,"complete external output readback")
 return {"path":str(path),**identity(raw)}

def environment():
 env={k:v for k,v in os.environ.items() if not k.startswith("GIT_") and k not in ("PYTHONPATH","PYTHONHOME","LD_PRELOAD")}
 env.update(GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0",PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1")
 return env

def git(root,*args):
 p=subprocess.run(["git","--no-replace-objects","--no-lazy-fetch","-C",str(root),*args],env=environment(),capture_output=True,timeout=120)
 require(p.returncode==0 and not p.stderr,"actual Git observation failed: "+repr(args))
 return p.stdout

def blob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def view(root,head):
 root=Path(root)
 require(root.is_absolute() and root.resolve(strict=True)==root and re.fullmatch("[0-9a-f]{40}",head) is not None,"actual canonical root and complete commit")
 require(git(root,"rev-parse","--show-toplevel").decode().strip()==str(root) and git(root,"rev-parse","HEAD^{commit}").decode().strip()==head,"actual current root/HEAD")
 require(git(root,"status","--porcelain=v1","-z","--untracked-files=all")==b"","clean current checkout including untracked")
 result={"root":str(root),"head":head,"tree":git(root,"rev-parse","HEAD^{tree}").decode().strip(),"index":identity(git(root,"ls-files","--stage","-z")),"flags":identity(git(root,"ls-files","-v","-z"))}
 entries={}
 for row in git(root,"ls-tree","-rz","--full-tree",head).split(b"\0"):
  if not row:continue
  meta,name=row.split(b"\t",1);mode,kind,oid=meta.decode().split()
  require(kind=="blob" and mode in ("100644","100755"),"ordinary Git source tree")
  entries[name.decode()]=(mode,oid)
 return result,entries

def committed(root,head,name,expected_mode=None):
 root=Path(root);raw,row=read(root/name)
 expected_mode=SOURCE_MODES.get(name,0o644) if expected_mode is None else expected_mode
 require(row["mode"]==expected_mode,"actual source permission: "+name)
 expected=("100755" if expected_mode&0o111 else "100644")+" blob "+blob(raw)+"\t"+name+"\0"
 require(git(root,"ls-tree","-z",head,"--",name)==expected.encode(),"actual committed source bytes: "+name)
 return raw,{"git_blob":blob(raw),**row}

def load(root,head,name):
 require(name in SOURCES and name.endswith(".py"),"finite source-bound Python module")
 path=Path(root)/name;raw,before=committed(root,head,name)
 label="_task_directory_current_"+uuid.uuid4().hex
 module=types.ModuleType(label);module.__file__=str(path);module.__package__=""
 sys.modules[label]=module
 try:exec(compile(raw,str(path),"exec",dont_inherit=True),module.__dict__)
 except BaseException:sys.modules.pop(label,None);raise
 require(committed(root,head,name)==(raw,before),"module import physical interval")
 return module

def apply_edits(raw,edits,inverse=False):
 value=raw.decode()
 require(type(edits) is list and bool(edits),"finite nonempty edit list")
 for row in reversed(edits) if inverse else edits:
  require(type(row) is dict and set(row)=={"old","new","count"} and type(row["old"]) is str and type(row["new"]) is str and row["old"] and row["new"] and type(row["count"]) is int and 1<=row["count"]<=32,"typed exact owner edit")
  a,b=(row["new"],row["old"]) if inverse else (row["old"],row["new"])
  require(value.count(a)==row["count"],"exact whole-span edit count")
  value=value.replace(a,b)
 return value.encode()

def historical(root):
 root=Path(root);observed,entries=view(root,PARENT)
 require(observed["tree"]==PARENT_TREE,"genuine J source parent tree")
 name=OLD_PREFIX+"contract.py";raw,row=read(root/name)
 require(identity(raw)==PARENT_CONTRACT and entries[name]==("100644",blob(raw)) and row["mode"]==0o644,"original J contract bytes")
 code="import json,pathlib,sys,types;root=pathlib.Path(sys.argv[1]);path=root/sys.argv[2];m=types.ModuleType('genuine_j_task_directory_contract');m.__file__=str(path);exec(compile(path.read_bytes(),str(path),'exec',dont_inherit=True),m.__dict__);print(json.dumps(m.capture(root,sys.argv[3]),sort_keys=True))"
 process=subprocess.run([sys.executable,"-I","-B","-S","-c",code,str(root),name,PARENT],env=environment(),capture_output=True,timeout=120)
 require(process.returncode==0 and not process.stderr,"unchanged original reader in genuine J failed")
 receipt=json.loads(process.stdout)
 require(receipt["head"]==PARENT and receipt["tree"]==PARENT_TREE and len(receipt["sources"])==65,"original 65-source J receipt")
 require(view(root,PARENT)[0]==observed and read(root/name)==(raw,row),"historical reader actual Git/physical interval")
 return {"view":observed,"original_contract":receipt}

def full_physical(root,head):
 observed,entries=view(root,head);present={};absent=[]
 for name,(mode,oid) in entries.items():
  path=Path(root)/name
  if not path.exists():
   require(not path.is_symlink(),"unmaterialized symlink");absent.append(name);continue
  raw,row=read(path,512<<20)
  require(blob(raw)==oid and bool(row["mode"]&0o111)==(mode=="100755"),"materialized tracked source differs")
  present[name]=row
 return {"view":observed,"present":present,"absent":absent}

def inspect_archive(root,head,role,raw):
 require(role in OUTPUT_GROUPS,"exact publication role")
 expected,members=(DIRECTORY_ARCHIVE,DIRECTORY_MEMBERS) if role=="directory" else (CHILD_ARCHIVE,CHILD_MEMBERS)
 require(identity(raw)==expected,"complete qualified "+role+" archive identity")
 archive_reader=load(root,head,ARCHIVES);actual=archive_reader.archive_members(raw)
 require(tuple(actual)==tuple(members) and {n:identity(v) for n,v in actual.items()}==members,"complete qualified object members")
 return {"archive":identity(raw),"members":members}

def typed_manifest(data, *, frozen):
 require(type(data) is dict and set(data)=={"schema","task_directory_ancestor","execution_parent","main_epoch","sources","source_modes","outputs","scope"},"exact main TaskDirectory manifest shape")
 require(data["schema"]=="trnm.worker-task-directory.aarch64-main-source.v1" and data["task_directory_ancestor"]=={"commit":K_HEAD,"tree":K_TREE} and data["execution_parent"]=={"commit":PARENT,"tree":PARENT_TREE},"two real immutable TaskDirectory ancestors")
 names=data["sources"];modes=data["source_modes"]
 require(type(names) is list and names==sorted(set(names)) and set(LEGACY_SOURCES)|set(OWN)<=set(names) and not set(names)&set(OUTPUTS),"complete non-circular main source union")
 require(type(modes) is dict and set(modes)==set(names),"complete main source permission map")
 for name,mode in modes.items():
  require(type(name) is str and name and not name.startswith("/") and ".." not in Path(name).parts and Path(name).as_posix()==name and type(mode) is int and 0<=mode<=0o777,"typed canonical source and physical permission")
 require(data["outputs"]=={k:list(v) for k,v in OUTPUT_GROUPS.items()} and data["scope"]==SCOPE,"unchanged exact six output and qualification scope")
 epoch=data["main_epoch"]
 require(type(epoch) is dict and set(epoch)=={"bytes","sha256"} and type(epoch["bytes"]) is int and epoch["bytes"]>=0 and type(epoch["sha256"]) is str,"typed main epoch identity")
 require((epoch=={"bytes":0,"sha256":"UNFROZEN"}) or (epoch["bytes"]>0 and re.fullmatch("[0-9a-f]{64}",epoch["sha256"]) is not None),"explicit frozen identity or literal draft")
 if frozen:require(epoch!={"bytes":0,"sha256":"UNFROZEN"},"main TaskDirectory source epoch remains unfrozen")
 return data
def exact_json(raw):
 def pairs(items):
  value={}
  for key,item in items:
   require(key not in value,"duplicate source manifest key");value[key]=item
  return value
 value=json.loads(raw,object_pairs_hook=pairs)
 require(encoded(value)==raw,"canonical complete source manifest bytes")
 return value
def manifest(root,head):
 raw,_=committed(root,head,MAIN_PREFIX+"source-transition.json",0o644)
 value=typed_manifest(exact_json(raw),frozen=True)
 require(tuple(value["sources"])==SOURCES and value["source_modes"]==SOURCE_MODES,"loaded complete source configuration")
 epoch,_=committed(root,head,EPOCH_PATH,0o644)
 require(identity(epoch)==value["main_epoch"],"actual frozen main epoch bytes")
 return value
def context_arguments(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,*,bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,predecessor_root):
 require(type(head) is str and re.fullmatch("[0-9a-f]{40}",head) is not None,"literal current HEAD")
 paths=tuple(Path(p) for p in (root,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,predecessor_root))
 require(len(set(paths))==11 and all(p.is_absolute() and p.resolve(strict=True)==p and p.is_dir() for p in paths),"eleven actual canonical independent roots")
 require(all(not a.is_relative_to(b) and not b.is_relative_to(a) for i,a in enumerate(paths) for b in paths[i+1:]),"eleven nonoverlapping actual roots")
 return (paths[0],head,*paths[1:])
def context_keywords(context):
 require(type(context) is tuple and len(context)==12,"complete head and eleven-root context")
 return dict(zip(BRANCH_KEYS,context[7:]))
def context_call(function,context,*args,**kwargs):
 branches=context_keywords(context)
 require(not set(branches)&set(kwargs),"no branch-root override")
 return function(*context[:7],*args,**branches,**kwargs)
def context_cli(context):
 values=(context[0],context[1],*context[2:])
 return [item for name,value in zip(CLI_KEYS,values) for item in ("--"+name,str(value))]
def arguments(parser):
 for name in CLI_KEYS:parser.add_argument("--"+name,required=True)
 return parser
def parsed_context(args):
 return context_arguments(args.root,args.head,args.baseline_root,args.source_parent_root,args.incoming_root,args.publication_parent_root,args.subreaper_root,
  bounded_root=args.bounded_root,arm_child_root=args.arm_child_root,subreaper_parent_root=args.subreaper_parent_root,node_parent_root=args.node_parent_root,predecessor_root=args.predecessor_root)
def source_names(root=None):
 return SOURCES
def history_module(root,head):
 value=manifest(root,head)
 module=load(root,head,HISTORY_PATH)
 require(module.ROOT==Path(root) and Path(module.__file__).resolve(strict=True)==Path(root)/HISTORY_PATH,"main history executes only at its real source path")
 require(module.CONTRACT_IDENTITY==value["main_epoch"],"same complete frozen main source epoch")
 return module
def record_contract(history,record,root,head):
 require(type(record) is dict and set(record)=={"view","actual_source_contract_observation"},"full main history observation record")
 view_record=record["view"];actual=record["actual_source_contract_observation"]
 require(type(view_record) is dict and set(view_record)=={"schema","source_contract","historical_root","file_projection_performed"} and view_record["schema"]==history.VIEW_SCHEMA and view_record["file_projection_performed"] is False,"full actual main source view")
 require(encoded(history.contract_binding(actual))==encoded(view_record["source_contract"]),"full main observation and stable source binding")
 bound=view_record["source_contract"]
 require(bound["root"]==str(root) and bound["expected_head"]==head and bound["committed_source_verified"] is True and bound["genuine_task_directory_ancestor_verified"] is True and bound["file_projection_performed"] is False,"actual main HEAD and genuine K ancestor")
 require(bound["transition_identity"]==history.CONTRACT_IDENTITY,"actual full main epoch identity")
 return bound
def immutable_legacy(root,head,main_names):
 require(git(root,"rev-parse",K_HEAD+"^{tree}").decode().strip()==K_TREE,"actual immutable K source tree")
 git(root,"merge-base","--is-ancestor",K_HEAD,head)
 git(root,"merge-base","--is-ancestor",PARENT,K_HEAD)
 for name in LEGACY_SOURCES:
  if name in main_names:continue
  current,_=committed(root,head,name,LEGACY_SOURCE_MODES[name])
  require(current==git(root,"show",K_HEAD+":"+name),"exact genuine K source outside main finite relation: "+name)
def execution_parent(root,context):
 root=Path(root)
 require(root not in (context[0],*context[2:]) and all(not root.is_relative_to(p) and not p.is_relative_to(root) for p in (context[0],*context[2:])),"independent real J execution input, never a historical-role substitute")
 parent=historical(root);rows={}
 for name in LEGACY_SOURCES:
  if name in LEGACY_ADDED:continue
  raw,row=read(root/name)
  require(raw==git(root,"show",PARENT+":"+name) and row["mode"]==LEGACY_SOURCE_MODES[name],"complete genuine J source and mode")
  rows[name]={"git_blob":blob(raw),**row}
 require(len(rows)==82,"original eighty-two physical execution inputs")
 return parent,rows
def capture(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,*,bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,predecessor_root,task_directory_parent_root=None,outputs=False):
 context=context_arguments(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
  bounded_root=bounded_root,arm_child_root=arm_child_root,subreaper_parent_root=subreaper_parent_root,node_parent_root=node_parent_root,predecessor_root=predecessor_root)
 root=context[0]
 require(root==ROOT and Path(__file__).resolve(strict=True)==root/MAIN_PREFIX/"contract.py","actual main TaskDirectory source module")
 observed,_=view(root,head);value=manifest(root,head);history=history_module(root,head)
 record=context_call(history.prepare_record,context);bound=record_contract(history,record,root,head)
 main_names=set(history.source_names(root))
 require(set(SOURCES)==main_names|set(LEGACY_SOURCES)|set(OWN),"exact complete main plus K plus new-source union")
 immutable_legacy(root,head,main_names)
 rows={name:committed(root,head,name,SOURCE_MODES[name])[1] for name in SOURCES}
 products={name:committed(root,head,name,0o644)[1] for name in OUTPUTS} if outputs else {}
 parent,parent_rows=(None,{}) if task_directory_parent_root is None else execution_parent(task_directory_parent_root,context)
 require(view(root,head)[0]==observed,"actual main Git interval")
 context_call(history.verify_record,context,record=record)
 return {"current":observed,"main_source_record":record,"main_source_contract":bound,"main_epoch":value["main_epoch"],"sources":rows,"outputs":products,
  "genuine_parent":parent,"parent_sources":parent_rows,"committed_current_sources":True,"genuine_task_directory_ancestor_verified":True}
def snapshot_binding(value):
 result=dict(value);record=result.pop("main_source_record")
 require(record["view"]["source_contract"]==result["main_source_contract"],"held complete main observation")
 result["main_source_view"]=record["view"]
 return result
def unchanged(context,before,*,task_directory_parent_root=None,outputs=False):
 history=history_module(context[0],context[1])
 context_call(history.verify_record,context,record=before["main_source_record"])
 after=context_call(capture,context,task_directory_parent_root=task_directory_parent_root,outputs=outputs)
 require(encoded(snapshot_binding(before))==encoded(snapshot_binding(after)),"full main/history/K/J physical source interval changed")
