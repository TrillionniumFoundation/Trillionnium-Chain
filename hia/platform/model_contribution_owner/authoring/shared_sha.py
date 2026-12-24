"""Share the complete native SHA state schedule between two fixed private arenas.

This source authoring module keeps the existing compiler and its limits.  It
extracts the complete admitted compression continuation, translates its memory
base explicitly, and retains all operations in their original order.  The
state-root adapter retains its original padding, input reads, refusal guard and
digest output.  Native qualification must compare every backing byte.
"""
from __future__ import annotations
import copy
import hashlib
import json
from hia.platform.model_evidence_owner.authoring.block_liveness import edges, transform
from hia.platform.model_state_owner.authoring.structured_ssa import compile_source, signatures

ROOT_SHA = "fb9f8875ee433f1f55eeea78170c04766e92cecb498c8581c06d5b07cac141f3"
KERNEL_SHA = "bca014f0d8c7cd0f9686c6b2ce67cdf80f872626221492884dac02df2e1d8461"
WORK_BASE = 131168


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def operation(name, kind, args=(), attrs=None, type="u64"):
    return {"op":kind,"args":list(args),"attrs":attrs or {},
            "out":[] if name is None else [{"name":name,"type":type}]}


def const(name, value, type="u64"):
    return operation(name,"const",attrs={"value":value},type=type)


def call(name, function, args):
    return operation(name,"call",args,{"function":function})


def blocks(function):
    return {b["id"]:b for b in function["blocks"]}


def targets(block):
    return [e["target"] for e in edges(block["term"])]


def continuation(function, entry):
    by_id=blocks(function); found=set(); todo=[entry]
    while todo:
        name=todo.pop()
        if name in found:continue
        if name not in by_id:raise ValueError("Unknown original continuation")
        found.add(name);todo.extend(targets(by_id[name]))
    return [copy.deepcopy(b) for b in function["blocks"] if b["id"] in found]


def translate(function):
    """Add one explicit private base, preserving all original memory operations."""
    before=copy.deepcopy(function)
    result=copy.deepcopy(function)
    changes=[]
    for block in result["blocks"]:
        base="mco_base_"+block["id"]
        block["params"].append({"name":base,"type":"u64"})
        translated=[]
        for index,old in enumerate(block["ops"]):
            op=copy.deepcopy(old); position=None
            if op["op"]=="call":
                if op["attrs"].get("function") not in ("tr_get","tr_put"):
                    raise ValueError("Unexpected helper in exact SHA continuation")
                position=1;ty="u64"
            elif op["op"] in ("buffer.load","buffer.store"):
                position=1;ty="usize"
            elif op["op"].startswith("buffer."):
                raise ValueError("Unexpected memory operation in exact SHA continuation")
            if position is not None:
                variable="mco_address_"+block["id"]+"_"+str(index)
                base_operand=base
                if ty=="usize":
                    base_operand=variable+"_base"
                    translated.append(operation(base_operand,"int.cast",[base],{"mode":"wrap"},type="usize"))
                translated.append(operation(variable,"int.add.wrap",[op["args"][position],base_operand],type=ty))
                op["args"][position]=variable
                changes.append({"block":block["id"],"operation":index,"original":old,
                                "translated":op,"base":base,"address":variable})
            translated.append(op)
        block["ops"]=translated
        for edge in edges(block["term"]):edge["args"].append(base)
    result["params"]=copy.deepcopy(blocks(result)[result["entry"]]["params"])
    verification=verify_translation(before,result)
    return result,{"function":before["name"],"original":identity(json.dumps(before,sort_keys=True).encode()),
                   "translated":identity(json.dumps(result,sort_keys=True).encode()),
                   "changes":changes,"operation_order_preserved":True,"independent_verification":verification}


