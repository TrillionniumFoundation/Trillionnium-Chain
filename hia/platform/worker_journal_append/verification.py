"""Read actual retained evidence without loading or executing any native image."""
from pathlib import Path
import argparse
import json
import lzma
import os
import re
from hia.platform.worker_journal_append import contract, fixtures, observe
from hia.platform.worker_journal_append.build import identity, inspect_linked, sources
from hia.platform.worker_journal_append.original import DECLARATIONS, ORIGINAL_SHA256, LOCK_SHA256, MANIFEST, projected_lock, current_graph
from hia.platform.worker_journal_next_task.original import check_metadata
from hia.platform.elf_object_storage import verify_retained

def load(path):
    return json.loads(Path(path).read_text())

def require(value, message):
    contract.require(value, "Append evidence: "+message)

def matches(path, expected):
    require(identity(path) == {key: expected[key] for key in ("bytes", "sha256")},
            "retained bytes differ: "+str(path))

def raw_identity(raw):
    return {"bytes": len(raw), "sha256": contract.digest(raw)}

def summary_shape(proof):
    require(proof["schema"] == "trnm.worker-journal-append-qualification.v2"
            and proof.get("dependency_profile") == current_graph.profile()
            and proof["status"] == "PASS", "missing successful qualification")
    require(proof["transaction_pairs"] == 60
            and proof["ordinary_protocol_pairs"] == 38
            and proof["persistent_stream_pairs"] == 1
            and proof["persistent_stream_requests"] == 6
            and proof["consumer_executions"] == 4 and proof["consumer_calls"] == 20,
            "incomplete ordinary observation counts")
    require(proof["genuine_hia_value_admission"] is True
            and proof["complete_native_append_api"] is True
            and proof["hosted_build_driver"] is True, "owner composition claims differ")
    for name in ("runtime_host_business_proxy", "runtime_host_language", "whole_worker_native",
                 "production_activation", "allocator_panic_unwind_equivalence",
                 "historical_loader_hold_resolved"):
        require(proof[name] is False, "scope expanded without evidence: "+name)

def recorded_execution(directory, artifact):
    row = load(directory / "observation.json")
    require(row["artifact"] == row["artifact_after"] == artifact,
            "observation uses another native/original product")
    require(row["timed_out"] is False and row["exit_code"] is not None
            and row["timeout_seconds"] == 60 and 0 <= row["seconds"] < 60,
            "missing, late or timed-out execution")
    with lzma.open(directory / "stdin.raw.xz", "rb") as stream:
        wire = stream.read()
    require(raw_identity(wire) == {key: row["stdin"][key] for key in ("bytes", "sha256")}
            and row["stdin"]["retained"] == "stdin.raw.xz"
            and load(directory / "stdin.json") == row["stdin"],
            "actual request retention differs")
    stdout, stderr = (directory / "stdout.raw").read_bytes(), (directory / "stderr.raw").read_bytes()
    require(raw_identity(stdout) == row["stdout"] and raw_identity(stderr) == row["stderr"],
            "actual output retention differs")
    require(load(directory / "before.json") == row["before"]
            and load(directory / "after.json") == row["after"]
            and fixtures.snapshot(directory / "fs") == row["after"],
            "recorded filesystem differs from retained actual fixture")
    return row, wire, stdout, stderr

