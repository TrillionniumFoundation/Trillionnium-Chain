"""Complete static AArch64 Ack object, relocation and runtime binding.

The original C/C++ gate is retained. Rust consumers additionally bind their
runtime table to the actual preserved unselected Rust ELF supplied by the
qualification controller.
"""
from pathlib import Path
import hashlib
import re
import stat
import struct

from hia.platform.worker_process_aarch64_v1 import elf_binding as elf
from hia.platform.worker_journal_read_aarch64_v1 import contract as reader

def need(value, message):
    if not value:
        raise ValueError(message)

def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read(path):
    path = Path(path)
    before = path.lstat()
    need(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
         and before.st_nlink == 1, "independent regular Ack input")
    raw = path.read_bytes()
    after = path.lstat()
    need(all(getattr(before, name) == getattr(after, name) for name in
             ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size",
              "st_mtime_ns", "st_ctime_ns")), "Ack input changed during reading")
    return raw, stat.S_IMODE(before.st_mode)

def ref(path):
    raw, mode = read(path)
    return {"path": str(path), "identity": ident(raw), "mode": mode}

def fixed(row):
    raw, mode = read(row["path"])
    need(ident(raw) == row["identity"] and ("mode" not in row or mode == row["mode"]),
         "complete fixed Ack artifact identity")
    return raw

ACK_PUBLIC=("trnm_worker_journal_append_ack_v1","trnm_worker_journal_append_ack_borrowed_v1")
ROLES={
 "ack-adapter":{"entry":ACK_PUBLIC[0],"exports":sorted(ACK_PUBLIC),"imports":["trnm_worker_journal_append_v1","trnm_worker_now_ms_v1","wjaa_encode_hia"]},
 "append-shared":{"entry":"trnm_worker_journal_append_v1","exports":["trnm_worker_journal_append_v1","wja_reader_image","wja_reader_state"],"imports":["f0"]},
 "append-policy":{"entry":"f0","exports":["f0"],"imports":["abort"]},
 "ack-encoder":{"entry":"wjaa_encode_hia","exports":["wjaa_encode_hia"],"imports":["abort","memcpy"]},
 "clock-adapter":{"entry":"trnm_worker_now_ms_v1","exports":["trnm_worker_now_ms_v1"],"imports":["__errno_location","clock_gettime","wnow_millis_hia"]},
 "clock-millis":{"entry":"wnow_millis_hia","exports":["wnow_millis_hia"],"imports":["abort"]},
}
PLATFORM_IMPORTS=("__errno_location","abort","clock_gettime","memcpy")
def section(parts,name):
 rows=[(i,s) for i,s in enumerate(parts["sections"]) if parts["names"][i]==name]
 need(len(rows)==1,"unique complete ELF section: "+name);return rows[0]
def dynamic_symbols(parts):
 rows=[]
 for i,s in enumerate(parts["sections"]):
  if s[1]!=11:continue
  need(s[9]==24 and s[5]%24==0,"complete dynamic symbol table");strings=parts["section"](s[6])
  for at,info,other,index,value,size in struct.iter_unpack("<IBBHQQ",parts["section"](i)):
   need(at<len(strings),"dynamic string extent");end=strings.find(b"\0",at);need(end>=at,"dynamic terminated name");name=strings[at:end].decode()
   if name:rows.append({"name":name,"index":index,"bind":info>>4,"type":info&15,"other":other,"value":value,"size":size})
 return rows
