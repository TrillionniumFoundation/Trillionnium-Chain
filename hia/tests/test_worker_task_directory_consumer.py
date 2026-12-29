"""Finite source/representation admission controls; not native execution."""
import ast,hashlib,json,os,re,tempfile,unittest
from pathlib import Path
from hia.platform.worker_task_directory_consumer_v1 import contract as c
from hia.platform.worker_proc_children_consumer_v1 import publish as old
from hia.platform.worker_proc_children_consumer_v1 import qualify as gate

ROOT=Path(__file__).resolve().parents[2]
def raw(name):return (ROOT/name).read_bytes()
def transition():return json.loads(raw(c.PREFIX+"source-transition.json"))
class SourceControls(unittest.TestCase):
 def test_exact_literal_loader_union(self):
  self.assertEqual(c.literal_roster(raw(c.CRATE+"build_worker_task_directory.rs")),c.SOURCES)
  self.assertTrue(set(old.SOURCES)<=set(c.SOURCES));self.assertEqual(len(old.SOURCES),37)
 def test_loader_roster_omission_refuses(self):
  value=raw(c.CRATE+"build_worker_task_directory.rs").replace(('        "'+c.SOURCES[0]+'",\n').encode(),b"",1)
  with self.assertRaises(ValueError):c.literal_roster(value)
 def test_loader_roster_duplicate_refuses(self):
  value=raw(c.CRATE+"build_worker_task_directory.rs").replace(b"const SOURCES: &[&str] = &[",('const SOURCES: &[&str] = &["'+c.SOURCES[0]+'",').encode(),1)
  with self.assertRaises(ValueError):c.literal_roster(value)
 def test_no_output_in_any_source_roster(self):
  self.assertFalse(set(c.SOURCES)&set(c.OUTPUTS));self.assertEqual(len(c.OUTPUTS),3)
  self.assertFalse(any("native/node_" in n or "node_integrated_source" in n for n in c.SOURCES))
 def test_complete_actual_owner_inverse(self):
  for name,row in transition()["files"].items():
   original=c.git(ROOT,"show",c.BASE+":"+row.get("prior_path",name))
   self.assertEqual(c.identity(original),row["prior"])
   self.assertEqual(c.apply_edits(original,row["edits"]),raw(name))
   self.assertEqual(c.inverse_edits(raw(name),row["edits"]),original)
 def test_extra_owner_change_is_not_hidden(self):
  row=transition()["files"][c.CRATE+"src/command_runtime_exec.rs"]
  modified=raw(c.CRATE+"src/command_runtime_exec.rs").replace(b"worker descendant cleanup deadline",b"changed cleanup deadline",1)
  self.assertNotEqual(modified,raw(c.CRATE+"src/command_runtime_exec.rs"))
  with self.assertRaises(ValueError):c.inverse_edits(modified,row["edits"])
  outside=raw(c.CRATE+"src/command_runtime_exec.rs")+b"\n// foreign owner bytes\n"
  self.assertNotEqual(c.identity(c.inverse_edits(outside,row["edits"])),row["prior"])
 def test_finite_edits_do_not_accept_missing_or_duplicate_anchor(self):
  edits=[{"old":"old","new":"new"}]
  for value in (b"missing",b"old old"):
   with self.assertRaises(ValueError):c.apply_edits(value,edits)
  for value in (b"missing",b"new new"):
   with self.assertRaises(ValueError):c.inverse_edits(value,edits)
 def test_original_guard_rejects_new_scan_and_accepts_real_parent_data(self):
  with self.assertRaises(ValueError):old.caller_contract(raw(old.CALLER))
  prior=c.git(ROOT,"show",c.BASE+":"+old.CALLER)
  self.assertEqual(old.caller_contract(prior)["original_child_scan_sha256"],old.CHILD_SCAN_SHA256)
 def test_old_guard_and_loader_are_unchanged(self):
  for name in (old.PREFIX+"publish.py",old.LOADER):
   self.assertEqual(raw(name),c.git(ROOT,"show",c.BASE+":"+name))
 def test_sixteen_original_scan_methods_are_retained(self):
  name=c.CRATE+"src/command_runtime_proc_children_tests.rs"
  self.assertEqual(raw(name),c.git(ROOT,"show",c.BASE+":"+name))
  methods=re.findall(rb"#\[test\]\s*fn ([A-Za-z0-9_]+)",raw(name))
  self.assertEqual(len(methods),16)
  self.assertEqual({gate.TEST_PREFIX+m.decode() for m in methods},set(gate.ADAPTER_TESTS))
 def test_both_original_conversion_methods_are_retained(self):
  name=c.CRATE+"src/command_runtime_proc_children_hia.rs"
  self.assertEqual(raw(name),c.git(ROOT,"show",c.BASE+":"+name))
  methods=re.findall(rb"#\[test\]\s*fn ([A-Za-z0-9_]+)",raw(name))
  self.assertEqual(len(methods),2)
  self.assertEqual({"command_runtime_exec::native_proc_children::tests::"+m.decode() for m in methods},set(gate.CONVERSION_TESTS))
 def test_independent_hia_leaf_bytes(self):
  for name,pin in c.LEAF_PINS.items():self.assertEqual(c.identity(raw(name)),pin)
 def test_wrapper_has_a_complete_finite_original(self):
  row=transition()["files"][c.PREFIX+"directory.rs"]
  self.assertEqual(row["prior_path"],"trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs")
  self.assertEqual(c.identity(c.inverse_edits(raw(c.PREFIX+"directory.rs"),row["edits"])),row["prior"])
 def test_original_native_and_wrapper_method_counts(self):
  for name,count in (("hia/tests/node_directory_names_native.rs",11),("hia/tests/node_directory_names_wrapper.rs",3)):
   self.assertEqual(raw(name),c.git(ROOT,"show",c.BASE+":"+name))
   self.assertEqual(len(re.findall(rb"#\[test\]\s*fn ",raw(name))),count)
 def test_foreign_root_is_refused_before_any_product(self):
  with tempfile.TemporaryDirectory(prefix="taskdir-root-") as td:
   with self.assertRaises(ValueError):c.capture(Path(td),c.BASE)
 def test_symlink_file_is_refused(self):
  with tempfile.TemporaryDirectory(prefix="taskdir-symlink-") as td:
   p=Path(td);(p/"body").write_bytes(b"x");(p/"alias").symlink_to(p/"body")
   with self.assertRaises(ValueError):c.read(p/"alias")
 def test_hardlink_file_is_refused(self):
  with tempfile.TemporaryDirectory(prefix="taskdir-hardlink-") as td:
   p=Path(td);(p/"body").write_bytes(b"x");os.link(p/"body",p/"alias")
   with self.assertRaises(ValueError):c.read(p/"body")
 def test_bounded_file_extent_is_enforced(self):
  with tempfile.TemporaryDirectory(prefix="taskdir-bound-") as td:
   p=Path(td)/"body";p.write_bytes(b"12345")
   with self.assertRaises(ValueError):c.read(p,4)
 def test_directory_is_not_a_source_file(self):
  with tempfile.TemporaryDirectory(prefix="taskdir-type-") as td:
   with self.assertRaises(ValueError):c.read(Path(td))
 def test_incomplete_or_foreign_archive_refuses(self):
  for value in (b"",b"!<arch>\n",b"!<arch>\n"+b"x"*60):
   with self.assertRaises((ValueError,UnicodeError)):c.inspect_archive(value)
 def test_non_elf_and_wrong_machine_refuse(self):
  for value in (b"",b"\0"*64,b"\x7fELF\x01\x01\x01"+b"\0"*57):
   with self.assertRaises(ValueError):c.sections(value)
 def test_new_coexist_does_not_rewrite_legacy_module_globals(self):
  tree=ast.parse(raw(c.PREFIX+"coexist.py"))
  for node in ast.walk(tree):
   if isinstance(node,(ast.Assign,ast.AnnAssign,ast.AugAssign)):
    targets=node.targets if isinstance(node,ast.Assign) else [node.target]
    for target in targets:
     if isinstance(target,ast.Attribute):
      self.assertNotIn(ast.unparse(target),("old.ROOT","old.native.ROOT","old.SOURCES","old.caller_contract"))
  self.assertIn("old.native.build(",raw(c.PREFIX+"coexist.py").decode())
 def test_original_oracles_are_real_files_not_generated_expected_results(self):
  for name in ("hia/tests/node_directory_names_step.c","hia/tests/node_directory_names_transport.c"):
   self.assertEqual(raw(name),c.git(ROOT,"show",c.BASE+":"+name))
  source=raw(c.PREFIX+"qualify.py")
  for token in (b'"step_cases":993',b'"ownership_cases":7',b'"original-wrapper"',b'"original-native"'):
   self.assertIn(token,source)
 def test_original_budgets_and_full_ordinary_matrix_are_retained(self):
  source=ast.parse(raw(c.PREFIX+"qualify_ordinary.py"))
  commands=[n for n in ast.walk(source) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="command"]
  self.assertTrue(commands)
  for node in commands:
   for kw in node.keywords:
    if kw.arg=="timeout":self.assertIn(ast.literal_eval(kw.value),(60,120))
  self.assertIn(b'command=gate.command_runner(output,report,env)',raw(c.PREFIX+"qualify_ordinary.py"))
  self.assertIn(b'"--all-targets"',raw(c.PREFIX+"qualify_ordinary.py"))
  self.assertIn(b'for label,features,child in variants:',raw(c.PREFIX+"qualify_ordinary.py"))
 def test_actual_gnu_ar_two_symbol_index_and_exact_padding(self):
  actual=bytes.fromhex("000000020000009a00009f1674726e6d5f776f726b65725f7461736b5f6469726563746f72795f737465705f6869615f76310074726e6d5f776f726b65725f7461736b5f6469726563746f72795f6869615f76310000")
  positions={"td_step.o":154,"td_syscalls.o":40726}
  self.assertEqual(c.verify_archive_index(actual,positions),{"symbols":[c.STEP_SYMBOL,c.SYMBOL],"member_offsets":[154,40726]})
  mutations=[actual[:-1],actual+b"\0",actual[:-1]+b"x",b"\0\0\0\3"+actual[4:],actual[:7]+bytes([actual[7]^1])+actual[8:],actual.replace(b"trnm_worker_task_directory_step",b"trnm_worker_task_directory_fake",1)]
  for changed in mutations:
   self.assertNotEqual(changed,actual)
   with self.assertRaises(ValueError):c.verify_archive_index(changed,positions)
if __name__=="__main__":unittest.main()
