"""Bind the four actual AArch64 CAS inputs to complete ordinary ELF images."""
import hashlib, json, struct

PLATFORM = frozenset(("__errno_location","__libc_start_main","abort","close","dlsym","open","poll","read","syscall","memset"))
OWNER_IMPORTS = frozenset(("__libc_start_main","trnm_worker_journal_atomic_write_v1","wjr_digest","wjr_encode","wjw_file_image"))
WRITER_IMPORTS = PLATFORM - {"memset"}

WRITER_SECTION_CALLS = {
    0x58: (".wjs_rx",5292,"wjw_file_init"),
    0x80: (".wjs_rx",4892,"wjw_file_stdin"),
    0x19c: (".wjs_rx",5072,"wjw_file_stdout"),
    0x290: (".wjs_rx",4892,"wjw_file_stdin"),
    0x584: (".wjf_rx",2768,"wjw_file_close"),
    0x5e8: (".wjf_rx",2768,"wjw_file_close"),
    0x728: (".wjf_rx",2300,"wjw_file_metadata"),
    0x744: (".wjf_rx",2300,"wjw_file_metadata"),
}

def need(value,message):
    if not value: raise ValueError(message)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def elf(raw):
    need(len(raw)>=64,"complete ELF header")
    h=struct.unpack_from("<16sHHIQQQIHHHHHH",raw)
    need(h[0]==b"\x7fELF\x02\x01\x01"+bytes(9) and h[2]==183 and h[3]==1 and h[8]==64,"exact ELF64 little AArch64 header")
    need(h[11]==64 and 0<h[12] and 0<=h[13]<h[12] and h[6]+h[12]*64<=len(raw),"complete section table")
    rows=[struct.unpack_from("<IIQQQQIIQQ",raw,h[6]+64*i) for i in range(h[12])]
    names=rows[h[13]]
    need(names[1]==3 and names[4]+names[5]<=len(raw),"section names file range")
    tab=raw[names[4]:names[4]+names[5]]
    def string(data,at):
        need(0<=at<len(data),"string offset")
        end=data.find(b"\0",at);need(end>=at,"terminated string")
        return data[at:end].decode("ascii")
    sections={}
    for ix,s in enumerate(rows):
        name=string(tab,s[0]);need(name not in sections,"unique section name")
        need(s[1]==8 or s[4]+s[5]<=len(raw),"complete section file range")
        sections[name]={"index":ix,"row":s,"data":bytes(s[5]) if s[1]==8 else raw[s[4]:s[4]+s[5]]}
    def symbols(name):
        s=sections[name]["row"]
        need(s[1] in (2,11) and s[9]==24 and s[5]%24==0 and s[6]<len(rows),"complete symbol table")
        t=rows[s[6]];need(t[1]==3 and t[4]+t[5]<=len(raw),"symbol strings")
        names=raw[t[4]:t[4]+t[5]];result=[]
        for at in range(s[4],s[4]+s[5],24):
            n,info,other,section,value,size=struct.unpack_from("<IBBHQQ",raw,at)
            result.append({"name":string(names,n),"info":info,"other":other,"section":section,"value":value,"bytes":size})
        return result
    return h,sections,symbols

def one(rows,name):
    values=[x for x in rows if x["name"]==name and x["section"]]
    need(len(values)==1,"one defined symbol: "+name)
    return values[0]

def relocations(sections,symbols):
    result=[]
    for name,s in sections.items():
        r=s["row"]
        need(r[1]!=9,"RELA-only input")
        if r[1]!=4: continue
        need(r[9]==24 and len(s["data"])%24==0,"complete RELA rows")
        linked=[k for k,v in sections.items() if v["index"]==r[6]]
        targets=[k for k,v in sections.items() if v["index"]==r[7]]
        need(len(linked)==len(targets)==1 and linked[0]==".symtab","static RELA linkage")
        for off,info,addend in struct.iter_unpack("<QQq",s["data"]):
            need(info>>32<len(symbols),"relocation symbol index")
            result.append({"section":targets[0],"offset":off,"type":info&0xffffffff,"addend":addend,"symbol":symbols[info>>32]})
    return result

