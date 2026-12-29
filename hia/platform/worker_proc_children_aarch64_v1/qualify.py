"""Run original C/Rust child-list behavior against the actual AArch64 archive."""
from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import random
import re
import select
import struct
import subprocess
import sys
import tempfile
import threading
import tomllib
import traceback
import types
import unittest

CALLABLE_TEST = "hia/tests/test_worker_proc_children_callable.py"
CORPUS_TEST = "hia/tests/test_worker_proc_children.py"
IDENTITY_TEST = "hia/tests/test_worker_proc_identity.py"
C_SOURCE = "hia/tests/c_worker_proc_children_callable.c"
RUST_SOURCE = "hia/tests/rust_worker_proc_children_callable.rs"
BEHAVIOR = (
    "test_capacity_error_precedence_and_refusals_are_atomic",
    "test_empty_and_full_original_input_extent_publish_the_complete_set",
    "test_readonly_guard_pages_and_concurrent_repeated_calls",
)
PINS = {
    CALLABLE_TEST: "15f149806336158e5d36ee19da962100ecf87fc97a26327e07b3ebd764974ed3",
    CORPUS_TEST: "7d4b98d8330848f49b5c8d4164266fcaaf838c28a140bca458e61dcef9698401",
    C_SOURCE: "7d7b666c4ca90329393e496abbb575032340567b33b9f6d4e29dbb5127dbe7e9",
    RUST_SOURCE: "4f9089f8c6bcb56e4a778580f2253354fc2bcf45ee5f08c1c7a59e0a49641c35",
}


def own_producer(root, head):
    root = Path(root)
    path = Path(__file__).absolute().with_name("static_build.py")
    if not (root.is_absolute() and root.resolve(strict=True) == root
            and path.resolve(strict=True) == path):
        raise ValueError("canonical actual root and producer path required")
    before = path.lstat()
    if not path.is_file() or before.st_nlink != 1:
        raise ValueError("single regular own producer required")
    raw = path.read_bytes()
    if path.is_relative_to(root):
        relative = str(path.relative_to(root))
        if relative != "hia/platform/worker_proc_children_aarch64_v1/static_build.py":
            raise ValueError("inside-root producer namespace differs")
        env = {key: value for key, value in os.environ.items()
               if not key.startswith("GIT_")}
        env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
                   GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
        def observe(*args):
            result = subprocess.run(
                ["git", "--no-replace-objects", "--no-lazy-fetch",
                 "-C", str(root), *args], env=env, capture_output=True, timeout=60)
            if result.returncode or result.stderr:
                raise ValueError("own producer actual Git observation failed")
            return result.stdout
        if (observe("rev-parse", "--show-toplevel").decode().strip() != str(root)
                or observe("rev-parse", "--verify", "HEAD^{commit}").decode().strip() != head):
            raise ValueError("own producer actual root or HEAD differs")
        entry = observe("ls-tree", "-z", head, "--", relative).split(b"\0")
        expected = b"100644 blob " + hashlib.sha1(
            b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest().encode()
        if len(entry) != 2 or entry[1] or entry[0] != expected + b"\t" + relative.encode():
            raise ValueError("inside-root producer is absent or differs from actual commit")
    after = path.lstat()
    physical = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
                "st_size", "st_mtime_ns", "st_ctime_ns")
    if any(getattr(before, key) != getattr(after, key) for key in physical):
        raise ValueError("own producer changed before execution")
    module = types.ModuleType("child_arm_current_candidate_producer")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    if (module.read(path)[0] != raw
            or any(getattr(before, key) != getattr(path.lstat(), key) for key in physical)):
        raise ValueError("own producer changed during verified execution")
    return module, raw


