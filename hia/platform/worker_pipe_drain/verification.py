"""Fail-closed retained original compiler, Cargo graph and ordinary controls."""
from pathlib import Path
import json
import re
import struct
import tomllib
from hia.platform.worker_pipe_drain import contract, controls
from hia.platform.worker_pipe_drain.original import ROOT, dependencies
from hia.tools import ml_dsa_original

PROFILE = {"opt_level":"0","debuginfo":2,"debug_assertions":True,"overflow_checks":True,"test":False}
LIBRARIES = {
    "anyhow": ("anyhow", "1.0.103", ["default","std"]),
    "bitflags": ("bitflags", "2.11.0", ["std"]),
    "linux_raw_sys": ("linux-raw-sys", "0.12.1", ["auxvec","elf","errno","general","ioctl","no_std","prctl"]),
    "rustix": ("rustix", "1.1.6", ["alloc","default","fs","process","std"]),
    "trnm_worker_install_oracle_deps": ("trnm-worker-install-oracle-deps","0.0.0",[]),
}


def require_native(out, native, image, qualification_inputs):
    out = Path(out)
    names = set(contract.BUILD_INPUTS) | {"components.json"}
    require(native["status"] == "PASS" and native["source_inputs"] == native["source_after"]
            and set(native["source_inputs"]) == names, "Mandatory native source closure omitted")
    for name, expected in native["source_inputs"].items():
        require(contract.digest((out / "source" / name).read_bytes()) == expected
                and qualification_inputs["hia/"+name]["sha256"] == expected,
                "Native source copy does not bind actual qualification source")
    require(contract.digest((out / "native-compiler.elf").read_bytes()) == contract.COMPILER_SHA256,
            "Exact native compiler bytes absent")
    identities = {"emitter.o":contract.EMITTER_OBJECT_SHA256,"emitter.so":contract.EMITTER_SHARED_SHA256,
                  "emitter-relinked.so":contract.EMITTER_SHARED_SHA256,"emitter.wire":contract.EMITTER_WIRE_SHA256,
                  "emitter.core.json":contract.EMITTER_DOCUMENT_SHA256,"adapter.text":contract.BODY_SHA256}
    for name, expected in identities.items():
        require(contract.digest((out / name).read_bytes()) == expected, "Actual native construction artifact differs: "+name)
    expected_claims = {"direct_machine_code":True,"self_hosted":True,"python_emitter_used":False,
                       "fallback_used":False,"external_linker_used":True,"whole_native_delivery_qualified":False}
    for receipt, kind in ((native["emitter"],"shared"),(native["emitter_object_receipt"],"object")):
        claims = {**expected_claims,"external_linker_used":kind=="shared"}
        expected_artifact = contract.EMITTER_SHARED_SHA256 if kind=="shared" else contract.EMITTER_OBJECT_SHA256
        require(receipt["schema"] == "trnm.hia.selfhost-build.v1" and receipt["ok"] is True
                and receipt["status"] == "native_emitted_not_executed" and receipt["kind"] == kind
                and receipt["compiler_sha256"] == contract.COMPILER_SHA256
                and receipt["compiler_wire_sha256"] == contract.EMITTER_WIRE_SHA256
                and receipt["object_sha256"] == contract.EMITTER_OBJECT_SHA256
                and receipt["artifact_sha256"] == expected_artifact
                and receipt["artifact_bytes"] == (out / ("emitter.so" if kind=="shared" else "emitter.o")).stat().st_size
                and receipt["exports"] == ["f0"] and receipt["claims"] == claims
                and receipt["borrowed_entry_profile"] == "legacy-f0-private-buffers"
                and receipt["output_profile_selection"] == "selfhost_elf", "Native compiler receipt is incomplete")
        migration = receipt["chain_migration"]
        source_hash = native["source_inputs"]["platform/worker_pipe_drain/emitter.hepta"]
        require(migration == {"backend":"selfhost","toolchain_repository":"TrillionniumFoundation/Hepta",
            "toolchain_revision":"f33d8da316de8fdf27b504371f1a5310997ff548","source_sha256":source_hash,
            "composed_source_sha256":source_hash,"core_sha256":contract.EMITTER_CORE_SHA256,
            "inputs":[{"path":"platform/worker_pipe_drain/emitter.hepta","sha256":source_hash},
                      {"path":"components.json","sha256":native["source_inputs"]["components.json"]}],
            "hosted_build_driver":True,"whole_chain_native":False}, "Native compiler source graph changed")
    require(json.loads((out / "emitter-object.receipt.json").read_text()) == native["emitter_object_receipt"],
            "Actual retained native object receipt changed")
    producer=json.loads((out / "compiler-invocation.receipt.json").read_text())
    require(producer==native["compiler_invocation"] and producer["cwd"]==str(ROOT)
            and producer["environment"]=={"PATH":""} and producer["seals"]==15
            and producer["compiler_sha256"]==contract.COMPILER_SHA256
            and producer["exit_code"]==0 and producer["timed_out"] is False and producer["timeout_seconds"]==30,
            "Actual held native compiler invocation absent or changed")
    require(len(producer["pass_fds"])==1 and type(producer["pass_fds"][0]) is int and producer["pass_fds"][0]>=0
            and producer["argv"]==["/proc/self/fd/"+str(producer["pass_fds"][0])], "Native compiler argv/held fd differs")
    for stream,expected in (("stdin",(out/"emitter.wire").read_bytes()),("stdout",(out/"emitter.o").read_bytes()),("stderr",b"")):
        raw=(out/("compiler-invocation."+stream+".raw")).read_bytes()
        require(raw==expected and producer[stream+"_sha256"]==contract.digest(raw), "Native compiler raw stream differs")
    link = json.loads((out / "emitter-link.receipt.json").read_text())
    require(link == native["emitter_link_receipt"] and link["exit_code"] == 0
            and link["timed_out"] is False and link["timeout_seconds"] == 30, "Actual native link receipt changed")
    executed = Path(native["emitter_object_receipt"]["output"]).parent
    expected_link = [str(Path("/usr/bin/ld").resolve()),"-m","elf_x86_64","-shared","-z","defs","-z","noexecstack",
                     "-z","relro","-z","now","--build-id=none","--hash-style=both",str(executed / "emitter.o"),
                     "-lc","-o",str(executed / "emitter-relinked.so")]
    require(link["argv"] == expected_link and (out / "emitter-link.stdout.raw").read_bytes() == b""
            and (out / "emitter-link.stderr.raw").read_bytes() == b"", "Native object link command/output changed")
    specifications = [("exact",contract.REQUEST,contract.IMAGE_BYTES+17,b"retained-canary",contract.IMAGE_BYTES),
        ("empty",b"",contract.IMAGE_BYTES,b"unchanged",0xfffffffe),
        ("short",contract.REQUEST[:-1],contract.IMAGE_BYTES,b"unchanged",0xfffffffe),
        ("long",contract.REQUEST+b"x",contract.IMAGE_BYTES,b"unchanged",0xfffffffe),
        ("wrong",b"wrongtag",contract.IMAGE_BYTES,b"unchanged",0xfffffffe),
        ("empty-output",contract.REQUEST,0,b"unchanged",0xfffffffe),
        ("short-output",contract.REQUEST,contract.IMAGE_BYTES-1,b"unchanged",0xfffffffe),
        ("invalid-before-capacity",b"wrongtag",0,b"unchanged",0xfffffffe)]
    require([row["name"] for row in native["emitter_calls"]] == [row[0] for row in specifications]
            and [row["name"] for row in native["emitter_refusals"]] == [row[0] for row in specifications[1:]],
            "Actual emitter invocation/refusal roster changed")
    for recorded,(name,request,capacity,scratch,code) in zip(native["emitter_calls"],specifications,strict=True):
        directory = out / "emitter-calls" / name
        expected = {"name":name,"status":"returned","process_exit_code":0,"abi_status":0,"value":code,"stderr":""}
        require(recorded == expected == json.loads((directory / "receipt.json").read_text()),
                "Actual emitter invocation result changed")
        for label,data in (("request",request),("scratch",scratch)):
            require((directory / (label+".before.raw")).read_bytes() == data
                    and (directory / (label+".after.raw")).read_bytes() == data, "Emitter read-only/scratch input changed")
        before = b"\xa5"*capacity
        after = image+b"\xa5"*17 if name=="exact" else before
        require((directory / "output.before.raw").read_bytes() == before
                and (directory / "output.after.raw").read_bytes() == after, "Emitter exact output/atomic refusal changed")