def verify_translation(before, after):
    """Independent operation-by-operation check of an explicit memory-base lift."""
    if {k:v for k,v in before.items() if k not in ("params","blocks")} != {
        k:v for k,v in after.items() if k not in ("params","blocks")}:
        raise ValueError("SHA continuation identity, ABI result or effects changed")
    if len(before["blocks"])!=len(after["blocks"]):
        raise ValueError("SHA continuation block inventory changed")
    for left,right in zip(before["blocks"],after["blocks"],strict=True):
        if left["id"]!=right["id"] or len(right["params"])!=len(left["params"])+1:
            raise ValueError("SHA block identity or parameter inventory changed")
        if right["params"][:-1]!=left["params"] or right["params"][-1]["type"]!="u64":
            raise ValueError("SHA existing block parameters changed")
        base=right["params"][-1]["name"]
        cursor=0
        for old in left["ops"]:
            expected=copy.deepcopy(old)
            memory=old["op"] in ("buffer.load","buffer.store") or old["op"]=="call"
            if memory:
                if old["op"]=="call" and old["attrs"].get("function") not in ("tr_get","tr_put"):
                    raise ValueError("Unproved called memory helper")
                ty="usize" if old["op"].startswith("buffer.") else "u64"
                operand=base
                if ty=="usize":
                    cast=right["ops"][cursor];cursor+=1
                    if (cast["op"]!="int.cast" or cast["args"]!=[base] or cast["attrs"]!={"mode":"wrap"}
                        or len(cast["out"])!=1 or cast["out"][0]["type"]!="usize"):
                        raise ValueError("Translated memory base cast differs")
                    operand=cast["out"][0]["name"]
                address=right["ops"][cursor];cursor+=1
                if (address["op"]!="int.add.wrap" or address["args"]!=[old["args"][1],operand]
                    or address["attrs"]!={} or len(address["out"])!=1 or address["out"][0]["type"]!=ty):
                    raise ValueError("Translated memory address differs")
                expected["args"][1]=address["out"][0]["name"]
            if cursor>=len(right["ops"]) or right["ops"][cursor]!=expected:
                raise ValueError("Original SHA operation, effects or evaluation order changed")
            cursor+=1
        if cursor!=len(right["ops"]):
            raise ValueError("Unexpected operations in translated SHA continuation")
        expected=copy.deepcopy(left["term"])
        for edge in edges(expected):edge["args"].append(base)
        if right["term"]!=expected:
            raise ValueError("SHA control flow or return changed")
    entry=blocks(after)[after["entry"]]
    if after["params"]!=entry["params"] or before["params"]!=entry["params"][:-1]:
        raise ValueError("SHA private entry base differs")
    return {"status":"PASS","original_operations_retained":True,
            "original_operation_order_retained":True,"original_control_flow_retained":True,
            "only_memory_base_additions":True}

def initial_pairs(block, function):
    values={};pairs=[];last=None
    for i,op in enumerate(block["ops"]):
        if op["op"]=="const":values[op["out"][0]["name"]]=op["attrs"]["value"]
        elif op["op"]=="call" and op["attrs"].get("function")==function:
            offset=values[op["args"][1]]
            if offset in (1088,1096,1200):break
            pairs.append((offset,values[op["args"][2]]));last=i
        else:break
    if len(pairs)!=72 or last is None:raise ValueError("Original SHA initialization is not complete")
    return pairs,last


