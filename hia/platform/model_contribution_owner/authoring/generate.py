"""Source-bound three-graph continuation over one original private State/View."""
from __future__ import annotations
import ast
from pathlib import Path
from hia.platform.execution_state.build import declarations, identity
from hia.platform.model_state_owner.authoring.structured_ssa import compile_source, signatures
from hia.platform.model_evidence_owner.authoring.block_liveness import transform
from .shared_sha import merge
from .literal_values import compose as compact
from .layouts import layout

HERE=Path(__file__).resolve().parent

def function(text,name):
    nodes=[n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name==name]
    if len(nodes)!=1:raise ValueError("Original source function inventory differs: "+name)
    return ast.get_source_segment(text,nodes[0])+"\n"

def replace_once(text,before,after):
    if text.count(before)!=1:raise ValueError("Original source rewrite anchor differs: "+repr(before))
    return text.replace(before,after,1)

def combine(functions,source,program):
    from hepta.hia_agent_assembly import assemble_program,render_assembly
    api=signatures(b"".join(functions.values()).decode())
    own=compile_source(source,api,program).encode()
    if set(declarations(own)).intersection(functions):raise ValueError("New helper shadows retained source")
    if b"\nfn f0(" not in own:raise ValueError("Native graph must begin with actual f0")
    merged=own+b"".join(functions[name] for name in sorted(functions))
    before=render_assembly(assemble_program(merged).as_dict()).encode()
    result,projection=transform(before)
    p=assemble_program(result).as_dict()
    counts={"functions":len(p["functions"]),"operations":sum(len(b["ops"]) for f in p["functions"] for b in f["blocks"])}
    if counts["functions"]>128 or counts["operations"]>8192:
        raise ValueError("Original graph cap exceeded: "+repr(counts))
    return result,{"source":source.encode(),"unprojected":before,"projection":projection,
                   "counts":counts,"retained_functions":{n:identity(v) for n,v in sorted(functions.items())}}

def kernel(root_source,kernel_source,repository):
    baseline,shared=merge(root_source,kernel_source)
    functions=declarations(baseline)
    replaced={name:functions.pop(name) for name in ("f0","mek_unpack")}
    p=layout(repository)
    old=(HERE.parents[1]/"model_evidence_admission_owner/authoring/kernel_source.py").read_text()
    unpack=function(old,"mek_unpack")
    unpack=replace_once(unpack,"def mek_unpack(w: mutbuf) -> u64:",
                        "def mcf_unpack(w: mutbuf, compressed: u64, raw: u64) -> u64:")
    unpack=replace_once(unpack,"4096 + __COMPRESSED__","4096 + compressed")
    unpack=replace_once(unpack,"24576 + __RAW__","24576 + raw")
    from hia.platform.model_evidence_admission_owner.authoring.layouts import layout as prior_layout
    prior=prior_layout(repository)
    wrapper="def mek_unpack(w: mutbuf) -> u64:\n    return mcf_unpack(w, "+str(len(prior["compressed"]))+", "+str(len(prior["raw"]))+")\n"
    source=(HERE/"kernel_source.py").read_text()
    macros={"COMPRESSED":len(p["compressed"]),"RAW":len(p["raw"]),"ROSTER_AT":p["roster_at"],
            "HASHES_AT":p["hashes_at"],"GENERATION_AT":p["domains"]["generation"]["offset"],
            "GENERATION_BYTES":p["domains"]["generation"]["bytes"],
            "ROUND_AT":p["domains"]["round"]["offset"],"ROUND_BYTES":p["domains"]["round"]["bytes"],
            **{key.upper()+"_INPUT":value for key,value in p["metadata_input"].items()}}
    for key,value in macros.items():source=source.replace("__"+key+"__",str(value))
    source+="\n"+unpack+"\n"+wrapper
    if "__" in source:raise ValueError("Unresolved freeze kernel macro")
    result,record=combine(functions,source,"trnm_model_contribution_compute_v1")
    record.update(shared_sha=shared,replaced_functions={n:identity(v) for n,v in replaced.items()},
        freeze_table={k:v for k,v in p.items() if k not in ("raw","compressed")},
        raw_table=p["raw"],compressed_table=p["compressed"],
        all_runtime_computation_hia=True,caller_config_authority=False)
    return result,record

def controller(controller_source,repository):
    baseline,flat=compact(controller_source);functions=declarations(baseline)
    names=("f0","mc_frame","ma_finish_admit","mea_finish","mea_resume","mea_reserve","mc_begin")
    replaced={name:functions.pop(name) for name in names}
    old=(HERE.parents[1]/"model_evidence_admission_owner/authoring/controller_source.py").read_text()
    candidate=(HERE.parents[1]/"model_candidate_owner/authoring/controller_source.py").read_text()
    selected={name:function(old,name) for name in names if name!="mc_begin"}
    selected["mc_begin"]=function(candidate,"mc_begin")
    for name in ("f0","ma_finish_admit"):
        selected[name]=replace_once(selected[name],"if ev_r(wire, 8, 8) == 32:",
            "if any_bits(ev_r(wire, 8, 8) == 32, ev_r(wire, 8, 8) == 33):")
    selected["mc_frame"]=replace_once(selected["mc_frame"],
        "        if ev_r(wire, 8, 8) != 32:\n            return 0",
        "        if ev_r(wire, 8, 8) != 32:\n            if ev_r(wire, 8, 8) != 33:\n                return 0")
    selected["mc_begin"]=replace_once(selected["mc_begin"],
        "    if ev_g(heap, obj + 8) == 1:\n",
        "    if ev_r(wire, 8, 8) == 33:\n        if ev_g(heap, obj + 8) != 2:\n            return eo_reply(wire, out, heap, 68, 0, 0)\n    if ev_g(heap, obj + 8) == 1:\n")
    selected["mea_finish"]=replace_once(selected["mea_finish"],
        "    size = ev_g(heap, stage + 53256)",
        "    if ev_r(wire, 8, 8) == 33:\n        return mcf_start(wire, out, heap)\n    size = ev_g(heap, stage + 53256)")
    selected["mea_resume"]=replace_once(selected["mea_resume"],
        "    if phase == 20:\n",
        "    if phase == 30:\n        return mea_reserve(wire, out, heap)\n    if phase == 20:\n")
    selected["mea_resume"]=replace_once(selected["mea_resume"],
        "    if phase == 4:\n",
        "    if phase == 5:\n        return mcf_scan(wire, out, heap)\n    if phase == 6:\n        return mcf_finish(wire, out, heap)\n    if phase == 4:\n")
    selected["mea_reserve"]=replace_once(selected["mea_reserve"],
        "    ev_take(wire, heap, stage + 45056, 128, 32)",
        "    if ev_g(heap, 512) == 30:\n        return mea_call(heap, stage, 0, stage + 64000, 128, 5)\n    ev_take(wire, heap, stage + 45056, 128, 32)")
    source="\n".join(selected[name] for name in names)
    source+="\n"+(HERE/"controller_source.py").read_text().replace("__INPUT_WIRE_BYTES__",str(layout(repository)["input_wire_bytes"]))
    result,record=combine(functions,source,"trnm_model_contribution_controller_v1")
    record.update(literal_values={k:v for k,v in flat.items() if k!='table'},literal_table=flat['table'],replaced_functions={n:identity(v) for n,v in replaced.items()},
                  same_private_heap=True,opcode33_view_only=True,
                  complete_tag24_body=True,outer_transactional_atomicity=False)
    return result,record
