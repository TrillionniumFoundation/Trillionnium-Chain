"""Typed retained evidence for the private-manual qualification v2.

This reader validates retained observations and source/compiler provenance.
It does not run the owner, redo the original transaction, or grant authority.
"""
from pathlib import Path
import hashlib
import json
import math

from .contract import COMPILER_SHA256, ORIGINAL_SHA256, require
from .case_roster import policy_cases, consumer_codes


QUALIFICATION_SCHEMA = "trnm.worker-private-manual-qualification.v2"
BUILD_SCHEMA = "trnm.worker-private-manual-append-build.v2"
POLICY_SCHEMA = "trnm.worker-private-manual-policy-cases.v2"
READBACK_SCHEMA = "trnm.worker-private-manual-readback.v1"
CONTRACT_SCHEMA = "trnm.worker-private-manual-retained-contract.v1"
CLIENT_BUILD_SCHEMA = "trnm.worker-private-manual-client-build.v1"
FALSE_SCOPE = (
    "automatic_submission_implemented", "whole_worker_native",
    "allocator_panic_unwind_equivalence", "runtime_host_business_proxy",
    "latency_parity_qualified", "production_activation",
)
QUALIFICATION_FIELDS = {
    "schema": QUALIFICATION_SCHEMA, "status": "PASS", "policy_cases": 33,
    "complete_original_function_executed": True, "complete_file_contents_retained": True,
    "genuine_hia_domain_decisions": True, "one_shared_owner_context": True,
    "actual_capacity_bytes": 67108864, "record_count_cap": None,
    "child_timeout_seconds": 60, **dict.fromkeys(FALSE_SCOPE, False),
}
BOOLEAN_FIELDS = {
    "ok", "hosted_build_driver", "direct_machine_code", "self_hosted", "external_linker_used",
    "genuine_hia_business_decisions", "platform_isa_boundary", "instruction_semantics_verified_by_this_check",
    "interpreter_used", "complete_original_function_compiled", "shared_original_static_owner",
    "original_operation_bodies_unchanged", "snapshot_metadata_is_observation_after_original_open",
    "original_internal_lock_retry_count_is_uninstrumented",
}
FALSE_FIELDS = set(FALSE_SCOPE) | {
    "emitted_object_literals_are_business_hia", "semantic_qualification_by_this_build",
    "original_body_instrumented", "original_complete_worker_suite_run",
    "runtime_host_language", "whole_native_delivery_qualified",
    "python_emitter_used", "fallback_used", "whole_chain_native",
    "original_transaction_compared_by_this_unit", "transitive_toolchain_hermetic",
}


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def source_digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def same(actual, expected, label):
    # JSON equality is typed: False must not be accepted as integer zero.
    if type(actual) is bytes or type(expected) is bytes:
        require(type(actual) is bytes and type(expected) is bytes and actual == expected, label)
    else:
        require(encoded(actual) == encoded(expected), label)


def fields(document, expected, label):
    require(type(document) is dict, label)
    for name, value in expected.items():
        require(name in document, label + ": missing " + name)
        same(document[name], value, label + ": " + name)


def read(path):
    path = Path(path)
    require(path.is_file() and not any(p.is_symlink() for p in (path, *path.parents)),
            "Missing or linked retained input: " + str(path))
    return path.read_bytes()


def identity(path):
    raw = read(path)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def external_identity(path):
    # The actual system linker may name libc through OS-owned library symlinks.
    # Preserve its recorded path, but hash the resolved regular file. Managed
    # evidence and repository inputs continue to use the strict unlinked reader.
    path = Path(path)
    require(path.is_absolute(), "Actual platform link input must be absolute")
    return identity(path.resolve(strict=True))


def document(path):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, "Duplicate retained JSON key")
            value[key] = item
        return value

    def invalid_constant(value):
        raise ValueError("Nonfinite retained JSON value: " + value)

    return json.loads(read(path), object_pairs_hook=unique, parse_constant=invalid_constant)


def relative(root, name):
    require(type(name) is str, "Retained source member must be a string")
    path = Path(name)
    require(path.parts and not path.is_absolute() and name == path.as_posix()
            and ".." not in path.parts and "." not in path.parts,
            "Noncanonical retained source member")
    return Path(root) / path