def require(value,message):
    if not value:
        raise ValueError(message)


def require_original(out, original, executed_directory):
    out, executed = Path(out), Path(executed_directory)
    require(executed.is_absolute() and ".." not in executed.parts
            and original["executed_directory"] == str(executed)
            and original["source_root"] == str(ROOT), "Original execution boundary differs")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = (out / "rustc-version.stdout.raw").read_text()
    require(version.splitlines()[0] == original["rustc_version"]
            and version.startswith("rustc "+pin+" ") and "release: "+pin+"\n" in version
            and "host: x86_64-unknown-linux-gnu\n" in version, "Original compiler family/version changed")
    require(set(original["tool_hashes"]) == {"rustc","cargo"}, "Original tool identity roster omitted")
    require(original["rustc_sha256"] == original["tool_hashes"]["rustc"], "Original compiler hashes disagree")
    for name, expected in original["tool_hashes"].items():
        raw = (out / (name+"-retained")).read_bytes()
        require(raw.startswith(b"\x7fELF\x02\x01") and contract.digest(raw) == expected
                and re.fullmatch("[0-9a-f]{64}",expected), "Original retained compiler differs: "+name)
    rustc, cargo = Path(original["rustc_path"]), Path(original["cargo_path"])
    require(rustc.is_absolute() and rustc.name == "rustc" and cargo.name == "cargo"
            and rustc.parent == cargo.parent, "Original Rust tool paths differ")
    require(original["environment_guard"]==ml_dsa_original.ENVIRONMENT_GUARD,
            "Original compilation/runtime override guard absent")
    expected_commands=([str(cargo),"metadata","--offline","--locked","--format-version=1",
                        "--filter-platform","x86_64-unknown-linux-gnu","--manifest-path",str(executed/"dependencies/Cargo.toml")],
                       [str(cargo),"build","--offline","--locked","--lib","--manifest-path",str(executed/"dependencies/Cargo.toml"),
                        "--target-dir",str(executed/"dependency-target"),"--message-format=json"])
    require(len(original["dependency_commands"])==2, "Actual Cargo command roster omitted")
    for index,(receipt,argv) in enumerate(zip(original["dependency_commands"],expected_commands,strict=True)):
        require(receipt==json.loads((out/f"dependency-{index}.command.json").read_text())
                and receipt["argv"]==argv and receipt["cwd"]==str(ROOT) and receipt["exit_code"]==0
                and receipt["timed_out"] is False and receipt["timeout_seconds"]==60,
                "Actual original Cargo invocation differs")
        env=receipt["environment"]
        require(set(env)=={"PATH","RUSTC","CARGO_HOME","CARGO_INCREMENTAL","CARGO_BUILD_JOBS","CARGO_NET_OFFLINE"}
                and env["RUSTC"]==str(rustc) and Path(env["CARGO_HOME"]).is_absolute()
                and env["CARGO_INCREMENTAL"]=="0" and env["CARGO_BUILD_JOBS"]=="2"
                and env["CARGO_NET_OFFLINE"]=="true" and env["PATH"].split(":")[0]==str(rustc.parent),
                "Actual original Cargo build environment differs")
        for stream in ("stdout","stderr"):
            raw=(out/f"dependency-{index}.{stream}").read_bytes()
            require(contract.digest(raw)==receipt[stream+"_sha256"], "Actual Cargo raw stream absent or changed")
    full_lock, packages = dependencies.locked_packages()
    require((out / "dependencies/Cargo.toml").read_text() == dependencies.MANIFEST
            and (out / "dependencies/src/lib.rs").read_text() == "#![forbid(unsafe_code)]\n",
            "Original dependency-only source changed")
    dependencies.check_dependency_lock((out / "dependencies/Cargo.lock").read_bytes(),packages)
    dependencies.check_features((out / "dependency-0.stdout").read_bytes())
    require(original["dependency_construction"] == {
        "mode":"exact-offline-build","original_lock_sha256":contract.digest(full_lock),
        "dependency_lock_sha256":contract.digest((out / "dependencies/Cargo.lock").read_bytes())},
        "Original locked dependency construction differs")
    records = [json.loads(line) for line in (out / "dependency-1.stdout").read_bytes().splitlines()]
    finished = [row for row in records if row.get("reason") == "build-finished"]
    require(len(finished) == 1 and finished[0].get("success") is True, "Actual original Cargo build incomplete")
    libraries = [row for row in records if row.get("reason") == "compiler-artifact"
                 and row["target"]["kind"] == ["lib"]]
    require(len(libraries) == len(LIBRARIES)
            and {row["target"]["name"] for row in libraries} == set(LIBRARIES),
            "Actual original Cargo library roster omitted or duplicated")
    selected = {}
    for row in libraries:
        name = row["target"]["name"]
        package, version, features = LIBRARIES[name]
        package_id = ("path+file://"+str(executed / "dependencies")+"#"+package+"@"+version
                      if name == "trnm_worker_install_oracle_deps" else
                      "registry+https://github.com/rust-lang/crates.io-index#"+package+"@"+version)
        require(row["package_id"] == package_id and row["profile"] == PROFILE
                and row["features"] == features and row["target"]["crate_types"] == ["lib"],
                "Original Cargo feature/profile/package changed: "+name)
        files = list(map(Path,row["filenames"]))
        metadata = [p for p in files if p.suffix == ".rmeta"]
        binaries = [p for p in files if p.suffix == ".rlib"]
        require(len(files) == 2 and len(metadata) == len(binaries) == 1,
                "Original actual Cargo library filenames differ: "+name)
        require(metadata[0].parent == executed / "dependency-target/debug/deps"
                and metadata[0].name.startswith("lib"+name+"-"), "Original dependency location differs")
        hashed = metadata[0].with_suffix(".rlib")
        relative = hashed.relative_to(executed).as_posix()
        raw = (out / relative).read_bytes()
        require(raw.startswith(b"!<arch>\n"), "Original retained rlib bytes absent")
        require((out / binaries[0].relative_to(executed)).read_bytes() == raw,
                "Original Cargo library alias differs")
        selected[name] = hashed
    required = {path.relative_to(executed).as_posix() for path in selected.values()}
    required.update(("dependencies/Cargo.toml","dependencies/Cargo.lock"))
    require(set(original["retained_dependency_inputs"]) == required,
            "Actual mandatory original dependency closure omitted")
    require(set(original["dependency_inputs"]) == {str(executed/name) for name in required},
            "Actual original dependency identity roster changed")
    for name in required:
        expected = contract.digest((out / name).read_bytes())
        require(original["retained_dependency_inputs"][name] == expected
                and original["dependency_inputs"][str(executed/name)] == expected,
                "Actual retained original dependency hash changed: "+name)
    expected = [str(rustc),"--edition=2021","-Dwarnings",str(executed / "pipe-reference.rs"),
                "-L","dependency="+str(executed / "dependency-target/debug/deps")]
    for name in ("anyhow","rustix"):
        expected += ["--extern",name+"="+str(selected[name])]
    expected += ["-o",str(executed / "pipe-reference")]
    receipt = json.loads((out / "rustc-command.json").read_text())
    require(original["argv"] == receipt["argv"] == expected and receipt["cwd"] == str(ROOT)
            and receipt["exit_code"] == 0 and receipt["timeout_seconds"] == 30
            and receipt["timed_out"] is False, "Changed original compiler invocation")
    for stream in ("stdout","stderr"):
        raw = (out / ("rustc."+stream+".raw")).read_bytes()
        require(raw == b"" and receipt[stream+"_sha256"] == contract.digest(raw),
                "Original compiler raw stream absent or changed")


