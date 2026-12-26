"""Full AArch64 instruction, relocation and dynamic-symbol binding for decisions."""
from pathlib import Path
import importlib.util,re,struct,subprocess
ROOT=Path(__file__).resolve().parents[3]
_path=ROOT/"hia/platform/worker_process_aarch64_v1/elf_binding.py"
_spec=importlib.util.spec_from_file_location("_worker_decisions_aarch64_original_elf",_path)
base=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(base)
TEST_ONLY_POLICY="trnm_worker_adapter_retry_policy_hia_v1"
PROGRAMS={
 "model_output": {
  "symbol": "trnm_worker_model_output_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "mo_ignored",
   "or_space"
  ]
 },
 "assigned_eligibility": {
  "symbol": "trnm_worker_assigned_eligibility_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "or_space",
   "rs_literal_byte",
   "rs_literal_len",
   "rs_normal_byte"
  ]
 },
 "adapter_retry_policy": {
  "symbol": "trnm_worker_adapter_retry_policy_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0"
  ]
 },
 "workflow_templates": {
  "symbol": "trnm_worker_workflow_templates_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "wft_checked_add",
   "wft_decimal_size",
   "wft_safe"
  ]
 },
 "adapter_error_truncate_v2": {
  "symbol": "trnm_worker_adapter_error_truncate_hia_v2",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0"
  ]
 },
 "ack_flush_verdict": {
  "symbol": "trnm_worker_ack_flush_verdict_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0"
  ]
 },
 "adapter_terminal_strip": {
  "symbol": "trnm_worker_adapter_terminal_strip_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "ats_next_state",
   "ats_width",
   "f0"
  ]
 },
 "adapter_retry_config_v2": {
  "symbol": "trnm_worker_adapter_retry_config_hia_v2",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "mo_ignored",
   "nc_quote",
   "or_space"
  ]
 },
 "adapter_attempt_transition": {
  "symbol": "trnm_worker_adapter_attempt_transition_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0"
  ]
 },
 "audit_reputation_projection": {
  "symbol": "trnm_worker_audit_reputation_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "wr_rank"
  ]
 },
 "llm_attempt_transition": {
  "symbol": "trnm_worker_llm_attempt_transition_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0"
  ]
 },
 "audit_active_table_tokens": {
  "symbol": "trnm_worker_audit_table_tokens_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0"
  ]
 },
 "audit_cell_fragment": {
  "symbol": "trnm_worker_audit_cell_fragment_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "wa_visible_byte"
  ]
 },
 "audit_reputation_fragment": {
  "symbol": "trnm_worker_audit_reputation_fragment_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0"
  ]
 },
 "audit_select": {
  "symbol": "trnm_worker_audit_select_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0"
  ]
 },
 "audit_display_labels": {
  "symbol": "trnm_worker_audit_display_labels_hia_v1",
  "imports": [
   "abort",
   "memcpy"
  ],
  "exports": [
   "f0",
   "or_space",
   "wp_schema_word"
  ]
 },
 "audit_index_group_wig2": {
  "symbol": "trnm_worker_audit_index_group_wig2_hia_v1",
  "imports": [
   "abort",
   "memcpy",
   "memmove"
  ],
  "exports": [
   "f0",
   "value_integer_size",
   "wg_cell",
   "wg_mask",
   "wg_member"
  ]
 },
 "audit_index_wire_measure": {
  "symbol": "trnm_worker_audit_index_wire_measure_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "json_short_escape",
   "value_integer_size"
  ]
 },
 "audit_index_wire": {
  "symbol": "trnm_worker_audit_index_wire_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "json_short_escape",
   "value_integer_size"
  ]
 },
 "audit_jsonl_line_measure": {
  "symbol": "trnm_worker_audit_jsonl_line_measure_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "json_short_escape",
   "or_space",
   "value_integer_size",
   "wp_schema_word"
  ]
 },
 "audit_jsonl_line": {
  "symbol": "trnm_worker_audit_jsonl_line_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "json_short_escape",
   "or_space",
   "value_integer_size",
   "wp_schema_word"
  ]
 },
 "audit_provenance": {
  "symbol": "trnm_worker_audit_provenance_hia_v1",
  "imports": [
   "abort",
   "memcpy"
  ],
  "exports": [
   "ap_alnum",
   "ap_alpha",
   "ap_boundary",
   "ap_lower",
   "ap_protocol_group_0",
   "ap_protocol_group_1",
   "ap_protocol_group_10",
   "ap_protocol_group_11",
   "ap_protocol_group_12",
   "ap_protocol_group_13",
   "ap_protocol_group_14",
   "ap_protocol_group_15",
   "ap_protocol_group_16",
   "ap_protocol_group_17",
   "ap_protocol_group_18",
   "ap_protocol_group_19",
   "ap_protocol_group_2",
   "ap_protocol_group_20",
   "ap_protocol_group_21",
   "ap_protocol_group_22",
   "ap_protocol_group_23",
   "ap_protocol_group_24",
   "ap_protocol_group_25",
   "ap_protocol_group_26",
   "ap_protocol_group_27",
   "ap_protocol_group_28",
   "ap_protocol_group_29",
   "ap_protocol_group_3",
   "ap_protocol_group_30",
   "ap_protocol_group_31",
   "ap_protocol_group_32",
   "ap_protocol_group_33",
   "ap_protocol_group_34",
   "ap_protocol_group_35",
   "ap_protocol_group_36",
   "ap_protocol_group_37",
   "ap_protocol_group_38",
   "ap_protocol_group_39",
   "ap_protocol_group_4",
   "ap_protocol_group_40",
   "ap_protocol_group_5",
   "ap_protocol_group_6",
   "ap_protocol_group_7",
   "ap_protocol_group_8",
   "ap_protocol_group_9",
   "ap_protocol_match",
   "f0",
   "or_space"
  ]
 },
 "audit_query_row_measure": {
  "symbol": "trnm_worker_audit_query_row_measure_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "json_short_escape",
   "or_space",
   "value_integer_size",
   "wp_schema_word"
  ]
 },
 "audit_query_row": {
  "symbol": "trnm_worker_audit_query_row_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "json_short_escape",
   "or_space",
   "value_integer_size",
   "wp_schema_word"
  ]
 },
 "audit_query_layout_measure": {
  "symbol": "trnm_worker_audit_query_layout_measure_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "json_short_escape",
   "value_integer_size"
  ]
 },
 "audit_query_layout": {
  "symbol": "trnm_worker_audit_query_layout_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "json_short_escape",
   "value_integer_size"
  ]
 },
 "audit_index_validation": {
  "symbol": "trnm_worker_audit_index_validate_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0",
   "value_integer_size",
   "wiv_label_size"
  ]
 },
 "audit_lookup": {
  "symbol": "trnm_worker_audit_lookup_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "al_quote",
   "ap_boundary",
   "ap_lower",
   "f0",
   "or_space"
  ]
 },
 "audit_query_offsets": {
  "symbol": "trnm_worker_audit_query_offsets_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0"
  ]
 },
 "audit_path_format": {
  "symbol": "trnm_worker_audit_path_format_hia_v1",
  "imports": [
   "abort"
  ],
  "exports": [
   "f0"
  ]
 }
}
DIRECT_API="hia/tools/direct_target.py"
DIRECT_API_PIN={"bytes":12500,"sha256":"944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8"}
API_ALLOWED_IMPORTS=frozenset(("abort","calloc","free","malloc","memcpy","memmove","memset"))
def checked_imports(parts,role):
 base.need(base.ident(base.regular(ROOT/DIRECT_API))==DIRECT_API_PIN,"fixed original direct API import authority")
 base.need(role in PROGRAMS,"exact original decision role")
 rows=[s for s in parts["symbols"] if s["index"]==0 and s["name"]]
 names=sorted(s["name"] for s in rows)
 base.need(len(names)==len(set(names)) and set(names)<=API_ALLOWED_IMPORTS,"unknown or duplicate decision import")
 base.need(all(s["bind"]==1 and s["type"]==0 and s["other"]==0 and s["value"]==s["size"]==0 for s in rows),"canonical original undefined decision symbol")
 base.need(names==PROGRAMS[role]["imports"],"exact original decision import roster")
 calls={r["symbol"]["name"] for r in parts["relocations"] if r["symbol"]["index"]==0}
 base.need(calls==set(names),"complete undefined symbol and relocation association")
 return {"undefined":names,"original_role":role,"direct_api":{"path":DIRECT_API,**DIRECT_API_PIN},"api_allowed_names":sorted(API_ALLOWED_IMPORTS),"all_imports_have_relocations":True}