def typed_outcomes(value):
    """Type checks strengthen the inherited artifact readers, without executing them."""
    if type(value) is list:
        for item in value:
            typed_outcomes(item)
    elif type(value) is dict:
        for name, item in value.items():
            if name in ("exit_code", "process_exit_code", "returncode", "abi_status"):
                require(type(item) is int and item == 0, "Retained command/ABI success type differs")
            elif name == "timed_out":
                require(item is False, "Retained timeout must be literal false")
            elif name in FALSE_FIELDS:
                require(item is False, "Retained scope must be literal false: " + name)
            elif name in BOOLEAN_FIELDS:
                require(type(item) is bool, "Retained boolean field type differs: " + name)
            elif name == "timeout_seconds":
                require(type(item) is int and 0 < item <= 60, "Retained integer deadline differs")
            elif name == "seconds":
                require(type(item) in (int, float) and math.isfinite(item) and item >= 0,
                        "Retained duration is not a finite observation")
            typed_outcomes(item)


def success(row, seconds, *, timed_out=True):
    fields(row, {"exit_code": 0, "timeout_seconds": seconds}, "Retained command outcome")
    if timed_out:
        fields(row, {"timed_out": False}, "Retained timeout outcome")
    typed_outcomes(row)


def qualification_header(document_value):
    fields(document_value, QUALIFICATION_FIELDS, "Private qualification v2")
    require(set(document_value) == set(QUALIFICATION_FIELDS) | {
        "source_inputs", "source_after", "runtime_euid", "native", "original", "ordinary",
        "faults", "capacity", "named_inode", "shared_mutex", "consumers"},
        "Private qualification v2 field roster differs")
    require(type(document_value["runtime_euid"]) is int and document_value["runtime_euid"] >= 0,
            "Actual runtime euid must be a nonnegative integer")
    typed_outcomes(document_value)


def policy(document_value, build_identity, core_identity, artifact_identity):
    fields(document_value, {
        "schema": POLICY_SCHEMA, "status": "PASS", "build": build_identity,
        "core": core_identity, "artifact": artifact_identity,
        "actual_native_hia_executed": True, "original_transaction_compared_by_this_unit": False,
    }, "Private policy retained contract")
    specifications = policy_cases()
    rows = document_value["cases"]
    require(type(rows) is list and len(rows) == len(specifications) == 33,
            "Complete source-owned policy roster differs")
    require(set(document_value) == {"schema", "status", "build", "core", "artifact", "cases",
            "actual_native_hia_executed", "original_transaction_compared_by_this_unit"},
            "Policy evidence field roster differs")
    for row, specification in zip(rows, specifications):
        require(type(row) is dict and set(row) == {"name", "line", "state", "expected", "value",
                "all_arguments_unchanged", "observation"}, "Policy row field roster differs")
        require(type(row.get("observation")) is dict and set(row["observation"]) == {
            "status", "returncode", "abi_status", "arguments", "stderr", "timeout_seconds",
            "artifact_sha256"}, "Policy decoded-call field roster differs")
        fields(row, {**specification, "value": specification["expected"],
                     "all_arguments_unchanged": True}, "Private policy case")
        expected_arguments = [
            specification["line"], b"unchanged-output-canary".hex(), specification["state"],
        ]
        fields(row["observation"], {
            "status": "returned", "returncode": 0, "abi_status": 0,
            "arguments": expected_arguments, "stderr": "", "timeout_seconds": 60,
            "artifact_sha256": artifact_identity["sha256"],
        }, "Private policy actual decoded call")
    typed_outcomes(document_value)


