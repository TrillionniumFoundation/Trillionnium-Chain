"""Committed AArch64 Worker directory and child composition source contract.

The historical x86_64 contract executes only in its real, fixed J checkout.
Current K source, physical identities and finite owner edits are verified here.
"""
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
SOURCES=('.github/workflows/hia-worker-proc-children-v1.yml', 'AGENTS.md', 'config/portability-inventory-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'hia/components.json', 'hia/platform/node_directory_names_v1/CONTRACT.md', 'hia/platform/node_directory_names_v1/linux_x64.S', 'hia/platform/node_directory_names_v1/step.hepta', 'hia/platform/worker_proc_children_aarch64_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_consumer_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py', 'hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_v1/CONTRACT.md', 'hia/platform/worker_proc_children_aarch64_v1/__init__.py', 'hia/platform/worker_proc_children_aarch64_v1/abi_linux_aarch64.S', 'hia/platform/worker_proc_children_aarch64_v1/abi_probe.c', 'hia/platform/worker_proc_children_aarch64_v1/qualify.py', 'hia/platform/worker_proc_children_aarch64_v1/static_build.py', 'hia/platform/worker_proc_children_callable_v1/CONTRACT.md', 'hia/platform/worker_proc_children_callable_v1/binding.rs', 'hia/platform/worker_proc_children_callable_v1/static_build.py', 'hia/platform/worker_proc_children_callable_v1/worker_proc_children.h', 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_consumer_v1/binding.rs', 'hia/platform/worker_proc_children_consumer_v1/coexist.py', 'hia/platform/worker_proc_children_consumer_v1/publish.py', 'hia/platform/worker_proc_children_consumer_v1/qualify.py', 'hia/platform/worker_process_aarch64_v1/elf_binding.py', 'hia/platform/worker_process_aarch64_v1/static_build.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_consumer_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/directory.rs', 'hia/platform/worker_task_directory_aarch64_consumer_v1/ordinary_support.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/publish.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_consumer_v1/test_source.py', 'hia/platform/worker_task_directory_aarch64_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_v1/abi_probe.c', 'hia/platform/worker_task_directory_aarch64_v1/abi_protocol.c', 'hia/platform/worker_task_directory_aarch64_v1/compiler_entry.py', 'hia/platform/worker_task_directory_aarch64_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_v1/elf_controls.py', 'hia/platform/worker_task_directory_aarch64_v1/extent_probe.c', 'hia/platform/worker_task_directory_aarch64_v1/generate_segmented.py', 'hia/platform/worker_task_directory_aarch64_v1/linux_aarch64.S', 'hia/platform/worker_task_directory_aarch64_v1/qualify.py', 'hia/platform/worker_task_directory_aarch64_v1/segmented_step.hepta', 'hia/platform/worker_task_directory_aarch64_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_v1/static_build.py', 'hia/platform/worker_task_directory_aarch64_v1/step_abi_aarch64.S', 'hia/platform/worker_task_directory_aarch64_v1/test_source.py', 'hia/platform/worker_task_directory_consumer_v1/CONTRACT.md', 'hia/platform/worker_task_directory_consumer_v1/__init__.py', 'hia/platform/worker_task_directory_consumer_v1/coexist.py', 'hia/platform/worker_task_directory_consumer_v1/contract.py', 'hia/platform/worker_task_directory_consumer_v1/directory.rs', 'hia/platform/worker_task_directory_consumer_v1/fixtures/adapter_native.rs', 'hia/platform/worker_task_directory_consumer_v1/native_build.py', 'hia/platform/worker_task_directory_consumer_v1/publish.py', 'hia/platform/worker_task_directory_consumer_v1/qualify.py', 'hia/platform/worker_task_directory_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_consumer_v1/source-transition.json', 'hia/src/codec/json_primitives.hepta', 'hia/src/worker_agent/audit_metadata_normalize.hepta', 'hia/src/worker_agent/proc_children.hepta', 'hia/src/worker_agent/proc_identity.hepta', 'hia/tests/__init__.py', 'hia/tests/c_worker_proc_children_callable.c', 'hia/tests/native_support.py', 'hia/tests/node_directory_names_native.rs', 'hia/tests/node_directory_names_step.c', 'hia/tests/node_directory_names_transport.c', 'hia/tests/node_directory_names_wrapper.rs', 'hia/tests/rust_worker_proc_children.rs', 'hia/tests/rust_worker_proc_children_callable.rs', 'hia/tests/test_worker_proc_children.py', 'hia/tests/test_worker_proc_children_aarch64_consumer.py', 'hia/tests/test_worker_proc_children_callable.py', 'hia/tests/test_worker_proc_children_coexist.py', 'hia/tests/test_worker_proc_children_consumer.py', 'hia/tests/test_worker_proc_identity.py', 'hia/tests/test_worker_task_directory_consumer.py', 'hia/toolchain-targets.lock.json', 'hia/toolchain.lock.json', 'hia/tools/direct_target.py', 'hia/tools/toolchain.py', 'rust-toolchain.toml', 'scripts/project-preflight.sh', 'trillionnium/Cargo.lock', 'trillionnium/Cargo.toml', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_aarch64_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/main.rs')
ADDED=('hia/platform/worker_task_directory_aarch64_consumer_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_consumer_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/directory.rs', 'hia/platform/worker_task_directory_aarch64_consumer_v1/ordinary_support.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/publish.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_aarch64_consumer_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_consumer_v1/test_source.py', 'hia/platform/worker_task_directory_aarch64_v1/CONTRACT.md', 'hia/platform/worker_task_directory_aarch64_v1/__init__.py', 'hia/platform/worker_task_directory_aarch64_v1/abi_probe.c', 'hia/platform/worker_task_directory_aarch64_v1/abi_protocol.c', 'hia/platform/worker_task_directory_aarch64_v1/compiler_entry.py', 'hia/platform/worker_task_directory_aarch64_v1/contract.py', 'hia/platform/worker_task_directory_aarch64_v1/elf_controls.py', 'hia/platform/worker_task_directory_aarch64_v1/extent_probe.c', 'hia/platform/worker_task_directory_aarch64_v1/generate_segmented.py', 'hia/platform/worker_task_directory_aarch64_v1/linux_aarch64.S', 'hia/platform/worker_task_directory_aarch64_v1/qualify.py', 'hia/platform/worker_task_directory_aarch64_v1/segmented_step.hepta', 'hia/platform/worker_task_directory_aarch64_v1/source-transition.json', 'hia/platform/worker_task_directory_aarch64_v1/static_build.py', 'hia/platform/worker_task_directory_aarch64_v1/step_abi_aarch64.S', 'hia/platform/worker_task_directory_aarch64_v1/test_source.py', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_aarch64_hia.rs')
MODIFIED=(CRATE+"build.rs",CRATE+"src/command_runtime_exec.rs")
SOURCE_MODES={'.github/workflows/hia-worker-proc-children-v1.yml': 420, 'AGENTS.md': 420, 'config/portability-inventory-v1.json': 420, 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md': 420, 'hia/components.json': 420, 'hia/platform/node_directory_names_v1/CONTRACT.md': 420, 'hia/platform/node_directory_names_v1/linux_x64.S': 420, 'hia/platform/node_directory_names_v1/step.hepta': 420, 'hia/platform/worker_proc_children_aarch64_consumer_v1/CONTRACT.md': 420, 'hia/platform/worker_proc_children_aarch64_consumer_v1/__init__.py': 420, 'hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py': 420, 'hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py': 420, 'hia/platform/worker_proc_children_aarch64_v1/CONTRACT.md': 420, 'hia/platform/worker_proc_children_aarch64_v1/__init__.py': 420, 'hia/platform/worker_proc_children_aarch64_v1/abi_linux_aarch64.S': 420, 'hia/platform/worker_proc_children_aarch64_v1/abi_probe.c': 420, 'hia/platform/worker_proc_children_aarch64_v1/qualify.py': 420, 'hia/platform/worker_proc_children_aarch64_v1/static_build.py': 420, 'hia/platform/worker_proc_children_callable_v1/CONTRACT.md': 420, 'hia/platform/worker_proc_children_callable_v1/binding.rs': 420, 'hia/platform/worker_proc_children_callable_v1/static_build.py': 420, 'hia/platform/worker_proc_children_callable_v1/worker_proc_children.h': 420, 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md': 420, 'hia/platform/worker_proc_children_consumer_v1/binding.rs': 420, 'hia/platform/worker_proc_children_consumer_v1/coexist.py': 420, 'hia/platform/worker_proc_children_consumer_v1/publish.py': 420, 'hia/platform/worker_proc_children_consumer_v1/qualify.py': 420, 'hia/platform/worker_process_aarch64_v1/elf_binding.py': 420, 'hia/platform/worker_process_aarch64_v1/static_build.py': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/CONTRACT.md': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/__init__.py': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/contract.py': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/directory.rs': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/ordinary_support.py': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/publish.py': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/qualify_ordinary.py': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/source-transition.json': 420, 'hia/platform/worker_task_directory_aarch64_consumer_v1/test_source.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/CONTRACT.md': 420, 'hia/platform/worker_task_directory_aarch64_v1/__init__.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/abi_probe.c': 420, 'hia/platform/worker_task_directory_aarch64_v1/abi_protocol.c': 420, 'hia/platform/worker_task_directory_aarch64_v1/compiler_entry.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/contract.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/elf_controls.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/extent_probe.c': 420, 'hia/platform/worker_task_directory_aarch64_v1/generate_segmented.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/linux_aarch64.S': 420, 'hia/platform/worker_task_directory_aarch64_v1/qualify.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/segmented_step.hepta': 420, 'hia/platform/worker_task_directory_aarch64_v1/source-transition.json': 420, 'hia/platform/worker_task_directory_aarch64_v1/static_build.py': 420, 'hia/platform/worker_task_directory_aarch64_v1/step_abi_aarch64.S': 420, 'hia/platform/worker_task_directory_aarch64_v1/test_source.py': 420, 'hia/platform/worker_task_directory_consumer_v1/CONTRACT.md': 420, 'hia/platform/worker_task_directory_consumer_v1/__init__.py': 420, 'hia/platform/worker_task_directory_consumer_v1/coexist.py': 420, 'hia/platform/worker_task_directory_consumer_v1/contract.py': 420, 'hia/platform/worker_task_directory_consumer_v1/directory.rs': 420, 'hia/platform/worker_task_directory_consumer_v1/fixtures/adapter_native.rs': 420, 'hia/platform/worker_task_directory_consumer_v1/native_build.py': 420, 'hia/platform/worker_task_directory_consumer_v1/publish.py': 420, 'hia/platform/worker_task_directory_consumer_v1/qualify.py': 420, 'hia/platform/worker_task_directory_consumer_v1/qualify_ordinary.py': 420, 'hia/platform/worker_task_directory_consumer_v1/source-transition.json': 420, 'hia/src/codec/json_primitives.hepta': 420, 'hia/src/worker_agent/audit_metadata_normalize.hepta': 420, 'hia/src/worker_agent/proc_children.hepta': 420, 'hia/src/worker_agent/proc_identity.hepta': 420, 'hia/tests/__init__.py': 420, 'hia/tests/c_worker_proc_children_callable.c': 420, 'hia/tests/native_support.py': 420, 'hia/tests/node_directory_names_native.rs': 420, 'hia/tests/node_directory_names_step.c': 420, 'hia/tests/node_directory_names_transport.c': 420, 'hia/tests/node_directory_names_wrapper.rs': 420, 'hia/tests/rust_worker_proc_children.rs': 420, 'hia/tests/rust_worker_proc_children_callable.rs': 420, 'hia/tests/test_worker_proc_children.py': 420, 'hia/tests/test_worker_proc_children_aarch64_consumer.py': 420, 'hia/tests/test_worker_proc_children_callable.py': 420, 'hia/tests/test_worker_proc_children_coexist.py': 420, 'hia/tests/test_worker_proc_children_consumer.py': 420, 'hia/tests/test_worker_proc_identity.py': 420, 'hia/tests/test_worker_task_directory_consumer.py': 420, 'hia/toolchain-targets.lock.json': 420, 'hia/toolchain.lock.json': 420, 'hia/tools/direct_target.py': 420, 'hia/tools/toolchain.py': 420, 'rust-toolchain.toml': 420, 'scripts/project-preflight.sh': 493, 'trillionnium/Cargo.lock': 420, 'trillionnium/Cargo.toml': 420, 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs': 420, 'trillionnium/crates/trnm-worker-agent/Cargo.toml': 420, 'trillionnium/crates/trnm-worker-agent/build.rs': 420, 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs': 420, 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children_aarch64.rs': 420, 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory.rs': 420, 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_aarch64.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_aarch64_hia.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_tests.rs': 420, 'trillionnium/crates/trnm-worker-agent/src/main.rs': 420}
OUTPUT_GROUPS={
 "directory":(CRATE+"native/worker_task_directory_aarch64_current.hex",CRATE+"native/worker_task_directory_aarch64_current.manifest",CRATE+"native/worker_task_directory_aarch64_current_binding.rs"),
 "child":(CRATE+"native/worker_task_directory_child_aarch64_current.hex",CRATE+"native/worker_task_directory_child_aarch64_current.manifest",CRATE+"native/worker_task_directory_child_aarch64_current_binding.rs")}
OUTPUTS=tuple(name for group in OUTPUT_GROUPS.values() for name in group)
PHYSICAL=("st_dev","st_ino","st_mode","st_nlink","st_uid","st_gid","st_size","st_mtime_ns","st_ctime_ns")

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
def relation(root,parent_root):
 root,parent_root=map(Path,(root,parent_root))
 relation_raw=read(root/PREFIX/"source-transition.json")[0];data=json.loads(relation_raw)
 require(set(data)=={"schema","parent","tree","modified","derived","retained_sources","added_sources","retained_functions"} and data["schema"]=="trnm.worker-task-directory.aarch64-finite-current-source.v1" and data["parent"]==PARENT and data["tree"]==PARENT_TREE,"finite source relation identity")
 require(set(data["modified"])==set(MODIFIED) and tuple(data["added_sources"])==ADDED,"complete finite current mutation roster")
 require(set(data["retained_sources"])==set(SOURCES)-set(ADDED)-set(MODIFIED),"complete retained source union")
 for name,pin in data["retained_sources"].items():
  prior=git(parent_root,"show",PARENT+":"+name)
  require(identity(prior)==pin and read(parent_root/name)[0]==prior and read(root/name)[0]==prior,"retained real parent source: "+name)
 for name,row in {**data["modified"],**data["derived"]}.items():
  require(set(row)=={"prior_path","prior","edits"},"complete finite derivation row")
  prior=git(parent_root,"show",PARENT+":"+row["prior_path"]);current=read(root/name)[0]
  require(identity(prior)==row["prior"] and read(parent_root/row["prior_path"])[0]==prior and apply_edits(prior,row["edits"])==current and apply_edits(current,row["edits"],True)==prior,"reversible complete source relation: "+name)
 for name,row in data["retained_functions"].items():
  require(set(row)=={"prior_path","functions","constants"},"finite original utility AST relation")
  prior=ast.parse(git(parent_root,"show",PARENT+":"+row["prior_path"]))
  current=ast.parse(read(root/name)[0])
  def selected(tree):
   result={}
   for item in tree.body:
    if isinstance(item,(ast.FunctionDef,ast.AsyncFunctionDef)) and item.name in row["functions"]:result[item.name]=ast.dump(item,include_attributes=False)
    if isinstance(item,ast.Assign) and len(item.targets)==1 and isinstance(item.targets[0],ast.Name) and item.targets[0].id in row["constants"]:result[item.targets[0].id]=ast.dump(item,include_attributes=False)
   return result
  require(selected(prior)==selected(current) and set(selected(current))==set(row["functions"])|set(row["constants"]),"all original serial/ELF/tool utility ASTs retained")
 return data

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
def capture(root,head,parent_root,outputs=False):
 root,parent_root=map(Path,(root,parent_root))
 require(root==ROOT and Path(__file__).resolve(strict=True)==root/PREFIX/"contract.py" and parent_root!=root,"actual current module and distinct genuine historical root")
 current,entries=view(root,head);parent=historical(parent_root)
 git(root,"merge-base","--is-ancestor",PARENT,head)
 changed=set(git(root,"diff","--name-only","-z","--no-renames",PARENT,head).decode().rstrip("\0").split("\0"))
 require(set(ADDED)|set(MODIFIED)<=changed and changed<=set(ADDED)|set(MODIFIED)|set(OUTPUTS),"complete finite current Git delta")
 relation(root,parent_root)
 rows={}
 for name in SOURCES:
  raw,row=committed(root,head,name);rows[name]=row
  if name not in ADDED:
   _,prior=read(parent_root/name)
   require(row["mode"]==prior["mode"],"inherited physical permission: "+name)
 products={}
 if outputs:
  for name in OUTPUTS:
   raw,row=committed(root,head,name,0o644);products[name]=row
 parent_rows={}
 for name in SOURCES:
  if name in ADDED:continue
  raw,row=read(parent_root/name);mode,oid=entries.get(name,("",""))
  original=git(parent_root,"show",PARENT+":"+name)
  require(raw==original,"actual genuine parent bytes: "+name)
  parent_rows[name]={"git_blob":blob(raw),**row}
 require(view(root,head)[0]==current,"current Git interval")
 return {"current":current,"genuine_parent":parent,"sources":rows,"outputs":products,"parent_sources":parent_rows,"committed_current_sources":True}
def unchanged(root,head,parent_root,before,outputs=False):
 require(capture(root,head,parent_root,outputs)==before,"full current and genuine-parent physical/source interval changed")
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