def bind_object(raw,executable,role,routes,*,static=False):
 need(role in ROLES,"explicit actual Ack member role");spec=ROLES[role]
 eraw=read(executable)[0];ob=elf.elf_parts(raw);ep=elf.elf_parts(eraw);need(ob["header"][0:3]==(1,183,1),"actual native relocatable member")
 idx,sec=section(ob,".text");code=ob["section"](idx);need(sec[2]==6 and code,"complete executable member text")
 alloc={ob["names"][i] for i,s in enumerate(ob["sections"]) if s[2]&2 and s[5]}
 need(alloc==({".text",".wja_read_rx",".wja_read_rw"} if role=="append-shared" else {".text"}),"complete member allocated-section roster")
 need(sorted(s["name"] for s in ob["symbols"] if s["bind"] and s["index"]>0)==spec["exports"],"exact member exported definitions")
 imports=sorted(s["name"] for s in ob["symbols"] if s["name"] and s["index"]==0);need(imports==spec["imports"],"exact member import roster")
 of=elf.unique_symbol(ob,spec["entry"]);ef=elf.unique_symbol(ep,spec["entry"]);base=ef["value"]-of["value"];linked=elf.virtual(eraw,ep,base,len(code),True);functions=[]
 for s in ob["symbols"]:
  if s["index"]!=idx or s["type"]!=2:continue
  found=[e for e in ep["symbols"] if e["index"]>0 and e["type"]==2 and e["name"]==s["name"] and e["value"]==base+s["value"] and e["size"]==s["size"]]
  need(len(found)==1,"complete member-relative function identity: "+s["name"]);e=found[0]
  need(e["bind"]==(s["bind"] if static else (1 if s["name"] in ACK_PUBLIC else 0)) and (not static or e["other"]==s["other"]),"exact linked private/public visibility")
  functions.append({"name":s["name"],"object_offset":s["value"],"linked_address":e["value"],"bytes":s["size"],"binding":e["bind"]})
 data_symbols=[]
 if role=="append-shared":
  for name,section_name,size,flags in (("wja_reader_image",".wja_read_rx",57344,6),("wja_reader_state",".wja_read_rw",4096,3)):
   oi,os=section(ob,section_name);ei,es=section(ep,section_name);s=elf.unique_symbol(ob,name);e=elf.unique_symbol(ep,name)
   need((s["index"],s["bind"],s["type"],s["other"],s["value"],s["size"])==(oi,1,0,2,0,0),"exact original hidden reader section symbol")
   need((e["index"],e["bind"],e["type"],e["value"],e["size"])==(ei,1 if static else 0,0,es[3],0) and (not static or e["other"]==2),"exact final reader section symbol")
   need(os[2]==es[2]==flags and os[5]==es[5]==size and ob["section"](oi)==ep["section"](ei),"complete corresponding reader section")
   elf.virtual(eraw,ep,e["value"],size,flags==6)
   data_symbols.append({"original":s,"linked":e,"section":section_name,"bytes":size,"complete_section_bytes_equal":True,"final_global_hidden" if static else "final_local_and_absent_from_dynamic_table":True})
  wanted=[(0x94,283,"f0",0),(0x144,283,".wja_read_rx",0xc0e8),(0x154,283,".wja_read_rx",0xc458),(0x160,283,".wja_read_rx",0xc5dc),(0x174,283,".wja_read_rx",0x4e8),(0x1b0,283,".wja_read_rx",0xbe8),(0x230,283,"f0",0),(0x2f4,283,".wja_read_rx",0xc5dc),(0x3f4,283,".wja_read_rx",0xde8),(0x410,283,".wja_read_rx",0xc734),(0x5e0,283,".wja_read_rx",0xcad0),(0xa88,274,".wja_read_rw",0)]
  actual=[(r["offset"],r["type"],ob["names"][r["symbol"]["index"]] if r["symbol"]["type"]==3 else r["symbol"]["name"],r["addend"]) for r in ob["relocations"]]
  need(len(code)==2936 and actual==wanted,"all twelve exact append object relocation entries")
 expected=bytearray(code);seen=set();rows=[]
 for rel in ob["relocations"]:
  pos=rel["offset"];s=rel["symbol"];kind=rel["type"];addend=rel["addend"]
  need(rel["target_section"]==idx and pos not in seen and pos%4==0 and pos+4<=len(code),"unique complete text relocation");seen.add(pos)
  if s["index"]==idx:
   need(kind==283 and addend==0 and s["type"]==2,"exact local Core function CALL26");target=base+s["value"]
  elif s["index"]==0:
   need(kind==283 and addend==0 and s["name"] in imports,"declared imported CALL26 only")
   if s["name"] in routes:target=routes[s["name"]]
   else:
    need(s["name"] in {x["entry"] for x in ROLES.values()},"exact own-member import target")
    symbol=elf.unique_symbol(ep,s["name"]);need(symbol["type"]==2 and symbol["bind"]==(1 if static else 0),"actual own-member definition");target=symbol["value"]
  else:
   need(role=="append-shared" and s["type"]==3 and s["bind"]==0 and s["other"]==0 and s["value"]==s["size"]==0,"canonical retained reader section symbol")
   name=ob["names"][s["index"]];need(name in (".wja_read_rx",".wja_read_rw"),"exact embedded reader section");si,linked_section=section(ep,name);source_section=ob["sections"][s["index"]]
   need(source_section[2]==linked_section[2] and source_section[5]==linked_section[5] and ob["section"](s["index"])==ep["section"](si),"complete embedded section bytes and flags")
   need((kind==283 and name==".wja_read_rx" and 0<=addend and addend+4<=source_section[5]) or (kind==274 and name==".wja_read_rw" and addend==0),"exact reader callable/state target extent")
   target=linked_section[3]+addend
  if kind==283:elf.virtual(eraw,ep,target,4,True)
  else:need(kind==274,"only actual ADR alternative");elf.virtual(eraw,ep,target,1,False)
  delta=target-(base+pos);word=struct.unpack_from("<I",code,pos)[0]
  if kind==283:
   need(word&0xfc000000==0x94000000 and delta%4==0 and -(1<<27)<=delta<(1<<27),"complete CALL26 opcode and displacement");final=0x94000000|((delta>>2)&0x03ffffff)
  else:
   need(word&0x9f000000==0x10000000 and -(1<<20)<=delta<(1<<20),"complete ADR opcode and displacement");final=0x10000000|((delta&3)<<29)|(((delta>>2)&0x7ffff)<<5)|(word&31)
  struct.pack_into("<I",expected,pos,final);need(struct.unpack_from("<I",linked,pos)[0]==final,"exact final instruction target")
  rows.append({"offset":pos,"type":kind,"symbol":s["name"],"addend":addend,"target":target,"instruction":final})
 need(bytes(expected)==linked,"all member instructions outside and inside exact relocations")
 return {"role":role,"object":ident(raw),"entry":spec["entry"],"linked_base":base,"full_text_bytes":len(code),"full_linked_text":ident(linked),"imports":imports,"exports":spec["exports"],"functions":functions,"data_symbols":data_symbols,"relocations":rows,"complete_rx_mapping":True,"all_text_bytes_equal":True}


