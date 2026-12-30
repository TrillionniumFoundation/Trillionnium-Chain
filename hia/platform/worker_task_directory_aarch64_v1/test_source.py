"""Finite source/admission controls; native and ordinary execution are separate."""
from __future__ import annotations
import argparse, hashlib, io, json, os, sys, tempfile, types, unittest
from pathlib import Path

HERE=Path(__file__).absolute().parent
def module(name,filename):
    p=HERE/filename;m=types.ModuleType(name);m.__file__=str(p);sys.modules[name]=m
    exec(compile(p.read_bytes(),str(p),"exec",dont_inherit=True),m.__dict__);return m
c=module("task_directory_arm_control_contract","contract.py")
g=c.own_module("task_directory_arm_control_generator",HERE/"generate_segmented.py")
q=c.own_module("task_directory_arm_control_qualifier",HERE/"qualify.py",contract=c)

class Sources(unittest.TestCase):
    def temporary(self):
        value=tempfile.TemporaryDirectory(prefix="owned-control-",dir=OUT)
        self.addCleanup(value.cleanup);return Path(value.name)
    def test_01_whole_retained_hia_inverse(self):
        original=c.read(ROOT/c.LEAF)[0];split,changes=g.retained_split(original)
        restored=split.splitlines(keepends=True)
        for row in changes:
            self.assertEqual(restored[row["line"]-2],row["after"])
            restored[row["line"]-2]=row["before"]
        self.assertEqual(original.decode().splitlines(keepends=True)[0]+"".join(restored),original.decode())
        self.assertEqual(len(changes),191)
    def test_02_changed_original_is_refused(self):
        raw=c.read(ROOT/c.LEAF)[0]
        for changed in (raw+b"\n",raw[:-1],raw.replace(b"32768",b"32767",1)):
            with self.subTest(bytes=len(changed)):
                with self.assertRaises(ValueError):g.generate(changed)
    def test_03_complete_generated_source_is_exact(self):
        raw,transition=g.generate(c.read(ROOT/c.LEAF)[0])
        self.assertEqual(raw,c.read(HERE/"segmented_step.hepta")[0])
        self.assertEqual(transition,json.loads(c.read(HERE/"source-transition.json")[0]))
        self.assertEqual(c.identity(raw),{"bytes":67184,"sha256":"66548dc0ad558d352098248b0f6a6c1d90504703469ae8c0fa0ad82ca1094c56"})
    def test_04_actual_current_source_admission(self):
        self.assertEqual(BEFORE["head"],HEAD)
        self.assertEqual(BEFORE["root"],str(ROOT))
        self.assertFalse(BEFORE["candidate_source_committed"])
        self.assertEqual(set(BEFORE["candidate_sources"]),{str(HERE/n) for n in c.OWN})
        self.assertTrue(set(OLD.SOURCES)<=set(BEFORE["sources"]))
    def test_05_retained_guards_are_actual_git_bytes(self):
        for name,digest in c.FIXED.items():
            with self.subTest(path=name):
                raw,row=c.read(ROOT/name);self.assertEqual(row["sha256"],digest)
                self.assertEqual(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),ENTRIES[name][1])
    def test_06_foreign_private_module_is_preserved(self):
        name="task_directory_arm_foreign_control";foreign=types.ModuleType(name);sys.modules[name]=foreign
        try:
            with self.assertRaises(ValueError):c.own_module(name,HERE/"generate_segmented.py")
            self.assertIs(sys.modules[name],foreign)
        finally:sys.modules.pop(name,None)
    def test_07_unregistered_candidate_path_is_refused(self):
        path=self.temporary()/"other.py";path.write_text("raise AssertionError('must not execute')\n")
        with self.assertRaises(ValueError):c.own_module("task_directory_arm_wrong_path",path)
    def test_08_symlinked_source_is_refused(self):
        root=self.temporary();p=root/"plain.py";p.write_text("x=1\n");(root/"alias.py").symlink_to(p)
        with self.assertRaises(ValueError):c.read(root/"alias.py")
    def test_09_hardlinked_source_is_refused(self):
        root=self.temporary();p=root/"plain.py";p.write_text("x=1\n");os.link(p,root/"other.py")
        with self.assertRaises(ValueError):c.read(p)
    def fixture_module(self):
        root=self.temporary();raw=b"ACTUAL_SOURCE_MARKER=173\n";p=root/"actual.py";p.write_bytes(raw);p.chmod(0o644)
        oid=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        return root,{"actual.py":("100644",oid)}
    def test_10_execution_class_mismatch_is_refused(self):
        root,entries=self.fixture_module();entries["actual.py"]=("100755",entries["actual.py"][1])
        with self.assertRaises(ValueError):c.load(root,entries,"task_directory_arm_wrong_exec","actual.py")
    def test_11_wrong_committed_blob_is_refused(self):
        root,entries=self.fixture_module();entries["actual.py"]=("100644","0"*40)
        with self.assertRaises(ValueError):c.load(root,entries,"task_directory_arm_wrong_blob","actual.py")
    def test_12_exact_source_module_executes(self):
        root,entries=self.fixture_module();name="task_directory_arm_actual_fixture_module"
        try:self.assertEqual(c.load(root,entries,name,"actual.py").ACTUAL_SOURCE_MARKER,173)
        finally:sys.modules.pop(name,None)
    def test_13_all_original_scan_and_conversion_names_remain(self):
        result=c.original_scan_requirements(ROOT)
        self.assertEqual(len(result["retained_scans"]),16)
        self.assertEqual(len(result["retained_conversions"]),2)
        self.assertIn("command_runtime_exec::unix::descendant_owner::children_selection_tests::ordinary_children_scan_unions_children_from_distinct_tasks",result["retained_scans"])
        self.assertFalse(result["ordinary_executed"])
    def test_14_original_rust_and_data_fixtures_have_exact_inverse(self):
        root=self.temporary();result=q.fixtures(ROOT,root)
        self.assertEqual(result["assertion_scope"],"original 3/11/6 Rust methods, 993 canonical HIA cases and 7 FD ownership cases")
        for name,count in (("original-wrapper.rs",3),("original-native.rs",11),("worker-fd.rs",6)):
            self.assertEqual((root/name).read_bytes().count(b"#[test]"),count)
    def test_15_ambiguous_fixture_replacement_is_refused(self):
        for value,edits in ((b"aa",[(b"a",b"b",1)]),(b"ab",[(b"a",b"b",1)])):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):q.transform(value,edits)
    def test_16_fixed_actual_x64_oracle_is_bound(self):
        raw,held,report=q.reference_snapshot(ROOT,BEFORE,REFERENCE)
        self.assertEqual(c.identity(raw),c.REFERENCE["stdout"])
        self.assertEqual(report["cases"],159)
        self.assertTrue(all(c.read(Path(n))[1]==row for n,row in held.items()))

