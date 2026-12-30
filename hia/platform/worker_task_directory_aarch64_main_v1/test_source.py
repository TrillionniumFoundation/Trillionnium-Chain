"""Finite source controls and separate genuine committed-source admission."""
from __future__ import annotations
import argparse,ast,io,json,os,re,shutil,subprocess,sys,tempfile,time,types,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
path=HERE/"contract.py";c=types.ModuleType("current_directory_control_contract");c.__file__=str(path)
exec(compile(path.read_bytes(),str(path),"exec",dont_inherit=True),c.__dict__)
ROOT=Path();PARENT=Path();HEAD="";OUTPUT=Path();CONTEXT=None
def original(name):return c.git(PARENT,"show",c.PARENT+":"+name)
def tree(value):return ast.parse(value)
def selected_methods(raw):
 return {x.name:ast.dump(x,include_attributes=False) for x in ast.walk(tree(raw)) if isinstance(x,ast.FunctionDef) and x.name.startswith("test_")}
def current(name):
 candidate=HERE.parents[2]/name
 return (candidate if candidate.exists() else ROOT/name).read_bytes()
def retained_support_text():
 raw=(HERE/"qualify_ordinary.py").read_bytes()
 node=next(x for x in tree(raw).body if isinstance(x,ast.Assign) and isinstance(x.targets[0],ast.Name) and x.targets[0].id=="RETAINED_SUPPORT_SOURCE")
 return ast.literal_eval(node.value)
