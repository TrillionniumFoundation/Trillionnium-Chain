"""Genuine HIA WorkerState semantics; the native adapter only admits spans.

All JSON grammar, IgnoredAny iteration, UTF-8/string processing, number
conversion and diagnostic positions execute in the fixed HIA compiler's
output. Python performs source admission, construction and evidence readback.
"""
from pathlib import Path
import json
import os

from hia.platform.worker_journal_write.contract import elf, digest, require
from hia.tools.toolchain import HIA_ROOT, checked_source, build_native

SOURCE = "src/worker_agent/journal_state_parse.hepta"
SOURCE_SHA256 = "364a0e8b58fb40ccafd3e8875f341ab44420252fad6d07bd834d552c48699c2c"
COMPOSED_SHA256 = "741a184484e65fa43d3062b74cc390394f18e2ae9ea11193506373db18f93ba8"
CORE_SHA256 = "32322339df14044998df2a24574c52dc68e1c2a07b26c09e53fc4c8c769016c3"
WIRE_SHA256 = "6485d58f1d04acdc0360e98c6b7ad0d0e3fcbff1c99eb367112099816fc3215d"
OBJECT_SHA256 = "ec4bf1f14e57d864704c9d37fbe100f77ea742dadd6f538dc9999ee3ceb82f4e"
RENAMED_SHA256 = "a15a07557a166fec5770b0ab50811141a673e2c532f750178303f0f3186263c2"
TEXT_SHA256 = "81fbe57f71d16967cf5773a3934b65ea3f77f82c4c04b3878359bc3cbe3a0295"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
TOOLCHAIN_REVISION = "f33d8da316de8fdf27b504371f1a5310997ff548"
PRIVATE_BYTES = 512
RESULT_BYTES = 80
OBJECT_BYTES = 207608
TEXT_BYTES = 207029
INPUTS = {
    SOURCE: SOURCE_SHA256,
    "src/codec/json_number.hepta": "c02560bebfabee74def99d26b2308f044b0598c9a3e07ac85c9a709e5cd3e0dd",
    "src/crypto/sha256_stream.hepta": "a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe",
    "src/math/binary64.hepta": "c88559a356bf721ed4a124d9c88f232ef11a12d1a9669f0eb77b6f83022dd8e0",
    "src/codec/json_primitives.hepta": "63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f",
}
INCLUDES = [
    {"source": "src/codec/json_number.hepta",
     "functions": ["jf_fixup", "jf_pow10_hi", "jf_pow10_lo", "jf_pow10_m", "jf_power", "jn_parts", "jn_pow10"]},
    {"source": "src/math/binary64.hepta",
     "functions": ["fp64_div", "fp64_exponent", "fp64_from_u64", "fp64_jam", "fp64_mantissa",
                   "fp64_mul", "fp64_pack", "fp64_product_high", "fp64_product_low"]},
    {"source": "src/crypto/sha256_stream.hepta", "functions": ["tr_get", "tr_put"]},
]


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def inspect_object(raw):
    require(len(raw) == OBJECT_BYTES and digest(raw) == OBJECT_SHA256,
            "Actual genuine HIA state parser object differs")
    header, sections, symbols, _ = elf(raw)
    require(header[1] == 1 and header[5] == 0 and header[10] == 0,
            "State parser must be a native relocatable object")
    rows = symbols(".symtab")
    undefined = [row for row in rows if row["section"] == 0 and row["name"]]
    exported = [row for row in rows if row["section"] and row["info"] >> 4 == 1]
    require(not undefined and len(exported) == 1 and exported[0]["name"] == "f0"
            and exported[0]["value"] == 0 and exported[0]["bytes"] == 78
            and exported[0]["section"] == sections[".text"]["index"]
            and not any(row["type"] in (4, 9) for row in sections.values()),
            "HIA parser imports/exports or relocation shape differ")
    text = sections[".text"]
    require(text["bytes"] == TEXT_BYTES and text["flags"] == 6 and text["alignment"] == 16
            and digest(text["data"]) == TEXT_SHA256,
            "Genuine HIA parser instruction bytes differ")
    return {"bytes": len(raw), "sha256": digest(raw), "text_bytes": text["bytes"],
            "text_sha256": TEXT_SHA256, "entry": "f0", "entry_offset": 0,
            "imports": [], "relocations": [], "host_business_proxy": False}