def main():
    global ROOT,HEAD,OUT,BEFORE,ENTRIES,OLD,REFERENCE
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("root","head","reference-root","output"):p.add_argument("--"+key,required=True)
    a=p.parse_args();ROOT=Path(a.root);HEAD=a.head;OUT=Path(a.output);REFERENCE=Path(a.reference_root)
    c.need(OUT.is_absolute() and OUT.resolve(strict=False)==OUT and not OUT.exists()
           and not OUT.is_relative_to(ROOT),"fresh control output")
    OUT.mkdir(mode=0o700)
    BEFORE,ENTRIES,OLD=c.source_snapshot(ROOT,HEAD)
    report={"status":"FAIL","head":HEAD,"native_executed":False,"ordinary_executed":False}
    try:
        stream=io.StringIO();r=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Sources))
        c.put(OUT/"unittest.stderr.raw",stream.getvalue().encode())
        report.update(tests_run=r.testsRun,failures=len(r.failures),errors=len(r.errors),skipped=len(r.skipped))
        c.need((r.testsRun,len(r.failures),len(r.errors),len(r.skipped))==(16,0,0,0),"all sixteen finite source controls")
        report["status"]="PASS_SIXTEEN_EXTERNAL_SOURCE_CONTROLS_NOT_NATIVE"
    finally:
        c.unchanged(ROOT,HEAD,BEFORE,OLD)
        report["source_interval_unchanged"]=True
        report["source_before"]=c.put(OUT/"source-before.json",c.encoded(BEFORE))
        c.put(OUT/"report.json",c.encoded(report))
    print(json.dumps(report));return 0
if __name__=="__main__":raise SystemExit(main())