def checked_exports(parts,role):
 base.need(base.ident(base.regular(ROOT/DIRECT_API))==DIRECT_API_PIN,"fixed original direct API export authority")
 base.need(role in PROGRAMS,"exact original decision role")
 rows=[s for s in parts["symbols"] if s["bind"]!=0 and s["index"]>0]
 names=sorted(s["name"] for s in rows)
 base.need(names==PROGRAMS[role]["exports"] and len(names)==len(set(names)) and "f0" in names,"exact original global decision definitions")
 base.need(all(s["bind"]==1 and s["type"]==2 and s["other"]==0 and parts["names"][s["index"]]==".text" for s in rows),"original globals are default text functions")
 return {"defined":names,"helper_names":[n for n in names if n!="f0"],"original_role":role,"original_definitions":[s for s in sorted(rows,key=lambda s:s["name"])]}
def localize_helper_definitions(before_bytes,after_bytes,public_name,role):
 def parse(raw):
  need(len(raw)>=64 and raw[:7]==b"\x7fELF\x02\x01\x01" and raw[:16]==before_bytes[:16],"ELF identification changed")
  h=struct.unpack_from("<HHIQQQIHHHHHH",raw,16)
  need(h[0]==1 and h[1]==183 and h[2]==1 and h[7]==64 and h[10]==64 and h[9]==0,"AArch64 relocatable ELF header")
  need(h[11]>0 and 0<h[12]<h[11] and h[5]+64*h[11]<=len(raw),"complete section table")
  rows=[struct.unpack_from("<IIQQQQIIQQ",raw,h[5]+64*i) for i in range(h[11])]
  need(rows[0]==(0,)*10,"original NULL section")
  def data(row):
   if row[1]==8:return b""
   need(row[4]+row[5]<=len(raw),"section data extent");return raw[row[4]:row[4]+row[5]]
  names=data(rows[h[12]]);used_names=set()
  def string(table,n,used):
   need(0<=n<len(table),"string offset");end=table.find(b"\0",n);need(end>=n,"terminated string")
   used.update(range(n,end+1));return table[n:end].decode()
  labels=[string(names,row[0],used_names) for row in rows]
  need(len(labels)==len(set(labels)) and labels[h[12]]==".shstrtab","complete unique section names")
  need(all(v==0 or i in used_names for i,v in enumerate(names)),"unbound section-name bytes")
  sections={};ranges=[];symbols={}
  for i,row in enumerate(rows):
   need(row[6]<len(rows),"section link range")
   if row[1] in (4,9):need(0<row[7]<len(rows),"relocation target range")
   info=labels[row[7]] if row[1] in (4,9) else row[7]
   sections[labels[i]]={"index":i,"type":row[1],"flags":row[2],"address":row[3],"bytes":row[5],"link":labels[row[6]],"info":info,"alignment":row[8],"entry_size":row[9],"data":data(row)}
   if row[1]!=8 and row[5]:
    need(row[4]>=64 and (row[8] in (0,1) or row[4]%row[8]==0),"aligned section extent")
    ranges.append((row[4],row[4]+row[5]))
  ranges.append((h[5],h[5]+64*h[11]));ranges.sort()
  need(all(a[1]<=b[0] for a,b in zip(ranges,ranges[1:])),"overlapping ELF sections/table")
  for name,section in sections.items():
   if section["type"]!=2:continue
   need(section["entry_size"]==24 and section["bytes"]%24==0,"complete symbol entries")
   table=sections[section["link"]];need(table["type"]==3,"symbol string-table association");used=set();values=[]
   for n,info,other,shndx,value,size in struct.iter_unpack("<IBBHQQ",section["data"]):
    need(shndx<len(labels) or shndx>=0xff00,"symbol section index")
    values.append({"name":string(table["data"],n,used),"info":info,"binding":info>>4,"type":info&15,"other":other,"section":labels[shndx] if shndx<len(labels) else shndx,"value":value,"bytes":size})
   need(all(v==0 or i in used for i,v in enumerate(table["data"])),"unbound symbol-string bytes")
   need(0<=section["info"]<=len(values) and all(x["binding"]==0 for x in values[:section["info"]]) and all(x["binding"]!=0 for x in values[section["info"]:]),"symbol local/global boundary")
   symbols[name]=values
  need(set(symbols)=={".symtab"},"complete original symbol-table roster")
  for name,section in sections.items():
   if section["type"] not in (4,9):continue
   need(name==".rela.text" and section["type"]==4 and section["entry_size"]==24 and section["bytes"]%24==0,"original relocation table shape")
   need(section["link"] in symbols and section["info"] in sections,"relocation symbol/target association")
   target=sections[section["info"]];syms=symbols[section["link"]]
   for off,info,addend in struct.iter_unpack("<QQq",section["data"]):
    need(info>>32<len(syms) and off%4==0 and off+4<=target["bytes"],"relocation entry association")
    need(info&0xffffffff==283 and addend==0,"original AArch64 CALL26 payload")
  return h,sections,symbols
 bh,bs,by=parse(before_bytes);ah,ass,ay=parse(after_bytes)
 need(role in PROGRAMS and PROGRAMS[role]["symbol"]==public_name,"exact localization role and ABI entry")
 helpers=[n for n in PROGRAMS[role]["exports"] if n!="f0"]
 original=by[".symtab"];current=ay[".symtab"]
 need(sorted(s["name"] for s in original if s["binding"] and s["section"]!="")==sorted([public_name,*helpers]),"original renamed global definition roster")
 need(len(original)==len(current),"localization complete symbol count")
 need(all(a==b for i,(a,b) in enumerate(zip(bh,ah)) if i not in (5,12)),"localization ELF semantic header changed")
 need(set(bs)==set(ass),"localization section roster changed")
 allocations=[];metadata=[];relocations=[]
 for name,before in bs.items():
  after=ass[name];keys=set(before)-{"index","data"}
  if name in (".strtab",".shstrtab"):keys.remove("bytes")
  if name==".symtab":
   keys.remove("info");need(after["info"]==before["info"]+len(helpers),"exact increased local symbol boundary")
  need(all(before[k]==after[k] for k in keys),"localization section metadata changed: "+name)
  if name not in (".symtab",".strtab",".shstrtab",".rela.text"):
   need(before["data"]==after["data"],"localization changed section bytes: "+name)
  if before["flags"]&2:
   need(before["data"]==after["data"],"localization changed allocated bytes")
   allocations.append({"section":name,"identity":ident(before["data"]),"flags":before["flags"],"alignment":before["alignment"]})
  metadata.append({"section":name,"before_bytes":before["bytes"],"after_bytes":after["bytes"],"semantic_metadata_equal_except_recorded_table_normalization":True,"local_boundary_increase":len(helpers) if name==".symtab" else 0})
 transformed=[];seen=[]
 for s in original:
  expected=dict(s)
  if s["name"] in helpers:
   need(s["binding"]==1 and s["type"]==2 and s["other"]==0 and s["section"]==".text","only exact original helper definitions may become local")
   expected["binding"]=0;expected["info"]=s["type"];seen.append(s["name"])
  transformed.append(expected)
 need(sorted(seen)==helpers,"all and only fixed original helpers localized")
 need(sorted(s["name"] for s in current if s["binding"] and s["section"]!="")==[public_name],"only product ABI entry remains public")
 mapping={};used=set();symbols=[]
 for index,expected in enumerate(transformed):
  matches=[i for i,s in enumerate(current) if s==expected and i not in used]
  need(len(matches)==1,"unique complete symbol bijection after localization")
  target=matches[0];used.add(target);mapping[index]=target
  symbols.append({"before_index":index,"after_index":target,"before":original[index],"after":current[target]})
 need(len(used)==len(current),"complete localized symbol table accounted")
 for name,before in bs.items():
  if before["type"] not in (4,9):continue
  after=ass[name];a=list(struct.iter_unpack("<QQq",before["data"]));b=list(struct.iter_unpack("<QQq",after["data"]))
  need(len(a)==len(b),"complete relocation count after localization")
  rows=[]
  for (off,info,addend),(new_off,new_info,new_addend) in zip(a,b):
   need((off,info&0xffffffff,addend)==(new_off,new_info&0xffffffff,new_addend),"relocation extent/type/addend changed")
   need(new_info>>32==mapping[info>>32],"CALL26 relocation changed semantic target")
   need(current[new_info>>32]==transformed[info>>32],"complete relocation symbol target")
   rows.append({"offset":off,"type":info&0xffffffff,"addend":addend,"before_symbol_index":info>>32,"after_symbol_index":new_info>>32,"before_symbol":original[info>>32],"after_symbol":current[new_info>>32]})
  relocations.append({"section":name,"before":ident(before["data"]),"after":ident(after["data"]),"target":before["info"],"symbol_table":before["link"],"entries":rows})
 need(allocations and relocations,"complete allocation and relocation proofs")
 return {"before":ident(before_bytes),"after":ident(after_bytes),"localized_helper_names":helpers,"allocated_sections":allocations,"section_metadata":metadata,"all_symbols":symbols,"relocations":relocations,"only_fixed_helper_bindings_changed":True,"all_symbol_names_values_sizes_and_visibility_bits_preserved":True,"complete_relocation_semantic_targets_preserved":True,"all_allocation_bytes_unchanged":True}