def literal_assignment(raw, name):
    selected = [node.value for node in ast.parse(raw).body
                if isinstance(node, ast.Assign)
                and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == name]
    if len(selected) != 1:
        raise ValueError("unique finite fixture assignment required: " + name)

    def strings(node):
        if isinstance(node, ast.Constant) and type(node.value) is str:
            return node.value
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return strings(node.left) + strings(node.right)
        if (isinstance(node, ast.Call) and not node.keywords and len(node.args) == 1
                and isinstance(node.func, ast.Attribute) and node.func.attr == "join"
                and isinstance(node.func.value, ast.Constant) and node.func.value.value == ""):
            mapping = node.args[0]
            if (isinstance(mapping, ast.Call) and not mapping.keywords and len(mapping.args) == 2
                    and isinstance(mapping.func, ast.Name) and mapping.func.id == "map"
                    and isinstance(mapping.args[0], ast.Name) and mapping.args[0].id == "chr"):
                bounds = mapping.args[1]
                if (isinstance(bounds, ast.Call) and not bounds.keywords
                        and isinstance(bounds.func, ast.Name) and bounds.func.id == "range"
                        and 1 <= len(bounds.args) <= 3
                        and all(isinstance(arg, ast.Constant) and type(arg.value) is int
                                for arg in bounds.args)):
                    values = range(*(arg.value for arg in bounds.args))
                    if len(values) <= 64 and all(0 <= value <= 0x10ffff for value in values):
                        return "".join(chr(value) for value in values)
        raise ValueError("fixture constant is outside the retained bounded string expression")

    value = strings(selected[0])
    if len(value) != 25 or len(set(value)) != 25:
        raise ValueError("complete retained twenty-five whitespace characters required")
    return value

def original_functions(raw, names, filename, namespace):
    parsed = ast.parse(raw)
    selected = [node for node in parsed.body
                if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in selected} != set(names) or len(selected) != len(names):
        raise ValueError("exact retained fixture functions required")
    derived = ast.Module(body=copy.deepcopy(selected), type_ignores=[])
    exec(compile(derived, str(filename), "exec", dont_inherit=True), namespace)
    return {node.name: hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()
            for node in selected}


