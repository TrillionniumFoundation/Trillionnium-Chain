"""One new local owned dense-head process, with a fixed pre-exec kernel envelope.

The original reviewed collector/raw wait4 owner stays unchanged. This entry has
no Node/M12, Evaluation-purpose, retained-label, adoption or settlement API.
Returned and archived JSON are historical data, never a fresh PanelPrediction.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import types

REQUEST = "trnm-hepta-head-owned-request-v1"
RESULT = "trnm-hepta-head-owned-observation-v1"
HISTORICAL = "trnm-hepta-head-owned-history-v1"
OWNED_SHA256 = "280e4d127f2168ca085e540ebc95f608fc35768d09df463f921303393c775d81"
INPUT_NAMES = {"worker": "worker.json", "pair": "pair.json",
               "parent": "parent.json", "candidate": "candidate.json"}
PAIR_PROFILES = {
    "trnm-hepta-cell-head-pair-replay-v1",
    "trnm-hepta-cell-head-signed-dual-pair-replay-v1",
    "trnm-hepta-cell-head-signed-dual-unique-maximum-pair-replay-v1",
}
UNIQUE_WORKER_PROFILE = "trnm-hepta-head-unique-maximum-panel-input-v1"
UNIQUE_PAIR_PROFILE = "trnm-hepta-cell-head-signed-dual-unique-maximum-pair-replay-v1"
UNIQUE_PREDICTION_PROFILE = "trnm-hepta-head-unique-maximum-panel-prediction-v1"
UNIQUE_ACTION_RULE = "cell-head-action-unique-maximum-or-uncertainty-abstain-v1"
NO_AUTHORITY = {key: False for key in (
    "evaluation_purpose_authorized", "current_hepta_source_permission",
    "independent_label_owner", "full_task_tree_cpu_cap", "nanosecond_contract_cap",
    "cost_completeness_verified", "final_use_authorized", "adoption_authorized",
    "settlement_authorized", "useful_work_authorized", "production_activation",
)}
MAX_INPUT_BYTES = 1_048_576

# Fixed repository program; the request cannot replace this source or argv shape.
PREEXEC_SHIM = r'''import ctypes,fcntl,hashlib,json,os,resource,stat,sys,time
def need(ok,reason):
    if not ok: raise ValueError(reason)
need(sys.platform=="linux" and len(sys.argv)==11,"HEAD_SHIM_ARGUMENTS")
cpu_text,native,native_pin,receipt,request_pin,worker,worker_pin,pair,parent,candidate=sys.argv[1:]
cpu=int(cpu_text)
need(str(cpu)==cpu_text and 1<=cpu<=30,"HEAD_SHIM_CPU_DOMAIN")
need(os.execve in os.supports_fd,"HEAD_SHIM_FD_EXEC_REQUIRED")
def capability_sets():
    with open("/proc/self/status","rb") as stream:
        status=stream.read(65537)
    need(len(status)<=65536,"HEAD_SHIM_STATUS_BOUND")
    caps={}
    for line in status.decode("ascii").splitlines():
        key,_,value=line.partition(":")
        if key in ("CapEff","CapPrm","CapInh","CapAmb"):
            value=value.strip()
            need(key not in caps and 0<len(value)<=16 and all(c in "0123456789abcdef" for c in value.lower()),"HEAD_SHIM_CAP_FORMAT")
            caps[key]=int(value,16)
    need(set(caps)=={"CapEff","CapPrm","CapInh","CapAmb"},"HEAD_SHIM_CAP_FORMAT")
    return caps
caps=capability_sets()
# Preserve the original pre-admission prohibition on CAP_SYS_RESOURCE. Other
# inherited capabilities are not needed by this worker; drop them rather than
# allowing the host's inheritable/ambient set to cross the sealed execution edge.
need(all(value&(1<<24)==0 for value in caps.values()),"HEAD_SHIM_PRIVILEGED_CPU_OVERRIDE")
libc=ctypes.CDLL(None,use_errno=True)
prctl=libc.prctl
prctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong]
prctl.restype=ctypes.c_int
need(prctl(38,1,0,0,0)==0 and prctl(39,0,0,0,0)==1,"HEAD_SHIM_NO_NEW_PRIVS")
# Linux capability API v3: two 32-bit words per set, pid 0 means self.
# Clearing only this child uses no elevated permission; any unsupported or
# refused operation fails closed before the worker or a success receipt.
class CapHeader(ctypes.Structure):
    _fields_=[("version",ctypes.c_uint32),("pid",ctypes.c_int)]
class CapData(ctypes.Structure):
    _fields_=[("effective",ctypes.c_uint32),("permitted",ctypes.c_uint32),("inheritable",ctypes.c_uint32)]
capset=libc.capset
capset.argtypes=[ctypes.POINTER(CapHeader),ctypes.POINTER(CapData)]
capset.restype=ctypes.c_int
need(prctl(47,4,0,0,0)==0,"HEAD_SHIM_AMBIENT_CLEAR") # PR_CAP_AMBIENT_CLEAR_ALL
header=CapHeader(0x20080522,0) # _LINUX_CAPABILITY_VERSION_3
need(capset(ctypes.byref(header),(CapData*2)())==0,"HEAD_SHIM_CAPABILITY_CLEAR")
caps=capability_sets()
need(all(value==0 for value in caps.values()),"HEAD_SHIM_CAPABILITY_READBACK")
prior=resource.getrlimit(resource.RLIMIT_CPU)
ceiling=min([cpu]+[value for value in prior if value!=resource.RLIM_INFINITY])
need(ceiling>0,"HEAD_SHIM_INHERITED_CPU")
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
resource.setrlimit(resource.RLIMIT_CPU,(ceiling,ceiling))
need(resource.getrlimit(resource.RLIMIT_CPU)==(ceiling,ceiling) and resource.getrlimit(resource.RLIMIT_CORE)==(0,0),"HEAD_SHIM_KERNEL_READBACK")
need(time.clock_gettime_ns(time.CLOCK_PROCESS_CPUTIME_ID)<ceiling*1_000_000_000,"HEAD_SHIM_CPU_EXHAUSTED")
fd=os.open(native,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK)
try:
    before=os.fstat(fd)
    need(stat.S_ISREG(before.st_mode) and 0<before.st_size<=512*1024*1024 and before.st_mode&0o111 and not before.st_mode&(stat.S_ISUID|stat.S_ISGID),"HEAD_SHIM_ELF_FILE")
    need(not os.fstatvfs(fd).f_flag&os.ST_NOEXEC and os.access("/proc/self/fd/"+str(fd),os.X_OK,effective_ids=True),"HEAD_SHIM_SOURCE_EXEC_PERMISSION")
    blocks=[];size=0;digest=hashlib.sha256()
    while True:
        block=os.read(fd,65536)
        if not block: break
        size+=len(block);need(size<=512*1024*1024,"HEAD_SHIM_ELF_BOUND")
        blocks.append(block);digest.update(block)
    after=os.fstat(fd)
    identity=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    need(identity(before)==identity(after) and size==before.st_size,"HEAD_SHIM_ELF_CHANGED")
    raw=b"".join(blocks)
    need(raw[:4]==b"\x7fELF" and digest.hexdigest()==native_pin,"HEAD_SHIM_ELF_PIN")
finally:
    os.close(fd)
sealed=os.memfd_create("trnm-hepta-head-owned-elf-v1",os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
need(os.fstat(sealed).st_mode&0o111,"HEAD_SHIM_EXECUTABLE_MEMFD_UNAVAILABLE")
view=memoryview(raw)
while view:
    count=os.write(sealed,view);need(count>0,"HEAD_SHIM_ELF_WRITE");view=view[count:]
required=fcntl.F_SEAL_WRITE|fcntl.F_SEAL_GROW|fcntl.F_SEAL_SHRINK|fcntl.F_SEAL_SEAL
fcntl.fcntl(sealed,fcntl.F_ADD_SEALS,required)
seals=fcntl.fcntl(sealed,fcntl.F_GET_SEALS)
need(seals&required==required,"HEAD_SHIM_ELF_SEALS")
os.lseek(sealed,0,os.SEEK_SET)
check=hashlib.sha256()
while True:
    block=os.read(sealed,65536)
    if not block: break
    check.update(block)
need(check.hexdigest()==native_pin,"HEAD_SHIM_SEALED_ELF_PIN")
used=time.clock_gettime_ns(time.CLOCK_PROCESS_CPUTIME_ID)
need(used<ceiling*1_000_000_000 and resource.getrlimit(resource.RLIMIT_CPU)==(ceiling,ceiling),"HEAD_SHIM_CPU_EXHAUSTED")
need(capability_sets()==caps,"HEAD_SHIM_CAPABILITY_READBACK")
record=dict(schema="trnm-hepta-head-preexec-kernel-readback-v1",process_id=os.getpid(),request_sha256=request_pin,native_executable_sha256=native_pin,requested_cpu_seconds=cpu,installed_cpu_seconds=ceiling,cpu_before_exec_ns=used,monotonic_before_exec_ns=time.monotonic_ns(),core_limits=[0,0],no_new_privs=prctl(39,0,0,0,0),capability_sets=caps,memfd_seals=seals,elf_bytes=size)
wire=json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
out=os.open(receipt,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
with os.fdopen(out,"wb") as stream:
    stream.write(wire);stream.flush();os.fsync(stream.fileno())
directory=os.open(os.path.dirname(receipt),os.O_DIRECTORY|os.O_RDONLY|os.O_CLOEXEC)
try: os.fsync(directory)
finally: os.close(directory)
need(resource.getrlimit(resource.RLIMIT_CPU)==(ceiling,ceiling) and prctl(39,0,0,0,0)==1 and capability_sets()==caps,"HEAD_SHIM_FINAL_READBACK")
os.execve(sealed,[native,cpu_text,worker,worker_pin,pair,parent,candidate],dict(os.environ))
'''


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def load_owned():
    path = Path(__file__).with_name("dev_owned_evaluation.py")
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= MAX_INPUT_BYTES,
                "HEAD_OWNED_SOURCE_BOUND")
        raw = stream.read(MAX_INPUT_BYTES + 1)
        after = os.fstat(stream.fileno())
    identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    require(identity(before) == identity(after) and len(raw) == before.st_size
            and hashlib.sha256(raw).hexdigest() == OWNED_SHA256, "HEAD_OWNED_SOURCE_PIN")
    module = types.ModuleType("_fixed_hepta_head_process_owner")
    module.__file__ = str(path)
    # Only this exact reviewed repository module, never caller/archive text.
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def absolute(raw):
    require(type(raw) is str and len(raw) <= 4096 and "\x00" not in raw,
            "HEAD_OWNED_PATH")
    path = Path(raw)
    require(path.is_absolute() and ".." not in path.parts and str(path) == raw,
            "HEAD_OWNED_PATH")
    return path


def digest_array(value, owned):
    require(type(value) is list and len(value) == 32
            and all(owned.integer(n, 0, 255) for n in value), "HEAD_OWNED_DIGEST_ARRAY")
    return bytes(value).hex()


def request(raw, expected, owned):
    require(type(raw) is bytes and 0 < len(raw) <= 65536
            and owned.hex_pin(expected) and owned.sha(raw) == expected,
            "HEAD_OWNED_REQUEST_PIN")
    value = owned.decode(raw)
    require(type(value) is dict and set(value) == {
        "schema", "cpu_ceiling_seconds", "wall_limit_ns", "native_executable", "inputs"},
        "HEAD_OWNED_REQUEST_FIELDS")
    require(owned.canonical(value) == raw and value["schema"] == REQUEST,
            "HEAD_OWNED_REQUEST_CANONICAL")
    require(owned.integer(value["cpu_ceiling_seconds"], 1, 30)
            and owned.integer(value["wall_limit_ns"], 1_000_000_000, 120_000_000_000),
            "HEAD_OWNED_LIMIT")
    require(type(value["inputs"]) is dict and set(value["inputs"]) == set(INPUT_NAMES),
            "HEAD_OWNED_INPUT_ROLES")
    for item in [value["native_executable"], *value["inputs"].values()]:
        require(type(item) is dict and set(item) == {"path", "sha256"}
                and owned.hex_pin(item["sha256"]), "HEAD_OWNED_INPUT_PIN")
        absolute(item["path"])
    return value


def pinned(item, owned, *, executable=False):
    path = absolute(item["path"])
    require(str(path.resolve(strict=True)) == str(path), "HEAD_OWNED_REDIRECTED_PATH")
    fd, raw = owned.opened(path, 512 * 1024 * 1024 if executable else MAX_INPUT_BYTES,
                           executable=executable)
    os.close(fd)
    require(owned.sha(raw) == item["sha256"], "HEAD_OWNED_INPUT_CHANGED")
    return raw


def no_label_shapes(inputs, owned):
    worker, pair, parent, candidate = [owned.decode(inputs[name])
                                       for name in ("worker", "pair", "parent", "candidate")]
    require(type(worker) is dict and set(worker) == {
        "profile", "pair_contract_sha256", "panels"}
        and worker["profile"] in ("trnm-hepta-head-panel-input-v1", UNIQUE_WORKER_PROFILE),
        "HEAD_OWNED_WORKER_FIELDS")
    require(type(pair) is dict and set(pair) == {
        "profile", "parent_sha256", "candidate_sha256", "source_profile_digest",
        "parent_binding_digest", "candidate_binding_digest", "candidate_ids", "rows"}
        and type(pair["profile"]) is str and pair["profile"] in PAIR_PROFILES,
        "HEAD_OWNED_PAIR_FIELDS")
    require((worker["profile"] == UNIQUE_WORKER_PROFILE)
            == (pair["profile"] == UNIQUE_PAIR_PROFILE), "HEAD_OWNED_ACTION_CONTRACT")
    fields = {"profile", "cell_id", "generation", "encoder_digest", "head_digest",
              "input_width", "action_width", "weights_q24", "bias_q24",
              "abstain_threshold_q24"}
    for head in (parent, candidate):
        require(type(head) is dict and set(head) == fields
                and head["profile"] == "cell-head-affine-q24-v1", "HEAD_OWNED_ARTIFACT_FIELDS")
        require(type(head["cell_id"]) is str and 1 <= len(head["cell_id"]) <= 128
                and owned.integer(head["generation"], 1, 2**64 - 1)
                and owned.integer(head["input_width"], 1, 4096)
                and owned.integer(head["action_width"], 1, 16)
                and owned.integer(head["abstain_threshold_q24"], -(2**63), 2**63 - 1),
                "HEAD_OWNED_ARTIFACT_TYPES")
        for key in ("encoder_digest", "head_digest"):
            digest_array(head[key], owned)
        for key in ("weights_q24", "bias_q24"):
            require(type(head[key]) is list and len(head[key]) <= 262144
                    and all(owned.integer(n, -(2**63), 2**63 - 1) for n in head[key]),
                    "HEAD_OWNED_ARTIFACT_NUMBERS")
    for key in ("source_profile_digest", "parent_binding_digest", "candidate_binding_digest"):
        digest_array(pair[key], owned)
    require(type(pair["candidate_ids"]) is list and 1 <= len(pair["candidate_ids"]) <= 16
            and all(type(x) is str and 1 <= len(x) <= 128 for x in pair["candidate_ids"]),
            "HEAD_OWNED_ACTION_TYPES")
    require(digest_array(worker["pair_contract_sha256"], owned) == owned.sha(inputs["pair"])
            and digest_array(pair["parent_sha256"], owned) == owned.sha(inputs["parent"])
            and digest_array(pair["candidate_sha256"], owned) == owned.sha(inputs["candidate"]),
            "HEAD_OWNED_INPUT_BINDING")
    panels = worker["panels"]
    require(type(panels) is list and len(panels) == 2, "HEAD_OWNED_PANELS")
    schedule = []
    for item, panel in zip(panels, ("future", "retention")):
        require(type(item) is dict and set(item) == {"panel", "request_ids"}
                and item["panel"] == panel and type(item["request_ids"]) is list
                and 1 <= len(item["request_ids"]) <= 64
                and all(type(x) is str for x in item["request_ids"]), "HEAD_OWNED_PANELS")
        schedule.extend((panel, identifier) for identifier in item["request_ids"])
    require(len(schedule) <= 64 and type(pair["rows"]) is list
            and len(pair["rows"]) == len(schedule), "HEAD_OWNED_ROWS")
    for row, (_, identifier) in zip(pair["rows"], schedule):
        require(type(row) is dict and set(row) == {"request_id", "input_q24"}
                and row["request_id"] == identifier and type(row["input_q24"]) is list
                and 1 <= len(row["input_q24"]) <= 4096
                and all(owned.integer(n, -(2**63), 2**63 - 1) for n in row["input_q24"]),
                "HEAD_OWNED_FEATURE_FIELDS")
    return worker, pair, parent, candidate, schedule


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_bytes(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(Path(path).parent)


def write_json(path, value, owned):
    write_bytes(path, owned.canonical(value) + b"\n")


def command(value, job, interpreter):
    inputs = job / "inputs"
    return [interpreter, "-I", "-S", "-B", "-c", PREEXEC_SHIM,
            str(value["cpu_ceiling_seconds"]), value["native_executable"]["path"],
            value["native_executable"]["sha256"], str(job / "KERNEL_PREEXEC.json"),
            value["_request_sha256"], str(inputs / INPUT_NAMES["worker"]),
            value["inputs"]["worker"]["sha256"], str(inputs / INPUT_NAMES["pair"]),
            str(inputs / INPUT_NAMES["parent"]), str(inputs / INPUT_NAMES["candidate"])]


def validate_output(job, value, inputs, owned):
    raw = owned.read_bytes(job / "owned/collector/stdout.log", 2 * MAX_INPUT_BYTES)
    output = owned.decode(raw)
    kernel = owned.read_json(job / "KERNEL_PREEXEC.json")
    collected = owned.read_json(job / "owned/collector/result.json")
    original_intent = owned.read_json(job / "owned/collector/intent.json")
    require(type(kernel) is dict and set(kernel) == {
        "schema", "process_id", "request_sha256", "native_executable_sha256",
        "requested_cpu_seconds", "installed_cpu_seconds", "cpu_before_exec_ns",
        "monotonic_before_exec_ns", "core_limits", "no_new_privs", "capability_sets",
        "memfd_seals", "elf_bytes"}, "HEAD_OWNED_KERNEL_FIELDS")
    require(kernel["schema"] == "trnm-hepta-head-preexec-kernel-readback-v1"
            and kernel["request_sha256"] == value["_request_sha256"]
            and kernel["native_executable_sha256"] == value["native_executable"]["sha256"],
            "HEAD_OWNED_KERNEL_BINDING")
    require(owned.integer(kernel["process_id"], 1, 2**31 - 1)
            and kernel["process_id"] == collected["root_identity"]["pid"]
            and owned.integer(kernel["requested_cpu_seconds"], 1, 30)
            and kernel["requested_cpu_seconds"] == value["cpu_ceiling_seconds"]
            and owned.integer(kernel["installed_cpu_seconds"], 1, value["cpu_ceiling_seconds"])
            and owned.integer(kernel["cpu_before_exec_ns"], 0,
                              kernel["installed_cpu_seconds"] * 1_000_000_000 - 1)
            and owned.integer(kernel["monotonic_before_exec_ns"], 1, 2**64 - 1)
            and original_intent["started_monotonic_ns"] <= kernel["monotonic_before_exec_ns"]
            <= collected["completed_monotonic_ns"],
            "HEAD_OWNED_KERNEL_CLOCK")
    require(type(kernel["core_limits"]) is list and len(kernel["core_limits"]) == 2
            and all(type(n) is int and n == 0 for n in kernel["core_limits"])
            and type(kernel["no_new_privs"]) is int and kernel["no_new_privs"] == 1
            and owned.integer(kernel["memfd_seals"], 15, 2**31 - 1)
            and kernel["memfd_seals"] & 15 == 15
            and owned.integer(kernel["elf_bytes"], 1, 512 * 1024 * 1024),
            "HEAD_OWNED_KERNEL_LIMIT")
    caps = kernel["capability_sets"]
    require(type(caps) is dict and set(caps) == {"CapEff", "CapPrm", "CapInh", "CapAmb"}
            and all(owned.integer(n, 0, 2**64 - 1) and n == 0
                    for n in caps.values()), "HEAD_OWNED_KERNEL_PRIVILEGE")
    require(type(output) is dict and set(output) == {
        "profile", "process_id", "kernel_process_cpu_seconds", "process_cpu_before_input_ns", "prediction"}
        and output["profile"] == "trnm-hepta-head-process-output-v1"
        and type(output["process_id"]) is int and output["process_id"] == kernel["process_id"]
        and type(output["kernel_process_cpu_seconds"]) is int
        and output["kernel_process_cpu_seconds"] == kernel["installed_cpu_seconds"]
        and owned.integer(output["process_cpu_before_input_ns"], kernel["cpu_before_exec_ns"],
                          kernel["installed_cpu_seconds"] * 1_000_000_000 - 1),
        "HEAD_OWNED_OUTPUT_PROFILE")
    prediction = output["prediction"]
    _, pair, parent, candidate, schedule = no_label_shapes(inputs, owned)
    unique_maximum = pair["profile"] == UNIQUE_PAIR_PROFILE
    prediction_profile = (UNIQUE_PREDICTION_PROFILE if unique_maximum
                          else "trnm-hepta-head-panel-prediction-v1")
    action_rule = (UNIQUE_ACTION_RULE if unique_maximum
                   else "argmax-lowest-unless-abstain-v1")
    require(type(prediction) is dict and set(prediction) == {
        "profile", "worker_request_sha256", "pair", "action_rule", "rows"}
        and prediction["profile"] == prediction_profile
        and prediction["action_rule"] == action_rule
        and digest_array(prediction["worker_request_sha256"], owned) ==
            value["inputs"]["worker"]["sha256"], "HEAD_OWNED_PREDICTION_IDENTITY")
    identity = prediction["pair"]
    require(type(identity) is dict and set(identity) == {
        "pair_contract_sha256", "parent_sha256", "candidate_sha256",
        "parent_generation", "candidate_generation", "parent_binding_digest",
        "candidate_binding_digest", "candidate_ids", "input_context_digest"},
        "HEAD_OWNED_PREDICTION_PAIR")
    for key, role in (("pair_contract_sha256", "pair"), ("parent_sha256", "parent"),
                      ("candidate_sha256", "candidate")):
        require(digest_array(identity[key], owned) == value["inputs"][role]["sha256"],
                "HEAD_OWNED_PREDICTION_BYTES")
    for key, head in (("parent_generation", parent), ("candidate_generation", candidate)):
        require(owned.integer(identity[key], 1, 2**64 - 1)
                and type(head["generation"]) is int and identity[key] == head["generation"],
                "HEAD_OWNED_PREDICTION_GENERATION")
    for key in ("parent_binding_digest", "candidate_binding_digest"):
        require(digest_array(identity[key], owned) == digest_array(pair[key], owned),
                "HEAD_OWNED_PREDICTION_BINDING")
    digest_array(identity["input_context_digest"], owned)
    require(type(identity["candidate_ids"]) is list
            and all(type(x) is str for x in identity["candidate_ids"])
            and identity["candidate_ids"] == pair["candidate_ids"], "HEAD_OWNED_ACTION_ORDER")
    rows = prediction["rows"]
    require(type(rows) is list and len(rows) == len(schedule), "HEAD_OWNED_OUTPUT_ROWS")
    for row, (panel, identifier) in zip(rows, schedule):
        require(type(row) is dict and set(row) == {
            "panel", "request_id", "input_digest", "parent_action_id", "candidate_action_id"}
            and row["panel"] == panel and row["request_id"] == identifier,
            "HEAD_OWNED_OUTPUT_ROW_IDENTITY")
        digest_array(row["input_digest"], owned)
        for key in ("parent_action_id", "candidate_action_id"):
            require(row[key] is None or (type(row[key]) is str
                    and row[key] in identity["candidate_ids"]), "HEAD_OWNED_OUTPUT_ACTION")
    return raw


def execute(job, request_raw, retained_request_sha256):
    owned = load_owned()
    value = request(request_raw, retained_request_sha256, owned)
    job = absolute(str(job))
    require(str(job.parent.resolve(strict=True)) == str(job.parent)
            and not os.path.lexists(job), "HEAD_OWNED_NEW_PRIVATE_JOB_REQUIRED")
    # Bounded admission/copy preparation is outside the measured child scope.
    inputs = {name: pinned(item, owned) for name, item in value["inputs"].items()}
    no_label_shapes(inputs, owned)
    pinned(value["native_executable"], owned, executable=True)
    interpreter = str(Path(sys.executable).resolve(strict=True))
    fd, python_raw = owned.opened(interpreter, 512 * 1024 * 1024, executable=True)
    os.close(fd)
    job.mkdir(mode=0o700)
    require(stat.S_IMODE(job.stat().st_mode) == 0o700, "HEAD_OWNED_PRIVATE_JOB_MODE")
    sync_directory(job.parent)
    (job / "inputs").mkdir(mode=0o700)
    sync_directory(job)
    write_bytes(job / "REQUEST.json", request_raw)
    for name, raw in inputs.items():
        write_bytes(job / "inputs" / INPUT_NAMES[name], raw)
    value = dict(value, _request_sha256=retained_request_sha256)
    argv = command(value, job, interpreter)
    profile = dict(schema=owned.RAW_PROFILE, scope=owned.SCOPE,
        request_sha256=retained_request_sha256, wall_limit_ns=value["wall_limit_ns"],
        cleanup_grace_ms=3000, max_processes=64, max_log_bytes=2*MAX_INPUT_BYTES,
        command_sha256=owned.digest(argv), cwd=str(job / "inputs"), environment={},
        executable_sha256=owned.sha(python_raw), supervisor_executable_sha256=owned.sha(python_raw),
        collector_source_sha256=owned.COLLECTOR_SHA256, measurement_source_sha256=OWNED_SHA256,
        supervisor_environment=owned.SUPERVISOR_ENV, supervisor_isolation_flags=owned.SUPERVISOR_FLAGS,
        caller_wait4_abi=owned.raw_wait4_module().runtime_abi(),
        caller_wait4_source_sha256=owned.RAW_WAIT4_SHA256)
    profile_pin = owned.digest(profile)
    owned.validate_profile(profile, profile_pin, argv, job / "inputs")
    write_json(job / "PROFILE.json", profile, owned)
    write_json(job / "ADAPTER_SOURCE.json", {
        "adapter_sha256": owned.sha(owned.read_bytes(Path(__file__), MAX_INPUT_BYTES)),
        "preexec_shim_sha256": owned.sha(PREEXEC_SHIM.encode()),
        "measurement_source_sha256": OWNED_SHA256,
        "collector_source_sha256": owned.COLLECTOR_SHA256,
        "raw_wait4_source_sha256": owned.RAW_WAIT4_SHA256}, owned)
    try:
        observed = owned.measure_owned(job / "owned", argv, job / "inputs", profile, profile_pin)
    except BaseException as error:
        write_json(job / "OUTCOME_UNKNOWN.json", {
            "schema": RESULT, "status": "UNKNOWN", "request_sha256": retained_request_sha256,
            "profile_sha256": profile_pin, "error_type": type(error).__name__,
            "error": str(error)[:4096], "cpu_ns": None, **NO_AUTHORITY}, owned)
        raise
    output_pin = error = None
    if observed["command_success"]:
        try:
            raw = validate_output(job, value, inputs, owned)
            write_bytes(job / "native-output.json", raw)
            output_pin = owned.sha(raw)
        except (OSError, ValueError, TypeError, KeyError) as failure:
            error = type(failure).__name__ + ": " + str(failure)
    status = ("COMPLETED_OUTPUT_SHAPE" if output_pin is not None else
              "OUTPUT_REFUSED" if observed["command_success"] else
              "HANDOFF_REFUSED" if observed["status"] == "COMPLETED" else observed["status"])
    report = dict(schema=RESULT, status=status, request_sha256=retained_request_sha256,
        profile_sha256=profile_pin, native_output_sha256=output_pin, output_error=error,
        kernel_preexec_sha256=(owned.sha(owned.read_bytes(job / "KERNEL_PREEXEC.json"))
                              if (job / "KERNEL_PREEXEC.json").is_file() else None),
        owned_observation=observed, **NO_AUTHORITY)
    write_json(job / "RESULT.json", report, owned)
    return report


def inspect(job, retained_request_sha256):
    """Retained data only; no caller observations can upgrade cold history."""
    owned = load_owned()
    job = absolute(str(job))
    raw = owned.read_bytes(job / "REQUEST.json", 65536)
    request(raw, retained_request_sha256, owned)
    result = owned.read_json(job / "RESULT.json")
    require(type(result) is dict and set(result) == {
        "schema", "status", "request_sha256", "profile_sha256", "native_output_sha256",
        "output_error", "kernel_preexec_sha256", "owned_observation"} | set(NO_AUTHORITY)
        and result["schema"] == RESULT
        and result["request_sha256"] == retained_request_sha256
        and result["status"] in {"COMPLETED_OUTPUT_SHAPE", "OUTPUT_REFUSED",
                                 "HANDOFF_REFUSED", "FAILED", "UNKNOWN"},
        "HEAD_OWNED_HISTORY_IDENTITY")
    for key in NO_AUTHORITY:
        require(result.get(key) is False, "HEAD_OWNED_HISTORY_AUTHORITY")
    profile = owned.read_json(job / "PROFILE.json")
    require(owned.digest(profile) == result.get("profile_sha256"), "HEAD_OWNED_HISTORY_PROFILE")
    output = job / "native-output.json"
    require(result.get("native_output_sha256") ==
            (owned.sha(owned.read_bytes(output, 2*MAX_INPUT_BYTES)) if output.is_file() else None),
            "HEAD_OWNED_HISTORY_OUTPUT")
    kernel = job / "KERNEL_PREEXEC.json"
    require(result["kernel_preexec_sha256"] ==
            (owned.sha(owned.read_bytes(kernel)) if kernel.is_file() else None),
            "HEAD_OWNED_HISTORY_KERNEL")
    observed = owned.verify_owned_readback(job / "owned", result["profile_sha256"])
    snapshot = result["owned_observation"]
    require(type(snapshot) is dict and set(snapshot) == set(observed),
            "HEAD_OWNED_HISTORY_OBSERVATION")
    for key in observed:
        if key in ("command_success", "caller_handoff_within_wall_cap"):
            require(type(snapshot[key]) is bool, "HEAD_OWNED_HISTORY_HANDOFF_TYPE")
        else:
            require(owned.canonical(snapshot[key]) == owned.canonical(observed[key]),
                    "HEAD_OWNED_HISTORY_OBSERVATION")
    require(not snapshot["command_success"] or
            (snapshot["caller_handoff_within_wall_cap"] and snapshot["status"] == "COMPLETED"),
            "HEAD_OWNED_HISTORY_HANDOFF")
    require((result["status"] == "COMPLETED_OUTPUT_SHAPE") ==
            (result["native_output_sha256"] is not None), "HEAD_OWNED_HISTORY_OUTPUT_STATUS")
    require(observed["command_success"] is False, "HEAD_OWNED_HISTORY_IS_NOT_CURRENT")
    return dict(schema=HISTORICAL, retained_status=result["status"],
                request_sha256=retained_request_sha256,
                native_output_sha256=result["native_output_sha256"],
                historical_owned_readback=observed, **NO_AUTHORITY)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    run = sub.add_parser("run")
    run.add_argument("--request", type=Path, required=True)
    run.add_argument("--request-sha256", required=True)
    run.add_argument("--out", type=Path, required=True)
    read = sub.add_parser("inspect")
    read.add_argument("--out", type=Path, required=True)
    read.add_argument("--request-sha256", required=True)
    args = parser.parse_args(argv)
    if args.mode == "inspect":
        print(json.dumps(inspect(args.out, args.request_sha256), sort_keys=True))
        return 0
    owned = load_owned()
    result = execute(args.out, owned.read_bytes(args.request, 65536), args.request_sha256)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "COMPLETED_OUTPUT_SHAPE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
