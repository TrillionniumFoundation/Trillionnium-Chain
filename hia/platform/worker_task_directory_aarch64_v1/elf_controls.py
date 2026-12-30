"""Mutate retained external ELF copies to exercise exact new-layer guards."""
from __future__ import annotations
import struct
from pathlib import Path
from . import contract as c

def _symbol_location(proof,raw,name):
    image=proof.elf_parts(raw);tables=[s for s in image["sections"] if s[1]==2]
    c.need(len(tables)==1 and tables[0][9]==24,"one complete original symbol table")
    table=tables[0];strings=image["section"](table[6]);matches=[]
    for offset in range(table[4],table[4]+table[5],24):
        at,_,_,index,_,_=struct.unpack_from("<IBBHQQ",raw,offset)
        end=strings.find(b"\0",at);c.need(end>=at,"complete symbol spelling")
        if strings[at:end].decode()==name and index>0:matches.append(offset)
    c.need(len(matches)==1,"one exact symbol mutation target")
    return image,table,matches[0]

def run(proof,object_raw,executable,output):
    output=Path(output);output.mkdir(mode=0o700)
    actual,held=c.read(executable);ob,table,so=_symbol_location(proof,object_raw,c.STEP)
    ep,etable,es=_symbol_location(proof,actual,c.STEP)
    private={c.STEP,c.BORROWED}
    positive=c.bind_object(proof,object_raw,executable,c.STEP,{c.BORROWED},private)
    cases=[]
    def reject(name,*,elf=None,obj=None):
        trial=actual if elf is None else bytes(elf)
        path=output/(name+".elf");c.put(path,trial)
        try:c.bind_object(proof,object_raw if obj is None else bytes(obj),path,c.STEP,{c.BORROWED},private)
        except ValueError as error:
            cases.append({"name":name,"refused":True,"message":str(error),"elf":c.identity(trial),
                          "object":c.identity(object_raw if obj is None else bytes(obj))})
        else:raise AssertionError("changed exact ELF identity accepted: "+name)
    def mutated(offset,fmt,value,raw=actual):
        data=bytearray(raw);struct.pack_into(fmt,data,offset,value);return data
    reject("entry-binding",elf=mutated(es+4,"<B",0x22))
    visibility=struct.unpack_from("<B",actual,es+5)[0]
    reject("entry-visibility",elf=mutated(es+5,"<B",2 if visibility==0 else 0))
    reject("entry-type",elf=mutated(es+4,"<B",1))
    size=struct.unpack_from("<Q",actual,es+16)[0]
    reject("entry-size",elf=mutated(es+16,"<Q",size+4))
    reject("entry-section",elf=mutated(es+6,"<H",0))
    address=struct.unpack_from("<Q",actual,es+8)[0]
    reject("entry-address",elf=mutated(es+8,"<Q",address+4))
    duplicate=bytearray(actual);other=etable[4]
    c.need(other!=es,"distinct retained symbol row")
    duplicate[other:other+24]=actual[es:es+24]
    reject("duplicate-entry",elf=duplicate)
    source=proof.unique_symbol(ob,c.STEP);base=address-source["value"]
    mapping=[s for s in ep["loads"] if s["address"]<=base<base+len(ob["section"](source["index"]))<=s["address"]+s["file_bytes"]]
    c.need(len(mapping)==1,"exact whole text LOAD for mutation")
    text_offset=mapping[0]["offset"]+base-mapping[0]["address"]
    changed=bytearray(actual);changed[text_offset]^=1
    reject("step-text",elf=changed)
    c.need(len(ob["relocations"])==1,"one owned ABI call")
    relocation=ob["relocations"][0];pos=text_offset+relocation["offset"]
    word=struct.unpack_from("<I",actual,pos)[0]
    reject("owned-call-target",elf=mutated(pos,"<I",word^1))
    index=proof.unique_symbol(ep,c.STEP)["index"];section=ep["sections"][index]
    reject("writable-code-section",elf=mutated(ep["header"][5]+index*64+8,"<Q",section[2]|1))
    ph=ep["header"]
    loads=[]
    for i in range(ph[9]):
        at=ph[4]+i*56;row=struct.unpack_from("<IIQQQQQQ",actual,at)
        if row[0]==1 and row[1]&1:loads.append((at,row))
    c.need(loads,"actual executable LOAD")
    reject("writable-executable-load",elf=mutated(loads[0][0]+4,"<I",loads[0][1][1]|2))
    rela=[s for s in ob["sections"] if s[1]==4]
    c.need(len(rela)==1 and rela[0][5]==24,"one complete ABI relocation record")
    at=rela[0][4];offset,info,addend=struct.unpack_from("<QQq",object_raw,at)
    reject("relocation-type",obj=mutated(at+8,"<Q",(info&~0xffffffff)|282,object_raw))
    reject("relocation-symbol",obj=mutated(at+8,"<Q",283,object_raw))
    reject("relocation-addend",obj=mutated(at+16,"<q",addend+1,object_raw))
    duplicate=bytearray(object_raw);duplicate[table[4]:table[4]+24]=object_raw[so:so+24]
    reject("duplicate-object-export",obj=duplicate)
    c.need(len(cases)==15 and c.read(executable)==(actual,held),"complete finite controls/source interval")
    return {"positive":positive,"refusals":cases,"accepted":1,"refused":15,"executable_unchanged":True,
            "original_elf_helpers_modified":False}
