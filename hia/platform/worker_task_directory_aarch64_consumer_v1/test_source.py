"""Finite source controls and separate genuine committed-source admission."""
from __future__ import annotations
import argparse,ast,io,json,os,re,shutil,subprocess,sys,tempfile,time,types,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
path=HERE/"contract.py";c=types.ModuleType("current_directory_control_contract");c.__file__=str(path)
exec(compile(path.read_bytes(),str(path),"exec",dont_inherit=True),c.__dict__)
ROOT=Path();PARENT=Path();HEAD="";OUTPUT=Path()
def original(name):return c.git(PARENT,"show",c.PARENT+":"+name)
def tree(value):return ast.parse(value)
def selected_methods(raw):
 return {x.name:ast.dump(x,include_attributes=False) for x in ast.walk(tree(raw)) if isinstance(x,ast.FunctionDef) and x.name.startswith("test_")}
class DataControls(unittest.TestCase):
 def test_01_complete_source_and_output_domains(self):
  self.assertEqual(c.SOURCES,tuple(sorted(set(c.SOURCES))));self.assertFalse(set(c.SOURCES)&set(c.OUTPUTS));self.assertEqual(len(c.OUTPUTS),6)
 def test_02_exact_finite_owner_and_new_source_scope(self):
  self.assertEqual(c.MODIFIED,(c.CRATE+"build.rs",c.CRATE+"src/command_runtime_exec.rs"))
  self.assertEqual(set(c.SOURCE_MODES),set(c.SOURCES));self.assertTrue(set(c.ADDED)<=set(c.SOURCES))
  self.assertNotIn(c.CRATE+"Cargo.toml",c.MODIFIED)
 def test_03_complete_reversible_owner_and_representation_bytes(self):
  data=json.loads((HERE/"source-transition.json").read_bytes())
  for name,row in {**data["modified"],**data["derived"]}.items():
   prior=original(row["prior_path"]);current=(ROOT/name).read_bytes()
   self.assertEqual(c.identity(prior),row["prior"]);self.assertEqual(c.apply_edits(prior,row["edits"]),current);self.assertEqual(c.apply_edits(current,row["edits"],True),prior)
 def test_04_original_external_sixteen_keep_external_semantics(self):
  raw=(ROOT/c.NATIVE_PREFIX/"test_source.py").read_bytes();methods=selected_methods(raw)
  self.assertEqual(len(methods),16)
  text=raw.decode();self.assertIn('candidate_source_committed',text);self.assertIn("assertFalse",text)
  self.assertEqual((ROOT/c.NATIVE_PREFIX/"contract.py").read_bytes().count(b'"external-candidate"'),1)
 def test_05_full_retained_scan_and_conversion_names(self):
  raw=original("hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py")
  def assignments(value):
   return {n.targets[0].id:ast.dump(n,include_attributes=False) for n in tree(value).body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
  old=assignments(raw);current=assignments((HERE/"ordinary_support.py").read_bytes())
  for name in ("TEST_PREFIX","ADAPTER_TESTS","CONVERSION_TEST","CONVERSION_TESTS"):self.assertEqual(current[name],old[name])
 def test_06_original_j_sixty_five_sources_are_included(self):
  assignments={n.targets[0].id:n.value for n in tree(original(c.OLD_PREFIX+"contract.py")).body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
  names=ast.literal_eval(assignments["SOURCES"]);self.assertEqual(len(names),65);self.assertTrue(set(names)<=set(c.SOURCES))
 def test_07_original_arm_child_fifty_four_sources_are_included(self):
  assignments={n.targets[0].id:n.value for n in tree(original("hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py")).body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
  names=ast.literal_eval(assignments["SOURCES"]);self.assertEqual(len(names),54);self.assertTrue(set(names)<=set(c.SOURCES))
 def test_08_inherited_modes_and_new_modes(self):
  for name in c.SOURCES:
   if name in c.ADDED:self.assertEqual(c.SOURCE_MODES[name],0o644)
   else:self.assertEqual(c.SOURCE_MODES[name],(PARENT/name).stat().st_mode&0o7777)
 def test_09_existing_cargo_and_business_body_remain_exact(self):
  data=json.loads((HERE/"source-transition.json").read_bytes())
  self.assertIn(c.CRATE+"Cargo.toml",data["retained_sources"])
  caller=c.CRATE+"src/command_runtime_exec.rs";prior=original(caller).decode();current=(ROOT/caller).read_text()
  a=prior[prior.index("        fn child_ids("):prior.index("        // The kernel's procfs child list")]
  b=current[current.index("        fn child_ids("):current.index("        // The kernel's procfs child list")]
  self.assertEqual(a,b)
 def test_10_exact_machine_and_object_capacity(self):
  self.assertEqual(c.DIRECTORY_ARCHIVE["bytes"],80732);self.assertEqual(c.CHILD_ARCHIVE["bytes"],65424)
  self.assertEqual(tuple(c.DIRECTORY_MEMBERS),("td-arm-step.o","td-arm-abi.o","td-arm-sys.o"))
  self.assertEqual(tuple(c.CHILD_MEMBERS),("child-arm.o","child-abi.o"))
  self.assertEqual(c.PARENT,"196c6d24f0e1ff1520eb36b8b65d4f0fb9a37e6a")
 def test_11_real_hardlink_source_refused(self):
  with tempfile.TemporaryDirectory(dir=OUTPUT) as d:
   p=Path(d)/"source";p.write_bytes(b"x");os.link(p,Path(d)/"alias")
   with self.assertRaises(ValueError):c.read(p)
 def test_12_real_symlink_source_refused(self):
  with tempfile.TemporaryDirectory(dir=OUTPUT) as d:
   p=Path(d)/"source";p.write_bytes(b"x");a=Path(d)/"alias";a.symlink_to(p)
   with self.assertRaises(ValueError):c.read(a)
 def test_13_write_restore_changes_full_physical_identity(self):
  with tempfile.TemporaryDirectory(dir=OUTPUT) as d:
   p=Path(d)/"source";p.write_bytes(b"source");a=c.read(p)
   clock={"status":"FAIL","before":a[1]["physical"],"deadline_seconds":2.0,"iterations":0,
          "scope":"write-and-restore after an observed same-filesystem ctime advance; no same-tick transient-write claim"}
   try:
    probe=Path(d)/"clock-probe";deadline=time.monotonic()+2.0;started=time.monotonic()
    while True:
     probe.write_bytes(b"tick");observed=c.state(probe.stat());clock["iterations"]+=1
     clock.setdefault("probe_first",observed);clock["probe_last"]=observed
     self.assertEqual(observed[0],a[1]["physical"][0])
     if observed[-1]>a[1]["physical"][-1]:break
     self.assertLess(time.monotonic(),deadline,"filesystem ctime did not advance within the bounded fixture")
     time.sleep(0.001)
    clock["elapsed_seconds"]=time.monotonic()-started
    clock["observed_ctime_advance_ns"]=observed[-1]-a[1]["physical"][-1]
    p.write_bytes(b"changed");p.write_bytes(b"source");b=c.read(p)
    clock["after"]=b[1]["physical"]
    self.assertEqual(a[0],b[0]);self.assertNotEqual(a[1]["physical"],b[1]["physical"])
    clock["status"]="PASS_WRITE_RESTORE_AFTER_OBSERVED_PHYSICAL_CLOCK_ADVANCE"
   finally:c.save(OUTPUT/"write-restore-physical-clock.json",c.encoded(clock))
 def test_14_boolean_edit_count_refused(self):
  with self.assertRaises(ValueError):c.apply_edits(b"alpha",[{"old":"alpha","new":"beta","count":True}])
 def test_15_missing_duplicate_or_noninverse_span_refused(self):
  for raw in (b"wrong",b"alpha alpha"):
   with self.assertRaises(ValueError):c.apply_edits(raw,[{"old":"alpha","new":"beta","count":1}])
  with self.assertRaises(ValueError):c.apply_edits(b"wrong",[{"old":"alpha","new":"beta","count":1}],True)
 def test_16_original_command_tool_and_artifact_functions_preserved(self):
  data=json.loads((HERE/"source-transition.json").read_bytes())
  for name,row in data["retained_functions"].items():
   def subset(raw):
    result={}
    for x in tree(raw).body:
     if isinstance(x,ast.FunctionDef) and x.name in row["functions"]:result[x.name]=ast.dump(x,include_attributes=False)
     if isinstance(x,ast.Assign) and len(x.targets)==1 and isinstance(x.targets[0],ast.Name) and x.targets[0].id in row["constants"]:result[x.targets[0].id]=ast.dump(x,include_attributes=False)
    return result
   self.assertEqual(subset(original(row["prior_path"])),subset((ROOT/name).read_bytes()))
   self.assertEqual(set(subset((ROOT/name).read_bytes())),set(row["functions"])|set(row["constants"]))
 def test_17_rust_loader_full_literal_source_roster(self):
  raw=(ROOT/c.CRATE/"build_worker_task_directory_aarch64.rs").read_bytes()
  rows=re.findall(rb"const SOURCES: &\[&str\] = &\[(.*?)\];",raw,re.S);self.assertEqual(len(rows),1)
  self.assertEqual(tuple(x.decode() for x in re.findall(rb'"([^"]+)"',rows[0])),c.SOURCES)
  self.assertLess(raw.index(b"validated_archive(root, &CHILD)"),raw.index(b"file.write_all(bytes)"))
 def test_18_generated_binding_uses_actual_rustfmt(self):
  p=HERE/"publish.py";module=types.ModuleType("current_binding_formatter");module.__file__=str(p);exec(compile(p.read_bytes(),str(p),"exec",dont_inherit=True),module.__dict__)
  raw=module.binding_bytes(b"complete archive",b"complete manifest")
  with tempfile.TemporaryDirectory(dir=OUTPUT) as d:
   p=Path(d)/"binding.rs";p.write_bytes(raw);formatter=Path(shutil.which("rustfmt")).resolve(strict=True)
   result=subprocess.run([formatter,"--edition","2021","--check",p],capture_output=True,timeout=120)
   self.assertEqual(result.returncode,0,result.stdout+result.stderr);self.assertEqual(p.read_bytes(),raw)

class CommittedControls(unittest.TestCase):
 def test_19_actual_committed_current_and_true_parent(self):
  value=c.capture(ROOT,HEAD,PARENT);self.assertTrue(value["committed_current_sources"])
  self.assertEqual(set(value["sources"]),set(c.SOURCES));self.assertEqual(value["genuine_parent"]["original_contract"]["head"],c.PARENT)
  for name in c.ADDED:self.assertRegex(value["sources"][name]["git_blob"],r"^[0-9a-f]{40}$")
  c.unchanged(ROOT,HEAD,PARENT,value)
 def test_20_wrong_real_head_and_root_are_rejected(self):
  with self.assertRaises(ValueError):c.capture(ROOT,c.PARENT,PARENT)
  with self.assertRaises(ValueError):c.capture(PARENT,c.PARENT,PARENT)
 def test_21_current_cannot_be_mislabeled_as_historical_parent(self):
  with self.assertRaises(ValueError):c.capture(ROOT,HEAD,ROOT)
  with self.assertRaises(ValueError):c.historical(ROOT)
  real=c.historical(PARENT);self.assertEqual(real["view"]["tree"],c.PARENT_TREE);self.assertEqual(len(real["original_contract"]["sources"]),65)

def main():
 global ROOT,PARENT,HEAD,OUTPUT
 parser=argparse.ArgumentParser(description=__doc__)
 for name in ("root","head","parent-root","stage","output"):parser.add_argument("--"+name,required=True)
 a=parser.parse_args();ROOT,PARENT,HEAD,OUTPUT=Path(a.root),Path(a.parent_root),a.head,Path(a.output)
 c.require(a.stage in ("data","committed") and OUTPUT.is_absolute() and OUTPUT.resolve(strict=False)==OUTPUT and not OUTPUT.exists(),"fresh finite source-control output")
 OUTPUT.mkdir(mode=0o700)
 before=c.capture(ROOT,HEAD,PARENT) if a.stage=="committed" else None
 suite=unittest.TestLoader().loadTestsFromTestCase(DataControls)
 if a.stage=="committed":suite.addTests(unittest.TestLoader().loadTestsFromTestCase(CommittedControls))
 stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
 c.save(OUTPUT/"stderr.raw",stream.getvalue().encode());count=21 if a.stage=="committed" else 18
 if before is not None:c.unchanged(ROOT,HEAD,PARENT,before)
 report={"status":"PASS" if result.wasSuccessful() and result.testsRun==count and not result.skipped else "FAIL","stage":a.stage,"tests_run":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),"skipped":len(result.skipped),"current_committed_admission":a.stage=="committed","original_external_sixteen_reclassified":False,"source_interval_unchanged":before is not None}
 c.save(OUTPUT/"report.json",c.encoded(report));print(json.dumps(report));raise SystemExit(0 if report["status"]=="PASS" else 1)
if __name__=="__main__":main()
