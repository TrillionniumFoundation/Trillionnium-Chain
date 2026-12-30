"""Source/data and FD refusal controls for the explicit main task-directory epoch."""
import ast,copy,importlib.util,json,os,re,sys,tempfile,unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
PREFIX="hia/platform/worker_task_directory_main_v1/"
pkg="_task_directory_main_source_controls"
spec=importlib.util.spec_from_file_location(pkg,ROOT/PREFIX/"__init__.py",
 submodule_search_locations=[str(ROOT/PREFIX)])
package=importlib.util.module_from_spec(spec);sys.modules[pkg]=package;spec.loader.exec_module(package)
c=__import__(pkg+".contract",fromlist=["contract"])
DATA_ROOT=Path(os.environ.get("TRNM_TASK_DIRECTORY_TEST_ROOT",str(ROOT)))
def raw(name):return (ROOT/name).read_bytes()
def roster_change(fn):
 tree=ast.parse(raw(PREFIX+"source_roster.py"))
 values={node.targets[0].id:ast.literal_eval(node.value)for node in tree.body if isinstance(node,ast.Assign)}
 fn(values)
 return ("\n".join(k+" = "+repr(v)for k,v in values.items())+"\n").encode()
def reject_roster(test,body):
 with tempfile.TemporaryDirectory(prefix="task-main-roster-")as td:
  p=Path(td)/"source_roster.py";p.write_bytes(body)
  with test.assertRaises(ValueError):c.read_roster(p)

