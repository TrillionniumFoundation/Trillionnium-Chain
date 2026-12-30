"""Strict original-object data controls; this suite never executes native code."""
import os,struct,unittest
from pathlib import Path
from hia.platform.executor_profile_aarch64_v1 import elf_binding as e,build as b
class ProfileAarch64ElfTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.path=Path(os.environ["TRNM_PROFILE_ARM_REFERENCE_OBJECT"])
  cls.raw=e.regular(cls.path)
  if e.ident(cls.raw)!={"bytes":196976,"sha256":"b0f06460394687ac0f9007f89d71a93f595536325e97baad633eb9bc18f1027f"}:
   raise ValueError("actual fixed-compiler original Profile reference object differs")
  cls.ep=e.object_view(cls.raw)[0]
 def bad(self,offset,fmt,value):
  data=bytearray(self.raw);struct.pack_into(fmt,data,offset,value)
  with self.assertRaises(ValueError):e.object_view(bytes(data))
 def section(self,name):return self.ep["names"].index(name)
 def section_offset(self,name):return self.ep["header"][5]+64*self.section(name)
 def sym_offset(self,ordinal):
  return self.ep["sections"][self.section(".symtab")][4]+24*ordinal
 def test_01_complete_actual_original_object(self):
  ep,text,functions,relocations=e.object_view(self.raw)
  self.assertEqual(len(functions),70);self.assertEqual(len(relocations),480)
  self.assertEqual({s["name"]for s in functions if s["name"].startswith("__hia_aarch64_fn_")},{"__hia_aarch64_fn_"+str(i)for i in range(48)})
  self.assertEqual(len(text),181848);self.assertEqual(ep["header"][1],183)
 def test_02_complete_header_refusals(self):
  for data in(self.raw[:63],self.raw[:-1],bytes(64),b"BAD!"+self.raw[4:]):
   with self.subTest(size=len(data)),self.assertRaises(ValueError):e.object_view(data)
  for off,fmt,value in((18,"<H",62),(20,"<I",2),(58,"<H",63),(62,"<H",65535),(52,"<H",63)):
   self.bad(off,fmt,value)
 def test_03_section_table_and_extent_refusals(self):
  self.bad(40,"<Q",len(self.raw)-8)
  self.bad(self.section_offset(".text")+32,"<Q",len(self.raw)+1)
  self.bad(self.section_offset(".text")+24,"<Q",len(self.raw)-4)
  for data in(self.raw+b"\0",self.raw+b"unbound"):
   with self.assertRaises(ValueError):e.object_view(data)
 def test_04_exact_table_associations(self):
  self.bad(self.section_offset(".symtab")+40,"<I",self.section(".text"))
  self.bad(self.section_offset(".symtab")+56,"<Q",16)
  self.bad(self.section_offset(".rela.text")+40,"<I",self.section(".strtab"))
  self.bad(self.section_offset(".rela.text")+44,"<I",self.section(".strtab"))
  self.bad(self.section_offset(".rela.text")+56,"<Q",16)
 def test_05_section_attributes(self):
  self.bad(self.section_offset(".text")+8,"<Q",7)
  self.bad(self.section_offset(".text")+48,"<Q",3)
  self.bad(self.section_offset(".note.GNU-stack")+8,"<Q",4)
  self.bad(self.section_offset(".text")+16,"<Q",4096)
 def test_06_symbol_extent_and_type(self):
  self.bad(self.sym_offset(3),"<I",0xffffffff)
  self.bad(self.sym_offset(3)+6,"<H",0xfffe)
  self.bad(self.sym_offset(3)+4,"<B",3)
  self.bad(self.sym_offset(73)+5,"<B",2)
 def test_07_complete_function_partition(self):
  self.bad(self.sym_offset(3)+8,"<Q",4)
  self.bad(self.sym_offset(3)+16,"<Q",0)
  self.bad(self.sym_offset(3)+5,"<B",0)
  self.bad(self.sym_offset(3)+4,"<B",0x12)
  self.bad(self.section_offset(".symtab")+44,"<I",1)
 def test_08_complete_relocation_association(self):
  off=self.ep["sections"][self.section(".rela.text")][4]
  info=struct.unpack_from("<Q",self.raw,off+8)[0]
  self.bad(off,"<Q",1);self.bad(off+8,"<Q",(info&~0xffffffff)|282)
  self.bad(off+16,"<q",1);self.bad(off+8,"<Q",(75<<32)|283)
 def test_09_original_call_placeholder(self):
  off=self.ep["sections"][self.section(".rela.text")][4]
  text_offset=self.ep["sections"][self.section(".text")][4]
  call=struct.unpack_from("<Q",self.raw,off)[0]
  self.bad(text_offset+call,"<I",0x94000001)
 def test_10_duplicate_symbol_and_export_adaptation(self):
  name=struct.unpack_from("<I",self.raw,self.sym_offset(3))[0]
  self.bad(self.sym_offset(4),"<I",name)
  with self.assertRaises(ValueError):e.single_export_adaptation(self.raw,self.raw,b.SYMBOL)
if __name__=="__main__":unittest.main()