def merge(root_source:bytes,kernel_source:bytes):
    from hepta.hia_agent_assembly import assemble_program,render_assembly
    if identity(root_source)["sha256"]!=ROOT_SHA or identity(kernel_source)["sha256"]!=KERNEL_SHA:
        raise ValueError("Exact prior SHA graphs differ")
    root=assemble_program(root_source).as_dict()
    kernel=assemble_program(kernel_source).as_dict()
    rf={f["name"]:copy.deepcopy(f) for f in root["functions"]}
    kf={f["name"]:copy.deepcopy(f) for f in kernel["functions"]}
    old_root=copy.deepcopy(rf["sha256_arena"])
    old_compressor=copy.deepcopy(kf["tr_sha_compress"])
    old_init=copy.deepcopy(kf["tr_sha_init"])
    stream_init=blocks(old_init)["b2"]
    root_init=blocks(old_root)["b6"]
    sp,last=initial_pairs(stream_init,"tr_put")
    rp,root_last=initial_pairs(root_init,"sha256_work_store64")
    if sp!=rp:raise ValueError("Two initial SHA states or their write order differ")

    # The original stream compressor has already decoded sixteen message words.
    common=copy.deepcopy(old_compressor)
    common["name"]="mco_sha_words";common["entry"]="b7"
    common["blocks"]=continuation(old_compressor,"b7")
    common["params"]=copy.deepcopy(blocks(common)["b7"]["params"])
    common,word_receipt=translate(common)
    continuation_entry=common["entry"]
    entry_params=[{"name":"mco_entry_"+str(i),"type":p["type"]} for i,p in enumerate(common["params"])]
    common["entry"]="mco_entry"
    common["params"]=entry_params
    common["blocks"].insert(0,{"id":"mco_entry","params":copy.deepcopy(entry_params),"ops":[],
        "term":{"op":"jump","target":continuation_entry,"args":[p["name"] for p in entry_params]}})
    word_receipt["entry_bridge"]={"target":continuation_entry,"parameters":entry_params}
    prefix=[copy.deepcopy(b) for b in old_compressor["blocks"] if b["id"] not in blocks(common)]
    wrapper=copy.deepcopy(blocks(old_compressor)["b7"])
    buffer_name,index_name=[p["name"] for p in wrapper["params"]]
    wrapper["ops"]=[const("mco_zero",0),call("mco_result","mco_sha_words",[buffer_name,index_name,"mco_zero"])]
    wrapper["term"]={"op":"ret","values":["mco_result"]}
    kf["tr_sha_compress"]["blocks"]=prefix+[wrapper]

    init_common=copy.deepcopy(old_init)
    init_common["name"]="mco_sha_initial";init_common["entry"]="b2"
    init_common["blocks"]=[copy.deepcopy(stream_init)]
    init_common["blocks"][0]["ops"]=copy.deepcopy(stream_init["ops"][:last+1])
    init_common["params"]=copy.deepcopy(stream_init["params"])
    init_common,initial_receipt=translate(init_common)
    init_block=blocks(kf["tr_sha_init"])["b2"]
    init_block["ops"]=[copy.deepcopy(stream_init["ops"][0]),
        call("mco_initialized","mco_sha_initial",["v6","v8"])]+copy.deepcopy(stream_init["ops"][last+1:])

    # Root's scratch is physically separate from its canonical input.
    root_block=blocks(rf["sha256_arena"])["b6"]
    remainder=copy.deepcopy(root_init["ops"][root_last+1:])
    needed={x for op in remainder for x in op["args"]}
    needed.update(root_init["term"]["args"])
    retained=[copy.deepcopy(op) for op in root_init["ops"][:root_last+1]
              if op["op"]=="const" and op["out"][0]["name"] in needed]
    root_block["ops"]=[const("mco_root_base",WORK_BASE),
        call("mco_root_initialized","mco_sha_initial",["v34","mco_root_base"])]+retained+remainder
    replacement=blocks(rf["sha256_arena"])["b16"]
    replacement["ops"]=[const("mco_root_compress_base",WORK_BASE),
        call("mco_root_compressed","mco_sha_words",["v341","v346","mco_root_compress_base"]),
        const("mco_block_bytes",64),operation("mco_next_block","int.add.wrap",["v345","mco_block_bytes"])]
    replacement["term"]={"op":"jump","target":"b7",
        "args":["v341","input_length_b16","v344","mco_next_block"]}
    removed={"b17","b18","b19","b20","b21"}
    rf["sha256_arena"]["blocks"]=[b for b in rf["sha256_arena"]["blocks"] if b["id"] not in removed]
    rf["f0"]["name"]="mco_state_root"
    kf["f0"]["name"]="mco_model_kernel"
    functions={}
    duplicates=[]
    for f in [*rf.values(),*kf.values(),common,init_common]:
        if f["name"] in functions:
            if functions[f["name"]]!=f:raise ValueError("Different same-named private helper")
            duplicates.append(f["name"])
        else:functions[f["name"]]=f
    combined=copy.deepcopy(kernel)
    combined["functions"]=list(functions.values())
    params=lambda names:[{"name":name,"type":typ} for name,typ in zip(names,("readbuf","mutbuf","mutbuf"),strict=True)]
    entry={"name":"f0","params":params(("r","o","w")),"returns":["u32"],
           "effects":["read","write","trap"],"entry":"entry","blocks":[
        {"id":"entry","params":params(("r","o","w")),"ops":[
            operation("size","buffer.len",["o"],type="usize"),
            const("root_size",32,type="usize"),
            operation("is_root","compare.eq",["size","root_size"],type="bool")],
         "term":{"op":"branch","cond":"is_root",
                 "then":{"target":"root","args":["r","o","w"]},
                 "else":{"target":"model","args":["r","o","w"]}}},
        {"id":"root","params":params(("rr","ro","rw")),"ops":[
            operation("root_result","call",["rr","ro","rw"],{"function":"mco_state_root"},type="u32")],
         "term":{"op":"ret","values":["root_result"]}},
        {"id":"model","params":params(("mr","mo","mw")),"ops":[
            operation("model_result","call",["mr","mo","mw"],{"function":"mco_model_kernel"},type="u32")],
         "term":{"op":"ret","values":["model_result"]}}]}
    dispatch=copy.deepcopy(combined)
    dispatch["functions"]=[entry]+combined["functions"]
    # Only functions unreachable from the sole externally callable f0 are omitted.
    by_name={f["name"]:f for f in dispatch["functions"]}
    reachable=set();todo=["f0"]
    while todo:
        name=todo.pop()
        if name in reachable:continue
        if name not in by_name:raise ValueError("Private call target missing")
        reachable.add(name)
        for block in by_name[name]["blocks"]:
            for op in block["ops"]:
                if op["op"]=="call":todo.append(op["attrs"]["function"])
    unreachable={name:identity(json.dumps(f,sort_keys=True).encode())
                 for name,f in by_name.items() if name not in reachable}
    dispatch["functions"]=[f for f in dispatch["functions"] if f["name"] in reachable]
    raw=render_assembly(dispatch).encode()
    assemble_program(raw)
    projected,projection=transform(raw)
    admitted=assemble_program(projected).as_dict()
    counts={"functions":len(admitted["functions"]),"operations":sum(len(b["ops"]) for f in admitted["functions"] for b in f["blocks"])}
    if counts["functions"]>128 or counts["operations"]>8192:raise ValueError("Original compiler graph limits exceeded")
    return projected,{"schema":"trnm.model-contribution-shared-sha.v1",
        "source_before":{"root":identity(root_source),"kernel":identity(kernel_source)},
        "source_after":identity(projected),"initialization_pairs":sp,
        "words":word_receipt,"initial":initial_receipt,"projection":projection,
        "unreachable_functions":unreachable,"identical_shared_functions":duplicates,
        "counts":counts,"original_guard_and_root_layout_preserved":True,
        "root_sha_work_base":WORK_BASE,"kernel_sha_work_base":0,
        "native_qualified":False,"full_stage_qualified":False}
