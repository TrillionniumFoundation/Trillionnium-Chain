"""Mandatory fresh native compiler, linker and symbol evidence reconstruction."""
from pathlib import Path
import hashlib
import json
import re

from hia.platform.pq_release_owner.contract import file_identity, identity, require, require_identity
from hia.platform.pq_release_owner.build import require_owner_addressing
from hia.platform.pq_release_transition.qualification.readback import document, read
from hia.platform.pq_tuf_owner.build import PQ_OBJECTS
from hia.tools import ml_dsa_original, toolchain

COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
REVISION = "f33d8da316de8fdf27b504371f1a5310997ff548"
STAGES = {
    "pq-native": ("preflight", "rename-auth", "rename-verify", "rename-profile", "emit-owned",
                  "inspect-owned", "link-owned", "public-symbols"),
    "initial-native": ("preflight", "check-owner-authoring", "rename-sha256", "rename-sha512",
                       "emit-release-owned", "independent-reference", "inspect-release-owned",
                       "inspect-release-relocations", "link-owned", "public-symbols", "dynamic-dependencies", "inspect-final"),
    "native": ("preflight", "check-owner-authoring", "emit-transition", "independent-reference",
               "inspect-transition", "inspect-relocations", "link-owned", "public-symbols", "dynamic-dependencies"),
}
UNITS = {
    "pq-native": (("auth", "hia/src/crypto/pq_auth_owner.hepta", False),
                  ("verify", "hia/src/crypto/pq_auth_verify.hepta", False),
                  ("profile", "hia/src/crypto/pq_profile_auth.hepta", False),
                  ("owned-emitter", "hia/platform/pq_auth/owned_emitter.hepta", True)),
    "initial-native": (("sha256", "hia/src/crypto/sha256.hepta", False),
                       ("sha512", "hia/src/crypto/sha512_stream.hepta", False),
                       ("release-owned-emitter", "hia/platform/pq_release_owner/owned_emitter.hepta", True)),
    "native": (("transition-emitter", "hia/platform/pq_release_transition/owned_emitter.hepta", True),),
}


def recorded(base, row):
    name = row["name"]
    require(row == document(base, name + ".receipt.json"), "Native command receipt differs: " + name)
    require(row["exit_code"] == 0 and row["timed_out"] is False
            and 0 <= row["seconds"] <= row["wall_limit_seconds"], "Native command failed: " + name)
    require_identity(base / (name + ".stdin.raw"), {"bytes": row["input_bytes"], "sha256": row["input_sha256"]})
    for stream in ("stdout", "stderr"):
        require(row[stream]["path"] == name + "." + stream + ".raw", "Native stream path differs")
        require_identity(base / row[stream]["path"], {key: row[stream][key] for key in ("bytes", "sha256")})
    require(not read(base, name + ".stderr.raw"), "Native command emitted failure diagnostics")