def original_rust_runtime(reference, fixture):
    raw = fixed(reference)
    parts = elf.elf_parts(raw)
    need(parts["header"][:3] == (3, 183, 1), "actual original ARM Rust PIE")
    index, unused = section(parts, ".dynamic")
    records = parts["section"](index)
    need(len(records) % 16 == 0, "complete original Rust dynamic records")
    index, unused = section(parts, ".dynstr")
    strings = parts["section"](index)
    def string(offset):
        need(offset < len(strings), "original Rust dynamic string offset")
        end = strings.find(b"\0", offset)
        need(end >= offset, "complete original Rust dynamic string")
        return strings[offset:end].decode()
    entries = list(struct.iter_unpack("<QQ", records))
    needed = [string(value) for tag, value in entries if tag == 1]
    paths = [string(value) for tag, value in entries if tag in (15, 29)]
    allowed = {"libc.so.6", "libgcc_s.so.1", "libm.so.6"}
    if fixture is not None:
        allowed.add(fixture.name)
    need(needed and len(needed) == len(set(needed)) and set(needed) <= allowed
         and "libc.so.6" in needed, "actual original standard Rust runtime only")
    need(paths == ([] if fixture is None else [str(fixture.parent)]),
         "original Rust runtime search paths")
    need(not any(row["name"] in {symbol for role in ROLES.values()
                                for symbol in role["exports"]}
                 for row in parts["symbols"]),
         "the original reference must not contain selected Ack objects")
    return needed, paths