def inventory(raw):
    h,s,sy=elf(raw);need(h[1]==1 and h[10]==0 and all(x["row"][1]!=11 for x in s.values()),"static relocatable without DYNSYM")
    rows=sy(".symtab")
    return {"defined":sorted(x["name"] for x in rows if x["name"] and x["section"] and x["info"]>>4==1),
            "undefined":sorted(x["name"] for x in rows if x["name"] and not x["section"])}

def rename_proof(before,after,old,new):
    bh,bs,by=elf(before);ah,ss,ay=elf(after)
    need(bh[:6]==ah[:6] and bh[7:13]==ah[7:13] and set(bs)==set(ss),"rename complete ELF header and section roster")
    tables=(".symtab",".strtab",".shstrtab")
    need(all(name in bs for name in tables),"all original ELF tables")
    need(list(ss)==[name for name in bs if name not in tables]+list(tables),"only GNU objcopy table-tail section permutation")
    need(bh[13]==bs[".shstrtab"]["index"] and ah[13]==ss[".shstrtab"]["index"],"exact section-name table indices")
    need(inventory(before)["defined"].count(old)==1 and new not in inventory(before)["defined"],"one original rename entry")
    def section_name(sections,index):
        names=[name for name,row in sections.items() if row["index"]==index]
        need(len(names)==1,"one mapped section index")
        return names[0]
    def linked_section(sections,index):
        return None if index==0 else section_name(sections,index)
    def symbol_view(symbol,sections,rename):
        row=dict(symbol)
        if rename and row["name"]==old:row["name"]=new
        index=row["section"]
        if 0<index<0xff00:
            row["section"]={"section":section_name(sections,index)}
        else:
            need(index in (0,0xfff1,0xfff2),"only original ordinary or reserved symbol section")
            row["section"]={"reserved":index}
        return row
    changes=[]
    for name,x in bs.items():
        a=x["row"];b=ss[name]["row"]
        need(a[1]==b[1] and a[3]==b[3] and a[8:]==b[8:],"rename section semantic metadata")
        need(linked_section(bs,a[6])==linked_section(ss,b[6]),"rename complete section linkage")
        need((section_name(bs,a[7])==section_name(ss,b[7])) if a[1]==4 else a[7]==b[7],"rename complete section info")
        if x["index"]!=ss[name]["index"]:
            changes.append({"section":name,"field":"section_index","before":x["index"],"after":ss[name]["index"]})
        if a[2]!=b[2]:
            need(name.startswith(".rela") and a[1]==4 and (a[2],b[2])==(0,64),"only GNU objcopy RELA info-link flags projection")
            changes.append({"section":name,"field":"sh_flags","before":0,"after":64})
        if name not in tables and a[1]!=4:
            need(a[5]==b[5] and x["data"]==ss[name]["data"],"entire renamed non-table bytes: "+name)
        elif a[1] in (2,4):need(a[5]==b[5],"all rename symbol and relocation rows retained")
    def key(x):return json.dumps(x,sort_keys=True,separators=(",",":"))
    expected_symbols=[symbol_view(x,bs,True) for x in by(".symtab")]
    actual_symbols=[symbol_view(x,ss,False) for x in ay(".symtab")]
    need(sorted(map(key,expected_symbols))==sorted(map(key,actual_symbols)),"complete renamed symbol table")
    br=relocations(bs,by(".symtab"));ar=relocations(ss,ay(".symtab"))
    want=[{**r,"symbol":symbol_view(r["symbol"],bs,True)} for r in br]
    actual=[{**r,"symbol":symbol_view(r["symbol"],ss,False)} for r in ar]
    need(sorted(map(key,want))==sorted(map(key,actual)),"every relocation target/addend preserved across rename")
    expected=inventory(before);expected["defined"]=sorted(new if n==old else n for n in expected["defined"])
    need(inventory(after)==expected,"complete rename inventory")
    return {"original":identity(before),"renamed":identity(after),"old":old,"new":new,
            "complete_symbol_and_relocation_equivalence":True,"all_instruction_and_image_bytes_equal":True,
            "symbol_count":len(actual_symbols),"relocation_count":len(ar),
            "section_index_map":{name:{"before":row["index"],"after":ss[name]["index"]} for name,row in bs.items()},
            "explicit_metadata_projection":changes}