def hia_build(receipt, artifact, source, core, kind, source_inputs):
    """Reconstruct source/Core/wire with the pinned hosted validator; do not emit/run native."""
    from hia.tools.toolchain import checked_source, HIA_ROOT
    checked, raw, _, pin, inputs = checked_source(source)
    from hepta.hia_agent_assembly import render_assembly
    same(document(core), checked.as_dict(), "Retained Core differs from actual source")
    selected = dict(checked.as_dict())
    selected["module"] = "selfhost_elf"
    wire = render_assembly(selected).encode()
    migration = {
        "toolchain_repository": pin["repository"], "toolchain_revision": pin["revision"],
        "source_sha256": hashlib.sha256(inputs[0][1]).hexdigest(),
        "composed_source_sha256": hashlib.sha256(raw).hexdigest(), "core_sha256": checked.sha256,
        "inputs": [{"path": p.relative_to(HIA_ROOT).as_posix(),
                    "sha256": hashlib.sha256(value).hexdigest()} for p, value in inputs],
        "backend": "selfhost", "hosted_build_driver": True, "whole_chain_native": False,
    }
    for path, raw_input in inputs:
        name = "hia/" + path.relative_to(HIA_ROOT).as_posix()
        same(source_inputs[name], {"bytes": len(raw_input), "sha256": hashlib.sha256(raw_input).hexdigest()},
             "HIA build source absent from complete current source roster")
    actual = identity(artifact)
    fields(receipt, {
        "schema": "trnm.hia.selfhost-build.v1", "ok": True,
        "status": "native_emitted_not_executed", "kind": kind, "exports": ["f0"],
        "borrowed_entry_profile": "legacy-f0-private-buffers",
        "output_profile_selection": "selfhost_elf", "compiler_sha256": COMPILER_SHA256,
        "compiler_wire_sha256": hashlib.sha256(wire).hexdigest(),
        "artifact_bytes": actual["bytes"], "artifact_sha256": actual["sha256"],
        "chain_migration": migration,
        "claims": {"direct_machine_code": True, "self_hosted": True,
                   "python_emitter_used": False, "fallback_used": False,
                   "external_linker_used": kind == "shared", "whole_native_delivery_qualified": False},
    }, "Source-bound actual HIA build")
    require(type(receipt["object_sha256"]) is str and len(receipt["object_sha256"]) == 64
            and all(c in "0123456789abcdef" for c in receipt["object_sha256"]),
            "Missing native object identity")
    if kind == "object":
        same(receipt["object_sha256"], actual["sha256"], "Retained native object differs")
    typed_outcomes(receipt)
    return receipt


def raw_command(directory, stem, seconds, *, expected=None):
    from .build import ROOT
    row = document(Path(directory) / (stem + ".command.json"))
    success(row, seconds)
    fields(row, {"cwd": str(ROOT)}, "Original compiler source root")
    if expected is not None:
        same(row["argv"], list(map(str, expected)), "Source-owned compiler command differs")
    for stream in ("stdin", "stdout", "stderr"):
        raw = read(Path(directory) / (stem + "." + stream + ".raw"))
        same(hashlib.sha256(raw).hexdigest(), row[stream + "_sha256"], "Raw compiler stream differs")
        require(not raw, "Ordinary compiler must have empty retained streams")
    return row


def client_specifications():
    """The complete source-owned compile roster; no compiler is invoked here."""
    rows = [
        {"name": "caller", "source": "qualification/caller.c",
         "language": "c", "optimization": "O2", "threads": False},
        {"name": "thread-client", "source": "qualification/thread_client.c",
         "language": "c", "optimization": "O2", "threads": True},
    ]
    for language, prefix in (("c", "c11"), ("c++", "cpp17")):
        for optimization in ("O0", "O2"):
            rows.append({"name": prefix + "-" + optimization,
                         "source": "qualification/reuse_client.c", "language": language,
                         "optimization": optimization, "threads": False})
    return rows