def inspect_static(path,objects,image,*,command,fixture=None,original_rust=None):
 need(set(objects)==set(ROLES),"exact complete six-member inspection roster")
 raw=read(path)[0];parts=elf.elf_parts(raw);header=parts["header"]
 need(header[0:3]==(3,183,1) and header[8]==56 and header[9]>0 and header[4]+56*header[9]<=len(raw),"actual complete ARM PIE program header table")
 programs=[struct.unpack_from("<IIQQQQQQ",raw,header[4]+i*56) for i in range(header[9])]
 loads=[p for p in programs if p[0]==1]
 need(loads and all(p[1] in (4,5,6) and p[5]<=p[6] and p[2]+p[5]<=len(raw) for p in loads),"complete static LOAD permissions and extents")
 need([p[1] for p in programs if p[0]==0x6474e551]==[6] and [p[1] for p in programs if p[0]==0x6474e552]==[4],"original non-executable stack and one GNU RELRO")
 _,rx=section(parts,".wja_read_rx");_,rw=section(parts,".wja_read_rw")
 need((rx[5],rw[5],rx[2],rw[2])==(57344,4096,6,3) and rx[3]%4096==0 and rw[3]==rx[3]+57344,"complete exact static Reader/cache geometry")
 need(raw[rx[4]:rx[4]+rx[5]]+raw[rw[4]:rw[4]+rw[5]]==image,"all static embedded HIA Reader/File bytes")
 reader.inspect_image(image)
 for sec,flags in ((rx,5),(rw,6)):
  owners=[p for p in loads if p[3]<=sec[3] and sec[3]+sec[5]<=p[3]+p[6]]
  need(len(owners)==1 and owners[0][1]==flags and sec[4]-owners[0][2]==sec[3]-owners[0][3],"one exact static embedded section protection")
  elf.virtual(raw,parts,sec[3],sec[5],flags==5)
 di,ds=section(parts,".dynamic");dyn=parts["section"](di);need(len(dyn)%16==0,"complete dynamic record extent")
 entries=list(struct.iter_unpack("<QQ",dyn));stri,strs=section(parts,".dynstr");strings=parts["section"](stri)
 def string(at):
  need(at<len(strings),"dynamic string offset");end=strings.find(b"\0",at);need(end>=at,"dynamic terminated string");return strings[at:end].decode()
 needed=[string(value) for tag,value in entries if tag==1]
 paths=[string(value) for tag,value in entries if tag in (15,29)]
 need(not any(tag==22 for tag,_ in entries) and any(tag==30 and value&8 for tag,value in entries) and any(tag==0x6ffffffb and value&1 for tag,value in entries),"original immediate dynamic binding and no textrel")
 if original_rust is not None:
  old_needed,old_paths=original_rust_runtime(original_rust,fixture)
  need(needed==old_needed and paths==old_paths,"selected Rust runtime differs from its preserved actual original")
 elif fixture is None:
  need(needed==["libc.so.6"] and paths==[],"ordinary static product loads only libc and no runtime search path")
 else:
  need(sorted(needed)==["libc.so.6",fixture.name] and paths==[str(fixture.parent)],"only explicit separate original clock fixture and owned search path")
 table=dynamic_symbols(parts);definitions={symbol for role in ROLES.values() for symbol in role["exports"]}
 need(not any(row["name"] in definitions for row in table),"all own symbols absent from every dynamic symbol table")
 allowed_fixture={"trnm_clock_fixture_set","trnm_clock_fixture_calls"} if fixture is not None else set()
 need(not any(row["name"].startswith("trnm_") and row["name"] not in allowed_fixture for row in table),"no hosted native business proxy")
 imports={row["name"] for row in table if not row["index"]}
 need(set(PLATFORM_IMPORTS)|allowed_fixture<=imports,"all original explicit platform and fixture imports")
 for name in definitions:elf.unique_symbol(parts,name)
 observed=command(path.name+"-actual-static-platform-plt",["/usr/bin/objdump","-d","-j",".plt",path],timeout=60);need(not observed.stderr,"actual static PLT observer diagnostics");routes={}
 for name in PLATFORM_IMPORTS:
  need(len([row for row in table if row["name"]==name and row["index"]==0])==1 and not any(row["index"]>0 and row["name"]==name for row in parts["symbols"]),"one true external platform import")
  matches=re.findall(rb"(?m)^([0-9a-f]+) <"+re.escape(name.encode())+rb"@plt>:$",observed.stdout);need(len(matches)==1,"one exact actual static PLT entry")
  routes[name]=int(matches[0],16);elf.virtual(raw,parts,routes[name],4,True)
 bindings={role:bind_object(fixed(row),path,role,routes,static=True) for role,row in objects.items()}
 return {"artifact":ref(path),"elf_type":"ET_DYN-PIE","needed":needed,"runtime_paths":paths,"dynamic_symbols":table,"platform_import_targets":routes,"complete_six_object_text":bindings,"embedded_reader":ident(image),"embedded_reader_exact":True,"reader_rx_bytes":57344,"reader_rw_bytes":4096,"one_embedded_reader_cache":True,"rwx":False,"executable_stack":False,"relro":True,"elf_policy":elf.executable_policy(path),"qualification_fixture":ref(fixture) if fixture is not None else None}