def transaction(directory, specification, artifact):
    require(load(directory / "case.json") == specification, "case differs from source-owned fixture")
    row, wire, stdout, _ = recorded_execution(directory, artifact)
    suffix = bytes.fromhex(specification["path"])
    requested = suffix if specification.get("relative") else os.fsencode(row["cwd"])+b"/"+suffix
    line = fixtures.materialize(specification["line"])
    expected = contract.HEADER.pack(1, len(requested), len(line), 0)+requested+line
    require(wire == expected, "request differs from the actual declared path/line")
    require(row["exit_code"] == 0 and len(stdout) == contract.RESPONSE.size,
            "transaction did not complete with exactly one reply")
    words = list(contract.RESPONSE.unpack(stdout))
    require(words == row["reply"] and words[0] == contract.NORMAL_MAGIC and words[2] == contract.MAGIC,
            "actual transaction reply differs")
    if "expect_status" in specification:
        require(words[1] == specification["expect_status"], "independent status expectation differs")
    if specification["kind"] == "file":
        history = fixtures.materialize(specification["history"])
        actual = row["before"][suffix.hex()]
        require(actual["type"] == "file" and actual["bytes"] == len(history)
                and actual["sha256"] == contract.digest(history)
                and actual["mode"] == specification.get("mode", 0o600),
                "actual history fixture differs from source specification")
    if specification.get("expect_empty_created"):
        actual = row["after"].get(suffix.hex(), {})
        require(actual.get("type") == "file" and actual["bytes"] == 0,
                "late size failure lost prior file creation")
    if specification.get("expect_no_parent"):
        require(os.path.dirname(suffix).hex() not in row["after"],
                "line break admission caused filesystem effects")
    require(row["hold_lock"] == specification.get("hold_lock", False)
            and row["release_after"] == specification.get("release_after"),
            "ordinary lock fixture differs")
    if specification.get("hold_lock") and words[1] == ((3 << 32) | 5):
        require(row["seconds"] >= 0.45, "deadline observation did not wait")
    return row

def native_build(directory, source_inputs):
    build = load(directory / "build.json")
    require(build["schema"] == "trnm.worker-journal-append-build.v1" and build["status"] == "PASS",
            "actual native build failed")
    require(build["source_inputs"] == build["source_after"] == source_inputs
            and load(directory / "source-before.json") == source_inputs,
            "native build source attribution differs")
    for name, value in source_inputs.items():
        matches(directory / "source" / name, value)
    image = (directory / "reader/owner.elf").read_bytes()
    contract.reader(image)
    require(build["reader_sha256"] == contract.READER_SHA256, "reader product changed")
    for kind, filename in (("shared", "owner.so"), ("normal", "owner.elf")):
        artifact = build["artifacts"][kind]
        require(artifact["filename"] == filename, "native product filename changed")
        matches(directory / filename, artifact)
        require(inspect_linked((directory / filename).read_bytes(), image, kind) == artifact["elf"],
                "retained linked image layout differs")
        link = build["links"][kind]
        require(link["exit_code"] == 0 and link["timeout_seconds"] <= 60
                and not (directory / (kind+"-link.stderr.raw")).read_bytes(),
                "actual native link was unsuccessful")
        trace = (directory / (kind+"-link.stdout.raw")).read_text().splitlines()
        require(trace == link["traced_inputs"], "actual native link trace differs")
    matches(directory / "owner.o", build["owner_object"])
    for name, value in build["build_tools"].items():
        matches(directory / "build-tools" / name, value)
    for value in build["platform_inputs"].values():
        matches(directory / value["retained"], value)
    policy = load(directory / "policy-build.json")
    require(policy == build["policy"] and policy["ok"] is True
            and policy["chain_migration"]["backend"] == "selfhost"
            and policy["compiler_sha256"] == contract.COMPILER_SHA256,
            "actual HIA policy construction differs")
    matches(directory / "policy.o", {"bytes": policy["artifact_bytes"], "sha256": policy["artifact_sha256"]})
    for entry in policy["chain_migration"]["inputs"]:
        require(source_inputs["hia/"+entry["path"]]["sha256"] == entry["sha256"],
                "native HIA policy input differs")
    constructor = load(directory / "constructor/build.json")
    object_build = load(directory / "constructor/object-build.json")
    require(constructor == build["constructor"]
            and object_build["object_sha256"] == constructor["object_sha256"]
            and object_build["compiler_sha256"] == constructor["compiler_sha256"] == contract.COMPILER_SHA256,
            "executed and retained actual HIA constructor differ")
    matches(directory / "constructor/emitter.o",
            {"bytes": object_build["artifact_bytes"], "sha256": object_build["artifact_sha256"]})
    matches(directory / "constructor/emitter.so",
            {"bytes": constructor["artifact_bytes"], "sha256": constructor["artifact_sha256"]})
    owner = (directory / "owner.o").read_bytes()
    reference = directory / "reference"
    require((reference / "reference.o").read_bytes()
            == (reference / "object-storage/assembled.o").read_bytes(),
            "actual raw assembler reference differs from retained storage input")
    require(verify_retained(reference / "object-storage") == owner,
            "canonical reference differs from the actual HIA-emitted object")
    require((directory / "constructor/request.before.raw").read_bytes() == contract.REQUEST+image
            and (directory / "constructor/request.after.raw").read_bytes() == contract.REQUEST+image
            and (directory / "constructor/output.before.raw").read_bytes() == b"\xa5"*(len(owner)+17)
            and (directory / "constructor/output.after.raw").read_bytes() == owner+b"\xa5"*17
            and (directory / "constructor/scratch.before.raw").read_bytes()
                == (directory / "constructor/scratch.after.raw").read_bytes(),
            "retained actual HIA constructor buffers differ")
    require([row["case"] for row in build["constructor_calls"]]
            == ["exact", "empty", "wrong", "long", "short-output"]
            and build["constructor_calls"][0]["value"] == len(owner)
            and all(row["value"] == 0xfffffffe for row in build["constructor_calls"][1:]),
            "constructor ordinary calls differ")
    require(build["genuine_hia_value_admission"] is True and build["shared_file_image"] is True
            and build["semantic_qualification_by_this_build"] is False
            and build["whole_worker_native"] is False and build["production_activation"] is False,
            "native build scope expanded")
    return build