def client_header(row):
    """Validate only the new client receipt fields, not a standalone qualification."""
    fields(row, {"schema": CLIENT_BUILD_SCHEMA, "status": "PASS",
                 "transitive_toolchain_hermetic": False}, "Client compilation contract")
    success(row, 60)
    require(set(row) == {"schema", "status", "argv", "exit_code", "timed_out",
            "timeout_seconds", "inputs", "stdout", "stderr", "artifact",
            "transitive_toolchain_hermetic"}, "Complete client compilation field roster differs")
    require(type(row["argv"]) is list and row["argv"]
            and all(type(value) is str for value in row["argv"]),
            "Client compilation argv must be explicit strings")
    require(type(row["inputs"]) is dict and len(row["inputs"]) == 4
            and all(type(name) is str for name in row["inputs"]),
            "The four original client compilation inputs are required")
    for item in (row["artifact"], *row["inputs"].values()):
        require(type(item) is dict and set(item) == {"bytes", "sha256"}
                and type(item["bytes"]) is int and item["bytes"] > 0
                and type(item["sha256"]) is str and len(item["sha256"]) == 64
                and all(c in "0123456789abcdef" for c in item["sha256"]),
                "Client input or successful artifact identity differs")
    empty = {"bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()}
    fields(row, {"stdout": empty, "stderr": empty}, "Ordinary client compiler raw outcome")


def clients(output, source_inputs):
    """Bind the six actual compiler/source/argv/artifact records; not a hermetic toolchain."""
    from .build import ROOT, HERE
    directory = Path(output) / "clients"
    specifications = client_specifications()
    same(sorted(path.name for path in directory.glob("*.compile.json")),
         sorted(row["name"] + ".compile.json" for row in specifications),
         "Complete six-client compile receipt roster differs")
    artifacts = {}
    for specification in specifications:
        target = directory / specification["name"]
        row = document(target.with_suffix(".compile.json"))
        client_header(row)
        language = specification["language"]
        compiler = Path("/usr/bin/cc" if language == "c" else "/usr/bin/g++").resolve(strict=True)
        source = HERE / specification["source"]
        owned = (source, HERE / "qualification/caller_common.h", HERE / "worker_private_manual_append.h")
        for path in owned:
            same(identity(path), source_inputs[path.relative_to(ROOT).as_posix()],
                 "Actual client-owned source differs from the captured source roster")
        expected_inputs = {str(path): identity(path) for path in (compiler, *owned)}
        same(row["inputs"], expected_inputs, "Exact four client compile input identities differ")
        argv = [str(compiler), "-std=" + ("c11" if language == "c" else "c++17"),
                "-" + specification["optimization"], "-Wall", "-Wextra", "-Werror",
                "-x", language, "-I", str(HERE), str(source), "-ldl", "-o", str(target)]
        if specification["threads"]:
            argv.insert(1, "-pthread")
        same(row["argv"], argv, "Exact original client compile command differs")
        for stream in ("stdout", "stderr"):
            path = target.with_suffix(".compile." + stream + ".raw")
            same(identity(path), row[stream], "Actual client compiler raw stream binding differs")
            require(not read(path), "Ordinary client compiler produced a nonempty stream")
        same(identity(target), row["artifact"], "Successful compiler artifact differs from the current client")
        artifacts[specification["name"]] = row["artifact"]
    return artifacts


def original(directory, proof):
    from . import original as owner_original
    from hia.platform.worker_journal_file import verification as file_verification
    directory = Path(directory)
    fields(proof, {
        "schema": "trnm.original-worker-private-manual.v1", "status": "PASS",
        "complete_source_sha256": ORIGINAL_SHA256, "complete_original_function_compiled": True,
        "shared_original_static_owner": True, "original_body_instrumented": False,
        "whole_worker_native": False,
    }, "Private original build")
    source, declarations = owner_original.fixture()
    same(read(directory / "reference.rs"), source, "Original private fixture changed")
    same(read(directory / "original-commit_salt.rs"), owner_original.ORIGINAL.read_bytes(),
         "Complete original source capture changed")
    same(proof["driver"], identity(directory / "reference.rs"), "Original driver identity differs")
    same(proof["unchanged_declarations"],
         {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
          for name, raw in declarations.items()}, "Unchanged original declarations differ")
    dependency_directory = directory / "dependencies"
    dependency = document(dependency_directory / "original-build.json")
    same(proof["dependency_build"], dependency, "Nested original dependency receipt differs")
    typed_outcomes(dependency)
    file_verification.original(dependency_directory, dependency, dependency_directory)
    for stem, seconds in (("rustc-version", 10), ("bin", 30), ("cdylib", 30)):
        row = document(dependency_directory / (stem + ".command.json"))
        success(row, seconds)
    for index in range(2):
        success(document(dependency_directory / f"dependency-{index}.command.json"), 60)
    for name, value in dependency["tools"].items():
        fields(value, identity(dependency_directory / (name + "-retained")),
               "Retained original compiler identity")
    libraries = dependency_directory / "dependency-target/debug/deps"
    retained = {p.relative_to(dependency_directory).as_posix(): identity(p)["sha256"]
                for p in libraries.glob("*.rlib")}
    retained.update({name: identity(dependency_directory / name)["sha256"]
                     for name in ("dependencies/Cargo.toml", "dependencies/Cargo.lock")})
    same(dependency["retained_dependency_inputs"], retained, "Complete actual dependency input roster")
    compiler = Path(dependency["tools"]["rustc"]["path"])
    externs = []
    for name in ("anyhow", "rustix"):
        paths = list(libraries.glob("lib" + name + "-*.rlib"))
        require(len(paths) == 1, "Ambiguous original private library")
        externs += ["--extern", name + "=" + str(paths[0])]
    target = directory / "private-manual-reference.so"
    expected = [compiler, "--edition=2021", "-Dwarnings", "--crate-type=cdylib",
                directory / "reference.rs", "-L", "dependency=" + str(libraries), *externs, "-o", target]
    same(raw_command(directory, "compile", 60, expected=expected), proof["compiler_command"],
         "Nested actual private compiler receipt differs")
    same(identity(target), proof["artifact"], "Original private artifact differs")


def native(directory, proof, source_inputs):
    from .build import ROOT, HERE, TOOLS, inspect_product
    from hia.platform.qualification_preflight import require_audit
    from hia.platform.worker_journal_file import verification as file_verification
    from hia.platform.worker_journal_next_task.contract import verify_renamed_object
    directory = Path(directory)
    fields(proof, {
        "schema": BUILD_SCHEMA, "status": "PASS", "source_inputs": source_inputs,
        "source_after": source_inputs, "genuine_hia_business_decisions": True,
        "platform_isa_boundary": True, "emitted_object_literals_are_business_hia": False,
        "runtime_host_business_proxy": False, "automatic_submission_implemented": False,
        "whole_worker_native": False, "allocator_panic_unwind_equivalence": False,
        "production_activation": False, "semantic_qualification_by_this_build": False,
    }, "Private native build v2")
    for name in ("source-before.json", "source-after.json"):
        same(document(directory / name), source_inputs, "Native source interval differs")
    for name, value in source_inputs.items():
        same(identity(relative(directory / "source", name)), value, "Retained complete native source differs")
    require_audit(directory / "preflight")
    fields(document(directory / "preflight/receipt.json"), {"cwd": str(ROOT)}, "Audit source root")
    file_proof = document(directory / "file/build.json")
    same(proof["file"], file_proof, "Nested actual journal file build differs")
    typed_outcomes(file_proof)
    from hia.platform.worker_journal_file import contract as file_contract
    file_image = read(directory / "file/owner.elf")
    same(file_proof["artifact"], {**identity(directory / "file/owner.elf"),
         "elf": file_contract.inspect_image(file_image)}, "Typed nested file artifact differs")
    file_verification.native(directory / "file", file_proof, source_inputs)
    require_audit(directory / "file/preflight")
    fields(document(directory / "file/preflight/receipt.json"), {"cwd": str(ROOT)}, "Nested audit source root")
    same(proof["build_tools"], {name: identity(path) for name, path in TOOLS.items()},
         "Native build tool identities differ")
    for name, value in proof["platform_inputs"].items():
        same(external_identity(name), value, "Actual native link platform input differs")
    owner = directory / "owner.so"
    same(identity(owner), proof["artifact"], "Native owner artifact differs")
    same(identity(directory / "adapter.o"), proof["adapter_object"], "Native adapter object differs")
    policy_build = document(directory / "policy-build.json")
    same(proof["policy"], policy_build, "Nested actual policy build differs")
    hia_build(policy_build, directory / "policy.o", HERE / "policy.hepta",
              directory / "policy-core.json", "object", source_inputs)
    hia_build(document(directory / "constructor-build.json"), directory / "constructor.so",
              HERE / "emitter.hepta", directory / "constructor-core.json", "shared", source_inputs)
    renamed = directory / "policy-private.o"
    same(proof["policy_rename"], verify_renamed_object(read(directory / "policy.o"), read(renamed),
         "f0", "wpm_policy_hia"), "Complete policy object rename differs")
    same(inspect_product(owner, read(directory / "file/owner.elf"), directory / "policy.o"),
         proof["inspection"], "Actual owner inspection differs")
    objects = [directory / "adapter.o", renamed]
    link = proof["link"]
    fields(link, {"exit_code": 0,
          "object_identities": {str(path): identity(path) for path in objects}}, "Native linker input")
    expected_link = [str(TOOLS["ld"]), "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                     "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
                     "--version-script=" + str(directory / "owned.map"), "-T", str(directory / "owner_sections.ld"),
                     "-t", *map(str, objects), "-lc", "-o", str(owner)]
    same(link["argv"], expected_link, "Actual native link command differs")
    trace = read(directory / "link.stdout.raw").decode().splitlines()
    same(link["inputs"], trace, "Actual native link trace differs")
    same(trace[:len(objects)], list(map(str, objects)), "Native link object roster differs")
    same(proof["platform_inputs"], {name: external_identity(name) for name in trace[len(objects):]},
         "Complete native link platform roster differs")
    require(not read(directory / "link.stderr.raw") and not read(directory / "rename.stderr.raw")
            and not read(directory / "rename.stdout.raw"), "Unexpected native build diagnostics")
    for name in ("owned.map", "owner_sections.ld"):
        same(read(directory / name), (HERE / name).read_bytes(), "Native link source capture differs")
    expected_calls = [{"case": name, "value": len(read(directory / "adapter.o")) if name == "exact" else 0xfffffffe,
                       "abi_status": 0} for name in ("exact", "empty", "wrong", "long", "short-output")]
    same(proof["constructor_calls"], expected_calls, "Complete native constructor call roster differs")


def observations(output, proof, client_artifacts):
    from . import cases
    from .qualify import NAMED_CASES
    from .observe import CHILD_SECONDS, parse_reply
    from .concurrency import WAIT_SECONDS
    from hia.platform.worker_journal_append import fixtures
    output = Path(output)
    catalog = {
        "ordinary": cases.ordinary(proof["runtime_euid"]), "faults": cases.faults(),
        "capacity": cases.capacity(),
        "named-inode": [fixtures.case("named-" + kind, b"new", b"old\n", race=kind, expect=status)
                        for kind, status in NAMED_CASES],
    }
    same([len(value) for value in catalog.values()], [37, 36, 9, 3], "Complete original pair roster")
    libraries = {"original": output / "original/private-manual-reference.so",
                 "native": output / "native/owner.so"}
    for group, specifications in catalog.items():
        recorded = []
        for specification in specifications:
            at = output / group / (specification["race"] if group == "named-inode" else specification["name"])
            same(document(at / "case.json"), specification, "Typed source-owned case differs")
            replies, roles = {}, {}
            for role, library in libraries.items():
                target = at / role
                row = document(target / "observation.json")
                success(row, CHILD_SECONDS)
                caller = output / "clients/caller"
                expected_inputs = {str(caller): client_artifacts["caller"], str(library): identity(library),
                    str(target / "path.raw"): identity(target / "path.raw"),
                    str(target / "line.raw"): identity(target / "line.raw")}
                same(row["inputs"], expected_inputs, "Complete actual case input roster differs")
                fault, held = (0, 0) if group == "named-inode" else (
                    specification.get("fault", 0), specification.get("held", 0))
                same(row["argv"], list(map(str, (caller, library, role, target / "fs",
                     target / "path.raw", target / "line.raw", fault, held))), "Actual case command differs")
                if group == "named-inode":
                    fields(row, {"failure": None, "wait_observation_seconds": WAIT_SECONDS}, "Named observation")
                replies[role] = parse_reply(read(target / "stdout.raw"))
                same(document(target / "reply.json"), replies[role], "Typed retained binary reply differs")
                roles[role] = {"observation": identity(target / "observation.json"), "seconds": row["seconds"]}
            expected = {"status": "PASS", "name": specification["name"],
                        "status_code": replies["original"]["header"][1],
                        "complete_before_after_bytes_compared": True}
            if group == "named-inode":
                expected.update(complete_held_inode_bytes_compared=True,
                                synchronized_on_actual_child_flock_wait=True)
            else:
                expected.update(roles=roles, message=replies["original"]["message"],
                                native_stage=replies["native"]["result"][2],
                                native_result=replies["native"]["result"],
                                complete_error_message_compared=True, closed_fd_effects_compared=True)
            same(document(at / "comparison.json"), expected, "Complete typed comparison result differs")
            recorded.append(expected)
        same(proof["named_inode" if group == "named-inode" else group], recorded,
             "Complete nested comparison rows differ")
    names = ("c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2")
    require(type(proof["consumers"]) is dict and set(proof["consumers"]) == set(names),
            "Complete consumer roster differs")
    for name in names:
        at = output / "consumers" / name
        comparison = document(at / "comparison.json")
        fields(comparison, {"status": "PASS", "calls_per_role": 13,
               "complete_outputs_compared": True, "complete_before_after_bytes_compared": True,
               "same_singleton_reused_after_errors": True}, "Complete consumer scope")
        same(comparison, proof["consumers"][name], "Nested consumer comparison differs")
        for role, library in libraries.items():
            target = at / role
            row = document(target / "observation.json")
            success(row, CHILD_SECONDS)
            caller = output / "clients" / name
            same(row["inputs"], {str(caller): client_artifacts[name], str(library): identity(library)},
                 "Complete reusable consumer input roster differs")
            same(row["argv"], list(map(str, (caller, library, role, target / "fs"))),
                 "Actual reusable consumer command differs")
            stdout = read(target / "stdout.raw")
            same([int(line.split(b" ", 1)[0]) for line in stdout.splitlines()], consumer_codes(),
                 "Source-owned complete reusable call sequence differs")
    shared = document(output / "shared-mutex/comparison.json")
    same(proof["shared_mutex"], shared, "Nested shared mutex observation differs")
    fields(shared, {"status": "PASS", "actual_different_path_mutex_serialization": True,
                   "actual_inode_flock_wait": True, "complete_before_blocked_after_files_compared": True},
           "Shared owner lifetime scope")
    for role, library in libraries.items():
        target = output / "shared-mutex" / role
        row = document(target / "observation.json")
        same(shared["roles"][role], row, "Nested shared mutex role differs")
        # The unchanged shared observer records failure, rather than a timed_out field.
        success(row, CHILD_SECONDS, timed_out=False)
        fields(row, {"failure": None, "wait_observation_seconds": WAIT_SECONDS}, "Shared observation")
        fields(row["controls"], {"parent_created_before_shared_mutex": True,
               "second_file_not_opened_while_first_mutex_held": True}, "Shared ownership controls")
        caller = output / "clients/thread-client"
        same(row["inputs"], {str(caller): client_artifacts["thread-client"], str(library): identity(library)},
             "Shared caller input roster differs")
        same(row["argv"], list(map(str, (caller, library, role, target / "fs"))), "Shared caller command differs")


def validate(output):
    from .build import ROOT, HERE, sources
    output = Path(output)
    proof = document(output / "qualification.json")
    qualification_header(proof)
    source_inputs = sources()
    for field in ("source_inputs", "source_after"):
        same(proof[field], source_inputs, "Qualification current source interval differs")
    for name in ("source-before.json", "source-after.json"):
        same(document(output / name), source_inputs, "Retained qualification source interval differs")
    for name, value in source_inputs.items():
        same(identity(relative(ROOT, name)), value, "Current complete source input differs")
    native_proof = document(output / "native/build.json")
    original_proof = document(output / "original/original-build.json")
    same(proof["native"], native_proof, "Nested native build receipt differs")
    same(proof["original"], original_proof, "Nested original build receipt differs")
    native(output / "native", native_proof, source_inputs)
    original(output / "original", original_proof)
    policy_directory = output / "policy"
    policy_build = hia_build(document(policy_directory / "build.json"), policy_directory / "policy.so",
        HERE / "policy.hepta", policy_directory / "core.json", "shared", source_inputs)
    same(policy_build["object_sha256"], identity(output / "native/policy.o")["sha256"],
         "Unit policy and final owner used different source-derived policy objects")
    policy(document(policy_directory / "cases.json"), identity(policy_directory / "build.json"),
           identity(policy_directory / "core.json"), identity(policy_directory / "policy.so"))
    client_artifacts = clients(output, source_inputs)
    observations(output, proof, client_artifacts)
    same({name: identity(output / "clients" / name) for name in client_artifacts}, client_artifacts,
         "Actual client artifacts changed during independent readback")
    same(sources(), source_inputs, "Current source changed during independent readback")
    return {"schema": CONTRACT_SCHEMA, "status": "PASS",
            "source_inputs_sha256": source_digest(source_inputs), "source_inputs": len(source_inputs),
            "policy_cases": 33, "client_builds": len(client_artifacts),
            "transitive_toolchain_hermetic": False, "source_core_wire_reconstructed": True,
            "native_and_original_build_provenance_checked": True,
            "runtime_native_code_executed_by_readback": False, "production_activation": False,
            "historical_evidence_requalified": False}
