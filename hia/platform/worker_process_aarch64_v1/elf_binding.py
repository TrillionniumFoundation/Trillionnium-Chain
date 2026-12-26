"""Strict adaptation and loaded-code evidence for the existing four HIA leaves.

The ELF parser and single-export adaptation preserve the executed borrowed-pipe
checks. Compiler-private functions are matched by object-relative addresses.
"""
from pathlib import Path
import hashlib, re, stat, struct, subprocess

def need(ok,message):
    if not ok:
        raise ValueError(message)

def ident(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def regular(path):
    p=Path(path);before=p.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,"single regular file required: "+str(p))
    raw=p.read_bytes();after=p.lstat()
    need((before.st_dev,before.st_ino,before.st_mode,before.st_nlink,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_mode,after.st_nlink,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"file changed during read")
    return raw

def elf_parts(raw):
 need(raw[:7]==b"\x7fELF\x02\x01\x01","ELF64 little endian required")
 h=struct.unpack_from("<HHIQQQIHHHHHH",raw,16);need(h[1]==183 and h[10]==64,"AArch64 section geometry")
 sections=[struct.unpack_from("<IIQQQQIIQQ",raw,h[5]+i*h[10]) for i in range(h[11])]
 def section(i):
  s=sections[i];need(s[1]!=8 and s[4]+s[5]<=len(raw),"section extent");return raw[s[4]:s[4]+s[5]]
 names=section(h[12])
 def name(s):
  n=s[0];end=names.find(b"\0",n);need(end>=n,"section name");return names[n:end].decode()
 tables={};symbols=[]
 for j,s in enumerate(sections):
  if s[1] not in (2,11):continue
  strings=section(s[6]);rows=[]
  for n,info,other,idx,value,size in struct.iter_unpack("<IBBHQQ",section(j)):
   end=strings.find(b"\0",n);need(end>=n,"symbol name")
   x={"name":strings[n:end].decode(errors="replace"),"bind":info>>4,"type":info&15,"other":other,"index":idx,"value":value,"size":size};rows.append(x)
   if s[1]==2:symbols.append(x)
  tables[j]=rows
 rel=[]
 for j,s in enumerate(sections):
  if s[1]==4:
   need(s[9]==24,"RELA entry size")
   for offset,info,addend in struct.iter_unpack("<QQq",section(j)):rel.append({"target_section":s[7],"offset":offset,"type":info&0xffffffff,"symbol":tables[s[6]][info>>32],"addend":addend})
 loads=[]
 if h[9]:
  need(h[8]==56,"program header size")
  for i in range(h[9]):
   typ,flags,off,va,pa,fs,ms,al=struct.unpack_from("<IIQQQQQQ",raw,h[4]+i*h[8])
   if typ==1:loads.append({"offset":off,"address":va,"file_bytes":fs,"memory_bytes":ms,"flags":flags})
 return {"header":h,"sections":sections,"names":[name(s) for s in sections],"symbols":symbols,"relocations":rel,"loads":loads,"section":section}

def unique_symbol(ep,name):
 found=[s for s in ep["symbols"] if s["name"]==name and s["index"]>0];need(len(found)==1,"unique symbol required: "+name);return found[0]

def virtual(raw,ep,address,size,rx=False):
 found=[s for s in ep["loads"] if s["address"]<=address and address+size<=s["address"]+s["file_bytes"]]
 need(len(found)==1,"complete PT_LOAD mapping");s=found[0]
 if rx:need(s["flags"]&5==5 and not s["flags"]&2,"complete native code is not RX")
 off=s["offset"]+address-s["address"];return raw[off:off+size]


def public_symbol_adaptation(before_bytes,after_bytes,public_name):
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
 symbol_rows=[];renamed=0
 for table,original in by.items():
  current=ay[table];need(len(original)==len(current),"complete symbol roster changed")
  for index,(a,b) in enumerate(zip(original,current)):
   expected=dict(a)
   if a["name"]=="f0":
    need(a["binding"]==1 and a["type"]==2 and a["section"]==".text","original f0 definition")
    expected["name"]=public_name;renamed+=1
   need(b==expected,"global/local symbol semantics changed")
   symbol_rows.append({"table":table,"index":index,"before":a,"after":b})
 need(renamed==1 and allocation and relocations,"complete single-export adaptation proof")
 return {"before":ident(before_bytes),"after":ident(after_bytes),"renamed_symbol":{"from":"f0","to":public_name},"allocated_sections":allocation,"relocation_payloads":relocations,"standard_metadata_changes":changes,"all_symbols":symbol_rows,"section_names_and_associations_preserved":True,"complete_local_and_global_symbol_semantics_preserved":True,"other_flags_changed":False}


def executable_policy(path):
 raw=regular(path);e=elf_parts(raw);need(e["header"][0] in (2,3),"native executable type")
 need(e["loads"] and all(not (x["flags"]&1 and x["flags"]&2) for x in e["loads"]),"no writable executable LOAD")
 h=e["header"];stack=[]
 for i in range(h[9]):
  row=struct.unpack_from("<IIQQQQQQ",raw,h[4]+i*h[8])
  if row[0]==0x6474e551:stack.append(row[1])
 need(len(stack)==1 and not stack[0]&1,"nonexecuting GNU stack")
 return {"executable":ident(raw),"load_segments":e["loads"],"gnu_stack_flags":stack[0],"writable_executable_loads":0}

def bind_step(object_raw, executable, public_name):
    eraw=regular(executable);ob=elf_parts(object_raw);ep=elf_parts(eraw)
    need(ob["header"][0]==1,"original direct relocatable object")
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
    abort=[s for s in ep["symbols"] if s["name"]=="abort" and s["index"]>0]
    if abort:
        need(len(abort)==1,"ambiguous abort definition");abort_address=abort[0]["value"];route="defined_abort"
    else:
        result=subprocess.run(["/usr/bin/objdump","-d","-j",".plt",str(executable)],check=True,capture_output=True,timeout=60)
        need(not result.stderr,"PLT observer diagnostics")
        matches=re.findall(rb"(?m)^([0-9a-f]+) <abort@plt>:$",result.stdout)
        need(len(matches)==1,"unique abort PLT target");abort_address=int(matches[0],16);route="abort@plt"
    virtual(eraw,ep,abort_address,4,True);expected=bytearray(code);calls=[]
    for rel in ob["relocations"]:
        need(rel["target_section"]==idx and rel["type"]==283 and rel["addend"]==0,"only exact CALL26 relocations")
        pos=rel["offset"];s=rel["symbol"]
        need(pos%4==0 and pos+4<=len(code),"call extent")
        need(struct.unpack_from("<I",code,pos)[0]&0xfc000000==0x94000000,"original call opcode")
        need(s["index"]==idx or (s["index"]==0 and s["name"]=="abort"),"undeclared import")
        target=base+s["value"] if s["index"]==idx else abort_address
        delta=target-(base+pos)
        need(delta%4==0 and -(1<<27)<=delta<(1<<27),"CALL26 displacement")
        word=0x94000000|((delta>>2)&0x03ffffff)
        struct.pack_into("<I",expected,pos,word)
        need(struct.unpack_from("<I",linked,pos)[0]==word,"linked call target differs")
        calls.append({"object_offset":pos,"symbol":s["name"],"linked_target":target,"instruction":word})
    need(bytes(expected)==linked,"full linked direct code differs")
    return {"object":ident(object_raw),"public_entry":public_name,"full_text_bytes":len(code),"full_text_after_relocations":ident(linked),"complete_pt_load_rx":True,"functions":symbols,"relocations":calls,"abort_route":route,"all_other_text_bytes_equal":True}

def bind_transport(object_raw, executable, names):
    ob=elf_parts(object_raw);eraw=regular(executable);ep=elf_parts(eraw)
    need(ob["header"][0]==1 and not ob["relocations"],"relocation-free syscall transport required")
    alloc=[(i,s) for i,s in enumerate(ob["sections"]) if s[2]&2 and s[5]]
    need(len(alloc)==1 and ob["names"][alloc[0][0]]==".text" and alloc[0][1][2]==6,"transport allocation scope")
    ix,_=alloc[0];code=ob["section"](ix)
    need(sorted(s["name"] for s in ob["symbols"] if s["bind"]==1 and s["index"]>0)==sorted(names),"transport export roster")
    first=unique_symbol(ob,names[0]);base=unique_symbol(ep,names[0])["value"]-first["value"]
    need(virtual(eraw,ep,base,len(code),True)==code,"full syscall transport code differs")
    functions=[]
    for name in names:
        a=unique_symbol(ob,name);b=unique_symbol(ep,name)
        need(b["bind"]==1 and a["size"]==b["size"] and b["value"]==base+a["value"],"transport public function differs")
        functions.append({"name":name,"bytes":a["size"],"linked_address":b["value"]})
    return {"object":ident(object_raw),"full_text_bytes":len(code),"complete_pt_load_rx":True,"full_text_equal":True,"functions":functions}
