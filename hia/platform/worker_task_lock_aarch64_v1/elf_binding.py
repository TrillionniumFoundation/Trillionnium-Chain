"""Whole-object, whole-text and private-helper binding for TaskExecutionLock."""
import struct
from hia.platform.worker_process_aarch64_v1.elf_binding import need,ident,regular,elf_parts,unique_symbol,virtual,executable_policy
from . import contract

def path_symbol_adaptation(before_bytes,after_bytes):
 renames={"f0":"wtl_path_hia","abort":"wtl_abort","memcpy":"wtl_memcpy"}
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
 need(all(a==b for i,(a,b) in enumerate(zip(bh,ah)) if i not in (5,12)),"ELF semantic header changed")
 need(set(bs)==set(ass),"section roster changed")
 allowed_tables={".symtab",".strtab",".shstrtab"};changes=[];allocation=[];relocations=[]
 for name,before in bs.items():
  after=ass[name]
  keys=set(before)-{"index","data"}
  if name in (".strtab",".shstrtab"):keys.remove("bytes")
  if before["type"] in (4,9):
   keys.remove("flags");need((before["flags"],after["flags"]) in ((0,64),(64,64)),"only original SHF_INFO_LINK normalization allowed")
   need(before["data"]==after["data"],"relocation payload changed")
   relocations.append({"section":name,"payload":ident(before["data"]),"target":before["info"],"symbol_table":before["link"],"entries":before["bytes"]//before["entry_size"]})
   if before["flags"]!=after["flags"]:changes.append({"section":name,"field":"sh_flags","before":before["flags"],"after":after["flags"],"meaning":"SHF_INFO_LINK"})
  need(all(before[k]==after[k] for k in keys),"section semantic metadata changed: "+name)
  if name not in allowed_tables:need(before["data"]==after["data"],"section bytes changed: "+name)
  if before["flags"]&2:
   need(before["data"]==after["data"] and before["bytes"]==after["bytes"],"allocated section changed")
   allocation.append({"section":name,"identity":ident(before["data"]),"flags":before["flags"],"alignment":before["alignment"]})
 need(set(by)==set(ay),"symbol table roster changed")
 symbol_rows=[];renamed={name:0 for name in renames}
 for table,original in by.items():
  current=ay[table];need(len(original)==len(current),"complete symbol roster changed")
  for index,(a,b) in enumerate(zip(original,current)):
   expected=dict(a)
   if a["name"] in renames:
    if a["name"]=="f0":
     need(a["binding"]==1 and a["type"]==2 and a["section"]==".text","original f0 definition")
    else:
     need(a["binding"]==1 and a["type"]==0 and a["section"]=="","original private support import")
    expected["name"]=renames[a["name"]];renamed[a["name"]]+=1
   need(b==expected,"global/local symbol semantics changed")
   symbol_rows.append({"table":table,"index":index,"before":a,"after":b})
 need(renamed=={name:1 for name in renames} and allocation and relocations,"complete task path symbol adaptation proof")
 return {"before":ident(before_bytes),"after":ident(after_bytes),"renamed_symbols":renames,"allocated_sections":allocation,"relocation_payloads":relocations,"standard_metadata_changes":changes,"all_symbols":symbol_rows,"section_names_and_associations_preserved":True,"complete_local_and_global_symbol_semantics_preserved":True,"other_flags_changed":False}

def _dynamic(ep):
 tables=[i for i,s in enumerate(ep["sections"]) if s[1]==11]
 need(len(tables)==1,"one complete dynamic symbol table required")
 i=tables[0];s=ep["sections"][i];need(s[9]==24 and s[5]%24==0,"dynamic symbol entry size")
 strings=ep["section"](s[6]);result=[]
 for n,info,other,index,value,size in struct.iter_unpack("<IBBHQQ",ep["section"](i)):
  need(0<=n<len(strings),"dynamic string index");end=strings.find(b"\0",n)
  need(end>=n,"terminated dynamic name")
  result.append({"name":strings[n:end].decode(),"bind":info>>4,"type":info&15,"other":other,"index":index,"value":value,"size":size})
 return result

def _section(ep,name):
 found=[i for i,n in enumerate(ep["names"]) if n==name]
 need(len(found)==1,"one section required: "+name)
 return found[0],ep["sections"][found[0]]

def _function_mapping(ob,ep,idx,base,public):
 rows=[]
 for s in ob["symbols"]:
  if s["index"]!=idx or s["type"]!=2:continue
  found=[x for x in ep["symbols"] if x["name"]==s["name"] and x["type"]==2 and x["index"]>0 and x["value"]==base+s["value"] and x["size"]==s["size"]]
  need(len(found)==1,"complete object-relative function identity: "+s["name"])
  current=found[0]
  need(current["bind"]==(1 if s["name"] in public else 0),"private/public function binding differs: "+s["name"])
  need(current["other"] in ((0,) if s["name"] in public else (0,2)),"function visibility differs")
  rows.append({"name":s["name"],"offset":s["value"],"address":current["value"],"bytes":s["size"],"binding":current["bind"],"visibility":current["other"]})
 return rows

def _relocated_text(raw,ob,ep,idx,base,section_bases,imports,allowed_types):
 code=ob["section"](idx);expected=bytearray(code);seen=set();rows=[]
 for r in ob["relocations"]:
  need(r["target_section"]==idx and r["type"] in allowed_types,"undeclared text relocation")
  pos=r["offset"];s=r["symbol"];kind=r["type"]
  need(pos%4==0 and pos+4<=len(code) and pos not in seen,"unique complete relocation site");seen.add(pos)
  opcode=0x94000000 if kind==283 else 0x14000000
  need(struct.unpack_from("<I",code,pos)[0]&0xfc000000==opcode,"original branch opcode differs")
  if s["index"]==0:
   need(s["name"] in imports and r["addend"]==0,"undeclared import or external addend")
   target=imports[s["name"]]
  else:
   need(s["index"] in section_bases,"relocation points outside bound sections")
   target=section_bases[s["index"]]+s["value"]+r["addend"]
  target_bytes=virtual(raw,ep,target,4,True)
  need(len(target_bytes)==4,"complete executable relocation target")
  delta=target-(base+pos)
  need(delta%4==0 and -(1<<27)<=delta<(1<<27),"direct branch displacement")
  word=opcode|((delta>>2)&0x03ffffff)
  struct.pack_into("<I",expected,pos,word)
  rows.append({"offset":pos,"type":kind,"symbol":s["name"],"symbol_section":s["index"],"addend":r["addend"],"target":target,"instruction":word})
 actual=virtual(raw,ep,base,len(code),True)
 need(bytes(expected)==actual,"complete linked text differs")
 return {"input_text":ident(code),"linked_text":ident(actual),"full_text_bytes":len(code),"relocations":rows,"all_other_text_bytes_equal":True,"complete_pt_load_rx":True}

def inspect_owner(path,platform_raw,original_path_raw,renamed_path_raw,lock_image):
 raw=regular(path);ep=elf_parts(raw);ob=elf_parts(platform_raw);pb=elf_parts(renamed_path_raw)
 contract.image_holes(platform_raw);contract.lock_image(lock_image)
 adaptation=path_symbol_adaptation(original_path_raw,renamed_path_raw)
 need(ep["header"][0]==3 and ob["header"][0]==pb["header"][0]==1,"ordinary shared owner and relocatable inputs required")
 policy=executable_policy(path)
 need(policy["gnu_stack_flags"]==6,"exact RW GNU stack")
 need(not ep["relocations"],"owner must need no dynamic or retained relocations")
 h=ep["header"];ph=[struct.unpack_from("<IIQQQQQQ",raw,h[4]+i*h[8]) for i in range(h[9])]
 need(sum(row[0]==0x6474e552 for row in ph)==1,"one actual GNU RELRO required")
 dyn=_dynamic(ep)
 need([s for s in dyn if s["name"] and s["index"]==0]==[],"unexpected dynamic runtime import")
 exported=sorted(s["name"] for s in dyn if s["index"]>0 and s["bind"] in (1,2) and s["other"]&3 in (0,3))
 need(exported==list(contract.PUBLIC),"exact three public TaskExecutionLock exports required")
 need(all(s["bind"]==1 and s["type"]==2 and s["other"]==0 for s in dyn if s["name"]),"public symbol ABI differs")
 dynamics=[i for i,s in enumerate(ep["sections"]) if s[1]==6]
 need(len(dynamics)==1,"one dynamic table required")
 entries=list(struct.iter_unpack("<qQ",ep["section"](dynamics[0])))
 need(not any(tag==1 for tag,value in entries),"DT_NEEDED is forbidden")
 needed_names=set(contract.PUBLIC)
 for name in contract.PUBLIC:
  d=[s for s in dyn if s["name"]==name];s=unique_symbol(ep,name)
  need(len(d)==1 and d[0]==s,"dynamic and ordinary public identities differ")
 ti,ts=_section(ob,".text");pi,ps=_section(pb,".text")
 need(ts[2]==ps[2]==6,"input code must be AX")
 need(sorted(s["name"] for s in ob["symbols"] if s["bind"]==1 and 0<s["index"]<0xff00)==sorted((*contract.PUBLIC,"wtl_abort","wtl_memcpy")),"platform definition roster")
 need(sorted(s["name"] for s in ob["symbols"] if s["index"]==0 and s["name"])==["wtl_path_hia"],"platform import roster")
 need(sorted(s["name"] for s in pb["symbols"] if s["bind"]==1 and 0<s["index"]<0xff00)==["wtl_decimal_size","wtl_path_hia"],"genuine HIA path definition roster")
 need(sorted(s["name"] for s in pb["symbols"] if s["index"]==0 and s["name"])==["wtl_abort","wtl_memcpy"],"genuine HIA support import roster")
 need([(pb["names"][i],s[2]) for i,s in enumerate(pb["sections"]) if s[2]&2 and s[5]]==[(".text",6)],"genuine HIA allocation scope")
 need({ob["names"][i] for i,s in enumerate(ob["sections"]) if s[2]&2 and s[5]}=={".text",".wtl_lock_rx",".wtl_lock_rw"},"platform allocation scope")
 source=unique_symbol(ob,contract.PUBLIC[0]);entry=unique_symbol(ep,contract.PUBLIC[0]);base=entry["value"]-source["value"]
 path_entry=unique_symbol(ep,"wtl_path_hia");path_base=path_entry["value"]-unique_symbol(pb,"wtl_path_hia")["value"]
 section_bases={ti:base};image_rows=[]
 for name,size,start,flags in ((".wtl_lock_rx",16384,0,6),(".wtl_lock_rw",4096,16384,3)):
  oi,os=_section(ob,name);ei,es=_section(ep,name)
  need(os[5]==es[5]==size and os[2]==es[2]==flags and es[8]==4096,"embedded image section ABI differs")
  actual=ep["section"](ei);expected=lock_image[start:start+size]
  need(ob["section"](oi)==actual==expected,"embedded qualified image bytes differ")
  need(virtual(raw,ep,es[3],size,name.endswith("_rx"))==expected,"embedded image PT_LOAD differs")
  loads=[x for x in ep["loads"] if x["address"]<=es[3] and es[3]+size<=x["address"]+x["file_bytes"]]
  need(len(loads)==1 and loads[0]["flags"]==(5 if flags==6 else 6),"embedded image protection differs")
  section_bases[oi]=es[3];image_rows.append({"section":name,"address":es[3],"bytes":size,"identity":ident(expected)})
 need(image_rows[1]["address"]==image_rows[0]["address"]+16384,"one shared file cache address differs")
 private={}
 for name in ("wtl_abort","wtl_memcpy","wtl_path_hia","wtl_decimal_size"):
  s=unique_symbol(ep,name);need(s["bind"]==0 and s["other"] in (0,2),"private helper exported or ambiguous")
  private[name]=s["value"]
 platform=_relocated_text(raw,ob,ep,ti,base,section_bases,{"wtl_path_hia":private["wtl_path_hia"]},(282,283))
 path_binding=_relocated_text(raw,pb,ep,pi,path_base,{pi:path_base},{n:private[n] for n in ("wtl_abort","wtl_memcpy")},(283,))
 need(all(r["addend"]==0 for r in pb["relocations"]),"genuine HIA path addends differ")
 platform["functions"]=_function_mapping(ob,ep,ti,base,set(contract.PUBLIC))
 path_binding["functions"]=_function_mapping(pb,ep,pi,path_base,set())
 need(any(r["symbol"]=="wtl_path_hia" for r in platform["relocations"]),"missing actual HIA path call")
 need({r["symbol"] for r in path_binding["relocations"] if r["symbol_section"]==0}=={"wtl_abort","wtl_memcpy"},"complete private helper call binding")
 return {"schema":"trnm.worker-task-lock-arm64.complete-owner-binding.v1","status":"PASS","owner":ident(raw),"platform_object":ident(platform_raw),"path_object":ident(original_path_raw),"private_path_object":ident(renamed_path_raw),"path_adaptation":adaptation,"public_exports":exported,"runtime_imports":[],"needed_libraries":[],"relro":True,"policy":policy,"platform":platform,"genuine_hia_path":path_binding,"embedded_journal_image":image_rows,"one_shared_file_statx_cache":True,"loaded_code_binding":True,"whole_worker_qualified":False,"emitted_literals_are_business_hia":False}