def resolve_imports(raw,parts,names,executable):
 base.need(len(names)==len(set(names)) and set(names)<=API_ALLOWED_IMPORTS,"unknown or duplicate linked import")
 targets={};pending=[]
 for name in names:
  definitions=[s for s in parts["symbols"] if s["name"]==name and s["index"]>0]
  base.need(len(definitions)<=1,"duplicate linked import definition: "+name)
  if definitions:
   symbol=definitions[0]
   base.need(symbol["bind"] in (1,2) and symbol["type"]==2,"linked import definition is not a function")
   base.virtual(raw,parts,symbol["value"],4,True)
   targets[name]={"address":symbol["value"],"route":"defined_"+name,"definition":symbol}
  else:pending.append(name)
 observation=None
 if pending:
  result=subprocess.run(["/usr/bin/objdump","-d","-j",".plt",str(executable)],check=True,capture_output=True,timeout=60)
  base.need(not result.stderr,"PLT observer diagnostics")
  observation={"stdout":base.ident(result.stdout),"stderr":base.ident(result.stderr),"section":".plt"}
  for name in pending:
   pattern=rb"(?m)^([0-9a-f]+) <"+re.escape(name.encode())+rb"@plt>:$"
   addresses=re.findall(pattern,result.stdout)
   base.need(len(addresses)==1,"unique linked import PLT target required: "+name)
   address=int(addresses[0],16);base.virtual(raw,parts,address,4,True)
   targets[name]={"address":address,"route":name+"@plt"}
 base.need(set(targets)==set(names),"complete actual import target roster")
 return {"targets":targets,"plt_observation":observation,"every_target_has_rx_mapping":True}