def bind_child_step(proof, object_raw, executable, public_name):
    eraw=proof.regular(executable);ob=proof.elf_parts(object_raw);ep=proof.elf_parts(eraw)
    proof.need(ob["header"][0]==1,"original direct relocatable object")
    alloc=[(i,s) for i,s in enumerate(ob["sections"]) if s[2]&2 and s[5]]
    proof.need(len(alloc)==1 and ob["names"][alloc[0][0]]==".text" and alloc[0][1][2]==6,"direct object allocation scope")
    idx,_=alloc[0];code=ob["section"](idx)
    exports=sorted(s["name"] for s in ob["symbols"] if s["bind"]==1 and s["index"]>0)
    proof.need(exports==[public_name],"direct export roster")
    of=proof.unique_symbol(ob,public_name);ef=proof.unique_symbol(ep,public_name)
    proof.need(ef["bind"]==1,"public direct entry must remain global")
    base=ef["value"]-of["value"];linked=proof.virtual(eraw,ep,base,len(code),True);symbols=[]
    for s in ob["symbols"]:
        if s["index"]!=idx or s["type"]!=2:
            continue
        found=[e for e in ep["symbols"] if e["name"]==s["name"] and e["type"]==2 and e["index"]>0 and e["value"]==base+s["value"] and e["size"]==s["size"]]
        proof.need(len(found)==1,"object-relative function identity differs: "+s["name"])
        e=found[0]
        proof.need(e["bind"]==s["bind"],"function visibility differs")
        symbols.append({"name":s["name"],"object_offset":s["value"],"linked_address":e["value"],"bytes":e["size"],"binding":e["bind"]})
    abort=[s for s in ep["symbols"] if s["name"]=="abort" and s["index"]>0]
    if abort:
        proof.need(len(abort)==1,"ambiguous abort definition");abort_address=abort[0]["value"];route="defined_abort"
    else:
        result=subprocess.run(["/usr/bin/objdump","-d","-j",".plt",str(executable)],check=True,capture_output=True,timeout=60)
        proof.need(not result.stderr,"PLT observer diagnostics")
        matches=re.findall(rb"(?m)^([0-9a-f]+) <abort@plt>:$",result.stdout)
        proof.need(len(matches)==1,"unique abort PLT target");abort_address=int(matches[0],16);route="abort@plt"
    memset=[s for s in ep["symbols"] if s["name"]=="memset" and s["index"]>0]
    if memset:
        proof.need(len(memset)==1 and memset[0]["type"]==2,"unique ordinary memset function required")
        memset_address=memset[0]["value"];memset_route="defined_memset"
    else:
        result=subprocess.run(["/usr/bin/objdump","-d","-j",".plt",str(executable)],check=True,capture_output=True,timeout=60)
        proof.need(not result.stderr,"PLT observer diagnostics")
        matches=re.findall(rb"(?m)^([0-9a-f]+) <memset@plt>:$",result.stdout)
        proof.need(len(matches)==1,"unique memset PLT target");memset_address=int(matches[0],16);memset_route="memset@plt"
    proof.need({s["name"] for s in ob["symbols"] if s["bind"]==1 and s["index"]==0}=={"abort","memset"},"exact retained runtime import roster")
    proof.virtual(eraw,ep,abort_address,4,True);proof.virtual(eraw,ep,memset_address,4,True)
    expected=bytearray(code);calls=[]
    for rel in ob["relocations"]:
        proof.need(rel["target_section"]==idx and rel["type"]==283 and rel["addend"]==0,"only exact CALL26 relocations")
        pos=rel["offset"];s=rel["symbol"]
        proof.need(pos%4==0 and pos+4<=len(code),"call extent")
        proof.need(struct.unpack_from("<I",code,pos)[0]&0xfc000000==0x94000000,"original call opcode")
        proof.need(s["index"]==idx or (s["index"]==0 and s["name"] in ("abort","memset")),"undeclared import")
        target=base+s["value"] if s["index"]==idx else {"abort":abort_address,"memset":memset_address}[s["name"]]
        delta=target-(base+pos)
        proof.need(delta%4==0 and -(1<<27)<=delta<(1<<27),"CALL26 displacement")
        word=0x94000000|((delta>>2)&0x03ffffff)
        struct.pack_into("<I",expected,pos,word)
        proof.need(struct.unpack_from("<I",linked,pos)[0]==word,"linked call target differs")
        calls.append({"object_offset":pos,"symbol":s["name"],"linked_target":target,"instruction":word})
    proof.need(sum(c["symbol"]=="memset" for c in calls)==1,"exact one retained fill-range call")
    proof.need(bytes(expected)==linked,"full linked direct code differs")
    return {"object":proof.ident(object_raw),"public_entry":public_name,"full_text_bytes":len(code),"full_text_after_relocations":proof.ident(linked),"complete_pt_load_rx":True,"functions":symbols,"relocations":calls,"abort_route":route,"memset_route":memset_route,"memset_call_count":1,"all_other_text_bytes_equal":True}


def bind_adapter(producer, proof, object_raw, executable):
    producer.adapter_object(proof, object_raw)
    ob = proof.elf_parts(object_raw)
    raw = proof.regular(executable)
    image = proof.elf_parts(raw)
    original = proof.unique_symbol(ob, producer.PUBLIC)
    actual = proof.unique_symbol(image, producer.PUBLIC)
    target = proof.unique_symbol(image, producer.BORROWED)
    producer.need(actual["size"] == original["size"] and actual["bind"] == 1,
                  "linked public adapter extent differs")
    idx = original["index"]
    code = ob["section"](idx)
    base = actual["value"] - original["value"]
    linked = proof.virtual(raw, image, base, len(code), True)
    relocation = ob["relocations"][0]
    position = relocation["offset"]
    producer.need(position % 4 == 0 and position + 4 <= len(code),
                  "adapter CALL26 offset differs")
    opcode, = struct.unpack_from("<I", code, position)
    producer.need(opcode & 0xfc000000 == 0x94000000,
                  "original adapter relocation is not BL")
    delta = target["value"] - (base + position)
    producer.need(delta % 4 == 0 and -(1 << 27) <= delta < (1 << 27),
                  "actual adapter call target is out of range")
    expected = bytearray(code)
    struct.pack_into("<I", expected, position, 0x94000000 | ((delta >> 2) & 0x03ffffff))
    producer.need(bytes(expected) == linked,
                  "complete linked adapter bytes differ after its one relocation")
    return {"object": producer.identity(object_raw), "public_symbol": producer.PUBLIC,
            "borrowed_symbol": producer.BORROWED, "full_text_bytes": len(code),
            "linked_text": producer.identity(linked), "call_offset": position,
            "actual_borrowed_target": target["value"], "only_declared_relocation_changed": True}