def business_receipt(raw,receipt,core,bounded,bounded_receipt):
    need(identity(raw)=={"bytes":receipt["artifact_bytes"],"sha256":receipt["artifact_sha256"]},"complete actual-slice object")
    need(identity(bounded)=={"bytes":bounded_receipt["artifact_bytes"],"sha256":bounded_receipt["artifact_sha256"]},"complete bounded reference")
    need(receipt["profile"]=="trnm.worker-decisions.aarch64-rust-slice-extent.v1" and
         bounded_receipt["foreign_buffer_exports"]==[["f0",1048576]],"explicit actual/bounded entry domains")
    need(receipt["core_sha256"]==bounded_receipt["core_sha256"] and
         receipt["input_sha256"]==bounded_receipt["input_sha256"],"same original Core identity")
    need(receipt["bounded_reference"]["object"]==identity(bounded),"full retained bounded object")
    canonical=(json.dumps(bounded_receipt,sort_keys=True,indent=2)+"\n").encode()
    need(receipt["bounded_reference"]["receipt"]==identity(canonical),"complete bounded receipt identity")
    actual=inventory(raw);reference=inventory(bounded)
    need(actual==reference==receipt["chain_migration"]["object_symbols"]==bounded_receipt["chain_migration"]["object_symbols"],"complete unchanged business import/export inventory")
    need(set(actual["undefined"])<=PLATFORM and set(actual["undefined"]) in ({"abort"},{"abort","memset"}),"fixed original business runtime imports")
    rh,rs,ry=elf(raw);bh,bs,by=elf(bounded)
    need([(n,s["row"][2]) for n,s in rs.items() if s["row"][2]&2]==[(".text",6)],"only actual business RX allocation")
    need([(n,s["row"][2]) for n,s in bs.items() if s["row"][2]&2]==[(".text",6)],"only bounded business RX allocation")
    def functions(sections,symbols):
        rows=[s for s in symbols if s["section"] and s["info"]&15==2];cursor=0
        need(len({s["name"] for s in rows})==len(rows),"unique complete input functions")
        for s in sorted(rows,key=lambda z:z["value"]):
            need(s["section"]==sections[".text"]["index"] and s["value"]==cursor and s["bytes"]>0 and s["bytes"]%4==0,"whole function partition")
            need(s["info"] in (2,18) and s["other"]==(2 if s["info"]==2 else 0),"original hidden/private function attributes")
            cursor+=s["bytes"]
        need(cursor==len(sections[".text"]["data"]),"every input instruction belongs to one function")
        return {s["name"]:s for s in rows}
    rf=functions(rs,ry(".symtab"));bf=functions(bs,by(".symtab"))
    private={"__hia_aarch64_fn_"+str(i) for i in range(len(core["functions"]))}
    need(private<=set(rf) and {x["name"] for x in core["functions"]}==set(receipt["function_frames"]),"entire Core/function roster")
    need(set(rf)==set(bf) and set(rf)==private|set(actual["defined"]),"exact complete Core/scalar wrappers")
    rr=relocations(rs,ry(".symtab"));br=relocations(bs,by(".symtab"))
    for r in rr+br:need(r["section"]==".text" and r["type"]==283 and r["addend"]==0,"retained business CALL26-only")
    def calls(rows,s):
        return [{"offset":r["offset"]-s["value"],"symbol":{k:v for k,v in r["symbol"].items() if k not in ("value","bytes","section")},
                 "defined":bool(r["symbol"]["section"]),"type":r["type"],"addend":r["addend"]}
                for r in rows if s["value"]<=r["offset"]<s["value"]+s["bytes"]]
    need(rf["f0"]["value"]==bf["f0"]["value"],"sole original entry coordinate")
    prefix=rf["f0"]["value"];need(rs[".text"]["data"][:prefix]==bs[".text"]["data"][:prefix],"all original Core bytes")
    for name,s in bf.items():
        t=rf[name]
        need({k:v for k,v in s.items() if k not in ("value","bytes")}=={k:v for k,v in t.items() if k not in ("value","bytes")},"function attributes retained")
        if name=="f0":continue
        need(s["bytes"]==t["bytes"] and bs[".text"]["data"][s["value"]:s["value"]+s["bytes"]]==rs[".text"]["data"][t["value"]:t["value"]+t["bytes"]],"entire non-entry body retained")
        need(calls(br,s)==calls(rr,t),"entire non-entry relocation semantics retained")
    preservation=receipt["entry_preservation"]
    need(preservation["reference"]==identity(bounded) and preservation["current"]==identity(raw)
         and preservation["core_prefix"]==identity(rs[".text"]["data"][:prefix])
         and preservation["full_text_partition_checked"]
         and preservation["all_nonentry_instructions_and_relocation_targets_unchanged"],"complete original preservation receipt")
    need(len(preservation["unchanged_functions"])==len(rf)-1,"every original non-entry proof retained")
    return {"inventory":actual,"complete_functions":len(rf),"core_functions":len(private),
            "full_objects_receipts_and_core_file_bound":True,"all_nonentry_bodies_and_calls_equal":True}