need,regular,ident,elf_parts,unique_symbol,virtual=base.need,base.regular,base.ident,base.elf_parts,base.unique_symbol,base.virtual

def bind_complete_text(object_raw, executable, public_name, role):
    eraw=regular(executable);ob=elf_parts(object_raw);ep=elf_parts(eraw)
    need(ob["header"][0]==1,"original direct relocatable object")
    imports=checked_imports(ob,role)
    need(PROGRAMS[role]["symbol"]==public_name,"exact original decision symbol")
    alloc=[(i,s) for i,s in enumerate(ob["sections"]) if s[2]&2 and s[5]]
    need(len(alloc)==1 and ob["names"][alloc[0][0]]==".text" and alloc[0][1][2]==6,"direct object allocation scope")
    idx,_=alloc[0];code=ob["section"](idx)
    exports=sorted(s["name"] for s in ob["symbols"] if s["bind"]==1 and s["index"]>0)
    need(exports==[public_name],"direct export roster")
    of=unique_symbol(ob,public_name);ef=unique_symbol(ep,public_name)
    need(ef["bind"]==1,"public direct entry must remain global")
    base=ef["value"]-of["value"];linked=virtual(eraw,ep,base,len(code),True);symbols=[]
    for s in ob["symbols"]:
        if s["index"]!=idx or s["type"]!=2:
            continue
        found=[e for e in ep["symbols"] if e["name"]==s["name"] and e["type"]==2 and e["index"]>0 and e["value"]==base+s["value"] and e["size"]==s["size"]]
        need(len(found)==1,"object-relative function identity differs: "+s["name"])
        e=found[0]
        need(e["bind"]==s["bind"],"function visibility differs")
        symbols.append({"name":s["name"],"object_offset":s["value"],"linked_address":e["value"],"bytes":e["size"],"binding":e["bind"]})
    routing=resolve_imports(eraw,ep,imports["undefined"],executable);targets=routing["targets"]
    expected=bytearray(code);calls=[];seen_offsets=set()
    for rel in ob["relocations"]:
        need(rel["target_section"]==idx and rel["type"]==283 and rel["addend"]==0,"only exact CALL26 relocations")
        pos=rel["offset"];s=rel["symbol"]
        need(pos not in seen_offsets,"duplicate CALL26 relocation offset");seen_offsets.add(pos)
        need(pos%4==0 and pos+4<=len(code),"call extent")
        need(struct.unpack_from("<I",code,pos)[0]&0xfc000000==0x94000000,"original call opcode")
        need(s["index"]==idx or (s["index"]==0 and s["name"] in targets),"undeclared import")
        target=base+s["value"] if s["index"]==idx else targets[s["name"]]["address"]
        delta=target-(base+pos)
        need(delta%4==0 and -(1<<27)<=delta<(1<<27),"CALL26 displacement")
        word=0x94000000|((delta>>2)&0x03ffffff)
        struct.pack_into("<I",expected,pos,word)
        need(struct.unpack_from("<I",linked,pos)[0]==word,"linked call target differs")
        calls.append({"object_offset":pos,"symbol":s["name"],"linked_target":target,"instruction":word})
    need(bytes(expected)==linked,"full linked direct code differs")
    return {"object":ident(object_raw),"public_entry":public_name,"full_text_bytes":len(code),"full_text_after_relocations":ident(linked),"complete_pt_load_rx":True,"functions":symbols,"relocations":calls,"abort_route":targets["abort"]["route"],"imports":imports,"external_routes":routing,"all_other_text_bytes_equal":True}

