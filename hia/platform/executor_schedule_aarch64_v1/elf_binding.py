"""Full AArch64 Schedule object, symbol adaptation and relocated loaded-image binding."""
from pathlib import Path
import hashlib,os,re,stat,struct,subprocess
def need(ok,message):
    if not ok:
        raise ValueError(message)

def ident(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def regular(path):
 p=Path(path);need(p.is_absolute()and p.resolve()==p,"canonical regular ELF path")
 before=p.lstat()
 def state(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_uid,s.st_gid,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
 need(stat.S_ISREG(before.st_mode)and before.st_nlink==1 and before.st_size<=256<<20,"single bounded regular ELF file")
 with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC),"rb")as stream:
  need(state(os.fstat(stream.fileno()))==state(before),"ELF changed before read")
  raw=stream.read((256<<20)+1);need(len(raw)==before.st_size and state(os.fstat(stream.fileno()))==state(before),"ELF changed during read")
 need(state(p.lstat())==state(before),"ELF changed after read")
 return raw

def elf_parts(raw):
 need(isinstance(raw,bytes)and 64<=len(raw)<=256<<20,"bounded complete ELF64 file")
 need(raw[:7]==b"\x7fELF\x02\x01\x01","ELF64 little endian required")
 h=struct.unpack_from("<HHIQQQIHHHHHH",raw,16)
 need(h[0]in(1,2,3)and h[1]==183 and h[2]==1 and h[6]==0 and h[7]==64,"AArch64 header geometry")
 need(h[10]==64 and 0<h[11]<0xff00 and 0<h[12]<h[11],"ordinary complete section numbering")
 def extent(offset,size,label):
  need(type(offset)is int and type(size)is int and 0<=offset<=len(raw)and 0<=size<=len(raw)-offset,label)
  return raw[offset:offset+size]
 extent(h[5],64*h[11],"complete section table")
 need(h[5]>=64 and h[5]%8==0,"section table alignment")
 sections=[struct.unpack_from("<IIQQQQIIQQ",raw,h[5]+i*64)for i in range(h[11])]
 need(sections[0]==(0,)*10,"complete NULL section")
 for s in sections:
  need(s[8]==0 or s[8]&(s[8]-1)==0,"power-of-two section alignment")
  if s[1]!=8:extent(s[4],s[5],"complete section extent")
  if s[9]:need(s[5]%s[9]==0,"complete section entries")
 def section(i):
  need(type(i)is int and 0<=i<len(sections),"valid section index")
  s=sections[i];need(s[1]!=8,"file-backed section required")
  return extent(s[4],s[5],"complete section extent")
 need(sections[h[12]][1]==3,"section-name string table association")
 names=section(h[12])
 def string(table,offset,label):
  need(0<=offset<len(table),"bounded "+label+" offset")
  end=table.find(b"\0",offset);need(end>=offset,"complete "+label)
  try:return table[offset:end].decode("utf-8")
  except UnicodeError as error:raise ValueError("invalid "+label)from error
 section_names=[string(names,s[0],"section name")for s in sections]
 tables={};symbols=[]
 for j,s in enumerate(sections):
  if s[1]not in(2,11):continue
  need(s[9]==24 and 0<s[6]<len(sections)and sections[s[6]][1]==3,"symbol/string table association")
  strings=section(s[6]);need(strings[:1]==b"\0"and strings[-1:]==b"\0","complete symbol string table")
  rows=[]
  for n,info,other,idx,value,size in struct.iter_unpack("<IBBHQQ",section(j)):
   need(idx<len(sections)or idx in(0xfff1,0xfff2),"ordinary symbol section index")
   x={"name":string(strings,n,"symbol name"),"bind":info>>4,"type":info&15,"other":other,"index":idx,"value":value,"size":size};rows.append(x)
  need(rows and rows[0]=={"name":"","bind":0,"type":0,"other":0,"index":0,"value":0,"size":0},"complete NULL symbol")
  need(0<s[7]<=len(rows)and all(x["bind"]==0 for x in rows[:s[7]])and all(x["bind"]!=0 for x in rows[s[7]:]),"exact local/global symbol partition")
  if s[1]==2:symbols.extend(rows)
  tables[j]=rows
 rel=[]
 for j,s in enumerate(sections):
  if s[1]==9:raise ValueError("explicit-addend relocation table required")
  if s[1]!=4:continue
  need(s[9]==24 and s[6]in tables and s[7]<len(sections),"RELA table associations")
  for offset,info,addend in struct.iter_unpack("<QQq",section(j)):
   ordinal=info>>32;need(ordinal<len(tables[s[6]]),"bounded relocation symbol ordinal")
   rel.append({"target_section":s[7],"offset":offset,"type":info&0xffffffff,"symbol":tables[s[6]][ordinal],"addend":addend})
 loads=[];programs=[]
 if h[9]:
  need(h[8]==56 and h[4]>=64 and h[4]%8==0,"program header geometry")
  extent(h[4],56*h[9],"complete program table")
  for i in range(h[9]):
   typ,flags,off,va,pa,fs,ms,al=struct.unpack_from("<IIQQQQQQ",raw,h[4]+i*56)
   need(flags&~7==0 and fs<=ms and va+ms<=1<<64,"complete segment extent and flags")
   extent(off,fs,"file-backed segment extent")
   need(al in(0,1)or al&(al-1)==0,"segment alignment")
   if typ==1:
    need(al in(0,1)or off%al==va%al,"PT_LOAD address alignment")
    loads.append({"offset":off,"address":va,"file_bytes":fs,"memory_bytes":ms,"flags":flags})
   programs.append((typ,flags,off,va,pa,fs,ms,al))
 else:need(h[4]==0 and h[8]==0,"absent program table fields")
 return {"header":h,"sections":sections,"names":section_names,"symbols":symbols,"relocations":rel,
         "loads":loads,"programs":programs,"section":section}

