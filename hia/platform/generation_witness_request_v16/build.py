"""Build the real HIA request protocol and its HIA-emitted opaque carrier."""
from __future__ import annotations
import hashlib,json,os,subprocess,tempfile
from pathlib import Path
from hia.platform.generation_witness_request_v16.binding import bind_sources
from hia.platform.generation_witness_request_v16.emission import build_carrier
from hia.platform.generation_witness_request_v16.link_readback import check_carrier
from hia.tools.toolchain import HIA_ROOT,build_native,pinned_toolchain
HERE=Path(__file__).resolve().parent
ROOT=HIA_ROOT.parent
EXPORTS={"trnm_witness_request_v16_"+role for role in ("new","request","is_unavailable","close")}
SYMBOL="trnm_generation_witness_request_v16_step"
def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, reason):
    if not value:
        raise ValueError(reason)


def command(args, *, output, stages):
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
    if "TMPDIR" in os.environ:
        env["TMPDIR"] = os.environ["TMPDIR"]
    argv = [str(x) for x in args]
    label = "command-" + str(len(stages)).zfill(3)
    stdout = stderr = b""
    code = None
    timed_out = False
    problem = None
    try:
        result = subprocess.run(argv, capture_output=True, env=env,
                                stdin=subprocess.DEVNULL, timeout=40)
        stdout, stderr, code = result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired as error:
        stdout, stderr = error.stdout or b"", error.stderr or b""
        timed_out, problem = True, error
    except BaseException as error:
        problem = error
    finally:
        (output / (label + ".stdout.raw")).write_bytes(stdout)
        (output / (label + ".stderr.raw")).write_bytes(stderr)
        row = {"argv": argv, "returncode": code, "timed_out": timed_out,
               "timeout_seconds": 40, "stdout_path": label + ".stdout.raw",
               "stderr_path": label + ".stderr.raw",
               "stdout_sha256": sha(stdout), "stderr_sha256": sha(stderr)}
        if problem is not None:
            row["exception"] = repr(problem)
        stages.append(row)
        (output / (label + ".json")).write_text(json.dumps(row, sort_keys=True, indent=2) + "\n")
    if problem is not None:
        raise problem
    result.check_returncode()
    return stdout


