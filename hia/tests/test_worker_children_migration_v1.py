"""Finite caller metadata tests; no native execution or whole-chain claim."""
import ast
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from contextlib import contextmanager
ROOT=Path(__file__).resolve().parents[2]
SOURCE_ROOT=Path(os.environ.get("TRNM_WORKER_CHILDREN_REGISTRY_SOURCE_ROOT",str(ROOT))).resolve()
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
relation=load("_test_children_migration_relation",ROOT/"hia/tools/worker_children_migration_v1.py")
checker=load("_test_children_migration_checker",ROOT/"hia/tools/check_migration.py")
def git(*args):
 return subprocess.check_output(["git","--no-replace-objects","--no-lazy-fetch",*args],cwd=SOURCE_ROOT,env=dict(os.environ,GIT_OPTIONAL_LOCKS="0",GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1"),timeout=120)
class WorkerChildrenCallerRelation(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.raw=(ROOT/relation.SIDECAR).read_bytes();cls.value=relation.validate_manifest(cls.raw)
  cls.registry=(ROOT/relation.REGISTRY).read_bytes()
  common=Path(git("rev-parse","--git-common-dir").decode().strip())
  cls.objects=((SOURCE_ROOT/common) if not common.is_absolute() else common)/"objects"
  cls.objects=cls.objects.resolve(strict=True)
  cls.original_checker=git("show",relation.CP7+":hia/tools/check_migration.py")
 @contextmanager
 def fixture(self):
  with tempfile.TemporaryDirectory(prefix="trnm-children-migration-") as temporary:
   root=Path(temporary)
   subprocess.run(["git","init","--quiet",str(root)],check=True,capture_output=True,timeout=120)
   (root/".git/objects/info/alternates").write_text(str(self.objects)+"\n")
   for name in relation.CALLERS:
    target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((SOURCE_ROOT/name).read_bytes());target.chmod(0o644)
   for name,raw in ((relation.REGISTRY,self.registry),(relation.SIDECAR,self.raw)):
    target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);target.chmod(0o644)
   yield root
 def test_actual_fourteen_sources_and_real_commit_objects(self):
  with self.fixture() as root:
   self.assertEqual(relation.validate_relation(root),self.value)
   self.assertEqual(relation.validate_relation(root,json.loads(self.registry)),self.value)
  self.assertEqual(len(relation.CALLERS),14);self.assertEqual(len(relation.RETAINED),7)
  self.assertEqual(relation.external_witnesses(),{relation.OWNER:relation.EXTERNAL})
  self.assertEqual(len(relation.EXTERNAL),7)
 def test_exact_owner_roster_order_and_no_unlisted_callers(self):
  for key in ("caller_extensions","retained_callers"):
   for kind in ("remove","duplicate","reorder","extra"):
    with self.subTest(field=key,kind=kind):
     value=copy.deepcopy(self.value)
     if kind=="remove":value[key].pop()
     elif kind=="duplicate":value[key].append(value[key][0])
     elif kind=="reorder":value[key].reverse()
     else:value[key].append("hia/unregistered.py")
     with self.assertRaises(ValueError):relation.validate_value(value)
  value=copy.deepcopy(self.value);value["component"]="foreign-owner"
  with self.assertRaises(ValueError):relation.validate_value(value)
 def test_source_only_scope_has_no_execution_or_retirement_claim(self):
  for key in relation.SCOPE:
   with self.subTest(field=key):
    value=copy.deepcopy(self.value);old=value["scope"][key]
    value["scope"][key]=(not old) if type(old) is bool else 1
    with self.assertRaises(ValueError):relation.validate_value(value)
  value=copy.deepcopy(self.value);value["scope"]["native_source_count_change"]=False
  with self.assertRaises(ValueError):relation.validate_value(value)
 def test_relation_fields_reference_heads_and_pin_types(self):
  for field in ("unexpected","schema","component"):
   value=copy.deepcopy(self.value);value[field]="changed"
   with self.assertRaises(ValueError):relation.validate_value(value)
  for key in ("commit","tree"):
   value=copy.deepcopy(self.value);value["source_reference"][key]="0"*40
   with self.assertRaises(ValueError):relation.validate_value(value)
  first=relation.CALLERS[0]
  for key,bad in (("bytes",True),("bytes",-1),("sha256","g"*64),("git_blob","z"*40),("git_mode","120000")):
   value=copy.deepcopy(self.value);value["source_reference"]["paths"][first][key]=bad
   with self.assertRaises(ValueError):relation.validate_value(value)
 def test_every_actual_caller_byte_change_is_refused(self):
  with self.fixture() as root:
   for name in relation.CALLERS:
    with self.subTest(source=name):
     path=root/name;raw=path.read_bytes();path.write_bytes(raw+b"\n")
     try:
      with self.assertRaises(ValueError):relation.validate_relation(root)
     finally:path.write_bytes(raw);path.chmod(0o644)
 def test_registry_changes_outside_exact_append_are_refused(self):
  for kind in ("old","remove","extra-owner","scope","repeat"):
   with self.subTest(kind=kind),self.fixture() as root:
    value=json.loads(self.registry)
    if kind=="old":del value["caller_extensions"][relation.OWNER][-14:]
    elif kind=="remove":value["caller_extensions"][relation.OWNER].pop(0)
    elif kind=="extra-owner":value["caller_extensions"]["foreign-owner"]=["hia/unregistered.py"]
    elif kind=="scope":value["whole_chain_native"]=True
    else:value["caller_extensions"][relation.OWNER].append(relation.CALLERS[0])
    (root/relation.REGISTRY).write_bytes(relation.encoded(value))
    with self.assertRaises(ValueError):relation.validate_relation(root)
 def test_sidecar_duplicate_or_modified_bytes_are_refused(self):
  duplicate=b'{"component":"foreign",'+self.raw.lstrip()[1:]
  with self.assertRaisesRegex(ValueError,"duplicate"):relation.validate_manifest(duplicate)
  for raw in (self.raw+b"\n",self.raw.replace(b'"source_registration_only": true',b'"source_registration_only": false')):
   with self.assertRaises(ValueError):relation.validate_manifest(raw)
 def test_symlink_hardlink_and_mode_changes_are_refused(self):
  for kind in ("symlink","hardlink","mode"):
   with self.subTest(kind=kind),self.fixture() as root:
    path=root/relation.CALLERS[0]
    if kind=="symlink":path.rename(root/"moved");path.symlink_to(root/"moved")
    elif kind=="hardlink":os.link(path,root/"alias")
    else:path.chmod(0o600)
    with self.assertRaises(ValueError):relation.validate_relation(root)
 def test_missing_caller_wrong_supplied_registry_and_root_alias(self):
  with self.fixture() as root:
   with self.assertRaises(ValueError):relation.validate_relation(root,{})
   path=root/relation.CALLERS[0];path.unlink()
   with self.assertRaises((ValueError,OSError)):relation.validate_relation(root)
  with self.fixture() as root:
   alias=root/"alias";alias.symlink_to(root,target_is_directory=True)
   with self.assertRaises(ValueError):relation.validate_relation(alias)
 def test_exact_seven_external_witnesses_and_owner(self):
  row={"id":relation.OWNER,"tests":list(relation.RETAINED)+list(relation.CALLERS)}
  self.assertEqual(checker.external_test_witnesses([row]),frozenset(relation.EXTERNAL))
  for name in relation.EXTERNAL:
   with self.subTest(missing=name):
    changed=copy.deepcopy(row);changed["tests"].remove(name)
    with self.assertRaises(ValueError):checker.external_test_witnesses([changed])
  for changed in (dict(row,id="foreign-owner"),dict(row,tests=row["tests"]+["trillionnium/foreign.rs"])):
   with self.assertRaises(ValueError):checker.external_test_witnesses([changed])
 def test_external_native_source_is_still_refused(self):
  row={"id":relation.OWNER,"source":relation.EXTERNAL[0],"tests":list(relation.RETAINED),"node_integration_complete":False}
  with self.assertRaisesRegex(ValueError,"Escaping native source"):
   checker.source_inventory({"components":[row],"native_foundations":[]})
 def test_checker_keeps_all_original_guards_and_exact_admission(self):
  old=ast.parse(self.original_checker);new=ast.parse((ROOT/"hia/tools/check_migration.py").read_bytes())
  old_functions={n.name:n for n in old.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
  new_functions={n.name:n for n in new.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
  self.assertEqual(set(new_functions)-set(old_functions),{"_worker_children_relation"})
  self.assertTrue(set(old_functions)<=set(new_functions))
  for name,before in old_functions.items():
   after=copy.deepcopy(new_functions[name])
   if name=="migration_inventory":
    matches=[n for n in after.body if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call)
             and ast.unparse(n.value)=="_worker_children_relation(root).validate_relation(root, extra)"]
    self.assertEqual(len(matches),1);after.body.remove(matches[0])
   elif name=="external_test_witnesses":
    assignments=[n for n in after.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="authorities" for t in n.targets)]
    self.assertEqual(len(assignments),1);authority=assignments[0].value
    matches=[i for i,(k,v) in enumerate(zip(authority.keys,authority.values))
             if k is None and ast.unparse(v)=="_worker_children_relation(ROOT).external_witnesses()"]
    self.assertEqual(len(matches),1);i=matches[0];del authority.keys[i];del authority.values[i]
   self.assertEqual(ast.dump(after,include_attributes=False),ast.dump(before,include_attributes=False),name)
  def assignments(tree):
   return {ast.dump(n.targets[0],include_attributes=False):n for n in tree.body if isinstance(n,ast.Assign) and len(n.targets)==1}
  original=assignments(old);current=assignments(new)
  self.assertEqual(set(current)-set(original),{"Name(id='_WORKER_CHILDREN_HELPER_ID', ctx=Store())"})
  for name,before in original.items():
   self.assertEqual(ast.dump(current[name],include_attributes=False),ast.dump(before,include_attributes=False),name)
  original_imports=[ast.dump(n,include_attributes=False) for n in old.body if isinstance(n,(ast.Import,ast.ImportFrom))]
  current_imports=[ast.dump(n,include_attributes=False) for n in new.body if isinstance(n,(ast.Import,ast.ImportFrom))]
  self.assertEqual([n for n in current_imports if n!="Import(names=[alias(name='types')])"],original_imports)
 def test_checker_rejects_changed_helper_before_execution(self):
  with tempfile.TemporaryDirectory(prefix="trnm-children-helper-") as temporary:
   root=Path(temporary);path=root/"hia/tools/worker_children_migration_v1.py";path.parent.mkdir(parents=True)
   path.write_bytes((ROOT/"hia/tools/worker_children_migration_v1.py").read_bytes());path.chmod(0o644)
   module=checker._worker_children_relation(root)
   self.assertEqual(module.external_witnesses(),{relation.OWNER:relation.EXTERNAL})
   sentinel=root/"must-not-execute"
   path.write_text("from pathlib import Path\nPath("+repr(str(sentinel))+").write_text('executed')\n")
   with self.assertRaises(ValueError):checker._worker_children_relation(root)
   self.assertFalse(sentinel.exists())
 def test_complete_prior_registry_and_native_counts_are_retained(self):
  prior=relation.parse(git("show",relation.CP7+":"+relation.REGISTRY))
  current=relation.parse(self.registry)
  restored=copy.deepcopy(current);del restored["caller_extensions"][relation.OWNER][-14:]
  self.assertEqual(relation.encoded(restored),relation.encoded(prior))
  self.assertEqual(relation.append_callers(git("show",relation.CP7+":"+relation.REGISTRY),relation.OWNER,relation.CALLERS),self.registry)
  self.assertEqual(current["native_foundations"],prior["native_foundations"])
  self.assertEqual(set(current["caller_extensions"]),set(prior["caller_extensions"]))
  self.assertIs(current["whole_chain_native"],False);self.assertIs(current["production_activation"],False)
if __name__=="__main__":
 unittest.main(verbosity=2)
