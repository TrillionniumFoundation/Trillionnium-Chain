import hashlib,json,os,sys,types
from pathlib import Path
def need(ok,reason):
    if not ok: raise ValueError(reason)
def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def pairs(items):
    result={}
    for key,value in items:
        need(key not in result,"HEAD_LIVE_BRIDGE_DUPLICATE")
        result[key]=value
    return result
module=types.ModuleType("_compiled_fixed_head_adapter")
module.__file__=ADAPTER_PATH
exec(compile(ADAPTER_SOURCE,ADAPTER_PATH,"exec"),module.__dict__)
owned=module.load_owned()
need(owned.sha(owned.read_bytes(Path(ADAPTER_PATH),1048576))==owned.sha(ADAPTER_SOURCE.encode()),"HEAD_LIVE_ADAPTER_SOURCE")
os.write(1,b"TRNM_HEAD_OWNER_READY_V1\n")
raw=sys.stdin.buffer.read(65537)
need(0<len(raw)<=65536,"HEAD_LIVE_BRIDGE_INPUT_BOUND")
envelope=json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:need(False,"HEAD_LIVE_BRIDGE_NONFINITE"))
need(type(envelope) is dict and set(envelope)=={"schema","binding","request","job"} and envelope["schema"]=="trnm-hepta-head-live-dispatch-v1" and canonical(envelope)==raw,"HEAD_LIVE_BRIDGE_INPUT")
binding=envelope["binding"]
need(type(binding) is dict and set(binding)=={"schema","target_id","owner_id","operation","nonce","request_sha256","native_sha256","python_sha256","bridge_sha256","native_argv_sha256"} and binding["schema"]=="trnm-hepta-head-live-binding-v1" and all(owned.hex_pin(binding[key]) for key in binding if key!="schema"),"HEAD_LIVE_BRIDGE_BINDING")
request_raw=canonical(envelope["request"]);request_pin=owned.sha(request_raw)
need(request_pin==binding["request_sha256"] and envelope["request"]["native_executable"]["sha256"]==binding["native_sha256"],"HEAD_LIVE_BRIDGE_REQUEST")
job=Path(envelope["job"])
report=module.execute(job,request_raw,request_pin)
value=dict(envelope["request"],_request_sha256=request_pin)
interpreter=str(Path(sys.executable).resolve(strict=True))
fd,python_raw=owned.opened(interpreter,512*1024*1024,executable=True)
os.close(fd)
need(owned.sha(python_raw)==binding["python_sha256"],"HEAD_LIVE_BRIDGE_PYTHON")
native_argv=[value["native_executable"]["path"],str(value["cpu_ceiling_seconds"]),
             str(job/"inputs"/"worker.json"),value["inputs"]["worker"]["sha256"],
             str(job/"inputs"/"pair.json"),str(job/"inputs"/"parent.json"),str(job/"inputs"/"candidate.json")]
need(owned.digest(native_argv)==binding["native_argv_sha256"],"HEAD_LIVE_BRIDGE_NATIVE_ARGV")
profile=owned.read_json(job/"PROFILE.json")
need(owned.digest(profile)==report["profile_sha256"] and profile["command_sha256"]==owned.digest(module.command(value,job,interpreter)),"HEAD_LIVE_BRIDGE_PROFILE")
native_raw=None
if report["status"]=="COMPLETED_OUTPUT_SHAPE":
    native_raw=owned.read_bytes(job/"native-output.json",2097152)
    need(owned.sha(native_raw)==report["native_output_sha256"],"HEAD_LIVE_BRIDGE_OUTPUT")
frame=dict(schema="trnm-hepta-head-live-return-v1",binding=binding,status=report["status"],
           profile_sha256=report["profile_sha256"],profile_command_sha256=profile["command_sha256"],
           kernel_preexec_sha256=report["kernel_preexec_sha256"],native_argv=native_argv,
           native_output=None if native_raw is None else native_raw.decode("utf-8"),
           native_output_sha256=report["native_output_sha256"],output_error=report["output_error"],
           observation=report["owned_observation"])
wire=canonical(frame)+b"\n"
need(len(wire)<=2097152,"HEAD_LIVE_BRIDGE_OUTPUT_BOUND")
sys.stdout.buffer.write(wire);sys.stdout.buffer.flush()