def original_build(directory, source_root, *, override=None):
    proof = load(directory / "original-build.json") if override is None else override
    require(proof.get("schema") == "trnm.original-worker-journal-append.v2"
            and proof.get("dependency_profile") == current_graph.require_current_locks(source_root) == current_graph.profile()
            and proof["status"] == "PASS" and proof["original_operation_bodies_unchanged"] is True,
            "original build failed or edited original operation")
    source = (source_root / "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs").read_bytes()
    require(contract.digest(source) == proof["source_sha256"] == ORIGINAL_SHA256,
            "original complete journal source differs")
    declarations = {}
    projected = source[:source.index(b"\nfn parent(")]+b"\n\n"
    found = []
    for name in DECLARATIONS:
        matches_ = re.findall(rb"(?ms)^(?:pub\(crate\) )?fn "+name.encode()
                              +rb"(?:<[^\n]*>)?\(.*?^\}\n", source)
        require(len(matches_) == 1, "ambiguous original operation")
        found.append(matches_[0])
        declarations[name] = contract.digest(matches_[0])
    projected += b"\n".join(found)
    require(declarations == proof["declarations_sha256"]
            and projected == (directory / "worker_journal.rs").read_bytes()
            and contract.digest(projected) == proof["projected_module_sha256"],
            "original projected helper bodies differ")
    template = (source_root / "hia/platform/worker_journal_append/rust_reference.rs").read_bytes()
    driver = template.replace(b"// WORKER_STATE_DECLARATION", b"").replace(
        b"#![allow(dead_code, unexpected_cfgs)]", b"#![allow(dead_code, unexpected_cfgs, unused_imports)]")
    require(driver == (directory / "reference.rs").read_bytes()
            and contract.digest(driver) == proof["driver_sha256"], "actual original driver differs")
    require(contract.digest((source_root / "trillionnium/Cargo.lock").read_bytes())
            == proof["full_lock_sha256"] == LOCK_SHA256
            and contract.digest((directory / "dependencies/Cargo.lock").read_bytes())
            == proof["projected_lock_sha256"], "locked original dependency inputs differ")
    require((directory / "dependencies/Cargo.toml").read_bytes() == MANIFEST.encode()
            and proof["manifest"] == identity(directory / "dependencies/Cargo.toml")
            and (directory / "dependencies/Cargo.lock").read_bytes() == projected_lock(),
            "current original manifest/projected lock differs")
    check_metadata((directory / "cargo-metadata.stdout.raw").read_bytes())
    artifact_events = [json.loads(line) for line in (directory / "cargo-build.stdout.raw").read_bytes().splitlines()
                       if line.startswith(b"{")]
    require(current_graph.serde_json_artifact(artifact_events) == proof["serde_json_artifact"],
            "actual current serializer artifact differs")
    for stem, label in (("cargo-metadata", "metadata_command"), ("cargo-build", "dependency_command"),
                        ("compile", "compiler_command")):
        row = load(directory / (stem+".command.json"))
        require(row == proof[label] and type(proof[label]["exit_code"]) is int
                and type(row["exit_code"]) is int and row["exit_code"] == 0 and row["timed_out"] is False
                and row["timeout_seconds"] <= 60, "original build command failed")
        for stream in ("stdin", "stdout", "stderr"):
            require(contract.digest((directory / (stem+"."+stream+".raw")).read_bytes())
                    == row[stream+"_sha256"], "original command stream differs")
    version = (directory / "rustc-version.stdout.raw").read_bytes()
    require(b"release: 1.95.0\n" in version and b"host: x86_64-unknown-linux-gnu\n" in version,
            "original Rust version differs")
    for name, value in proof["tools"].items():
        matches(directory / (name+"-retained"), value)
    for name, value in proof["rlibs"].items():
        matches(directory / name, value)
    matches(directory / "append-reference", proof["artifact"])
    require(proof["original_complete_worker_suite_run"] is False, "original suite scope expanded")
    return proof