def no_dynamic_decisions(parts,names):
 names=set(names);base.need(len(names)==30,"complete dynamic decision exclusion roster")
 tables=[];observed=[]
 for index,section in enumerate(parts["sections"]):
  if section[1]!=11:continue
  base.need(section[9]==24 and section[5]%24==0,"complete SHT_DYNSYM entries")
  link=section[6]
  base.need(0<link<len(parts["sections"]) and parts["sections"][link][1]==3,"dynamic symbol string-table association")
  strings=parts["section"](link);raw=parts["section"](index);count=0
  for name,info,other,shndx,value,size in struct.iter_unpack("<IBBHQQ",raw):
   base.need(name<len(strings),"dynamic symbol name offset")
   end=strings.find(b"\0",name);base.need(end>=name,"terminated dynamic symbol name")
   symbol=strings[name:end].decode(errors="replace")
   base.need(symbol not in names,"Worker decision symbol is dynamically exported or referenced: "+symbol)
   count+=1;observed.append(symbol)
  tables.append({"section_index":index,"string_table_index":link,"symbols":count})
 return {"tables":tables,"all_dynamic_symbol_entries":len(observed),"all_thirty_dynamic_decision_names_absent":True,"undefined_references_and_definitions_checked":True}
def bind_all(objects,directory,executable,*,artifact_role):
 base.need(artifact_role in ("ordinary","unit-test"),"explicit Worker artifact role")
 names={r["symbol"] for r in objects}
 base.need(len(objects)==30 and len(names)==30,"complete thirty original decision objects")
 base.need([(r["role"],r["symbol"]) for r in objects]==[(role,value["symbol"]) for role,value in PROGRAMS.items()],"complete original ordered decision roster")
 actual=base.regular(executable);parts=base.elf_parts(actual)
 dynamic=no_dynamic_decisions(parts,names)
 symbols={s["name"] for s in parts["symbols"] if s["index"]>0}
 proofs=[];omitted=[]
 for row in objects:
  body=base.regular(Path(directory)/row["member"]);base.need(base.ident(body)==row["identity"],"native decision object identity")
  if row["symbol"] not in symbols:
   base.need(artifact_role=="ordinary" and row["symbol"]==TEST_ONLY_POLICY,"required original decision entry absent")
   omitted.append(row["symbol"]);continue
  proof=bind_complete_text(body,executable,row["symbol"],row["role"])
  base.need(proof["imports"]==row["import_binding"] and proof["imports"]["undefined"]==row["imports"],"complete object and recorded receipt import roster")
  base.need(proof["full_text_bytes"]==row["text_bytes"] and len(proof["relocations"])==row["call26"],"full original decision geometry")
  proofs.append({"role":row["role"],"symbol":row["symbol"],"proof":proof})
 base.need(len(proofs)==30-len(omitted) and len(omitted)<=1,"complete selected decision coverage")
 policy=base.executable_policy(executable);base.need(base.regular(executable)==actual,"complete decision ELF inspection interval")
 return {"artifact_role":artifact_role,"policy":policy,"dynamic_symbols":dynamic,"required_and_present_entries":len(proofs),"test_only_ordinary_omissions":omitted,"complete_object_proofs":proofs,"complete_image_interval_unchanged":True}
def absent(objects,executable):
 names={r["symbol"] for r in objects};base.need(names=={v["symbol"] for v in PROGRAMS.values()} and len(names)==30,"thirty exact original decision entries")
 raw=base.regular(executable);parts=base.elf_parts(raw);dynamic=no_dynamic_decisions(parts,names)
 actual={s["name"] for s in parts["symbols"] if s["index"]>0}
 base.need(not(actual&names),"unselected Worker contains a native decision entry")
 policy=base.executable_policy(executable);base.need(base.regular(executable)==raw,"complete unselected ELF inspection interval")
 return {"policy":policy,"dynamic_symbols":dynamic,"all_thirty_decision_entries_absent":True,"complete_image_interval_unchanged":True}