def unique_symbol(ep,name):
 found=[s for s in ep["symbols"] if s["name"]==name and s["index"]>0];need(len(found)==1,"unique symbol required: "+name);return found[0]

def virtual(raw,ep,address,size,rx=False):
 found=[s for s in ep["loads"] if s["address"]<=address and address+size<=s["address"]+s["file_bytes"]]
 need(len(found)==1,"complete PT_LOAD mapping");s=found[0]
 if rx:need(s["flags"]&5==5 and not s["flags"]&2,"complete native code is not RX")
 off=s["offset"]+address-s["address"];return raw[off:off+size]

def executable_policy(path):
 raw=regular(path);e=elf_parts(raw);need(e["header"][0] in (2,3),"native executable type")
 need(e["loads"] and all(not (x["flags"]&1 and x["flags"]&2) for x in e["loads"]),"no writable executable LOAD")
 h=e["header"];stack=[]
 for i in range(h[9]):
  row=struct.unpack_from("<IIQQQQQQ",raw,h[4]+i*h[8])
  if row[0]==0x6474e551:stack.append(row[1])
 need(len(stack)==1 and not stack[0]&1,"nonexecuting GNU stack")
 return {"executable":ident(raw),"load_segments":e["loads"],"gnu_stack_flags":stack[0],"writable_executable_loads":0}


IMPORTS=("abort","memset")
ORIGINAL_PUBLIC=["f0","fp64_add","fp64_div","fp64_exponent","fp64_from_u64","fp64_jam","fp64_mantissa","fp64_mul","fp64_pack","fp64_product_high","fp64_product_low","fp64_ratio","fp64_valid","sch_max","sch_min","sch_sat_mul"]
CORE_NAMES=frozenset("__hia_aarch64_fn_"+str(i)for i in range(57))