def verify(output, *, current=False):
    out = Path(output)
    require(not (out / "failure.json").exists(), "a failed attempt cannot qualify")
    proof = load(out / "qualification.json")
    summary_shape(proof)
    source_inputs = load(out / "source-before.json")
    require(source_inputs == proof["source_inputs"] == proof["source_after"]
            == load(out / "source-after.json"), "qualification source changed")
    for name, value in source_inputs.items():
        require(not Path(name).is_absolute() and ".." not in Path(name).parts,
                "source capture leaves its root")
        matches(out / "source" / name, value)
    if current:
        require(source_inputs == sources(), "current module differs from qualified source")
    built = native_build(out / "native", source_inputs)
    original = original_build(out / "original", out / "source")
    native_id = {key: built["artifacts"]["normal"][key] for key in ("bytes", "sha256")}
    artifacts = {"original": original["artifact"], "native": native_id}
    require(proof["native_artifacts"] == built["artifacts"]
            and proof["original_artifact"] == original["artifact"], "summary artifact attribution differs")
    cases = fixtures.cases()
    require(len(cases) == 60 and [row["name"] for row in proof["transactions"]]
            == [row["name"] for row in cases], "transaction roster differs")
    for specification, comparison in zip(cases, proof["transactions"]):
        parent = out / "transactions" / specification["name"]
        observations = {kind: transaction(parent / kind, specification, artifact)
                        for kind, artifact in artifacts.items()}
        expected, actual = observations["original"], observations["native"]
        require(expected["reply"] == actual["reply"]
                and expected["before"] == actual["before"] and expected["after"] == actual["after"],
                "retained original/native transaction differs")
        require(comparison == load(parent / "comparison.json") and comparison["status"] == "PASS"
                and comparison["reply"] == actual["reply"]
                and comparison["original_seconds"] == expected["seconds"]
                and comparison["native_seconds"] == actual["seconds"],
                "transaction summary differs from actual observations")
    protocols = observe.protocol_cases()
    require(len(protocols) == 38 and [row["name"] for row in proof["protocol"]]
            == [row["name"] for row in protocols], "ordinary protocol roster differs")
    for specification, comparison in zip(protocols, proof["protocol"]):
        parent = out / "protocol" / specification["name"]
        for kind, artifact in artifacts.items():
            directory = parent / kind
            require(load(directory / "case.json") == specification, "ordinary protocol case changed")
            row, wire, stdout, _ = recorded_execution(directory, artifact)
            require(wire == bytes.fromhex(specification["wire"]) and not stdout
                    and row["exit_code"] == specification["exit_code"]
                    and row["before"] == row["after"] == {}, "ordinary protocol result differs")
        require(comparison == load(parent / "comparison.json") and comparison["status"] == "PASS"
                and comparison["exit_code"] == specification["exit_code"],
                "ordinary protocol summary differs")
    streams = {}
    for kind, artifact in artifacts.items():
        directory = out / "stream" / kind
        row, wire, stdout, _ = recorded_execution(directory, artifact)
        path = os.fsencode(row["cwd"])+b"/journal"
        expected = b"".join(contract.HEADER.pack(1, len(path), len(line), 0)+path+line
                             for line in observe.stream_lines())
        require(row["exit_code"] == 0 and wire == expected
                and len(stdout) == 6*contract.RESPONSE.size, "persistent actual request/response differs")
        replies = [list(contract.RESPONSE.unpack_from(stdout, offset))
                   for offset in range(0, len(stdout), contract.RESPONSE.size)]
        require(replies == row["replies"] and [reply[1] for reply in replies] == observe.stream_statuses()
                and (directory / "fs/journal").read_bytes() == observe.stream_file(),
                "persistent reply or resulting journal differs")
        streams[kind] = row
    require(streams["original"]["replies"] == streams["native"]["replies"]
            and streams["original"]["before"] == streams["native"]["before"]
            and streams["original"]["after"] == streams["native"]["after"],
            "persistent original/native effects differ")
    consumers = load(out / "consumers/consumers.json")
    require([row["name"] for row in consumers] == ["c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2"],
            "ordinary public consumer roster differs")
    shared_id = {key: built["artifacts"]["shared"][key] for key in ("bytes", "sha256")}
    for row in consumers:
        directory = out / "consumers" / row["name"]
        require(row == load(directory / "observation.json")
                and row["calls"] == 5 and row["exit_code"] == 0 and row["timed_out"] is False
                and row["timeout_seconds"] == 60 and 0 <= row["seconds"] < 60,
                "ordinary public caller was incomplete")
        matches(directory / "caller", row["binary"])
        require(row["library"] == shared_id
                and row["source"] == source_inputs["hia/platform/worker_journal_append/caller.c"]
                and row["compile"] == load(directory / "compile.json")
                and row["compile"]["exit_code"] == 0 and row["compile"]["timed_out"] is False,
                "public consumer source/product attribution differs")
        for prefix, receipt in (("", row), ("compile.", row["compile"])):
            for stream in ("stdout", "stderr"):
                raw = (directory / (prefix+stream+".raw")).read_bytes()
                require(raw_identity(raw) == receipt[stream], "public consumer actual stream differs")
        require((directory / "stdout.raw").read_bytes() == b"C_CALLS_PASS 5\n"
                and not (directory / "stderr.raw").read_bytes()
                and row["before"] == {} and fixtures.snapshot(directory / "fs") == row["after"],
                "public caller actual output/filesystem differs")
        require((directory / "fs/new/nested/log").read_bytes() == b'{"a":1}\ntrue\n'
                and (directory / "fs/large/nested/log").read_bytes() == b""
                and not (directory / "fs/never").exists(), "public API transaction effect differs")
    return {
        "schema": "trnm.worker-journal-append-evidence-readback.v1", "status": "PASS",
        "source_inputs": len(source_inputs), "transaction_pairs": 60, "ordinary_protocol_pairs": 38,
        "persistent_stream_pairs": 1, "persistent_stream_requests": 6,
        "consumer_executions": 4, "consumer_calls": 20,
        "native_code_executed_by_readback": False, "historical_loader_hold_resolved": False,
        "whole_worker_native": False, "production_activation": False,
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--current", action="store_true")
    arguments = parser.parse_args()
    print(json.dumps(verify(arguments.evidence, current=arguments.current), sort_keys=True))
