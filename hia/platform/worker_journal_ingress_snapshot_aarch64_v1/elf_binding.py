"""Complete AArch64 object/text relocation binding for Ingress v3."""
import struct
from .contract import need, identity as ident

def elf(raw):
 need(raw[:7]==b"\x7fELF\x02\x01\x01","ELF64LE")
 h=struct.unpack_from("<16sHHIQQQIHHHHHH",raw);need(h[2]==183 and h[11]==64 and h[6]+64*h[12]<=len(raw),"complete AArch64 section headers")
 rows=[struct.unpack_from("<IIQQQQIIQQ",raw,h[6]+64*i) for i in range(h[12])];ns=rows[h[13]];names=raw[ns[4]:ns[4]+ns[5]]
 def string(table,at):
  need(at<len(table),"string extent");end=table.find(b"\0",at);need(end>=0,"terminated ELF string");return table[at:end].decode()
 sections=[]
 for i,row in enumerate(rows):
  n=string(names,row[0]);need(row[1]==8 or row[4]+row[5]<=len(raw),"complete section bytes")
  sections.append({"index":i,"name":n,"type":row[1],"flags":row[2],"addr":row[3],"offset":row[4],"size":row[5],"link":row[6],"info":row[7],"align":row[8],"entsize":row[9]})
 symbols={}
 for s in sections:
  if s["type"] not in (2,11):continue
  need(s["entsize"]==24 and s["size"]%24==0,"complete symbol table")
  tab=sections[s["link"]];strings=raw[tab["offset"]:tab["offset"]+tab["size"]];values=[]
  for at in range(s["offset"],s["offset"]+s["size"],24):
   n,info,other,shndx,value,size=struct.unpack_from("<IBBHQQ",raw,at);section=sections[shndx]["name"] if 0<shndx<len(sections) else ("UND" if shndx==0 else "ABS" if shndx==0xfff1 else str(shndx))
   values.append({"name":string(strings,n),"bind":info>>4,"type":info&15,"other":other,"section":section,"value":value,"size":size,"index":len(values)})
  symbols[s["name"]]=values
 relocs=[]
 for s in sections:
  if s["type"]!=4:continue
  need(s["entsize"]==24 and s["size"]%24==0,"complete RELA entries");syms=symbols[sections[s["link"]]["name"]]
  for at in range(s["offset"],s["offset"]+s["size"],24):
   offset,info,addend=struct.unpack_from("<QQq",raw,at);idx=info>>32;need(idx<len(syms),"relocation symbol extent")
   relocs.append({"section":sections[s["info"]]["name"],"offset":offset,"type":info&0xffffffff,"symbol":syms[idx],"addend":addend})
 return h,{s["name"]:s for s in sections if s["name"]},symbols,relocs
def symkey(s,rename=None,localize=()):
 n=rename.get(s["name"],s["name"]) if rename else s["name"];binding=0 if s["name"] in localize else s["bind"]
 return (n,binding,s["type"],s["other"],s["section"],s["value"],s["size"])
def relkey(r,rename=None,localize=()):
 return (r["section"],r["offset"],r["type"],symkey(r["symbol"],rename,localize),r["addend"])
def object_binding(raw,image,role,plt):
 h,rs,syms,relocs=elf(raw);ih,isec,isyms,ir=elf(image)
 origins=[s for s in syms[".symtab"] if s["name"]==role];dest=[s for s in isyms[".symtab"] if s["name"]==role]
 need(len(origins)==len(dest)==1 and origins[0]["section"]==dest[0]["section"]==".text","unique complete function binding "+role)
 base=dest[0]["value"]-origins[0]["value"];text=rs[".text"];out=isec[".text"];start=out["offset"]+base-out["addr"];need(start>=out["offset"] and start+text["size"]<=out["offset"]+out["size"],"entire original text linked "+role)
 old=raw[text["offset"]:text["offset"]+text["size"]];new=bytearray(image[start:start+text["size"]]);changes=[]
 for r in relocs:
  need(r["section"]==".text" and r["type"] in (282,283),"explicit original CALL26/JUMP26 only "+role)
  offset=r["offset"];need(offset%4==0 and offset+4<=len(old),"complete relocated instruction");symbol=r["symbol"];section=symbol["section"]
  if section==".text":target=base+symbol["value"]+r["addend"]
  elif section in (".wjt_read_rx",".wjt_read_rw"):target=isec[section]["addr"]+symbol["value"]+r["addend"]
  elif section=="UND" and symbol["name"] in ("wjt_plan","wjt_ack","wjt_ingress","wjt_digest","wjt_capture"):
   definitions=[s for s in isyms[".symtab"] if s["name"]==symbol["name"] and s["section"]==".text" and s["type"]==2]
   need(len(definitions)==1,"one actually linked original HIA target");target=definitions[0]["value"]+r["addend"]
  else:
   need(section=="UND" and symbol["name"] in plt,"only explicit original libc relocation");target=plt[symbol["name"]]+r["addend"]
  position=base+offset;delta=target-position;need(delta%4==0 and -(1<<27)<=delta<(1<<27),"actual relocated branch range")
  before=struct.unpack_from("<I",old,offset)[0];after=struct.unpack_from("<I",new,offset)[0]
  need(before&0xfc000000==(0x94000000 if r["type"]==283 else 0x14000000),"exact original branch opcode")
  need(after==(before&0xfc000000)|((delta//4)&0x03ffffff),"actual original relocation destination "+role)
  new[offset:offset+4]=old[offset:offset+4];changes.append({"offset":offset,"type":r["type"],"symbol":symbol["name"],"original_symbol_section":section,"addend":r["addend"],"actual_target":target})
 need(bytes(new)==old,"all original instructions and every relocation bound "+role)
 return {"role":role,"object":ident(raw),"text":ident(old),"linked_base":base,"relocations":changes,"all_nonrelocated_bytes_unchanged":True}