def check_receipt(receipt):
    migration = receipt["chain_migration"]
    require(receipt["schema"] == "trnm.hia.selfhost-build.v1" and receipt["ok"] is True
            and receipt["kind"] == "object" and receipt["object_sha256"] == OBJECT_SHA256
            and receipt["compiler_sha256"] == COMPILER_SHA256
            and receipt["compiler_wire_sha256"] == WIRE_SHA256
            and receipt["exports"] == ["f0"]
            and receipt["borrowed_entry_profile"] == "legacy-f0-private-buffers"
            and receipt["claims"]["self_hosted"] is True
            and receipt["claims"]["direct_machine_code"] is True
            and receipt["claims"]["fallback_used"] is False
            and receipt["claims"]["python_emitter_used"] is False,
            "Genuine state parser did not use the exact actual selfhost compiler")
    require(migration["backend"] == "selfhost" and migration["source_sha256"] == SOURCE_SHA256
            and migration["composed_source_sha256"] == COMPOSED_SHA256
            and migration["core_sha256"] == CORE_SHA256
            and migration["toolchain_revision"] == TOOLCHAIN_REVISION,
            "State parser HIA source/Core/compiler provenance differs")
    captured = {row["path"]: row["sha256"] for row in migration["inputs"]}
    require(len(captured) == len(migration["inputs"])
            and set(captured) == {*INPUTS, "components.json"}
            and all(captured[name] == expected for name, expected in INPUTS.items()),
            "Exact original HIA numeric component closure differs")
    return captured


def build(directory, held_producer):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    from hia.platform.worker_journal_next_task.authoring.generate_state_parser import generate
    require((HIA_ROOT / SOURCE).read_text() == generate(),
            "Reviewed genuine HIA parser authoring output differs")
    checked, raw, _, _, inputs = checked_source(HIA_ROOT / SOURCE)
    document = checked.as_dict()
    require(digest(raw) == COMPOSED_SHA256, "Composed genuine HIA parser source differs")
    (directory / "composed.hepta").write_bytes(raw)
    save(directory / "core.json", document)
    for path, contents in inputs:
        relative = path.relative_to(HIA_ROOT)
        target = directory / "source" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(contents)
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    obj = directory / "state-parser.o"
    receipt, compiled = build_native(HIA_ROOT / SOURCE, obj,
        byte_exports=("f0",), kind="object", backend="selfhost",
        compiler=str(compiler), compiler_sha256=COMPILER_SHA256)
    require(compiled == document, "State parser Core changed between admission and native compilation")
    captured = check_receipt(receipt)
    save(directory / "receipt.json", receipt)
    from hepta.hia_agent_assembly import render_assembly
    selected = dict(document)
    selected["module"] = "selfhost_elf"
    wire = render_assembly(selected).encode()
    require(digest(wire) == WIRE_SHA256, "State parser actual compiler input differs")
    (directory / "source.wire").write_bytes(wire)
    producer = directory / "producer"
    producer.mkdir()
    produced, invocation = held_producer(producer, wire, compiler)
    require(produced == obj.read_bytes(), "Held fixed compiler did not reproduce genuine parser")
    shape = inspect_object(produced)
    require(all(digest((HIA_ROOT / name).read_bytes()) == expected for name, expected in captured.items()),
            "State parser construction source changed during emission")
    proof = {"schema": "trnm.worker-state-genuine-hia-build.v2", "status": "PASS",
        "source": SOURCE, "source_sha256": SOURCE_SHA256, "composed_sha256": COMPOSED_SHA256,
        "core_sha256": CORE_SHA256, "compiler_wire_sha256": WIRE_SHA256,
        "object": shape, "source_inputs": captured, "source_after": captured.copy(),
        "compiler_receipt": receipt, "compiler_invocation": invocation,
        "private_context_bytes": PRIVATE_BYTES, "public_result_bytes": RESULT_BYTES,
        "caller_scratch_minimum": "input byte length", "parser_input_limit": None,
        "ignored_container_depth_limit": None, "strict_value_parser_substitution": False,
        "runtime_host_business_proxy": False, "semantic_qualification_by_this_build": False}
    save(directory / "build.json", proof)
    require(verify(directory) == shape, "Genuine parser build readback differs")
    return obj, proof