class LinkedRequest:
    """Owned test image; physical callbacks never supply protocol decisions."""
    def __init__(self,backend,*,output=None):
        pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols
        need(backend in ("direct","selfhost"),"Unknown native backend")
        inputs=bind_sources()
        self._temporary=(tempfile.TemporaryDirectory(prefix="witness-request-v16-link-")
                         if output is None else None)
        out=Path(self._temporary.name) if self._temporary else Path(output).absolute()
        if output is not None:out.mkdir(mode=0o700)
        self.library=out/"witness-request.so"
        self.receipt={"schema":"trnm.hia.witness-request-linked.v16","status":"FAIL",
                      "backend":backend,"stages":[],"runtime_c_carrier":False,
                      "normal_execution_qualified":False}
        tools={name:Path("/usr/bin",name).resolve(strict=True)
               for name in ("cc","ld","objcopy","nm","readelf","as","objdump")}
        tool_hashes={name:sha(path.read_bytes()) for name,path in tools.items()}
        def execute(args):
            return command(args,output=out,stages=self.receipt["stages"])
        try:
            execute(["bash",ROOT/"scripts/project-preflight.sh","--dev"])
            execute([os.sys.executable,"-I","-S","-B",HERE/"authoring/generate_owner.py",
                     "--reference-root",ROOT,"--check"])
            carrier=build_carrier(backend,False,out,inputs,self.receipt,tools)
            carrier_bytes=carrier.read_bytes()
            raw,renamed=out/"step.o",out/"step-private.o"
            options={} if backend=="direct" else {
                "compiler":os.environ.get("HIA_NATIVE_COMPILER"),
                "compiler_sha256":os.environ.get("HIA_NATIVE_COMPILER_SHA256")}
            receipt,program=build_native(HERE/"owner.hepta",raw,kind="object",
                                        byte_exports=("f0",),backend=backend,**options)
            need(not receipt.get("claims",{}).get("fallback_used"),"Native fallback refused")
            for captured in receipt["chain_migration"]["inputs"]:
                path=HIA_ROOT/captured["path"];value=path.read_bytes()
                need(sha(value)==captured["sha256"] and
                     (path not in inputs or inputs[path]==value),"Native source interval changed")
                inputs[path]=value
            before=inspect_object_symbols(raw.read_bytes(),"ELF64",62)
            exports=frozenset(receipt["exports"])
            allowed={"calloc","free"} if backend=="selfhost" else {
                "abort","calloc","free","memcpy","memset","memmove"}
            need(before["defined"]==exports and "f0" in exports and
                 before["undefined"]<=allowed and
                 (backend!="selfhost" or exports=={"f0"}),"Bare native object surface differs")
            execute([tools["objcopy"],"--redefine-sym","f0="+SYMBOL,
                     *("--localize-symbol="+name for name in sorted(exports-{"f0"})),raw,renamed])
            after=inspect_object_symbols(renamed.read_bytes(),"ELF64",62)
            need(after=={**before,"defined":frozenset({SYMBOL})},"Private binding changed ABI")
            for tag,path in (("before",raw),("after",renamed)):
                execute([tools["objcopy"],"--dump-section",
                         ".text="+str(out/("step-"+tag+".text")),path,out/("step-"+tag+"-copy.o")])
            text=(out/"step-before.text").read_bytes()
            need(text and text==(out/"step-after.text").read_bytes(),
                 "Private binding changed machine instructions")
            symbols=inspect_object_symbols(carrier_bytes,"ELF64",62)
            need(symbols["defined"]==EXPORTS and symbols["undefined"]==
                 {SYMBOL,"calloc","free","memcpy","memset"},"Carrier imports or exports differ")
            execute([tools["cc"],"-shared",
                     "-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--gc-sections,--no-relax",
                     "-Wl,--version-script="+str(HERE/"exports.map"),carrier,renamed,"-o",self.library])
            dynamic=execute([tools["nm"],"-D","--defined-only",self.library]).decode().splitlines()
            need({line.split()[-1] for line in dynamic if line.strip()}==EXPORTS,
                 "Unexpected public native export")
            image=self.library.read_bytes()
            machine=check_carrier(image,carrier_bytes,observed=False)
            need(all(not path.is_symlink() and path.read_bytes()==data for path,data in inputs.items()),
                 "Source changed during build")
            need({name:sha(path.read_bytes()) for name,path in tools.items()}==tool_hashes,
                 "Platform build tool changed")
            bind_sources()
            self.artifact_sha256=sha(image)
            self.receipt.update(status="PASS",artifact_sha256=self.artifact_sha256,
                units={"step":{"receipt":receipt,"symbol":SYMBOL,"text_sha256":sha(text),
                    "private_sha256":sha(renamed.read_bytes()),"functions":len(program["functions"]),
                    "operations":sum(len(b["ops"]) for f in program["functions"] for b in f["blocks"])}},
                public_exports=sorted(EXPORTS),tools=tool_hashes,
                sources={str(path):sha(data) for path,data in inputs.items()},
                carrier_machine_readback=machine,private_rename_text_equal=True,
                actual_native_emitted_carrier=True,runtime_c_carrier=False,
                current_request_and_reply_decisions_in_hia=True,
                persistent_private_last_verified_and_unavailable=True,
                actual_sign_selfverify_and_reply_verify_retained=True,
                actual_transport_and_instant_clock_retained=True,
                canonical_binding_and_independent_pin_retained=True,
                original_public_current_deadline_ns=250000000,
                native_stage_budget=9,physical_effect_count_max=8,
                matching_cas_stage_count=8,matching_cas_physical_effect_count=7,
                native_constructor_authentication_retired=False,
                currentness_is_not_a_lease=True,advance_logic_in_hia=True,
                inherited_deadline_logic_in_hia=True,
                matching_cas_receipt_skips_final_deadline=True,
                normal_request_profile_qualified=False,
                independent_service_administration_qualified=False,
                normal_execution_qualified=False)
        finally:
            (out/"build.json").write_text(json.dumps(self.receipt,indent=2,sort_keys=True)+"\n")
    def close(self):
        if self._temporary:self._temporary.cleanup()
    def __enter__(self):
        return self
    def __exit__(self,*_):
        self.close()