def qualify(root, head, compiler, output):
    producer, producer_before = own_producer(root, head)
    root, output = Path(root), Path(output)
    before, entries = producer.source_view(root, head)
    own_origin, own_all = producer.own_sources(root, head, entries)
    producer.need(output.is_absolute() and output.resolve(strict=False) == output
                  and not output.exists() and not output.is_relative_to(root),
                  "fresh external target qualification required")
    output.mkdir()
    source_paths = set(PINS) | {IDENTITY_TEST, "rust-toolchain.toml",
                               "hia/platform/worker_proc_children_callable_v1/binding.rs"}
    captured = {name: producer.committed(root, entries, name) for name in source_paths}
    if own_origin["candidate_source_committed"]:
        captured.update({str(path.relative_to(root)): row for path, row in own_all.items()})
    for name, pin in PINS.items():
        producer.need(captured[name][1]["sha256"] == pin,
                      "retained qualification input differs: " + name)
    own_paths = [Path(__file__).resolve(), Path(__file__).with_name("abi_probe.c").resolve()]
    owned = own_all
    native = producer.build(root, head, compiler, output / "native")
    producer.need(native["candidate_source_committed"] is own_origin["candidate_source_committed"]
                  and native["own_source_binding"] == own_origin,
                  "producer and qualifier own source admission differs")
    commands = producer.Commands(output)
    legacy = sys.modules["child_arm_retained_x64_contract"]
    proof = sys.modules["child_arm_retained_elf_proof"]
    here = root / "hia/platform/worker_proc_children_callable_v1"
    commands.run(["/usr/bin/gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                  "-pthread", "-I", here, root / C_SOURCE,
                  output / "native" / producer.ARCHIVE,
                  "-Wl,-z,noexecstack,-z,relro,-z,now", "-o", output / "c-caller"], root)
    def command(argv, *, input=None, timeout=60):
        return commands.run(argv, root, input=input, timeout=timeout)
    fixture_globals = {
        "__name__": "retained_child_corpus_for_aarch64",
        "__file__": str(root / CORPUS_TEST), "require": producer.need,
        "MAXIMUM": 1 << 20,
        "WHITESPACE": literal_assignment(captured[IDENTITY_TEST][0], "WHITESPACE"),
        "random": random, "Path": Path, "threading": threading, "subprocess": subprocess,
        "sys": sys, "select": select, "os": os,
    }
    corpus_ast = original_functions(captured[CORPUS_TEST][0],
                                    ("scripted_cases", "physical_cases"),
                                    root / CORPUS_TEST, fixture_globals)
    retained = types.SimpleNamespace(**{name: fixture_globals[name]
                                       for name in ("scripted_cases", "physical_cases")})
    namespace = {
        "__name__": "child_aarch64_retained_behavior", "__file__": str(root / CALLABLE_TEST),
        "ROOT": root, "HERE": here, "C_SOURCE": root / C_SOURCE,
        "RUST_SOURCE": root / RUST_SOURCE, "_OUTPUT": output,
        "build": legacy, "retained": retained, "command": command,
        "hashlib": hashlib, "json": json, "os": os, "Path": Path, "struct": struct,
        "subprocess": subprocess, "tempfile": tempfile, "tomllib": tomllib,
        "unittest": unittest,
    }
    body = ast.parse(captured[CALLABLE_TEST][0])
    utility_ast = original_functions(captured[CALLABLE_TEST][0],
                                     ("native_rows", "rust_rows"),
                                     root / CALLABLE_TEST, namespace)
    selected = []
    method_ast = {}
    for node in body.body:
        if not isinstance(node, ast.ClassDef):
            continue
        if node.name == "CallableNativeTests":
            current = copy.deepcopy(node)
            current.body = [method for method in current.body
                            if isinstance(method, ast.FunctionDef) and method.name in BEHAVIOR]
            producer.need(len(current.body) == 3, "all three retained C behavior methods required")
        elif node.name == "CallableOriginalRustTests":
            current = copy.deepcopy(node)
        else:
            continue
        for method in current.body:
            if isinstance(method, ast.FunctionDef):
                original = next(m for m in node.body
                                if isinstance(m, ast.FunctionDef) and m.name == method.name)
                producer.need(ast.dump(original, include_attributes=False)
                              == ast.dump(method, include_attributes=False),
                              "retained behavior method AST changed")
                method_ast[node.name + "." + method.name] = hashlib.sha256(
                    ast.dump(method, include_attributes=False).encode()).hexdigest()
        selected.append(current)
    producer.need(len(selected) == 2, "two retained behavior classes required")
    exec(compile(ast.Module(body=selected, type_ignores=[]),
                 str(root / CALLABLE_TEST), "exec", dont_inherit=True), namespace)
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(namespace[node.name])
                               for node in selected)
    producer.need(suite.countTestCases() == 6, "exact six actual original behavior methods required")
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    producer.put(output / "retained-six-tests.stdout", log.getvalue().encode())
    counts = {"tests": result.testsRun, "failures": len(result.failures),
              "errors": len(result.errors), "skipped": len(result.skipped)}
    producer.put(output / "retained-six-tests.json",
                 producer.encoded({"counts": counts, "method_ast": method_ast,
                                   "utilities": utility_ast, "corpus": corpus_ast}))
    producer.need(counts == {"tests": 6, "failures": 0, "errors": 0, "skipped": 0},
                  "actual original C/Rust behavior qualification failed")
    commands.run(["/usr/bin/gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                  "-I", here, own_paths[1], output / "native" / producer.ARCHIVE,
                  "-Wl,-z,noexecstack,-z,relro,-z,now", "-o", output / "abi-probe"], root)
    abi = command([output / "abi-probe"])
    producer.need(abi == b"packed-refusal:pass u32-mapping:pass input-limit:pass\n",
                  "actual packed-status ABI controls differ")
    extras = [(b"0 10000", (1 << 20) + 32, (1 << 20) + 32),
              (b"broken \xff", (1 << 20) + 32, (1 << 20) + 32)]
    extra_rows = namespace["native_rows"](extras)
    expected = struct.pack("<QII", 2, 0, 10000)
    producer.need(extra_rows[0][0] == 0
                  and extra_rows[0][1] == expected + b"\xa5" * (extras[0][1] - len(expected))
                  and extra_rows[0][2][1254:] == b"\x6c" * (extras[0][2] - 1254),
                  "larger live writable span clamp changes successful output or suffix")
    producer.need(extra_rows[1] == (1, b"\xa5" * extras[1][1], b"\x6c" * extras[1][2]),
                  "larger live writable span clamp changes refusal atomicity")
    direct_raw = producer.read(output / "native" / producer.MEMBERS[0])[0]
    adapter_raw = producer.read(output / "native" / producer.MEMBERS[1])[0]
    linked = {}
    for name in ("c-caller", "rust-caller", "abi-probe"):
        executable = output / name
        linked[name] = {"elf_policy": proof.executable_policy(executable),
                        "direct_hia": bind_child_step(proof, direct_raw, executable, producer.BORROWED),
                        "adapter": bind_adapter(producer, proof, adapter_raw, executable)}
    object_image = proof.elf_parts(direct_raw)
    producer.need(direct_raw.count(b"memset\0") == 1 and direct_raw.count(b"abort\0") == 1,
                  "exact original external symbol string entries required")
    mutations = {
        "allocator_import": direct_raw.replace(b"memset\0", b"malloc\0"),
        "undeclared_abort_replacement": direct_raw.replace(b"abort\0", b"exit_\0"),
    }
    text_index = object_image["names"].index(".text")
    text_offset = object_image["sections"][text_index][4]
    changed = bytearray(direct_raw)
    changed[text_offset] ^= 1
    mutations["changed_direct_instruction"] = bytes(changed)
    rela_index = object_image["names"].index(".rela.text")
    rela = object_image["sections"][rela_index]
    memory_offset = next(r["offset"] for r in object_image["relocations"]
                         if r["symbol"]["name"] == "memset")
    matching = [index for index, row in enumerate(struct.iter_unpack(
        "<QQq", object_image["section"](rela_index))) if row[0] == memory_offset]
    producer.need(len(matching) == 1, "unique actual memory relocation row required")
    changed = bytearray(direct_raw)
    struct.pack_into("<q", changed, rela[4] + 24 * matching[0] + 16, 1)
    mutations["changed_memory_call_addend"] = bytes(changed)
    rejected = {}
    for label, mutant in mutations.items():
        try:
            bind_child_step(proof, mutant, output / "c-caller", producer.BORROWED)
        except ValueError as error:
            rejected[label] = str(error)
        else:
            raise ValueError("actual object mutation was accepted: " + label)
    producer.put(output / "actual-elf-negative-controls.json",
                 producer.encoded({"count": len(rejected), "rejected": rejected}))
    for name, value in captured.items():
        producer.need(producer.committed(root, entries, name) == value,
                      "qualification source changed during native execution")
    for path, value in owned.items():
        producer.need(producer.read(path) == value, "candidate qualification source changed")
    producer.need(Path(producer.__file__).read_bytes() == producer_before,
                  "candidate producer changed during qualification")
    after, _ = producer.source_view(root, head)
    producer.need(after == before, "actual source view changed during qualification")
    report = {"schema": "trnm.worker-proc-children-aarch64.callable-qualification.v1",
              "status": "PASS_ACTUAL_AARCH64_CALLABLE", "source_view": before,
              "producer_result": producer.identity((output / "native/result.json").read_bytes()),
              "retained_six_methods": counts, "retained_method_ast": method_ast,
              "original_fixture_functions": {**corpus_ast, **utility_ast},
              "qualification_sources": {name: value[1] for name, value in captured.items()},
              "candidate_qualification_sources": {str(path): value[1] for path, value in owned.items()},
              "actual_linked_objects": linked, "commands": commands.rows,
              "packed_status_controls_executed": True, "larger_live_span_cases": 2,
              "actual_elf_negative_controls": rejected,
              "source_interval_unchanged": True, "target_execution_qualified": True,
              "own_source_binding": own_origin,
              "candidate_source_committed": own_origin["candidate_source_committed"],
              "ordinary_worker_selected": False,
              "self_hosted_compiler": False, "old_nine_arm_carriers_qualified": False,
              "whole_chain_qualified": False}
    producer.put(output / "report.json", producer.encoded(report))
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--head", required=True)
    parser.add_argument("--compiler", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = qualify(args.root, args.head, args.compiler, args.output)
    except BaseException:
        if args.output.is_dir() and not (args.output / "failure.json").exists():
            (args.output / "failure.json").write_text(json.dumps(
                {"status": "FAIL", "traceback": traceback.format_exc()}, sort_keys=True, indent=2) + "\n")
        traceback.print_exc()
        raise
    print(json.dumps({"status": result["status"], "report": str(args.output / "report.json"),
                      "retained_six_methods": result["retained_six_methods"]}, sort_keys=True))


if __name__ == "__main__":
    main()
