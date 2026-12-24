#!/usr/bin/env python3
"""Native host replay of the corrected fixed Duration/None timeout corpus only."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import signal
import struct
import subprocess
import tarfile
from types import SimpleNamespace

HELPER = "hia_nds1_m04_native_replay.py"
HELPER_SHA = "3ac7a47c43d3206e759f3dc4810b4280f61961b6f49b52ce9bfb88e96992803a"
_helper = Path(__file__).absolute().with_name(HELPER)
if _helper.is_symlink() or hashlib.sha256(_helper.read_bytes()).hexdigest() != HELPER_SHA:
    raise ValueError("reviewed native replay helper identity differs")
import hia_nds1_m04_native_replay as native

need, digest, ident, ordinary, decode, git, bind_at = (
    native.need, native.digest, native.ident, native.ordinary, native.decode,
    native.git, native.bind_at)
EVIDENCE = "hia/qualification/chain-socket-fixed-timeout-cross-target-20261224/"
SOURCE = "hia/platform/socket_timeout_v1/"
OBS_SHA = "2a35bc975a57ebfbc5dd223c1dbe7e0b74bd788d57706799fbccab931c4d82d0"
ARCHIVE = {"bytes": 7880056, "sha256": "3658bbf3ed536a6c0075cc4fcaa0fe1b38fff540758f8beca8a8e48f1c0e0d38"}
GUARDS = {"bytes": 4104400, "sha256": "ac5545fa3eb2ed326b3603fe7cf7e74322216a18c1b3f281e883d655e795e797"}
OLD = "a148b0c21cc5433bcb06a5e684516be0747b0261"
INGRESS = "trillionnium/crates/trnm-pon-node/src/ingress.rs"
OLD_SHA = "5c3fa400b4b7e9dc2d3331b0a37848e2d421c18d886abaaf6bb288e405f24f64"
LOCKS = {"hia/toolchain.lock.json": "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
         "hia/tools/toolchain.py": "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
         "rust-toolchain.toml": "24ef3b9d3edbd850aa386cb0a98e10450b0030991a4537cb359f54d49dbbb33a"}
RUNNER = ("scripts/ci/"+HELPER, "scripts/ci/hia_socket_timeout_native_replay.py",
          "scripts/ci/test_hia_socket_timeout_native_replay.py", ".github/workflows/hia-socket-timeout-native-replay.yml")
TESTS = {"bounded_real_read_expiry_and_reset_keep_socket_usable",
         "exact_duration_conversion_none_zero_truncation_minimum_and_time_t_saturation",
         "exact_one_setsockopt_and_zero_duration_no_call",
         "full_errno_domain_and_atomic_malformed_transition_guards",
         "real_ipv4_ipv6_original_kernel_getter_and_borrowed_descriptor_parity",
         "real_raw_faults_preserve_errno_and_zero_before_kernel_request"}
TARGET = "exact_one_setsockopt_and_zero_duration_no_call"
READONLY = (r"_ZN15external_guards2RO17h[0-9a-f]+E",)
REFUSALS = ("semantic-native-number", "socket-level", "option", "negative-seconds", "microseconds-out-of-range", "socklen")
PRIVATE = (b"/home/qian-qi", b"/tmp/dot-", b"desktop-ts", b"rog-ts")


def admitted(obs, archive):
    need(digest(obs) == OBS_SHA and ident(archive) == ARCHIVE, "frozen corrected archive/observation differs")
    doc = decode(obs)
    need(doc["archive"] == ARCHIVE and len(doc["members"]) == 77
         and len(doc["source_identities"]) == 18, "corrected archive denominator differs")
    need(doc["upstream_revision"] == "f33d8da316de8fdf27b504371f1a5310997ff548"
         and doc["upstream_tree"] == "378bc0dc613befc7006f1514bd2229357ae0d07c"
         and all(doc[k] is False for k in ("physical_arm_observed", "production_changed",
             "whole_chain_native", "whole_node_qualified", "ordinary_consumer_activated",
             "actual_kernel_timeout_eintr_observed")), "frozen scope differs")
    result = {}; total = 0
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:xz") as tar:
        for item in tar:
            key = item.name
            need(PurePosixPath(key).name == key and key in doc["members"] and key not in result
                 and item.isfile() and item.type in (tarfile.REGTYPE, tarfile.AREGTYPE), "unexpected archive member")
            row = doc["members"][key]
            need(item.size == row["bytes"] and 0 <= item.size <= 12 << 20, "archive member extent differs")
            total += item.size
            need(total <= 64 << 20, "archive expanded budget exceeded")
            f = tar.extractfile(item)
            need(f is not None, "archive member missing")
            raw = f.read(item.size+1)
            need(ident(raw) == row and not any(x in raw for x in PRIVATE), "archive member differs: "+key)
            result[key] = raw
    need(set(result) == set(doc["members"]) and ident(result["common-guards.bin"]) == GUARDS,
         "archive inventory/raw stream differs")
    for arch in native.ARCH:
        target = doc["experimental_targets"][arch]
        need(target["raw_stream"] == GUARDS and target["raw_guard_records"] == 16550
             and target["natural_errno_transitions"] == 16380 and target["actual_original_differential_tests"] == 6
             and target["external_abi_controls"] == 4 and target["static_readonly_input"] is True
             and target["typed_static_error_shape_verified"] is True
             and target["actual_zero_duration_no_syscall"] is True, "frozen target scope differs")
    need(set(doc["aarch64_actual_transport_refusals"]) == set(REFUSALS), "frozen refusal roster differs")
    return doc, result


def load(root, head):
    obs = ordinary(root/(EVIDENCE+"observation.json"), 1<<20)
    archive = ordinary(root/(EVIDENCE+"artifacts.tar.xz"), 8<<20)
    for name, raw in (("observation.json", obs), ("artifacts.tar.xz", archive)):
        bind_at(root, head, EVIDENCE+name, raw)
    return admitted(obs, archive)


def binding(root, head, hosted, doc, files):
    need(re.fullmatch("[0-9a-f]{40}", head) and git(root, "rev-parse", "HEAD") == head, "wrong Chain head")
    if hosted:
        need(not git(root, "status", "--porcelain=v1", "--untracked-files=no"), "tracked source drift")
    source = {}
    for rel, expected in doc["source_identities"].items():
        raw = ordinary(root/(SOURCE+rel), 1<<20)
        need(ident(raw) == expected and raw == files[rel], "corrected source differs: "+rel)
        bind_at(root, head, SOURCE+rel, raw)
        source[SOURCE+rel] = ident(raw)|{"blob": native.blob_id(raw)}
    for rel, expected in LOCKS.items():
        raw = ordinary(root/rel, 1<<20)
        need(digest(raw) == expected, "stock toolchain source differs")
        bind_at(root, head, rel, raw)
        source[rel] = ident(raw)|{"blob": native.blob_id(raw)}
    gate = ordinary(root/"config/hia-migration-v1.json", 2<<20)
    bind_at(root, head, "config/hia-migration-v1.json", gate)
    need(next(x for x in decode(gate)["blocking_gates"] if x["id"] == "cross-target")["state"] == "OPEN",
         "finite replay cannot alter stock gate")
    runner = {}
    for rel in RUNNER:
        raw = ordinary(root/rel, 1<<20)
        bind_at(root, head, rel, raw)
        runner[rel] = ident(raw)|{"blob": native.blob_id(raw)}
    need(runner[RUNNER[0]]["sha256"] == HELPER_SHA, "reviewed helper changed")
    old = git(root, "show", OLD+":"+INGRESS, raw=True)
    need(digest(old) == OLD_SHA and ident(old)|{"commit":OLD,"git_blob":native.blob_id(old)}
         == doc["historical_original_ingress"], "original caller source differs")
    bind_at(root, OLD, INGRESS, old)
    return {"head":head, "tree":git(root,"rev-parse","HEAD^{tree}"), "source":source,
            "runner":runner, "historical":doc["historical_original_ingress"], "migration_gate":ident(gate)}


def verify_original(root, rust_src, work, doc, files):
    rust_src = rust_src.resolve(strict=True)
    historical = work/"original-ingress.rs"
    historical.write_bytes(git(root, "show", OLD+":"+INGRESS, raw=True))
    script = root/(SOURCE+"qualify.py")
    raw = ordinary(script, 1<<20)
    need(raw == files["qualify.py"], "original verifier differs")
    ns = {"__name__":"frozen_corrected_timeout_verifier","__file__":str(script)}
    exec(compile(raw, "qualify.py", "exec"), ns)
    result = ns["verify_original"](SimpleNamespace(original_ingress=historical, rustc=rust_src.parents[3]/"bin/rustc"))
    need(result == doc["original_std_source_binding"] == decode(files["original-binding-verified.json"]),
         "original std source binding differs")
    return result


def parse_tests(stdout, stderr, targeted=False):
    need(not stderr, "original test stderr differs")
    names = re.findall(rb"(?m)^test ([A-Za-z0-9_]+) \.\.\. ok$", stdout)
    expected = {TARGET.encode()} if targeted else {n.encode() for n in TESTS}
    n,filtered = len(expected),5 if targeted else 0
    need(len(names) == n and set(names) == expected
         and re.search(rb"(?m)^test result: ok\. "+str(n).encode()+rb" passed; 0 failed; 0 ignored; 0 measured; "+str(filtered).encode()+rb" filtered out;",stdout),
         "original timeout roster/result differs")
    return sorted(x.decode() for x in names)


def trace_summary(raw):
    calls = [x for x in raw.decode("ascii").splitlines() if "setsockopt(" in x]
    # The original localhost listener's single SO_REUSEADDR setup call is
    # separate from the eight exact timeout calls on the borrowed stream.
    # Reject every other call, including an extra timeout for zero duration.
    need(len(calls) == 9, "timeout native syscall count differs")
    listener = re.search(r"setsockopt\((\d+),\s*SOL_SOCKET,\s*SO_REUSEADDR,\s*\[1\],\s*4\)\s*=\s*0\s*$", calls[0])
    need(listener is not None, "original listener setup differs")
    calls = calls[1:]
    expected = [(20,0,1),(20,0,0),(21,5,0),(21,0,0)]*2
    actual=[]; fds=[]
    for line in calls:
        m = re.search(r'setsockopt\((\d+),\s*SOL_SOCKET,\s*(SO_RCVTIMEO(?:_OLD)?|SO_SNDTIMEO(?:_OLD)?),\s*(.+),\s*16\)\s*=\s*0\s*$', line)
        need(m is not None, "timeout native syscall level/option/length/result differs")
        option = 20 if m[2].startswith("SO_RCVTIMEO") else 21
        v = m[3]
        if re.fullmatch(r'"(?:\\x[0-9a-f]{2}){16}"', v):
            seconds,micros = struct.unpack("<qq",bytes.fromhex(v[1:-1].replace("\\x","")))
        else:
            decoded = re.fullmatch(r"\{tv_sec=(-?\d+),\s*tv_usec=(-?\d+)\}",v)
            need(decoded is not None,"timeout native timeval bytes unavailable")
            seconds,micros=map(int,decoded.groups())
        actual.append((option,seconds,micros)); fds.append(int(m[1]))
    need(actual == expected and len(set(fds)) == 1 and fds[0] != int(listener[1]), "timeout native arguments/borrowed descriptor differ")
    return {"calls":8,"timevals":[list(x) for x in actual],"raw_trace_sha256":digest(raw),
            "native_results":[0]*8,"listener_setup_calls":1,"zero_duration_no_syscall":True}


def refusal_elf(raw):
    # Six tiny immutable rejection harnesses call only the transport, not
    # f0. Validate static native ELF geometry, executable entry and W^X/stack.
    need(raw[:7] == b"\x7fELF\x02\x01\x01" and 64 <= len(raw) <= 4096, "invalid refusal ELF")
    typ,machine,version,entry,phoff,shoff,_,eh,phs,phn,shs,shn,_ = struct.unpack_from("<HHIQQQIHHHHHH",raw,16)
    need((typ,machine,version,eh,phs,shs)==(2,183,1,64,56,64) and phn==2 and shn==5
         and phoff+phs*phn<=len(raw) and shoff+shs*shn<=len(raw), "refusal ELF geometry differs")
    load=0; stack=0
    for i in range(phn):
        t,flags,off,v,_,fs,ms,_ = struct.unpack_from("<IIQQQQQQ",raw,phoff+i*phs)
        if t==1:
            need(flags==5 and fs==ms and off+fs<=len(raw) and v<=entry<v+ms, "refusal executable extent differs")
            load+=1
        elif t==0x6474e551:
            need(flags==6 and fs==ms==0, "refusal stack differs"); stack+=1
        else:
            raise ValueError("unexpected refusal ELF segment")
    need(load==stack==1, "refusal ELF not exactly static")
    return ident(raw)|{"machine":183,"elf_type":2,"direct_exec":True}


def refusal_trace(raw, rc):
    need(rc in (-signal.SIGTRAP,128+signal.SIGTRAP) and b"SIGTRAP" in raw
         and b"setsockopt(" not in raw, "transport rejection must trap before any setsockopt")
    return {"signal":"SIGTRAP","actual_setsockopt_calls":0,"raw_trace_sha256":digest(raw)}


def replay(root, head, mode, rust_src, out):
    arch = native.native_host(mode,head)
    doc,files = load(root,head)
    before = binding(root,head,mode=="hosted",doc,files)
    need(out.is_absolute() and out == out.resolve(strict=False) and root not in out.parents and not out.exists() and not out.is_symlink()
         and not any(x.is_symlink() for x in out.parents), "fresh external output required")
    out.mkdir(mode=0o700); work=out/"work"; work.mkdir(mode=0o700)
    original = verify_original(root,rust_src,work,doc,files)
    strace = Path("/usr/bin/strace").resolve(strict=True)
    ver,err = native.run([strace,"--version"],work,out,"strace-version")
    need(not err,"strace version failed")
    target=doc["experimental_targets"][arch]
    runtime=None; elfs={}
    for role,suffix,readonly in (("tests","tests",()),("guards","guards",()),("external","external-guards",READONLY)):
        raw=files[arch+"-"+suffix]; e=work/role
        elfs[role]=native.elf(raw,arch,3,readonly); native.write_exe(e,raw)
        got=native.native_runtime(e,target["elf_needed_runtime_files"])
        need(runtime is None or got==runtime,"native timeout runtime differs"); runtime=got
    so,se=native.run([work/"tests","--test-threads=1","--nocapture"],work,out,"native-tests")
    tests=parse_tests(so,se)
    trace=work/"private.trace"
    so,se=native.run([strace,"-f","-xx","-s","64","-e","trace=setsockopt","-o",trace,
                      work/"tests",TARGET,"--exact","--test-threads=1"],work,out,"native-trace-test")
    targeted=parse_tests(so,se,True); syscall=trace_summary(ordinary(trace,1<<20))
    so,se=native.run([work/"guards"],work,out,"native-guards")
    need(so==files["common-guards.bin"] and se==files[arch+"-guards.stderr"],"native timeout guards differ")
    ext_so,ext_se=native.run([work/"external"],work,out,"native-external")
    need(ext_so==files[arch+"-external.stdout"] and ext_se==files[arch+"-external.stderr"],"native external controls differ")
    for role,suffix in (("tests","tests"),("guards","guards"),("external","external-guards")):
        need(ordinary(work/role,12<<20)==files[arch+"-"+suffix],"executed artifact changed")
    refusals={}; stock={}
    if arch=="aarch64":
        for i,name in enumerate(REFUSALS,1):
            raw=files[f"arm-refusal-{i}.elf"]; e=work/f"refusal-{i}"; info=refusal_elf(raw)
            native.write_exe(e,raw); tr=work/f"refusal-{i}.trace"
            with (out/f"refusal-{i}.stdout").open("xb") as a, (work/f"refusal-{i}.stderr").open("xb") as b:
                p=subprocess.Popen([str(strace),"-f","-e","trace=setsockopt","-o",str(tr),str(e)],cwd=work,
                    env=native.env_clean(),stdin=subprocess.DEVNULL,stdout=a,stderr=b,
                    close_fds=True,start_new_session=True,preexec_fn=native.limits)
                try:
                    p.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid,signal.SIGKILL);p.wait()
                    raise ValueError("native transport refusal exceeded deadline")
            need(ordinary(out/f"refusal-{i}.stdout",1<<20)==files[f"arm-refusal-{i}.stdout"]
                 and ordinary(e,4096)==raw,"native refusal artifact/stdout differs")
            refusals[name]=info|refusal_trace(ordinary(tr,1<<20),p.returncode)
    else:
        for kind in ("direct","selfhost"):
            key=f"stock-{kind}-guards"; raw=files[key]; e=work/key
            info=native.elf(raw,arch,3);native.write_exe(e,raw)
            need(native.native_runtime(e,target["elf_needed_runtime_files"])==runtime,"stock replay runtime differs")
            got,se=native.run([e],work,out,key)
            need(got==files["common-guards.bin"] and se==files[key+".stderr"],"stock exact raw replay differs")
            stock[kind]={"elf":info,"raw":ident(got)}
        key="stock-direct-external-guards"; raw=files[key]; e=work/key
        info=native.elf(raw,arch,3,READONLY);native.write_exe(e,raw)
        need(native.native_runtime(e,target["elf_needed_runtime_files"])==runtime,"stock direct external runtime differs")
        got,se=native.run([e],work,out,key)
        need(got==files["stock-direct-external.stdout"] and se==files["stock-direct-external.stderr"]
             and ordinary(e,12<<20)==raw,"stock direct external controls differ")
        stock["direct"]["external"]=info
    need(binding(root,head,mode=="hosted",doc,files)==before,"source interval changed")
    need(ident(ordinary(root/(EVIDENCE+"artifacts.tar.xz"),8<<20))==ARCHIVE
         and digest(ordinary(root/(EVIDENCE+"observation.json"),1<<20))==OBS_SHA,"archive interval changed")
    need(verify_original(root,rust_src,work,doc,files)==original,"original interval changed")
    shutil.rmtree(work)
    result={"schema":"trnm.hia.experimental.socket-fixed-timeout-native-replay.v1",
            "status":"finite_fixed_timeout_native_replay_pass","mode":mode,"architecture":arch,
            "native_direct_execution":True,"github_hosted_native":mode=="hosted","physical_bare_metal_asserted":False,
            "qemu_used":False,"fresh_hia_recompile":False,"stock_cross_target_gate_qualified":False,
            "ordinary_production_qualified":False,"actual_kernel_eintr_qualified":False,
            "source_binding":before,"original_std_source_binding":original,"archive":ARCHIVE,"observation_sha256":OBS_SHA,
            "elfs":elfs,"native_runtime":runtime,"tests":tests,"targeted":targeted,"native_trace":syscall,
            "guard_records":16550,"natural_errno_transitions":16380,"guard_raw":GUARDS,"external_abi_controls":4,
            "arm_transport_refusals":refusals,"stock_x64_replay":stock,
            "strace":ident(ordinary(strace,8<<20))|{"version":ver.decode().splitlines()[0]}}
    (out/"report.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",required=True,choices=("local","hosted"))
    p.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[2])
    p.add_argument("--head",required=True);p.add_argument("--rust-src",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();r=replay(a.root.resolve(strict=True),a.head,a.mode,a.rust_src,a.output)
    print("PASS",r["architecture"],"fixed timeout 6/16550")
if __name__=="__main__": main()