def object_view(raw,*,adapted=False,public_name=None):
 need(len(raw)>=64,"complete ELF header")
 e=elf_parts(raw);h=e["header"]
 need(raw[:16]==b"\x7fELF\x02\x01\x01"+bytes(9)and h[0:3]==(1,183,1),"exact relocatable AArch64 ELF")
 need(h[3]==h[4]==h[6]==h[8]==h[9]==0 and h[7]==64,"original relocatable header fields")
 need(h[11]==len(e["sections"])and 0<h[12]<h[11]and h[5]+64*h[11]<=len(raw),"complete section table")
 need(e["sections"][0]==(0,)*10,"NULL section")
 need(len(e["names"])==len(set(e["names"]))and set(e["names"])=={"",".text",".rela.text",".symtab",".strtab",".shstrtab",".note.GNU-stack"},"exact original section roster")
 ix=e["names"].index(".text");text=e["section"](ix)
 indices={name:e["names"].index(name)for name in e["names"]}
 for name in(".text",".rela.text",".symtab",".strtab",".shstrtab",".note.GNU-stack"):
  s=e["sections"][indices[name]]
  need(s[3]==0 and s[4]%max(1,s[8])==0,"relocatable section address/alignment")
  if name==".text":need(s[1:3]==(1,6)and s[6:10]==(0,0,16,0),"exact text section")
  elif name==".rela.text":need(s[1]==4 and s[2]in(0,64)and s[6:10]==(indices[".symtab"],ix,8,24),"exact text relocation association")
  elif name==".symtab":need(s[1:3]==(2,0)and s[6]==indices[".strtab"]and s[8:10]==(8,24),"exact original symbol table")
  else:
   typ=1 if name==".note.GNU-stack"else 3
   need(s[1:3]==(typ,0)and s[6:10]==(0,0,1,0),"exact nonexecutable section attributes")
   if name==".note.GNU-stack":need(s[5]==0,"empty GNU stack note")
 need(h[5]+64*h[11]==len(raw),"complete object file ends at its section table")
 regions=[(0,64), (h[5],len(raw))]
 regions.extend((s[4],s[4]+s[5])for s in e["sections"][1:]if s[5])
 at=0
 for start,end in sorted(regions):
  need(at<=start and not any(raw[at:start]),"no overlapping sections or unbound nonzero padding")
  at=end
 need(at==len(raw),"complete object byte coverage")
 need([(i,s[2])for i,s in enumerate(e["sections"])if s[2]&2]==[(ix,6)],"sole complete RX allocation")
 funcs=[s for s in e["symbols"]if s["type"]==2 and s["index"]>0]
 need(len({s["name"]for s in funcs})==len(funcs)==73,"all 57 Core bodies and 16 scalar wrappers")
 expected_names=set(ORIGINAL_PUBLIC)|CORE_NAMES
 if adapted:
  need(type(public_name)is str and public_name=="trnm_executor_schedule_aarch64_hia_v1","exact public scheduler symbol")
  expected_names.remove("f0");expected_names.add(public_name)
 need({s["name"]for s in funcs}==expected_names,"complete original scheduler function roster")
 cursor=0
 for s in sorted(funcs,key=lambda s:s["value"]):
  need(s["index"]==ix and s["size"]>0 and s["value"]==cursor and s["size"]%4==0,"complete contiguous function partition")
  if s["name"].startswith("__hia_aarch64_fn_"):
   need(s["bind"]==0 and s["other"]==2,"compiler-private Core binding/visibility")
  else:
   expected_bind=0 if adapted and s["name"]!=public_name else 1
   need(s["bind"]==expected_bind and s["other"]==0,"exact scalar wrapper binding/visibility")
  cursor+=s["size"]
 need(cursor==len(text),"full function text coverage")
 imports=sorted(s["name"]for s in e["symbols"]if s["name"]and s["index"]==0)
 need(tuple(imports)==IMPORTS,"exact original runtime import roster")
 nonfunctions=[s for s in e["symbols"]if s["type"]!=2]
 expected_nonfunctions=[
  {"name":"","bind":0,"type":0,"other":0,"index":0,"value":0,"size":0},
  {"name":"","bind":0,"type":3,"other":0,"index":ix,"value":0,"size":0},
  {"name":"$x","bind":0,"type":0,"other":0,"index":ix,"value":0,"size":0},
  *({"name":name,"bind":1,"type":0,"other":0,"index":0,"value":0,"size":0}for name in IMPORTS)]
 key=lambda row:repr(sorted(row.items()))
 need(sorted(nonfunctions,key=key)==sorted(expected_nonfunctions,key=key),"complete section/mapping/import symbol roster")
 public=sorted(s["name"]for s in e["symbols"]if s["bind"]==1 and s["index"]>0)
 if adapted:need(public==[public_name],"single qualified Schedule export")
 rel=[];seen=set()
 for row in e["relocations"]:
  p=row["offset"];s=row["symbol"]
  need(row["target_section"]==ix and row["type"]==283 and row["addend"]==0 and p%4==0 and p+4<=len(text)and p not in seen,"unique exact CALL26 relocation")
  need(struct.unpack_from("<I",text,p)[0]==0x94000000,"original CALL26 placeholder")
  need(s["index"]==ix or(s["index"]==0 and s["name"]in IMPORTS and s["bind"]==1 and s["type"]==0),"exact relocation symbol association")
  seen.add(p);rel.append({"offset":p,"type":283,"addend":0,"symbol":dict(s)})
 need(len(rel)==516,"complete original scheduler CALL26 roster")
 return e,text,funcs,sorted(rel,key=lambda r:r["offset"])