def verify(directory):
    directory = Path(directory)
    proof = json.loads((directory / "build.json").read_bytes())
    require(proof.get("schema") == "trnm.worker-state-genuine-hia-build.v2"
            and proof.get("status") == "PASS",
            "Current genuine state parser build envelope differs")
    receipt = json.loads((directory / "receipt.json").read_bytes())
    captured = check_receipt(receipt)
    require(proof["compiler_receipt"] == receipt
            and proof["source_inputs"] == proof["source_after"] == captured
            and proof["source"] == SOURCE and proof["source_sha256"] == SOURCE_SHA256
            and proof["composed_sha256"] == COMPOSED_SHA256 and proof["core_sha256"] == CORE_SHA256
            and proof["compiler_wire_sha256"] == WIRE_SHA256
            and proof["private_context_bytes"] == PRIVATE_BYTES
            and proof["public_result_bytes"] == RESULT_BYTES
            and proof["caller_scratch_minimum"] == "input byte length"
            and proof["parser_input_limit"] is None and proof["ignored_container_depth_limit"] is None
            and proof["strict_value_parser_substitution"] is False
            and proof["runtime_host_business_proxy"] is False
            and proof["semantic_qualification_by_this_build"] is False,
            "Genuine state parser build/readback scope differs")
    for name, expected in captured.items():
        require(digest((directory / "source" / name).read_bytes()) == expected,
                "Retained genuine parser component changed: " + name)
    manifest = json.loads((directory / "source/components.json").read_bytes())
    require(manifest["includes"][SOURCE] == INCLUDES, "Explicit state parser HIA include roster differs")
    raw = (directory / "composed.hepta").read_bytes()
    require(digest(raw) == COMPOSED_SHA256, "Retained composed genuine HIA source differs")
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    actual = assemble_program(raw).as_dict()
    core = json.loads((directory / "core.json").read_bytes())
    require(actual == core and digest(canonical(core)) == CORE_SHA256,
            "Retained parser Core is not assembled from the genuine HIA source")
    selected = dict(core)
    selected["module"] = "selfhost_elf"
    wire = render_assembly(selected).encode()
    require(wire == (directory / "source.wire").read_bytes() and digest(wire) == WIRE_SHA256,
            "Retained genuine parser compiler wire differs")
    producer = directory / "producer"
    invocation = json.loads((producer / "compiler.receipt.json").read_bytes())
    require(invocation == proof["compiler_invocation"] and invocation["exit_code"] == 0
            and invocation["timed_out"] is False and invocation["seals"] == 15
            and invocation["compiler_sha256"] == COMPILER_SHA256
            and digest((producer / "native-compiler.elf").read_bytes()) == COMPILER_SHA256
            and (producer / "compiler.stdin.raw").read_bytes() == wire
            and not (producer / "compiler.stderr.raw").read_bytes(),
            "Actual retained fixed parser compiler invocation differs")
    for stream in ("stdin", "stdout", "stderr"):
        require(digest((producer / ("compiler." + stream + ".raw")).read_bytes())
                == invocation[stream + "_sha256"], "Actual parser compiler raw stream differs")
    obj = (directory / "state-parser.o").read_bytes()
    require(obj == (producer / "compiler.stdout.raw").read_bytes(),
            "Retained parser object is not the fixed compiler's actual output")
    shape = inspect_object(obj)
    require(proof["object"] == shape, "Retained genuine parser object shape differs")
    return shape