def inspect(raw,kind,objects,images):
    h,sections,sy=elf(raw)
    need(h[1]==(3 if kind=="shared" else 2) and h[9]==56 and h[5]+h[10]*56<=len(raw),"actual shared/ordinary ELF and complete program table")
    ph=[struct.unpack_from("<IIQQQQQQ",raw,h[5]+56*i) for i in range(h[10])]
    loads=[r for r in ph if r[0]==1]
    need(loads and all(p[1] in (4,5,6) and p[2]+p[5]<=len(raw) and p[5]<=p[6] for p in loads),"complete non-WX file mappings")
    need([p[1] for p in ph if p[0]==0x6474e551]==[6],"sole RW stack")
    relro=[p for p in ph if p[0]==0x6474e552]
    need(len(relro)==1 and relro[0][1]==4,"sole GNU RELRO")
    need([raw[p[2]:p[2]+p[5]] for p in ph if p[0]==3]==([] if kind=="shared" else [b"/lib/ld-linux-aarch64.so.1\0"]),"explicit loader boundary")
    def mapped(address,size,permissions):
        need(0<=address<1<<64 and size>0 and address+size<=1<<64,"valid virtual interval")
        matches=[p for p in loads if p[3]<address+size and address<p[3]+p[6]]
        need(len(matches)==1,"unique complete LOAD mapping")
        p=matches[0];need(p[1]==permissions and p[3]<=address and address+size<=p[3]+p[5],"exact permissions and fully file-backed mapping")
        offset=p[2]+address-p[3];need(offset+size<=p[2]+p[5] and offset+size<=len(raw),"complete mapped file extent")
        return raw[offset:offset+size],offset
    for name,s in sections.items():
        row=s["row"]
        if row[2]&2 and row[2]&4 and row[5]:
            body,offset=mapped(row[3],row[5],5);need(body==s["data"] and offset==row[4],"entire RX section file mapping: "+name)
    allsym=sy(".symtab");dyn=sy(".dynsym")
    all_defined=set();all_imports=set()
    parsed=[]
    for item in objects:
        oh,os_,osy=elf(item["bytes"]);need(oh[1]==1 and oh[10]==0,"original static object")
        rows=osy(".symtab");inv=inventory(item["bytes"]);all_defined.update(inv["defined"]);all_imports.update(inv["undefined"])
        parsed.append((item,os_,rows))
    imports=all_imports-all_defined
    need(imports==PLATFORM,"fixed complete ten actual platform imports")
    need({s["name"] for s in dyn if s["name"] and not s["section"]}==imports,"exact dynamic import closure")
    need({s["name"] for s in dyn if s["name"] and s["section"] and s["info"]>>4 in (1,2)}==({"trnm_worker_journal_replace_v1"} if kind=="shared" else set()),"sole public dynamic owner export")
    own=all_defined|{"wjr_encode","wjr_digest"}
    need(not any(s["name"] in own-{"trnm_worker_journal_replace_v1"} for s in dyn),"no private owned dynamic export or reference")
    if kind=="normal":need(h[4]==one(allsym,"wjr_normal_start")["value"],"actual ordinary CAS entry")
    entries=list(struct.iter_unpack("<QQ",sections[".dynamic"]["data"]));strings=sections[".dynstr"]["data"]
    def ds(at):
        need(0<=at<len(strings),"dynamic name offset");end=strings.find(b"\0",at);need(end>=at,"dynamic name end");return strings[at:end].decode("ascii")
    need([ds(v) for t,v in entries if t==1]==["libc.so.6"] and not any(t in (15,22,29) for t,v in entries),"only declared libc/no search path or text relocations")
    need(any(t==30 and v&8 for t,v in entries) and any(t==0x6ffffffb and v&1 for t,v in entries),"actual eager binding")
    need(not any(t in (12,13,25,26) and v for t,v in entries),"no dynamic initialization hooks")
    reloc=[]
    for name,s in sections.items():
        row=s["row"];need(row[1]!=9,"dynamic RELA only")
        if row[1]!=4:continue
        need(name==".rela.plt" and row[9]==24 and row[6]==sections[".dynsym"]["index"],"only declared dynamic PLT relocations")
        for address,info,addend in struct.iter_unpack("<QQq",s["data"]):
            need(info>>32<len(dyn) and info&0xffffffff==1026 and addend==0,"original JUMP_SLOT dynamic relocation")
            name=dyn[info>>32]["name"];need(name in imports and not dyn[info>>32]["section"],"declared runtime symbol")
            need(relro[0][3]<=address and address+8<=relro[0][3]+relro[0][6],"complete GOT slot in RELRO")
            mapped(address,8,6);reloc.append((name,address))
    need(len(reloc)==len(imports) and {n for n,a in reloc}==imports and len({a for n,a in reloc})==len(reloc),"unique entire runtime relocation roster")
    plt=sections[".plt"];pa=plt["row"][3]
    need(plt["row"][5]==32+16*len(reloc) and mapped(pa,plt["row"][5],5)[0]==plt["data"],"complete canonical PLT file/RX mapping")
    def target(words,address,header=False):
        off=1 if header else 0
        if header:
            need(words[0]==0xa9bf7bf0 and words[5:]==(0xd503201f,)*3,"canonical complete PLT resolver header")
        need(words[off]&0x9f00001f==0x90000010 and words[off+1]&0xffc003ff==0xf9400211 and
             words[off+2]&0xffc003ff==0x91000210 and words[off+3]==0xd61f0220,"canonical full PLT instructions")
        word=words[off];imm=((word>>29)&3)|(((word>>5)&0x7ffff)<<2)
        if imm&(1<<20):imm-=1<<21
        page=((address+4*off)&~4095)+(imm<<12)
        a=page+(((words[off+1]>>10)&4095)*8);b=page+((words[off+2]>>10)&4095)
        need(a==b,"PLT load/add same actual GOT target");return a
    need(target(struct.unpack("<8I",mapped(pa,32,5)[0]),pa,True)==min(a for n,a in reloc)-8,"PLT resolver header targets exact reserved GOT slot")
    targets={}
    for i,(name,address) in enumerate(reloc):
        at=pa+32+16*i;need(target(struct.unpack("<4I",mapped(at,16,5)[0]),at)==address,"each actual PLT entry targets its own runtime slot")
        targets[name]=at
    geometries=[(".wjl_rx",8192,6),(".wjf_rx",8192,6),(".wjf_rw",4096,3),(".wjs_rx",8192,6),(".wjs_rw",4096,3),(".wjr_read_rx",57344,6),(".wjr_read_rw",4096,3)]
    for name,size,flags in geometries:
        s=sections[name];r=s["row"];need(r[1]==1 and r[2]==flags and r[5]==size and r[3]%4096==0,"exact complete embedded owner geometry")
        b,at=mapped(r[3],size,5 if flags==6 else 6);need(b==s["data"] and at==r[4],"complete embedded owner mapping")
    address={n:sections[n]["row"][3] for n,z,f in geometries}
    need(address[".wjf_rx"]==address[".wjl_rx"]+8192 and address[".wjf_rw"]==address[".wjf_rx"]+8192 and
         address[".wjs_rx"]==address[".wjf_rx"]+12288 and address[".wjs_rw"]==address[".wjs_rx"]+8192 and
         address[".wjr_read_rw"]==address[".wjr_read_rx"]+57344,"exact Lock/File/stdio/Reader relative placement")
    for name,section in (("wjr_lock_image",".wjl_rx"),("wjw_file_image",".wjf_rx"),("wjw_file_state",".wjf_rw"),
                         ("wjr_reader_image",".wjr_read_rx"),("wjr_reader_state",".wjr_read_rw")):
        need(one(allsym,name)["value"]==address[section],"declared image symbol base")
    need(sections[".wjl_rx"]["data"]+sections[".wjf_rx"]["data"]+sections[".wjf_rw"]["data"]==images["lock"],"entire unchanged Lock/File image")
    need(sections[".wjr_read_rx"]["data"]+sections[".wjr_read_rw"]["data"]==images["reader"],"entire unchanged Reader image")
    need(sections[".wjf_rx"]["data"]+sections[".wjf_rw"]["data"]==images["file"],"entire unchanged shared File image")
    need(sections[".wjs_rx"]["data"]+sections[".wjs_rw"]["data"]==images["stdio"],"entire unchanged ordinary stdio image")
    section_bases=dict(address);auxiliary={}
    for name,size,flags,permissions in ((".data",12,3,6),(".rodata",52,2,4)):
        providers=[(item,os_[name]) for item,os_,rows in parsed if name in os_ and os_[name]["row"][5]]
        need(len(providers)==1 and providers[0][0]["label"]=="writer","sole qualified Writer auxiliary section")
        original=providers[0][1];final=sections[name];a=original["row"];b=final["row"]
        need(a[1]==b[1]==1 and a[2]==b[2]==flags and a[5]==b[5]==size and a[8]==b[8],"exact original Writer auxiliary section metadata")
        body,at=mapped(b[3],size,permissions)
        need(body==original["data"]==final["data"] and at==b[4],"whole original Writer auxiliary bytes and file permissions")
        section_bases[name]=b[3];auxiliary[name]={"identity":identity(body),"address":b[3],"file_offset":at,"permissions":permissions}
    for item,os_,rows in parsed:
        need(all(not row["row"][5] or not row["row"][2]&2 or name==".text" or name in address or (item["label"]=="writer" and name in auxiliary) for name,row in os_.items()),"no unbound nonempty allocated input section")
    proofs=[]
    for item,os_,rows in parsed:
        entry=one(rows,item["entry"]);linked=one(allsym,item["entry"]);tx=os_[".text"]
        need(entry["section"]==tx["index"] and entry["info"]&15==2 and linked["info"]&15==2 and linked["bytes"]==entry["bytes"],"same complete owned entry function")
        base=linked["value"]-entry["value"];expect=bytearray(tx["data"]);seen=set();bound=[];section_calls=set()
        for s in rows:
            if s["section"]==tx["index"] and s["info"]&15==2:
                matches=[z for z in allsym if z["name"]==s["name"] and z["section"] and z["value"]==base+s["value"] and z["bytes"]==s["bytes"] and z["info"]&15==2]
                need(len(matches)==1,"complete exact input function in final image")
        def destination(symbol):
            if symbol["section"]==0:
                name=symbol["name"]
                if name in imports:return targets[name]
                need(name in all_defined,"declared cross-object owned target")
                return one(allsym,name)["value"]
            names=[n for n,v in os_.items() if v["index"]==symbol["section"]]
            need(len(names)==1,"declared object target section")
            name=names[0]
            if name==".text":return base+symbol["value"]
            need(name in section_bases and os_[name]["row"][2]&2,"exact whole bound object target section")
            return section_bases[name]+symbol["value"]
        for rel in relocations(os_,rows):
            offset=rel["offset"];typ=rel["type"];sym=rel["symbol"];addend=rel["addend"]
            need(rel["section"]==".text" and typ in (283,275,277) and offset%4==0 and 0<=offset<=len(expect)-4 and offset not in seen,"every original owned text relocation")
            seen.add(offset);word=struct.unpack_from("<I",expect,offset)[0];target_address=destination(sym)+addend;place=base+offset
            need(0<=target_address<1<<64,"relocation target address")
            if typ==283:
                need(word&0xfc000000==0x94000000,"original BL call relocation")
                if addend:
                    need(item["label"]=="writer" and offset in WRITER_SECTION_CALLS,"only fixed qualified Writer section-entry CALL26 addends")
                    section,expected_addend,alias=WRITER_SECTION_CALLS[offset]
                    need(addend==expected_addend and sym["section"]==os_[section]["index"] and sym["info"]==3 and sym["name"]=="" and sym["value"]==0,"exact original Writer section symbol and entry addend")
                    local=one(rows,alias);final=one(allsym,alias)
                    need(local["section"]==os_[section]["index"] and local["value"]==addend and local["bytes"]==0 and final["section"]==sections[section]["index"] and final["value"]==target_address and final["bytes"]==0,"exact original and linked named Writer entry")
                    need(addend%4==0 and 0<=addend<=os_[section]["row"][5]-4 and os_[section]["row"][2]==6,"aligned whole original executable image entry")
                    section_calls.add(offset)
                else:
                    need(item["label"]!="writer" or offset not in WRITER_SECTION_CALLS,"fixed Writer entry addend cannot disappear")
                distance=target_address-place;need(distance%4==0 and -(1<<27)<=distance<(1<<27),"actual CALL26 range")
                word=(word&0xfc000000)|((distance>>2)&0x03ffffff)
                mapped(target_address,4,5)
            elif typ==275:
                need(word&0x9f000000==0x90000000,"original ADRP relocation")
                pages=((target_address&~4095)-(place&~4095))>>12;need(-(1<<20)<=pages<(1<<20),"actual ADRP range")
                immediate=pages&0x1fffff;word=(word&~((3<<29)|(0x7ffff<<5)))|((immediate&3)<<29)|((immediate>>2)<<5)
            else:
                need(word&0xffc00000==0x91000000,"original 64-bit ADD low12 relocation")
                word=(word&~(4095<<10))|((target_address&4095)<<10)
            struct.pack_into("<I",expect,offset,word)
            bound.append({"offset":offset,"type":typ,"symbol":sym["name"],"addend":addend,"target":target_address,"place":place})
        need(section_calls==(set(WRITER_SECTION_CALLS) if item["label"]=="writer" else set()),"all and only eight qualified embedded Writer calls")
        actual,at=mapped(base,len(expect),5);need(bytes(expect)==actual,"complete owned text, including all nonrelocated instructions: "+item["label"])
        proofs.append({"role":item["label"],"object":identity(item["bytes"]),"entry":item["entry"],"text_address":base,
                       "text_file_offset":at,"complete_text":identity(actual),"all_relocations":bound,
                       "all_nonrelocated_text_equal":True,"unique_full_file_backed_RX_mapping":True})
    return {"kind":kind,"elf":identity(raw),"dynamic_imports":sorted(imports),"dynamic_exports":["trnm_worker_journal_replace_v1"] if kind=="shared" else [],
            "complete_four_object_text":proofs,"complete_canonical_plt_header_and_entries":True,
            "whole_reader_lock_file_stdio_bytes":{n:identity(b) for n,b in images.items()},"exact_image_geometry":address,
            "complete_writer_auxiliary_sections":auxiliary,
            "no_writable_executable_load":True,"stack":"RW","gnu_relro":True,"bind_now":True}