def single_export_adaptation(before,after,public_name):
 old,ot,ofs,ors=object_view(before);new,nt,nfs,nrs=object_view(after,adapted=True,public_name=public_name)
 need(ot==nt,"all emitted instructions must be unchanged")
 def sym(s):
  r=dict(s)
  if r["name"]=="f0":r["name"]=public_name
  elif r["index"]>0 and r["bind"]==1:r["bind"]=0
  if r["index"]>0:r["index"]=old["names"][s["index"]]
  return r
 def actual(s):
  r=dict(s)
  if r["index"]>0:r["index"]=new["names"][r["index"]]
  return r
 order=lambda r:repr(sorted(r.items()))
 need(sorted(map(sym,old["symbols"]),key=order)==sorted(map(actual,new["symbols"]),key=order),"complete symbol semantics changed beyond exact rename/localization")
 need(len(ors)==len(nrs),"complete relocation count")
 for a,b in zip(ors,nrs):
  need({k:v for k,v in a.items()if k!="symbol"}=={k:v for k,v in b.items()if k!="symbol"}and sym(a["symbol"])==actual(b["symbol"]),"relocation target or payload changed")
 for name in old["names"]:
  a=old["sections"][old["names"].index(name)];b=new["sections"][new["names"].index(name)]
  need(a[1:4]==b[1:4]or(name==".rela.text"and a[1]==b[1]==4 and a[2]in(0,64)and b[2]==64 and a[3]==b[3]),"section semantic attributes changed")
  need(a[8:]==b[8:],"section alignment or entry size")
  if name not in(".symtab",".strtab",".shstrtab",".rela.text"):
   need(old["section"](old["names"].index(name))==new["section"](new["names"].index(name)),"unrelated section changed")
 return {"before":ident(before),"after":ident(after),"text":ident(ot),"sole_public":public_name,
         "localized_scalar_wrappers":len([s for s in ofs if s["bind"]==1 and s["name"]!="f0"]),
         "all_instructions_preserved":True,"all_symbol_semantics_and_relocations_bound":True,
         "relocations":len(ors),"functions":len(ofs),"imports":list(IMPORTS)}

def runtime_plt_target(raw,ep,address,name):
 need(".plt"in ep["names"],"actual PLT section")
 s=ep["sections"][ep["names"].index(".plt")]
 need(s[1]==1 and s[2]&6==6 and not s[2]&1 and s[3]<=address and address+16<=s[3]+s[5],"complete RX PLT entry")
 code=virtual(raw,ep,address,16,True)
 adrp,ldr,add,br=struct.unpack("<4I",code)
 need(adrp&0x9f00001f==0x90000010 and ldr&0xffc003ff==0xf9400211
      and add&0xffc003ff==0x91000210 and br==0xd61f0220,"exact original AArch64 PLT instruction form")
 imm=((adrp>>5)&0x7ffff)<<2|((adrp>>29)&3)
 if imm&(1<<20):imm-=1<<21
 page=(address&~4095)+(imm<<12)
 got=page+((ldr>>10)&0xfff)*8
 need(page+((add>>10)&0xfff)==got,"same exact PLT GOT slot")
 matches=[r for r in ep["relocations"]if r["offset"]==got]
 need(len(matches)==1 and matches[0]["type"]==1026 and matches[0]["addend"]==0
      and matches[0]["symbol"]["name"]==name and matches[0]["symbol"]["index"]==0
      and matches[0]["symbol"]["bind"]in(1,2),"unique actual runtime JUMP_SLOT relocation")
 segments=[x for x in ep["loads"]if x["address"]<=got and got+8<=x["address"]+x["file_bytes"]]
 need(len(segments)==1 and segments[0]["flags"]&6==6 and not segments[0]["flags"]&1,"file-backed nonexecuting runtime GOT")
 return {"entry":ident(code),"got_address":got,"relocation":matches[0]}

