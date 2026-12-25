"""Bind the unchanged direct clock program and target libc owner to real RX code."""
from pathlib import Path
import hashlib, importlib.util, re, struct, subprocess

_BASE=Path(__file__).resolve().parents[1]/"worker_process_aarch64_v1/elf_binding.py"
_raw=_BASE.read_bytes()
if hashlib.sha256(_raw).hexdigest()!="9e7dc4e1150a50a722823d4ce2dee4bf0f4cb47e1a24a1eb1da9e7f3e0ad552e":
    raise ValueError("original complete AArch64 ELF reader differs")
_spec=importlib.util.spec_from_file_location("original_worker_aarch64_elf",_BASE)
base=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(base)
need,ident=base.need,base.ident
OWNER="trnm_worker_now_ms_v1";CONVERSION="wnow_millis_hia"
CALLS=["clock_gettime",CONVERSION,"__errno_location"]

def owner_object(raw):
    parsed=base.elf_parts(raw)
    need(parsed["header"][0]==1,"clock owner must be relocatable")
    sections=parsed["sections"];alloc=[i for i,s in enumerate(sections) if s[2]&2 and s[5]]
    need(len(alloc)==1 and parsed["names"][alloc[0]]==".text" and sections[alloc[0]][2]==6,"clock owner only immutable text")
    index=alloc[0];code=parsed["section"](index)
    symbols=parsed["symbols"]
    need([s["name"] for s in symbols if s["bind"]==1 and s["index"]>0]==[OWNER],"unique clock owner export")
    need(sorted(s["name"] for s in symbols if s["name"] and s["index"]==0)==sorted(CALLS),"clock owner exact imports")
    function=base.unique_symbol(parsed,OWNER)
    need(function["index"]==index and function["type"]==2 and function["value"]==0 and function["size"]==len(code),"complete owner function extent")
    relocations=parsed["relocations"]
    need([r["symbol"]["name"] for r in relocations]==CALLS,"clock acquisition/conversion/errno call order")
    for r in relocations:
        need(r["target_section"]==index and r["type"]==283 and r["addend"]==0 and r["symbol"]["index"]==0,"clock exact CALL26 imports")
        off=r["offset"];need(off%4==0 and off+4<=len(code) and struct.unpack_from("<I",code,off)[0]==0x94000000,"clock raw call instruction")
    return {"identity":ident(raw),"text":ident(code),"calls":[{"offset":r["offset"],"symbol":r["symbol"]["name"],"type":r["type"],"addend":r["addend"]} for r in relocations],"entry":function,"single_libc_clock_gettime":True}

def runtime_target(raw,parsed,executable,name):
    defined=[s for s in parsed["symbols"] if s["name"]==name and s["index"]>0]
    if defined:
        need(len(defined)==1,"unique defined runtime function")
        address=defined[0]["value"];base.virtual(raw,parsed,address,4,True)
        return address,{"symbol":name,"route":"defined_function","address":address}
    observed=subprocess.run(["/usr/bin/objdump","-d","-j",".plt",str(executable)],check=True,capture_output=True,timeout=60)
    need(not observed.stderr,"PLT observer diagnostic")
    labels=re.findall(rb"(?m)^([0-9a-f]+) <"+re.escape(name.encode())+rb"@plt>:$",observed.stdout)
    need(len(labels)==1,"unique runtime PLT function: "+name)
    address=int(labels[0],16)
    code=base.virtual(raw,parsed,address,16,True);a,b,c,d=struct.unpack("<4I",code)
    need(a&0x9f00001f==0x90000010 and b&0xffc003ff==0xf9400211 and c&0xffc003ff==0x91000210 and d==0xd61f0220,"exact AArch64 PLT ADRP/LDR/ADD/BR")
    immediate=((a>>5)&0x7ffff)<<2 | ((a>>29)&3)
    if immediate&(1<<20):immediate-=1<<21
    page=(address&~4095)+(immediate<<12);slot=page+(((b>>10)&4095)*8)
    need(slot==page+((c>>10)&4095),"PLT slot register identity")
    base.virtual(raw,parsed,slot,8)
    matches=[r for r in parsed["relocations"] if r["offset"]==slot]
    need(len(matches)==1 and matches[0]["type"] in (1025,1026) and matches[0]["addend"]==0 and matches[0]["symbol"]["name"]==name and matches[0]["symbol"]["index"]==0,"actual dynamic provider binding")
    return address,{"symbol":name,"route":"dynamic_plt","address":address,"got_slot":slot,"relocation_type":matches[0]["type"],"complete_plt":ident(code)}

def bind_owner(object_raw,executable):
    contract=owner_object(object_raw);obj=base.elf_parts(object_raw)
    raw=base.regular(executable);linked=base.elf_parts(raw)
    symbol=base.unique_symbol(linked,OWNER);need(symbol["bind"]==1 and symbol["size"]==contract["text"]["bytes"],"ordinary owner symbol extent")
    address=symbol["value"];original=obj["section"](contract["entry"]["index"])
    actual=base.virtual(raw,linked,address,len(original),True);expected=bytearray(original);calls=[]
    for row in contract["calls"]:
        name=row["symbol"]
        if name==CONVERSION:
            target=base.unique_symbol(linked,CONVERSION)["value"];evidence={"symbol":name,"route":"linked_original_hia","address":target}
        else:target,evidence=runtime_target(raw,linked,executable,name)
        delta=target-(address+row["offset"])
        need(delta%4==0 and -(1<<27)<=delta<(1<<27),"clock CALL26 range")
        instruction=0x94000000|((delta>>2)&0x03ffffff)
        struct.pack_into("<I",expected,row["offset"],instruction)
        need(struct.unpack_from("<I",actual,row["offset"])[0]==instruction,"actual clock CALL26 target")
        calls.append({"offset":row["offset"],"instruction":instruction,**evidence})
    need(bytes(expected)==actual,"complete clock owner RX differs outside exact calls")
    return {"object":ident(object_raw),"full_text_bytes":len(original),"complete_pt_load_rx":True,"full_text_after_relocations":ident(actual),"calls":calls,"all_other_text_bytes_equal":True}

def inspect(executable,native):
    native=Path(native)
    return {"policy":base.executable_policy(executable),
            "owner":bind_owner(base.regular(native/"clock-owner.o"),executable),
            "conversion":base.bind_step(base.regular(native/"clock-millis.o"),executable,CONVERSION)}

def excluded(executable):
    raw=base.regular(executable);parsed=base.elf_parts(raw)
    found=[s for s in parsed["symbols"] if s["name"] in (OWNER,CONVERSION)]
    need(not found,"unselected consumer contains native clock symbols")
    return {"policy":base.executable_policy(executable),"excluded_symbols":[OWNER,CONVERSION]}