def require_controls(out, executed):
    out, executed = Path(out), Path(executed)
    callable_report = json.loads((out / "callable-controls/report.json").read_text())
    names = {"refused-adoption-does-not-transfer-descriptors", "prepare-order-preserves-flags-and-read-prefix",
             "eof-closes-descriptor-and-release-unmaps-output", "absent-stream-does-not-read-or-progress",
             "invalid-accessible-handles-and-borrowed-fcntl-error"}
    rows = callable_report["rows"]
    require(callable_report["status"] == "PASS" and callable_report["controls"] == len(rows) == len(names)
            and {row["name"] for row in rows} == names and all(row["status"] == "PASS" for row in rows)
            and callable_report["owned_handles_remaining"] == 0
            and callable_report["runtime_host_business_proxy"] is False, "Incomplete native callable controls")
    refusal = next(row for row in rows if row["name"] == "refused-adoption-does-not-transfer-descriptors")
    require(refusal["cases"] == 5 and refusal["unrepresentable_borrowed_fd_refusals"] == 4
            and refusal["live_alias_flags_unchanged"] is True, "Borrowed fd alias guard not qualified")
    protocol = json.loads((out / "protocol-controls/report.json").read_text())
    expected = {"eof":(0,0),"arguments":(64,0),"partial":(64,0),"unknown":(64,0),
                "invalid-fd":(64,0),"duplicate-fd":(64,0),"absent":(0,4),"prefix-preserved":(64,1),
                "repeated":(0,32),"actual-inherited-pipes":(0,5)}
    require(protocol["status"] == "PASS" and protocol["controls"] == len(protocol["rows"]) == len(expected)
            and {row["name"] for row in protocol["rows"]} == set(expected), "Native protocol roster changed")
    for row in protocol["rows"]:
        name = row["name"]
        require((row["exit_code"],row["responses"]) == expected[name], "Native protocol outcome changed")
        stem = "actual-pipes" if name == "actual-inherited-pipes" else name
        incoming = (out / "protocol-controls" / (stem+".stdin.raw")).read_bytes()
        empty_adopt = struct.pack("<Qii",1,-1,-1)
        inputs = {"eof":b"","arguments":b"","partial":b"\1","unknown":bytes(16),
                  "invalid-fd":struct.pack("<Qii",1,-2,-1),"duplicate-fd":struct.pack("<Qii",1,3,3),
                  "absent":empty_adopt+struct.pack("<6Q",2,0,5,0,7,0),
                  "prefix-preserved":empty_adopt+b"\1","repeated":(empty_adopt+struct.pack("<2Q",7,0))*16}
        require(row["argv"] == [str(executed / "native/worker-pipe-drain.elf"),*(["extra"] if name=="arguments" else [])]
                and row["timeout_seconds"] == 3 and row["timed_out"] is False,
                "Native protocol invocation differs")
        if name != "actual-inherited-pipes":
            require(incoming == inputs[name] and row["pass_fds"] == [], "Native protocol input changed")
        else:
            passed = row["pass_fds"]
            require(len(passed) == 2 and passed[0] != passed[1] and all(0<=fd<=2**31-1 for fd in passed)
                    and incoming == struct.pack("<Qii",1,*passed)+struct.pack("<8Q",2,0,5,0,6,0,7,0),
                    "Ordinary actual pipe transfer/input changed")
        raw = (out / "protocol-controls" / (stem+".stdout.raw")).read_bytes()
        require(len(controls.response_rows(raw)) == expected[name][1]
                and (out / "protocol-controls" / (stem+".stderr.raw")).read_bytes() == b"",
                "Native protocol raw outputs absent or changed")
        if name == "actual-inherited-pipes":
            observations = controls.response_rows(raw)
            require(observations[2]["status"] == 3 and observations[2]["stdout"] == b"ordinary\x00out"
                    and observations[2]["stderr"] == b"ordinary\xfferr"
                    and observations[3]["stdout"] == b"ordinary\x00out"
                    and observations[3]["stderr"] == b"ordinary\xfferr"
                    and observations[2]["state"][2:4] == [2**64-1]*2
                    and observations[4]["state"] == [0]*10, "Ordinary actual pipe bytes/closure changed")
    callers = json.loads((out / "c-callers/report.json").read_text())
    require((out / "c-callers/caller.c").read_text() == controls.caller_source(),
            "Actual native C/C++ caller source absent or changed")
    require(callers["status"] == "PASS" and callers["controls"] == len(callers["rows"]) == 2
            and {row["name"] for row in callers["rows"]} == {"c11","cpp17"}, "Native C/C++ caller roster changed")
    for row in callers["rows"]:
        name = row["name"]
        compiler, language, standard = ("cc","c","c11") if name == "c11" else ("c++","c++","c++17")
        command = [compiler,"-x",language,"-std="+standard,"-O2","-Wall","-Wextra","-Werror",
                   str(executed / "c-callers/caller.c"),"-o",str(executed / "c-callers" / name)]
        require(row["status"] == "PASS" and row["argv"] == command
                and row["run_argv"] == [str(executed / "c-callers" / name),str(executed / "native/worker-pipe-drain.elf")]
                and row["build_exit_code"] == row["exit_code"] == 0
                and row["build_timeout_seconds"] == 30 and row["timeout_seconds"] == 3,
                "Native C/C++ caller command/status changed")
        require(contract.digest((out / "c-callers" / name).read_bytes()) == row["binary_sha256"],
                "Native C/C++ caller executable changed")
        require((out / "c-callers" / (name+".stdout.raw")).read_bytes() == b"PASS\n",
                "Native C/C++ caller raw output absent")
        for stream in ("stderr.raw","build.stdout.raw","build.stderr.raw"):
            require((out / "c-callers" / (name+"."+stream)).read_bytes() == b"",
                    "Native C/C++ caller raw stream changed")
