import importlib,importlib.util,json,os,pathlib,subprocess,sys,tempfile,types,unittest
P=pathlib.Path
HERE=P(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import hia_genuine_graph_domains_v66 as d
import hia_verified_imports_v66 as v
ROOTS={key:P(os.environ["HIA_V66_"+key.upper()+"_ROOT"]).resolve(strict=True)
       for key in("baseline","source_parent","incoming","phase2")}
class HistoricalDomains(unittest.TestCase):
 def test_three_real_domains_and_distinct_genuine_baselines(self):
  got=d.roots(*(ROOTS[k]for k in("baseline","source_parent","incoming","phase2")))
  self.assertEqual(set(got),set(ROOTS))
  for role in("baseline","source_parent","incoming"):
   spec=d.DOMAINS[role];value=d.inspect(role,ROOTS[role],ROOTS[spec["baseline"]])
   self.assertEqual(value["root"]["head"],spec["head"])
   self.assertIs(value["historical_metadata_executed"],False)
   self.assertIs(value["current_merged_qualified"],False)
 def test_swapped_real_roots_are_refused(self):
  with self.assertRaises(ValueError):d.roots(ROOTS["source_parent"],ROOTS["baseline"],ROOTS["incoming"],ROOTS["phase2"])
 def test_phase2_cannot_be_replaced_with_c1(self):
  with self.assertRaises(ValueError):d.roots(ROOTS["baseline"],ROOTS["source_parent"],ROOTS["incoming"],ROOTS["baseline"])
 def test_unknown_domain_is_refused_before_execution(self):
  with self.assertRaises(ValueError):d.inspect("combined-old-v62",ROOTS["incoming"],ROOTS["phase2"])
 def test_boolean_size_cannot_masquerade_as_integer(self):
  row={"bytes":True,"sha256":"0"*64,"git_blob":"0"*40}
  with self.assertRaises(ValueError):d.flattened({"extra":{"source.py":row}})
 def test_unknown_identity_field_is_refused(self):
  row={"bytes":1,"sha256":"0"*64,"git_blob":"0"*40,"mode":420}
  with self.assertRaises(ValueError):d.flattened({"extra":{"source.py":row}})
 def test_duplicate_json_and_nonfinite_values_are_refused(self):
  for raw in(b'{"x":1,"x":1}',b'{"x":NaN}',b'{"x":Infinity}'):
   with self.subTest(raw=raw):
    with self.assertRaises(ValueError):d.strict_json(raw)
 def test_type_sensitive_identity_and_noncanonical_paths(self):
  self.assertFalse(d.same({"flag":False},{"flag":0}))
  for name in("../x","a/../b","a//b","/x","./x","a\x00b"):
   with self.subTest(name=name):
    with self.assertRaises(ValueError):d.relative(name)
class RealGitAndFreshImports(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(prefix="v66-real-git-");self.root=P(self.tmp.name)
  self.env={"PATH":"/usr/bin:/bin","LANG":"C","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null",
            "GIT_OPTIONAL_LOCKS":"0","GIT_NO_REPLACE_OBJECTS":"1","GIT_NO_LAZY_FETCH":"1"}
  self.command("init","-b","feature/chain-hia-v66-control")
  (self.root/"scripts/ci").mkdir(parents=True)
  (self.root/"scripts/ci/domain_fixture.py").write_text("VALUE = 7\n")
  self.command("add","--","scripts/ci/domain_fixture.py")
  self.command("-c","user.name=V66 fixture","-c","user.email=v66-fixture@example.invalid","commit","-m","actual fixture")
  self.head=self.command("rev-parse","HEAD").decode().strip()
 def tearDown(self):self.tmp.cleanup()
 def command(self,*args):
  q=subprocess.run(["/usr/bin/git",*args],cwd=self.root,env=self.env,capture_output=True)
  if q.returncode:raise AssertionError(q.stderr.decode())
  return q.stdout
 def test_changed_working_bytes_and_exec_class_are_refused(self):
  p=self.root/"scripts/ci/domain_fixture.py";d.bound_file(self.root,self.head,"scripts/ci/domain_fixture.py")
  p.write_text("VALUE = 8\n")
  with self.assertRaises(ValueError):d.bound_file(self.root,self.head,"scripts/ci/domain_fixture.py")
  p.write_text("VALUE = 7\n");p.chmod(0o755)
  with self.assertRaises(ValueError):d.bound_file(self.root,self.head,"scripts/ci/domain_fixture.py")
 def test_symlink_and_hardlink_source_are_refused(self):
  p=self.root/"scripts/ci/domain_fixture.py";real=self.root/"body.py";p.rename(real);p.symlink_to(real)
  with self.assertRaises(ValueError):d.bound_file(self.root,self.head,"scripts/ci/domain_fixture.py")
  p.unlink();os.link(real,p)
  with self.assertRaises(ValueError):d.bound_file(self.root,self.head,"scripts/ci/domain_fixture.py")
 def test_stale_module_and_pyc_cannot_replace_current_git_source(self):
  stale=types.ModuleType("domain_fixture");stale.VALUE=999;stale.__file__=str(self.root/"scripts/ci/domain_fixture.py")
  saved=sys.modules.get("domain_fixture");sys.modules["domain_fixture"]=stale
  cache=self.root/"scripts/ci/__pycache__";cache.mkdir()
  (cache/("domain_fixture.cpython-"+str(sys.version_info.major)+str(sys.version_info.minor)+".pyc")).write_bytes(b"not executable source")
  try:
   with v.VerifiedImports(self.root,self.head)as scope:
    mod=importlib.import_module("domain_fixture");self.assertEqual(mod.VALUE,7);self.assertIsNot(mod,stale)
    self.assertIn("scripts/ci/domain_fixture.py",scope.check())
   self.assertIs(sys.modules.get("domain_fixture"),stale)
  finally:
   if saved is None:sys.modules.pop("domain_fixture",None)
   else:sys.modules["domain_fixture"]=saved
 def test_first_import_path_shadow_and_unregistered_source_are_refused(self):
  shadow=self.root/"outside";shadow.mkdir();(shadow/"domain_fixture.py").write_text("VALUE = 999\n")
  (shadow/"unregistered_v66_fixture.py").write_text("VALUE = 999\n")
  sys.path.insert(0,str(shadow))
  try:
   with v.VerifiedImports(self.root,self.head):
    self.assertEqual(importlib.import_module("domain_fixture").VALUE,7)
    with self.assertRaises(ModuleNotFoundError):importlib.import_module("unregistered_v66_fixture")
  finally:sys.path.remove(str(shadow))
 def test_true_head_and_repository_stdlib_shadow_are_refused(self):
  with self.assertRaises(ValueError):v.VerifiedImports(self.root,"0"*40)
  (self.root/"scripts/ci/json.py").write_text("VALUE = 999\n");self.command("add","--","scripts/ci/json.py")
  self.command("-c","user.name=V66 fixture","-c","user.email=v66-fixture@example.invalid","commit","-m","actual shadow fixture")
  with self.assertRaises(ValueError):v.VerifiedImports(self.root,self.command("rev-parse","HEAD").decode().strip())

ALL_ROOTS={role:P(os.environ["HIA_V66_"+argument.upper()]).resolve(strict=True)for role,argument in(
 ("baseline","baseline_root"),("source_parent","source_parent_root"),("incoming","incoming_root"),
 ("publication_parent","publication_parent_root"),("subreaper","subreaper_root"),("T","bounded_root"),
 ("S","arm_child_root"),("D","subreaper_parent_root"),("N","node_parent_root"),("phase2","phase2_root"))}
class GenuineNodeParent(unittest.TestCase):
 def test_all_ten_historical_roots_are_actual_and_independent(self):
  value=d.combined_roots(*(ALL_ROOTS[k]for k in d.ROOT_ORDER))
  self.assertEqual(set(value),set(d.ROOT_ORDER))
  for key in value:
   self.assertEqual((value[key]["head"],value[key]["tree"]),d.ROOT_SPECS[key])
 def test_branch_aliases_and_swapped_current_sources_are_refused(self):
  values=[ALL_ROOTS[k]for k in d.ROOT_ORDER];values[8]=values[7]
  with self.assertRaises(ValueError):d.combined_roots(*values)
  values=[ALL_ROOTS[k]for k in d.ROOT_ORDER];values[5],values[6]=values[6],values[5]
  with self.assertRaises(ValueError):d.combined_roots(*values)
 def test_original_N_data_cannot_claim_current_or_executed_metadata(self):
  bindings=d.combined_roots(*(ALL_ROOTS[k]for k in d.ROOT_ORDER))
  value=d.inspect_node_parent(bindings)
  self.assertEqual(value["root"]["head"],d.NODE_PARENT["head"])
  self.assertEqual(len(value["graph_archive_data"]),12)
  self.assertIs(value["historical_metadata_executed"],False)
  self.assertIs(value["current_combined_qualified"],False)
 def test_original_N_command_uses_its_actual_path_and_all_four_old_roots(self):
  bindings={key:{"root":str(path)}for key,path in ALL_ROOTS.items()}
  argv=d.node_parent_argv(bindings,P(os.environ["HIA_V66_CARGO_HOME"]),P("/external/proof"),"/usr/bin/python3")
  self.assertEqual(argv[3],str(ALL_ROOTS["N"]/d.NODE_READER))
  self.assertEqual(argv[argv.index("--root")+1],str(ALL_ROOTS["N"]))
  self.assertEqual(argv[argv.index("--head")+1],d.NODE_PARENT["head"])
  for role,option in(("baseline","baseline-root"),("source_parent","source-parent-root"),("incoming","incoming-root"),("phase2","phase2-root")):
   self.assertEqual(argv[argv.index("--"+option)+1],str(ALL_ROOTS[role]))
  with tempfile.TemporaryDirectory(prefix="v66-original-output-")as temp:
   top=P(temp).resolve();alias=top/"alias";alias.symlink_to(ALL_ROOTS["N"],target_is_directory=True)
   for path in(alias/"uncreated-historical-proof",top/".." /top.name/"uncreated-historical-proof"):
    with self.subTest(path=str(path)):
     with self.assertRaisesRegex(ValueError,"canonical"):d.run_node_parent(bindings,P(os.environ["HIA_V66_CARGO_HOME"]),path)
    self.assertFalse(path.exists())
 def test_N_source_groups_and_unknown_identity_fields_are_refused(self):
  import copy
  doc=json.loads((ALL_ROOTS["N"]/d.NODE_AUTHORITY).read_bytes());d.node_parent_rows(doc)
  wrong=copy.deepcopy(doc);wrong["source_maps"]["other"]={}
  with self.assertRaises(ValueError):d.node_parent_rows(wrong)
  wrong=copy.deepcopy(doc);name=next(iter(wrong["reader_sources"]));wrong["reader_sources"][name]["bytes"]=True
  with self.assertRaises(ValueError):d.node_parent_rows(wrong)

MAIN_ROOTS={**ALL_ROOTS,"predecessor":P(os.environ["HIA_V66_PREDECESSOR_ROOT"]).resolve(strict=True)}
class MainPredecessorRoleControls(unittest.TestCase):
 def bindings(self):
  return d.main_roots(*(MAIN_ROOTS[k] for k in d.MAIN_ROOT_ORDER))
 def test_all_eleven_actual_roots_include_fixed_source_only_predecessor(self):
  rows=self.bindings()
  self.assertEqual(tuple(rows),d.MAIN_ROOT_ORDER)
  self.assertEqual((rows["predecessor"]["head"],rows["predecessor"]["tree"]),d.PREDECESSOR)
 def test_old_N_receives_exact_original_ten_roles(self):
  rows=self.bindings();projected=d.retained_node_bindings(rows)
  self.assertEqual(set(projected),set(d.ROOT_ORDER))
  self.assertTrue(all(projected[name] is rows[name] for name in d.ROOT_ORDER))
  self.assertNotIn("predecessor",projected)
 def test_predecessor_missing_or_changed_typed_identity_is_refused(self):
  import copy
  rows=self.bindings()
  for key,value in (("head","0"*40),("tree","0"*40),("logical_index",{"bytes":True,"sha256":"0"*64})):
   wrong=copy.deepcopy(rows);wrong["predecessor"][key]=value
   with self.subTest(field=key),self.assertRaises(ValueError):d.retained_node_bindings(wrong)
  wrong=dict(rows);wrong.pop("predecessor")
  with self.assertRaises(ValueError):d.retained_node_bindings(wrong)
 def test_predecessor_alias_and_noncanonical_output_reject_before_execution(self):
  rows=self.bindings();wrong={key:dict(row) for key,row in rows.items()}
  wrong["predecessor"]["root"]=wrong["N"]["root"]
  with self.assertRaises(ValueError):d.retained_node_bindings(wrong)
  with tempfile.TemporaryDirectory(prefix="v66-parent-output-")as temp:
   top=P(temp).resolve();alias=top/"alias";alias.symlink_to(MAIN_ROOTS["predecessor"],target_is_directory=True)
   with self.assertRaisesRegex(ValueError,"canonical"):
    d.run_main_node_parent(rows,P(os.environ["HIA_V66_CARGO_HOME"]),alias/"uncreated")
   self.assertFalse((MAIN_ROOTS["predecessor"]/"uncreated").exists())