class MainSourceControls(unittest.TestCase):
 def test_full_original_and_current_literal_roster(self):
  self.assertEqual(len(c.RETAINED_SOURCES),65)
  self.assertTrue(set(c.RETAINED_SOURCES)<=set(c.SOURCES))
  self.assertEqual(c.loader_sources(raw(c.LOADER)),c.SOURCES)
  self.assertEqual(set(c.SOURCE_MODES),set(c.SOURCES))
  self.assertEqual(len(c.OWN),11)
 def test_missing_original_source_refuses(self):
  reject_roster(self,roster_change(lambda v:v.update(SOURCES=tuple(n for n in v["SOURCES"]if n!=c.RETAINED_SOURCES[0]))))
 def test_duplicate_source_refuses(self):
  reject_roster(self,roster_change(lambda v:v.update(SOURCES=(*v["SOURCES"],v["SOURCES"][0]))))
 def test_output_in_source_domain_refuses(self):
  reject_roster(self,roster_change(lambda v:v.update(SOURCES=tuple(sorted((*v["SOURCES"],c.HEX))))))
 def test_boolean_mode_alias_refuses(self):
  reject_roster(self,roster_change(lambda v:v["SOURCE_MODES"].update({v["SOURCES"][0]:True})))
 def test_unknown_mode_refuses(self):
  reject_roster(self,roster_change(lambda v:v["SOURCE_MODES"].update({v["SOURCES"][0]:0o700})))
 def test_duplicate_literal_key_refuses(self):
  b=raw(PREFIX+"source_roster.py").replace(b"SOURCE_EPOCH = {",b'SOURCE_EPOCH = {"bytes": 1,',1)
  self.assertNotEqual(b,raw(PREFIX+"source_roster.py"));reject_roster(self,b)
 def test_loader_source_omission_refuses(self):
  b=raw(c.LOADER).replace(('        "'+c.SOURCES[0]+'",\n').encode(),b"",1)
  self.assertNotEqual(b,raw(c.LOADER))
  with self.assertRaises(ValueError):c.loader_sources(b)
 def test_loader_mode_omission_refuses(self):
  b=raw(c.LOADER);m=re.search(rb"const SOURCE_MODES: &\[u32\] = &\[\s*(0o[0-7]{3},)",b)
  self.assertIsNotNone(m)
  changed=b[:m.start(1)]+b[m.end(1):]
  with self.assertRaises(ValueError):c.loader_sources(changed)
 def test_loader_epoch_coupling_is_complete(self):
  b=raw(c.LOADER)
  self.assertIn(b"if *relative == SOURCE_EPOCH_PATH",b)
  self.assertRegex(b,rb"assert_eq!\(\s*source\.len\(\),\s*SOURCE_EPOCH_BYTES,")
  self.assertRegex(b,rb"assert_eq!\(\s*digest\(&source\),\s*SOURCE_EPOCH_SHA256,")
  changed=b.replace(b'const SOURCE_EPOCH_BYTES: usize = ',b'const SOURCE_EPOCH_BYTES: usize = 1 + ',1)
  with self.assertRaises(ValueError):c.loader_sources(changed)
 def test_genuine_K_complete_two_layer_inverse(self):
  b=(DATA_ROOT/c.CALLER).read_bytes()
  self.assertEqual(c.identity(b),c.K_TASK_DIRECTORY_CALLER)
  value=c.task_directory_caller_contract(b)
  self.assertEqual(value,{"original_child_scan_sha256":c.CHILD_SCAN_SHA256,"original_ownership_sha256":c.OWNERSHIP_SHA256})
  with self.assertRaises(ValueError):c.caller_contract(b)
 def test_partial_inverse_still_refuses(self):
  b=(DATA_ROOT/c.CALLER).read_bytes();entry=c.TASK_DIRECTORY_INVERSE[0]
  for row in reversed(entry["edits"]):b=b.replace(row["new"].encode(),row["old"].encode(),1)
  self.assertEqual(c.identity(b),entry["prior"])
  with self.assertRaises(ValueError):c.caller_contract(b)
  with self.assertRaises(ValueError):c.task_directory_caller_contract(b)
 def test_extra_or_changed_owner_bytes_refuse(self):
  b=(DATA_ROOT/c.CALLER).read_bytes()
  for changed in (b+b"\n",b.replace(b"fn reap_one_complete_scan(",b"fn changed_scan(",1)):
   self.assertNotEqual(changed,b)
   with self.assertRaises(ValueError):c.task_directory_caller_contract(changed)
 def test_actual_eleven_roots_are_required(self):
  with self.assertRaises(ValueError):c.context_keywords((Path("/x"),"0"*40))
  with self.assertRaises(ValueError):c.context_keywords((Path("/same"),"0"*40,*([Path("/same")]*10)))
 def test_nonliteral_head_refuses(self):
  with self.assertRaises(ValueError):c.context_keywords((Path("/r0"),"HEAD",*(Path("/r"+str(i))for i in range(1,11))))
 def test_unfrozen_or_foreign_root_refuses_before_products(self):
  with tempfile.TemporaryDirectory(prefix="task-main-context-")as td:
   roots=[Path(td)/str(i)for i in range(11)]
   for p in roots:p.mkdir()
   ctx=(roots[0],"0"*40,*roots[1:])
   with self.assertRaises(ValueError):c.capture(ctx)
 def test_symlink_and_hardlink_refuse(self):
  with tempfile.TemporaryDirectory(prefix="task-main-links-")as td:
   p=Path(td);(p/"body").write_bytes(b"x");(p/"sym").symlink_to(p/"body")
   with self.assertRaises(ValueError):c.read(p/"sym")
   os.link(p/"body",p/"alias")
   with self.assertRaises(ValueError):c.read(p/"body")
 def test_directory_and_oversize_refuse(self):
  with tempfile.TemporaryDirectory(prefix="task-main-files-")as td:
   p=Path(td);(p/"body").write_bytes(b"12345")
   with self.assertRaises(ValueError):c.read(p)
   with self.assertRaises(ValueError):c.read(p/"body",4)
 def test_same_inode_byte_restoration_is_observed(self):
  with tempfile.TemporaryDirectory(prefix="task-main-restore-")as td:
   p=Path(td)/"body";p.write_bytes(b"old");before=c.read(p)
   with p.open("r+b")as f:f.write(b"new");f.flush();os.fsync(f.fileno());f.seek(0);f.write(b"old");f.flush();os.fsync(f.fileno())
   after=c.read(p)
   self.assertEqual(before[0],after[0]);self.assertEqual(before[1]["physical"][1],after[1]["physical"][1])
   self.assertNotEqual(before[1]["physical"],after[1]["physical"])
 def test_original_archive_symbol_index_refusals(self):
  good=bytes.fromhex("000000020000009a00009f1674726e6d5f776f726b65725f7461736b5f6469726563746f72795f737465705f6869615f76310074726e6d5f776f726b65725f7461736b5f6469726563746f72795f6869615f76310000")
  positions={"td_step.o":154,"td_syscalls.o":40726}
  self.assertEqual(c.verify_archive_index(good,positions)["symbols"],[c.STEP_SYMBOL,c.SYMBOL])
  for b in(good[:-1],good+b"\0",good[:-1]+b"x"):
   with self.assertRaises(ValueError):c.verify_archive_index(b,positions)
 def test_foreign_archive_and_ELF_refuse(self):
  for b in(b"",b"!<arch>\n",b"!<arch>\n"+b"x"*60):
   with self.assertRaises((ValueError,UnicodeError)):c.inspect_archive(b)
  for b in(b"",b"\0"*64,b"\x7fELF\x01\x01\x01"+b"\0"*57):
   with self.assertRaises(ValueError):c.sections(b)
 def test_no_legacy_globals_are_rewritten(self):
  forbidden={"old.ROOT","old.native.ROOT","old.SOURCES","old.caller_contract","gate.ROOT","c.ROOT"}
  for name in ("contract.py","native_build.py","publish.py","qualify.py","coexist.py","qualify_ordinary.py"):
   for node in ast.walk(ast.parse(raw(PREFIX+name))):
    if isinstance(node,(ast.Assign,ast.AnnAssign,ast.AugAssign)):
     targets=node.targets if isinstance(node,ast.Assign)else[node.target]
     for target in targets:
      if isinstance(target,ast.Attribute):self.assertNotIn(ast.unparse(target),forbidden)
 def test_static_readers_keep_explicit_source_api_and_false_scope(self):
  for name in("publish.py","coexist.py"):
   tree=ast.parse(raw(PREFIX+name))
   fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=="verify_existing")
   self.assertEqual(len(fn.args.args),7)
   self.assertEqual(tuple(a.arg for a in fn.args.kwonlyargs),c.BRANCH_KEYS)
   self.assertTrue(all(v is None for v in fn.args.kw_defaults))
  co=ast.parse(raw(PREFIX+"coexist.py"))
  fn=next(n for n in co.body if isinstance(n,ast.FunctionDef)and n.name=="verify_existing")
  self.assertEqual(fn.body[-1].value.func.id,"verify_child")
  self.assertIn(b'"ordinary_worker_execution_claimed":False',raw(PREFIX+"coexist.py"))
 def test_full_original_ordinary_obligations_and_budgets_remain(self):
  source=raw(PREFIX+"qualify_ordinary.py")
  for token in(b'"--all-targets"',b'"--locked"',b'"--offline"',b'"-D","warnings"',b'timeout=900',b'timeout=60',
   b'gate.command_runner(output,report,env)',b'for label,features,child in variants:',b'genuine_J_oracle(original_root,context,output)'):
   self.assertIn(token,source)
  leaf=raw(PREFIX+"qualify.py")
  for token in(b'"step_cases":993',b'"ownership_cases":7',b'"original-wrapper"',b'"original-native"',b'timeout=120'):
   self.assertIn(token,leaf)

if __name__=="__main__":unittest.main()
