"""Combined source and publication interval controls; no native qualification."""
import ast,os,tempfile,types,unittest
from pathlib import Path
from hia.platform.executor_schedule_aarch64_v1 import common as c,publish,qualify_ordinary as ordinary
from hia.platform.executor_schedule_aarch64_v1.source_roster import SOURCES
from hia.platform.executor_profile_aarch64_v1.source_roster import SOURCES as PROFILE_SOURCES
Q_HEAD="42e16ff61772f9da20a30107ad9a5fad71a27790"
P_HEAD="2e91851a66395b62936c2e97aa2bf10bea808a60"
SELF="hia/tests/test_executor_schedule_profile_aarch64_source.py"
PREFIX="hia/platform/executor_schedule_aarch64_v1/"
def functions(raw):
 return {n.name:ast.dump(n,include_attributes=False)for n in ast.parse(raw).body
         if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
def old(name):return c.git(c.ROOT,"show",Q_HEAD+":"+name).decode()
def roster(raw):
 tree=ast.parse(raw)
 return ast.literal_eval(next(n.value for n in tree.body if isinstance(n,ast.Assign)
                         and any(isinstance(t,ast.Name)and t.id=="SOURCES"for t in n.targets)))
class ScheduleProfileCombinedSources(unittest.TestCase):
 def fixture(self,root):
  names=("AGENTS.md",);outputs=ordinary.PROFILE_OUTPUTS;calls=[]
  for index,name in enumerate(outputs):
   p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(("data-only-"+str(index)).encode());p.chmod(0o644)
  def verify(actual,head):
   self.assertEqual(actual,root);calls.append(head)
   return {"sources":{n:c.identity(b"data-only source declaration")for n in names},
           "outputs":{n:c.identity((root/n).read_bytes())for n in outputs}}
  p=types.SimpleNamespace(OUTPUTS=outputs,source_names=lambda actual:names,verify_existing=verify)
  return p,calls
 def test_01_real_ancestry_and_complete_combined_execution_sources(self):
  for head in(Q_HEAD,P_HEAD):c.git(c.ROOT,"merge-base","--is-ancestor",head,"HEAD")
  prior=roster(old(PREFIX+"source_roster.py"))
  self.assertEqual(len(prior),59);self.assertEqual(len(PROFILE_SOURCES),72)
  self.assertEqual(SOURCES,tuple(sorted(set(prior)|set(PROFILE_SOURCES)|{SELF})))
  self.assertEqual(len(SOURCES),106)
  self.assertFalse(set(SOURCES)&set((*publish.OUTPUTS,*ordinary.PROFILE_OUTPUTS)))
 def test_02_literal_loader_rejects_every_missing_or_duplicate_new_source(self):
  prior=set(roster(old(PREFIX+"source_roster.py")));added=set(SOURCES)-prior
  self.assertEqual(len(added),47);self.assertEqual(publish.source_names(c.ROOT),SOURCES)
  raw=c.read_file(c.ROOT/publish.LOADER)
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);path=root/publish.LOADER;path.parent.mkdir(parents=True)
   for name in sorted(added):
    row=('    "'+name+'",\n').encode();self.assertEqual(raw.count(row),1)
    for changed in(raw.replace(row,b"",1),raw.replace(row,row+row,1)):
     path.write_bytes(changed)
     with self.assertRaisesRegex(ValueError,"exact complete ARM source roster"):
      publish.source_names(root)
 def test_03_original_schedule_controls_and_native_freezer_unchanged(self):
  for name in("hia/tests/test_executor_schedule_aarch64_source.py",PREFIX+"qualify.py",PREFIX+"freeze_image.py"):
   self.assertEqual(c.read_file(c.ROOT/name),old(name).encode(),name)
 def test_04_original_ordinary_commands_and_budgets_unchanged(self):
  before=ast.parse(old(PREFIX+"qualify_ordinary.py"));after=ast.parse(c.read_file(c.ROOT/(PREFIX+"qualify_ordinary.py")))
  bf={n.name:n for n in before.body if isinstance(n,ast.FunctionDef)}
  af={n.name:n for n in after.body if isinstance(n,ast.FunctionDef)}
  for name in("loader_controls","ordinary_consumers"):
   self.assertEqual(ast.dump(af[name],include_attributes=False),ast.dump(bf[name],include_attributes=False))
  def nested_command(tree):
   return ast.dump(next(n for n in ast.walk(tree)if isinstance(n,ast.FunctionDef)and n.name=="command"),include_attributes=False)
  self.assertEqual(nested_command(af["run"]),nested_command(bf["run"]))
  def calls(tree):
   return [ast.dump(n,include_attributes=False)for n in ast.walk(tree)if isinstance(n,ast.Call)
           and isinstance(n.func,ast.Name)and n.func.id=="command"]
  self.assertEqual(calls(af["run"]),calls(bf["run"]))
 def test_05_companion_captures_all_three_complete_file_states(self):
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);p,calls=self.fixture(root)
   first=ordinary.companion_publication(root,"data-control-head",p)
   self.assertEqual(first,ordinary.companion_publication(root,"data-control-head",p))
   self.assertEqual(calls,["data-control-head"]*2)
   self.assertEqual(tuple(first["output_states"]),ordinary.PROFILE_OUTPUTS)
   for row in first["output_states"].values():
    self.assertEqual(row["mode"],0o644);self.assertEqual(len(row["physical"]),9)
 def test_06_self_consistent_companion_content_change_fails_interval(self):
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);p,_=self.fixture(root)
   before=ordinary.companion_publication(root,"data-control-head",p)
   path=root/ordinary.PROFILE_OUTPUTS[0];path.write_bytes(path.read_bytes()+b"changed")
   after=ordinary.companion_publication(root,"data-control-head",p)
   with self.assertRaisesRegex(ValueError,"complete companion publication interval changed"):
    c.need(after==before,"complete companion publication interval changed")
 def test_07_same_bytes_replacement_fails_full_physical_interval(self):
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);p,_=self.fixture(root)
   before=ordinary.companion_publication(root,"data-control-head",p)
   path=root/ordinary.PROFILE_OUTPUTS[1];replacement=path.with_name("owned-replacement")
   replacement.write_bytes(path.read_bytes());replacement.chmod(0o644);replacement.replace(path)
   after=ordinary.companion_publication(root,"data-control-head",p)
   self.assertEqual(before["publication"],after["publication"])
   self.assertNotEqual(before["output_states"],after["output_states"])
 def test_08_noncanonical_mode_symlink_and_hardlink_rejected(self):
  for case in("mode","symlink","hardlink"):
   with self.subTest(case=case),tempfile.TemporaryDirectory()as d:
    root=Path(d);p,_=self.fixture(root);path=root/ordinary.PROFILE_OUTPUTS[0]
    if case=="mode":path.chmod(0o755)
    elif case=="symlink":
     target=path.with_name("owned-target");target.write_bytes(path.read_bytes());path.unlink();path.symlink_to(target)
    else:os.link(path,path.with_name("owned-extra-link"))
    with self.assertRaises(ValueError):ordinary.companion_publication(root,"data-control-head",p)
 def test_09_incomplete_and_undeclared_companion_maps_rejected(self):
  for case in("source","duplicate","outputs","map","identity"):
   with self.subTest(case=case),tempfile.TemporaryDirectory()as d:
    root=Path(d);p,_=self.fixture(root);verify=p.verify_existing
    if case=="source":p.source_names=lambda actual:("foreign/source.py",)
    elif case=="duplicate":p.source_names=lambda actual:("AGENTS.md","AGENTS.md")
    elif case=="outputs":p.OUTPUTS=p.OUTPUTS[:-1]
    else:
     def changed(actual,head):
      value=verify(actual,head)
      if case=="map":value["outputs"].pop(ordinary.PROFILE_OUTPUTS[-1])
      else:value["outputs"][ordinary.PROFILE_OUTPUTS[0]]=c.identity(b"wrong")
      return value
     p.verify_existing=changed
    with self.assertRaises(ValueError):ordinary.companion_publication(root,"data-control-head",p)
 def test_10_companion_checks_are_guarded_by_actual_profile_request(self):
  tree=ast.parse(c.read_file(c.ROOT/(PREFIX+"qualify_ordinary.py")))
  run=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=="run")
  entered=[n for n in ast.walk(run)if isinstance(n,ast.If)and isinstance(n.test,ast.Name)and n.test.id=="with_profile"]
  self.assertEqual(len(entered),1)
  self.assertEqual(sum(isinstance(n,ast.ImportFrom)and n.module=="hia.platform.executor_profile_aarch64_v1"
                       for n in ast.walk(entered[0])),1)
  final=next(n for n in run.body if isinstance(n,ast.Try)).finalbody
  calls=[n for block in final for n in ast.walk(block)if isinstance(n,ast.Call)
         and isinstance(n.func,ast.Name)and n.func.id=="companion_publication"]
  self.assertEqual(len(calls),1)
  self.assertIn("source_interval_unchanged",ast.unparse(ast.Module(body=final,type_ignores=[])))
if __name__=="__main__":unittest.main()