def validate(root, source_inputs, image, owned_object):
    root = Path(root)
    builds = {}
    # Require every roster and raw stream before trusting any optional manifest.
    for layer in STAGES:
        base = root / layer
        proof = document(base, "build.json")
        builds[layer] = proof
        require(proof["status"] == "PASS" and proof["source_before"] == proof["source_after"],
                "Native source/build fence differs: " + layer)
        require([row["name"] for row in proof["stages"]] == list(STAGES[layer]),
                "Native stage roster differs: " + layer)
        require([row["name"] for row in proof["builds"]] == [name for name, _, _ in UNITS[layer]],
                "Native unit roster differs: " + layer)
        names = [f"native-{name}-{index:02d}" for name, _, shared in UNITS[layer]
                 for index in range(4 if shared else 3)]
        require([row["name"] for row in proof["native_invocations"]] == names,
                "Native compiler invocation roster differs: " + layer)
        for row in proof["stages"] + proof["native_invocations"]:
            recorded(base, row)
        for name, expected in proof["source_before"].items():
            require(source_inputs.get(name) == expected, "Native captured source is outside complete qualification: " + name)
            require_identity(base / "inputs" / name, expected)
        artifact_paths = base.iterdir() if layer == "pq-native" else base.rglob("*")
        suffixes = {path.relative_to(base).as_posix() for path in artifact_paths
                    if path.is_file() and path.suffix in (".o", ".so", ".hepta")}
        require(set(proof["artifacts"]) == suffixes, "Native object/source artifact roster differs")
        for name, expected in proof["artifacts"].items():
            require_identity(base / name, expected)

    native = builds["native"]
    base = root / "native"
    stages = {row["name"]: row for row in native["stages"]}
    repository = Path(stages["preflight"]["cwd"])
    emitted_at = Path(stages["link-owned"]["argv"][-1]).parent
    here = repository / "hia/platform/pq_release_transition"
    platform = native["platform_tools"]
    require(set(platform) == {"ld", "objcopy", "objdump", "nm", "as", "readelf"}, "Native platform tool roster differs")
    tool = {name: value["path"] for name, value in platform.items()}
    python = stages["check-owner-authoring"]["argv"][0]
    require(Path(python).is_absolute() and Path(python).name.startswith("python3"), "Native qualification interpreter differs")
    obj = emitted_at / "transition-owned.o"
    image_path = emitted_at / "pq-release-transition.so"
    expected = (
        ("preflight", ml_dsa_original.PREFLIGHT_COMMAND),
        ("check-owner-authoring", [python, "-I", "-S", "-B", here / "authoring/generate_owner.py",
                                    "--check", "--receipt", emitted_at / "owner-authoring.json"]),
        ("emit-transition", [python, "-I", "-S", "-B", here / "emit_owned.py"]),
        ("independent-reference", [tool["as"], "--64", here / "owner_linux_x64.S", "-o", emitted_at / "transition-reference.o"]),
        ("inspect-transition", [tool["objdump"], "-dr", "-Mintel", obj]),
        ("inspect-relocations", [tool["readelf"], "-rW", obj]),
        ("link-owned", [tool["ld"], "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                         "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
                         "--version-script=" + str(here / "owned.map"), obj,
                         emitted_at / "initial-dependency/release-owned.o", emitted_at / "initial-dependency/sha256-private.o",
                         emitted_at / "initial-dependency/sha512-private.o",
                         *[emitted_at / "pq-dependency" / name for name in PQ_OBJECTS], "-lc", "-o", image_path]),
        ("public-symbols", [tool["nm"], "-D", "--defined-only", image_path]),
        ("dynamic-dependencies", [tool["readelf"], "-dW", image_path]),
    )
    for name, argv in expected:
        row = stages[name]
        require(row["argv"] == list(map(str, argv)) and row["cwd"] == str(repository)
                and row["wall_limit_seconds"] == 60, "Native build command/flags differ: " + name)
        if name != "emit-transition":
            require(row["input_bytes"] == 0, "Unexpected native stage input: " + name)
    request = document(base, "emit-transition.stdin.raw")
    emitter_image = file_identity(base / "transition-emitter.so")
    require(request == {"image": str(emitted_at / "transition-emitter.so"), "sha256": emitter_image["sha256"],
                        "output": str(obj)}, "Native emitter execution input differs")
    outcome = document(base, "emit-transition.stdout.raw")
    require(outcome == {"status": "PASS", "object_bytes": owned_object["bytes"], "object_sha256": owned_object["sha256"],
                        "emitter_image_sha256": emitter_image["sha256"], "host_compiler_modules_loaded": []},
            "Native emitter execution output differs")
    require(native["emitted_object"] == native["reference_object"] == owned_object and native["final_image"] == image,
            "Native fixed object/image differs")
    for name, expected in (("transition-owned.o", owned_object), ("transition-reference.o", owned_object),
                           ("pq-release-transition.so", image)):
        require_identity(base / name, expected)
    exports = sorted(line.split()[-1] for line in read(base, "public-symbols.stdout.raw").decode().splitlines() if line.strip())
    expected_exports = sorted(document(base / "inputs", "hia/platform/pq_release_transition/owned_exports.json")["exports"])
    require(exports == native["exports"] == expected_exports and len(exports) == len(set(exports)) == 94,
            "Native raw symbol inventory differs")
    needed = [line for line in read(base, "dynamic-dependencies.stdout.raw").decode().splitlines() if "(NEEDED)" in line]
    require(needed == native["needed"] and len(needed) == 1 and "[libc.so.6]" in needed[0],
            "Native raw dynamic dependency inventory differs")
    require_owner_addressing(read(base, "inspect-transition.stdout.raw").decode())
    require(b"R_X86_64_PLT32" in read(base, "inspect-relocations.stdout.raw"), "Native relocation inspection is incomplete")
    authoring = document(base, "owner-authoring.json")
    require(authoring["native_emitter_required"] is True and authoring["runtime_host_proxy"] is False
            and authoring["owner_object_bytes"] == owned_object["bytes"] and authoring["owner_object_sha256"] == owned_object["sha256"]
            and authoring["assembly_sha256"] == source_inputs["hia/platform/pq_release_transition/owner_linux_x64.S"]["sha256"]
            and authoring["source_sha256"] == source_inputs["hia/platform/pq_release_transition/owned_emitter.hepta"]["sha256"],
            "Native authoring/source equality receipt differs")
    require_identity(base / "initial-dependency/build.json", file_identity(root / "initial-native/build.json"))
    require_identity(base / "pq-dependency/build.json", file_identity(root / "pq-native/build.json"))
    require(native["initial_dependency"] == file_identity(root / "initial-native/build.json")
            and native["pq_dependency"]["receipt"] == file_identity(root / "pq-native/build.json"),
            "Native dependency receipt binding differs")

    # Replay only canonical parsing/rendering to bind recorded requests to actual
    # HIA source. No machine-code emitter or business operation executes here.
    toolchain.pinned_toolchain()
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    for layer, specifications in UNITS.items():
        base, proof = root / layer, builds[layer]
        calls = {row["name"]: row for row in proof["native_invocations"]}
        for unit, (name, source, shared) in zip(proof["builds"], specifications, strict=True):
            receipt = unit["receipt"]
            require(receipt["schema"] == "trnm.hia.selfhost-build.v1" and receipt["ok"] is True
                    and receipt["compiler_sha256"] == COMPILER and receipt["kind"] == ("shared" if shared else "object")
                    and receipt["exports"] == ["f0"] and receipt["output_profile_selection"] == "selfhost_elf",
                    "Native compiler receipt profile differs")
            require(receipt["claims"] == {"direct_machine_code": True, "self_hosted": True,
                    "python_emitter_used": False, "fallback_used": False,
                    "external_linker_used": shared, "whole_native_delivery_qualified": False}, "Native compiler fallback/claims differ")
            stem = "native-" + name
            git_head, git_status, compiler = (calls[stem + suffix] for suffix in ("-00", "-01", "-02"))
            root_path = git_head["argv"][2]
            require(git_head["argv"] == ["git", "-C", root_path, "rev-parse", "HEAD"]
                    and git_status["argv"] == ["git", "-C", root_path, "status", "--porcelain=v1", "--untracked-files=no"]
                    and git_head["wall_limit_seconds"] == git_status["wall_limit_seconds"] == 10
                    and read(base, stem + "-00.stdout.raw") == (REVISION + "\n").encode()
                    and not read(base, stem + "-01.stdout.raw"), "Native compiler checkout proof differs")
            require(len(compiler["argv"]) == 1 and re.fullmatch(r"/proc/self/fd/[0-9]+", compiler["argv"][0]) is not None
                    and compiler["executable_sha256"] == COMPILER and compiler["environment"] == {"PATH": ""}
                    and compiler["pass_fds"] == [int(compiler["argv"][0].rsplit("/", 1)[1])]
                    and compiler["wall_limit_seconds"] == 30, "Native held compiler invocation differs")
            composed, inputs = toolchain.compose_source(toolchain.HIA_ROOT.parent / source)
            require(read(base, name + ".hepta") == composed, "Native composed HIA source differs")
            for path, raw in inputs:
                relative = path.relative_to(toolchain.HIA_ROOT.parent).as_posix()
                require(source_inputs[relative] == identity(raw), "Native checked source changed")
            checked = assemble_program(composed)
            core = checked.as_dict()
            require(document(base, name + ".core.json") == core, "Native retained Core differs from actual HIA")
            require(unit["functions"] == len(core["functions"])
                    and unit["ops"] == sum(len(block["ops"]) for fn in core["functions"] for block in fn["blocks"]),
                    "Native Core operation roster differs")
            migration = receipt["chain_migration"]
            require(migration == {"toolchain_repository": "TrillionniumFoundation/Hepta", "toolchain_revision": REVISION,
                    "source_sha256": source_inputs[source]["sha256"], "composed_source_sha256": identity(composed)["sha256"],
                    "core_sha256": checked.sha256, "inputs": [{"path": path.relative_to(toolchain.HIA_ROOT).as_posix(),
                    "sha256": identity(raw)["sha256"]} for path, raw in inputs], "backend": "selfhost",
                    "hosted_build_driver": True, "whole_chain_native": False}, "Native source/compiler migration binding differs")
            core["module"] = "selfhost_elf"
            wire = render_assembly(core).encode()
            require(read(base, stem + "-02.stdin.raw") == wire and compiler["input_sha256"]
                    == receipt["compiler_wire_sha256"] == identity(wire)["sha256"], "Native compiler request differs from HIA")
            machine = read(base, stem + "-02.stdout.raw")
            require(machine.startswith(b"\x7fELF\x02\x01") and identity(machine)["sha256"] == receipt["object_sha256"],
                    "Native compiler object output differs")
            output = name + (".so" if shared else ".o")
            require_identity(base / output, {"bytes": receipt["artifact_bytes"], "sha256": receipt["artifact_sha256"]})
            if shared:
                link = calls[stem + "-03"]
                argv = link["argv"]
                require(len(argv) == 18 and argv[:16] == ["ld", "-m", "elf_x86_64", "-shared", "-z", "defs",
                        "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
                        argv[14], "-lc"] and argv[16] == "-o"
                        and Path(argv[14]).name == "program.o" and Path(argv[17]).name == "program.so"
                        and Path(argv[14]).parent == Path(argv[17]).parent
                        and Path(argv[14]).parent.parent == Path(receipt["output"]).parent
                        and Path(argv[14]).parent.name.startswith("hia-link-")
                        and link["wall_limit_seconds"] == 30 and link["environment"] is None
                        and link["pass_fds"] == [] and link["input_bytes"] == 0,
                        "Native emitter linker flags differ")
            else:
                require(read(base, output) == machine, "Native object was replaced after compilation")
    return {"status": "PASS", "layers": 3, "units": 8, "compiler_invocations": 27,
            "recorded_stages": 29, "exports": 94, "host_machine_emitter_used": False}
