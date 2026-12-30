"""Structural controls on the complete real 57-Core bounded ARM emission.

The environment points to an original emitted object. These controls do not
execute AArch64 instructions or qualify an ordinary consumer.
"""
import hashlib,os,struct,unittest
from pathlib import Path
from hia.platform.executor_schedule_aarch64_v1 import elf_binding as elf

class ScheduleAarch64ObjectControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path=Path(os.environ["TRNM_SCHEDULE_AARCH64_REFERENCE_OBJECT"])
        cls.raw=elf.regular(cls.path)
        if (len(cls.raw),hashlib.sha256(cls.raw).hexdigest()) != (
            226560,"0f707d2c6e9daad72ac438fa52411f4dfa369c7eca09dcc22d53dd476b03ed64"):
            raise ValueError("complete original scheduler object required")
        cls.parts=elf.elf_parts(cls.raw)
    @classmethod
    def tearDownClass(cls):
        if elf.regular(cls.path)!=cls.raw:raise ValueError("original object changed")
    def reject(self,raw):
        with self.assertRaises(ValueError):elf.object_view(bytes(raw))
    def modified(self,fmt,offset,value):
        raw=bytearray(self.raw);struct.pack_into(fmt,raw,offset,value);return raw
    def section_header(self,name):
        return self.parts["header"][5]+64*self.parts["names"].index(name)
    def relocation_data(self):
        return self.parts["sections"][self.parts["names"].index(".rela.text")][4]
    def test_complete_real_original_object(self):
        parts,text,functions,relocations=elf.object_view(self.raw)
        self.assertEqual((len(functions),len(relocations)),(73,516))
        self.assertEqual({s["name"]for s in functions if s["bind"]==0},set(elf.CORE_NAMES))
        self.assertEqual(sorted(s["name"]for s in functions if s["bind"]==1),elf.ORIGINAL_PUBLIC)
        self.assertEqual(tuple(sorted(s["name"]for s in parts["symbols"]if s["index"]==0 and s["name"])),elf.IMPORTS)
        self.assertEqual(sum(s["size"]for s in functions),len(text))
    def test_foreign_machine(self):
        self.reject(self.modified("<H",18,62))
    def test_foreign_elf_class(self):
        self.reject(self.modified("<B",4,1))
    def test_foreign_identification_version(self):
        self.reject(self.modified("<B",6,0))
    def test_missing_section_table(self):
        self.reject(self.modified("<H",60,0))
    def test_writable_text(self):
        self.reject(self.modified("<Q",self.section_header(".text")+8,7))
    def test_duplicate_section_name(self):
        name=self.parts["sections"][self.parts["names"].index(".text")][0]
        self.reject(self.modified("<I",self.section_header(".rela.text"),name))
    def test_unknown_scalar_wrapper(self):
        self.assertEqual(self.raw.count(b"sch_min\0"),1)
        self.reject(self.raw.replace(b"sch_min\0",b"sch_zin\0"))
    def test_unknown_private_core(self):
        self.assertEqual(self.raw.count(b"__hia_aarch64_fn_56\0"),1)
        self.reject(self.raw.replace(b"__hia_aarch64_fn_56\0",b"__hia_aarch64_fn_57\0"))
    def test_jump_instead_of_call_relocation(self):
        at=self.relocation_data()+8
        info=struct.unpack_from("<Q",self.raw,at)[0]
        self.reject(self.modified("<Q",at,(info&~0xffffffff)|282))
    def test_unaligned_call_relocation(self):
        at=self.relocation_data();value=struct.unpack_from("<Q",self.raw,at)[0]
        self.reject(self.modified("<Q",at,value+1))
    def test_changed_call_instruction(self):
        rel=self.parts["relocations"][0]
        text=self.parts["sections"][self.parts["names"].index(".text")]
        self.reject(self.modified("<I",text[4]+rel["offset"],0xd503201f))
    def test_out_of_range_relocation_symbol(self):
        self.reject(self.modified("<Q",self.relocation_data()+8,(0xffffffff<<32)|283))
    def test_trailing_unbound_bytes(self):
        self.reject(self.raw+b"unexpected")
    def test_truncated_section_table(self):
        self.reject(self.raw[:-1])

if __name__=="__main__":
    unittest.main()