def bind_schedule(object_raw,executable,public_name,command=None,label="schedule"):
 raw=regular(executable);ob,code,funcs,rels=object_view(object_raw,adapted=True,public_name=public_name);ep=elf_parts(raw)
 need(ep["header"][0]==3,"PIE required")
 of=unique_symbol(ob,public_name);ef=unique_symbol(ep,public_name)
 need(ef["bind"]==1 and ef["type"]==2 and ef["other"]==0 and ef["size"]==of["size"],"actual public function identity")
 base=ef["value"]-of["value"];linked=virtual(raw,ep,base,len(code),True)
 matched=[]
 for s in funcs:
  found=[v for v in ep["symbols"]if v["name"]==s["name"]and v["type"]==2 and v["index"]>0 and v["value"]==base+s["value"]]
  need(len(found)==1,"complete object-relative function identity: "+s["name"]);v=found[0]
  need((v["bind"],v["other"],v["size"])==(s["bind"],s["other"],s["size"]),"exact linked binding/visibility/size")
  need(ep["sections"][v["index"]][2]&6==6 and not ep["sections"][v["index"]][2]&1,"executable nonwritable function section")
  matched.append({"name":s["name"],"address":v["value"],"bytes":v["size"],"bind":v["bind"],"visibility":v["other"]})
 plt=None;targets={}
 for name in IMPORTS:
  defined=[s for s in ep["symbols"]if s["name"]==name and s["index"]>0 and s["type"]==2]
  if defined:
   need(len(defined)==1,"unique defined runtime import");address=defined[0]["value"];route="defined"
  else:
   if plt is None:
    argv=["objdump","-d","-j",".plt",str(executable)]
    if command is None:
     p=subprocess.run(argv,capture_output=True,timeout=60);need(p.returncode==0 and not p.stderr,"PLT observer");plt=p.stdout
    else:plt=command(label+"-runtime-plt",argv,timeout=60)
   hits=re.findall(rb"(?m)^([0-9a-f]+) <"+name.encode()+rb"@plt>:$",plt)
   need(len(hits)==1,"unique exact runtime PLT target: "+name);address=int(hits[0],16);route=name+"@plt"
  virtual(raw,ep,address,4,True);targets[name]={"address":address,"route":route}
  if route!="defined":targets[name]["plt_binding"]=runtime_plt_target(raw,ep,address,name)
  else:
   need(defined[0]["bind"]in(1,2)and defined[0]["other"]in(0,2)and defined[0]["size"]>0,"exact defined runtime function")
   virtual(raw,ep,address,defined[0]["size"],True)
 expected=bytearray(code);calls=[]
 for r in rels:
  p=r["offset"];s=r["symbol"];target=base+s["value"]if s["index"]else targets[s["name"]]["address"]
  delta=target-(base+p);need(delta%4==0 and -(1<<27)<=delta<(1<<27),"CALL26 target range")
  word=0x94000000|((delta>>2)&0x3ffffff);struct.pack_into("<I",expected,p,word)
  need(struct.unpack_from("<I",linked,p)[0]==word,"exact runtime/internal CALL26 target")
  calls.append({"offset":p,"symbol":s["name"],"target":target,"instruction":word})
 need(bytes(expected)==linked,"every loaded Schedule instruction after relocation")
 policy=executable_policy(executable)
 headers=[struct.unpack_from("<IIQQQQQQ",raw,ep["header"][4]+i*56)for i in range(ep["header"][9])]
 need(any(row[0]==0x6474e552 and row[5]>0 for row in headers),"GNU RELRO required")
 dynamic=[s for s in ep["sections"]if s[1]==6]
 need(len(dynamic)==1,"one complete dynamic table")
 row=dynamic[0];tags=list(struct.iter_unpack("<qQ",raw[row[4]:row[4]+row[5]]))
 need(any(t==24 or(t==30 and v&8)or(t==0x6ffffffb and v&1)for t,v in tags),"BIND_NOW required")
 need(regular(executable)==raw,"loaded image byte interval")
 return {**ident(raw),"object":ident(object_raw),"complete_native_text":ident(linked),"functions":matched,
         "runtime_targets":targets,"calls":calls,"full_text_after_relocation":True,"policy":policy,
         "pie":True,"relro":True,"bind_now":True}