class DataControls(unittest.TestCase):
 def test_01_complete_source_and_output_domains(self):
  self.assertEqual(c.SOURCES,tuple(sorted(set(c.SOURCES))));self.assertFalse(set(c.SOURCES)&set(c.OUTPUTS));self.assertEqual(len(c.OUTPUTS),6)
  self.assertTrue(set(c.LEGACY_SOURCES)|set(c.OWN)<=set(c.SOURCES))
 def test_02_exact_finite_owner_and_new_source_scope(self):
  self.assertEqual(len(c.OWN),8);self.assertEqual(len(set(c.OWN)),8)
  self.assertEqual(set(c.SOURCE_MODES),set(c.SOURCES))
  self.assertEqual(c.K_HEAD,"9a6b6b2cd2525c99b25f5790d045c342e989b948")
  self.assertEqual(c.OWNER_PATHS,(c.CRATE+"Cargo.toml",c.CRATE+"build.rs",c.CRATE+"src/command_runtime_exec.rs"))
  value=json.loads((HERE/"source-transition.json").read_bytes());self.assertEqual(c.typed_manifest(value,frozen=False),value)
  draft=dict(value);draft["main_epoch"]={"bytes":0,"sha256":"UNFROZEN"}
  with self.assertRaises(ValueError):c.typed_manifest(draft,frozen=True)
 def test_03_complete_reversible_owner_and_representation_bytes(self):
  data=json.loads(c.git(ROOT,"show",c.K_HEAD+":"+c.PREFIX+"source-transition.json"))
  for name,row in {**data["modified"],**data["derived"]}.items():
   prior=original(row["prior_path"]);current=c.git(ROOT,"show",c.K_HEAD+":"+name)
   self.assertEqual(c.identity(prior),row["prior"]);self.assertEqual(c.apply_edits(prior,row["edits"]),current);self.assertEqual(c.apply_edits(current,row["edits"],True),prior)
  self.assertEqual(c.git(ROOT,"rev-parse",c.K_HEAD+"^{tree}").decode().strip(),c.K_TREE)
 def test_04_original_external_sixteen_keep_external_semantics(self):
  raw=(ROOT/c.NATIVE_PREFIX/"test_source.py").read_bytes();methods=selected_methods(raw)
  self.assertEqual(len(methods),16)
  text=raw.decode();self.assertIn('candidate_source_committed',text);self.assertIn("assertFalse",text)
  self.assertEqual((ROOT/c.NATIVE_PREFIX/"contract.py").read_bytes().count(b'"external-candidate"'),1)
 def test_05_full_retained_scan_and_conversion_names(self):
  raw=original("hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py")
  def assignments(value):
   return {n.targets[0].id:ast.dump(n,include_attributes=False) for n in tree(value).body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
  old=assignments(raw);current=assignments(retained_support_text())
  for name in ("TEST_PREFIX","ADAPTER_TESTS","CONVERSION_TEST","CONVERSION_TESTS"):self.assertEqual(current[name],old[name])
 def test_06_original_j_sixty_five_sources_are_included(self):
  assignments={n.targets[0].id:n.value for n in tree(original(c.OLD_PREFIX+"contract.py")).body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
  names=ast.literal_eval(assignments["SOURCES"]);self.assertEqual(len(names),65);self.assertTrue(set(names)<=set(c.SOURCES))
 def test_07_original_arm_child_fifty_four_sources_are_included(self):
  assignments={n.targets[0].id:n.value for n in tree(original("hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py")).body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
  names=ast.literal_eval(assignments["SOURCES"]);self.assertEqual(len(names),54);self.assertTrue(set(names)<=set(c.SOURCES))
 def test_08_inherited_modes_and_new_modes(self):
  for name in c.LEGACY_SOURCES:self.assertEqual(c.SOURCE_MODES[name],c.LEGACY_SOURCE_MODES[name])
  for name in c.OWN:self.assertEqual(c.SOURCE_MODES[name],0o644)
  for value in c.SOURCE_MODES.values():self.assertIs(type(value),int);self.assertTrue(0<=value<=0o777)
 def test_09_existing_cargo_and_business_body_remain_exact(self):
  cargo=c.CRATE+"Cargo.toml";caller=c.CRATE+"src/command_runtime_exec.rs"
  self.assertEqual((ROOT/cargo).read_bytes(),c.git(ROOT,"show",c.K_HEAD+":"+cargo))
  current=(ROOT/caller).read_text();prior=c.git(ROOT,"show",c.K_HEAD+":"+caller).decode()
  self.assertEqual(current,prior)
  a=prior[prior.index("        fn child_ids("):prior.index("        // The kernel's procfs child list")]
  original_body=original(caller).decode();b=original_body[original_body.index("        fn child_ids("):original_body.index("        // The kernel's procfs child list")]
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
  old=c.git(ROOT,"show",c.K_HEAD+":"+c.PREFIX+"ordinary_support.py");current=retained_support_text()
  def subset(raw):
   return {x.name:ast.dump(x,include_attributes=False) for x in tree(raw).body if isinstance(x,ast.FunctionDef) and x.name!="configure"}
  self.assertEqual(subset(old),subset(current))
  qualifier=(HERE/"qualify_ordinary.py").read_bytes()
  oldq=c.git(ROOT,"show",c.K_HEAD+":"+c.PREFIX+"qualify_ordinary.py")
  for name in ("artifact","loader_controls"):
   def function(raw):return next(ast.dump(x,include_attributes=False) for x in tree(raw).body if isinstance(x,ast.FunctionDef) and x.name==name)
   self.assertEqual(function(oldq),function(qualifier))
 def test_17_rust_loader_full_literal_source_roster(self):
  raw=current(c.CRATE+"build_worker_task_directory_aarch64_main.rs")
  rows=re.findall(rb"const SOURCES: &\[&str\] = &\[(.*?)\];",raw,re.S);self.assertEqual(len(rows),1)
  self.assertEqual(tuple(x.decode() for x in re.findall(rb'"([^"]+)"',rows[0])),c.SOURCES)
  self.assertLess(raw.index(b"validated_archive(root, &CHILD)"),raw.index(b"file.write_all(bytes)"))
  self.assertIn(b"std::io::Read::by_ref(&mut file)",raw)
  self.assertIn(b"MAIN_EPOCH_SHA256",raw);self.assertIn(b"MAIN_EPOCH_BYTES",raw)
 def test_18_generated_binding_uses_actual_rustfmt(self):
  p=HERE/"publish.py";module=types.ModuleType("current_binding_formatter");module.__file__=str(p);exec(compile(p.read_bytes(),str(p),"exec",dont_inherit=True),module.__dict__)
  raw=module.binding_bytes(b"complete archive",b"complete manifest")
  with tempfile.TemporaryDirectory(dir=OUTPUT) as d:
   p=Path(d)/"binding.rs";p.write_bytes(raw);formatter=Path(shutil.which("rustfmt")).resolve(strict=True)
   result=subprocess.run([formatter,"--edition","2021","--check",p],capture_output=True,timeout=120)
   self.assertEqual(result.returncode,0,result.stdout+result.stderr);self.assertEqual(p.read_bytes(),raw)

 def test_22_committed_bootstrap_registration_and_failure_cleanup(self):
  path=HERE/"publish.py";publisher=types.ModuleType("new_main_bootstrap_control");publisher.__file__=str(path)
  exec(compile(path.read_bytes(),str(path),"exec",dont_inherit=True),publisher.__dict__)
  contract_raw=(HERE/"contract.py").read_bytes();manifest_raw=(HERE/"source-transition.json").read_bytes()
  cases=[];label_prefix="_task_directory_committed_contract_"
  with tempfile.TemporaryDirectory(dir=OUTPUT) as d:
   root=Path(d)/"actual-git-fixture";root.mkdir()
   contract_path=root/c.MAIN_PREFIX/"contract.py";contract_path.parent.mkdir(parents=True)
   manifest_path=root/c.MAIN_PREFIX/"source-transition.json";manifest_path.write_bytes(manifest_raw);manifest_path.chmod(0o644)
   def command(args):
    process=subprocess.run(["git","--no-replace-objects","--no-lazy-fetch","-C",str(root),*args],env=c.environment(),capture_output=True,timeout=120)
    self.assertEqual(process.returncode,0,process.stdout+process.stderr);return process.stdout
   command(["init","--quiet"])
   for case,suffix,error_type in (("success",b"",None),("exec-refusal",b"\nraise RuntimeError('bootstrap control exec refusal')\n",RuntimeError),("interval-refusal",b"\nROOT = ROOT / 'wrong-root'\n",ValueError)):
    with self.subTest(case=case):
     contract_path.write_bytes(contract_raw+suffix);contract_path.chmod(0o644)
     command(["add","--",c.MAIN_PREFIX+"contract.py",c.MAIN_PREFIX+"source-transition.json"])
     command(["-c","user.name=TaskDirectory bootstrap control","-c","user.email=task-directory-bootstrap-control@localhost","commit","--quiet","-m",case])
     head=command(["rev-parse","HEAD^{commit}"]).decode().strip()
     self.assertEqual(command(["status","--porcelain=v1","-z","--untracked-files=all"]),b"")
     source_before=c.read(contract_path);manifest_before=c.read(manifest_path)
     prior={name:id(value) for name,value in sys.modules.items() if name.startswith(label_prefix)}
     module=None
     try:
      if error_type is None:
       module=publisher.own_contract(root,head)
       self.assertIs(sys.modules.get(module.__name__),module)
       self.assertTrue(module.__name__.startswith(label_prefix));self.assertNotIn(module.__name__,prior)
       self.assertEqual(Path(module.__file__).resolve(strict=True),contract_path);self.assertEqual(module.ROOT,root)
       observed={name:id(value) for name,value in sys.modules.items() if name.startswith(label_prefix)}
       self.assertEqual(set(observed)-set(prior),{module.__name__})
       self.assertEqual({name:observed[name] for name in prior},prior)
      else:
       with self.assertRaises(error_type):publisher.own_contract(root,head)
       observed={name:id(value) for name,value in sys.modules.items() if name.startswith(label_prefix)}
       self.assertEqual(observed,prior)
      self.assertEqual(c.read(contract_path),source_before);self.assertEqual(c.read(manifest_path),manifest_before)
      self.assertEqual(command(["rev-parse","HEAD^{commit}"]).decode().strip(),head)
      self.assertEqual(command(["status","--porcelain=v1","-z","--untracked-files=all"]),b"")
      cases.append({"case":case,"head":head,"contract":c.identity(source_before[0]),"manifest":c.identity(manifest_before[0]),"successful_module_registered":error_type is None,"failed_module_removed":error_type is not None,"actual_git_fixture_only":True,"main_source_admission_claimed":False})
     finally:
      if module is not None and sys.modules.get(module.__name__) is module:del sys.modules[module.__name__]
   self.assertEqual(len(cases),3)
  c.save(OUTPUT/"committed-bootstrap-registration-controls.json",c.encoded({"status":"PASS","cases":cases,"native_executed":False,"ordinary_executed":False}))

class CommittedControls(unittest.TestCase):
 def test_19_actual_committed_current_and_true_parent(self):
  value=c.context_call(c.capture,CONTEXT,task_directory_parent_root=PARENT)
  self.assertTrue(value["committed_current_sources"]);self.assertTrue(value["genuine_task_directory_ancestor_verified"])
  self.assertEqual(set(value["sources"]),set(c.SOURCES));self.assertEqual(value["genuine_parent"]["original_contract"]["head"],c.PARENT)
  for name in c.OWN:self.assertRegex(value["sources"][name]["git_blob"],r"^[0-9a-f]{40}$")
  c.unchanged(CONTEXT,value,task_directory_parent_root=PARENT)
 def test_20_wrong_real_head_and_root_are_rejected(self):
  wrong=(CONTEXT[0],c.PARENT,*CONTEXT[2:])
  with self.assertRaises(ValueError):c.context_call(c.capture,wrong,task_directory_parent_root=PARENT)
  wrong=(PARENT,c.PARENT,*CONTEXT[2:])
  with self.assertRaises(ValueError):c.context_call(c.capture,wrong,task_directory_parent_root=PARENT)
 def test_21_current_cannot_be_mislabeled_as_historical_parent(self):
  with self.assertRaises(ValueError):c.execution_parent(ROOT,CONTEXT)
  with self.assertRaises(ValueError):c.historical(ROOT)
  real=c.historical(PARENT);self.assertEqual(real["view"]["tree"],c.PARENT_TREE);self.assertEqual(len(real["original_contract"]["sources"]),65)

def main():
 global ROOT,PARENT,HEAD,OUTPUT,CONTEXT
 parser=argparse.ArgumentParser(description=__doc__)
 for name in ("root","head","task-directory-parent-root","stage","output"):parser.add_argument("--"+name,required=True)
 for name in c.CLI_KEYS[2:]:parser.add_argument("--"+name)
 a=parser.parse_args();ROOT,PARENT,HEAD,OUTPUT=Path(a.root),Path(a.task_directory_parent_root),a.head,Path(a.output)
 c.require(a.stage in ("data","committed") and OUTPUT.is_absolute() and OUTPUT.resolve(strict=False)==OUTPUT and not OUTPUT.exists(),"fresh versioned main source-control output")
 OUTPUT.mkdir(mode=0o700)
 CONTEXT=c.parsed_context(a) if a.stage=="committed" else None
 before=c.context_call(c.capture,CONTEXT,task_directory_parent_root=PARENT) if CONTEXT else None
 suite=unittest.TestLoader().loadTestsFromTestCase(DataControls)
 if a.stage=="committed":suite.addTests(unittest.TestLoader().loadTestsFromTestCase(CommittedControls))
 stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
 c.save(OUTPUT/"stderr.raw",stream.getvalue().encode());count=22 if a.stage=="committed" else 19
 if before is not None:c.unchanged(CONTEXT,before,task_directory_parent_root=PARENT)
 report={"status":"PASS" if result.wasSuccessful() and result.testsRun==count and not result.skipped else "FAIL","stage":a.stage,"tests_run":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),"skipped":len(result.skipped),"current_committed_admission":a.stage=="committed","original_external_sixteen_reclassified":False,"old_K_twenty_one_reclassified":False,"source_interval_unchanged":before is not None}
 c.save(OUTPUT/"report.json",c.encoded(report));print(json.dumps(report));raise SystemExit(0 if report["status"]=="PASS" else 1)
if __name__=="__main__":main()
