"""Strict ordinary-record comparison and unchanged execution-gate controls."""
from __future__ import annotations
import ast,copy,re,types,unittest
from pathlib import Path
from hia.tests.test_worker_followup_main_publications import (
 ROOT,PREFIX,BRANCHES,source,old_source,functions,definitions,encoded,identity,need)
def reader():
 return definitions("coexist.py",{"re":re,"upstream":types.SimpleNamespace(encoded=encoded)})
def result():
 command={"argv":["/usr/bin/python3","-I","-B","-S","-X",
  "pycache_prefix=/tmp/trnm-combined-carrier-pycache-abcdefgh","-c","original","/tmp/V"],
  "cwd":"/tmp/V","returncode":0,"stdout":identity(b"actual"),"stderr":identity(b""),
  "isolated_bytecode_cache":dict.fromkeys(("created_fresh","empty_before","empty_after","removed_after"),True)}
 value={key:{} for key in ("sources","source_modes","outputs","output_modes","groups","source_epoch","current_physical","genuine_v_physical","genuine_v_verification","bounded_read_verification","aarch64_child_verification")}
 value.update(schema="fixture",status="PASS",head="a"*40,file_count=62,genuine_v_command=command,
  committed_sources_verified=True,committed_outputs_verified=True,native_execution_repeated=False,
  ordinary_worker_execution_qualified=False,whole_chain_native=False)
 return value
class CombinedOrdinaryRoutingControls(unittest.TestCase):
 def test_public_ordinary_roots_and_current_reader_routing(self):
  for file,name in (("coexist.py","verify_existing"),("qualify_ordinary.py","run")):
   fn=functions(source(file))[name];actual={a.arg:d for a,d in zip(fn.args.kwonlyargs,fn.args.kw_defaults)}
   self.assertTrue(set(BRANCHES)<=set(actual));self.assertTrue(all(actual[k] is None for k in BRANCHES))
  raw=source("qualify_ordinary.py").decode()
  self.assertIn("upstream.context_call(current_coexist.verify_existing, context)",raw)
  self.assertIn("upstream.context_output(B,context)",raw)
  self.assertIn("for p in (context[0],*context[2:])",raw)
 def test_complete_original_ordinary_commands_images_and_budgets_remain(self):
  old,new=functions(old_source("qualify_ordinary.py"))["run"],functions(source("qualify_ordinary.py"))["run"]
  def selected(fn):
   return [ast.dump(n,include_attributes=False) for n in ast.walk(fn) if
    isinstance(n,ast.Call) and ast.unparse(n.func) in {"command","images","gate.command_runner","gate.compiler_inputs"}
    and not (ast.unparse(n.func)=="command" and n.args and isinstance(n.args[0],ast.Constant) and n.args[0].value in {"combined-bounded-all-targets","combined-bounded-strict-clippy","combined-directory-all-targets","combined-directory-strict-clippy"})
    or isinstance(n,ast.FunctionDef) and n.name in {"images","command"}]
  self.assertEqual(selected(old),selected(new))
  a,b=functions(old_source("coexist.py")),functions(source("coexist.py"))
  for name in ("exact_rows","merge_rows","group_machine"):
   self.assertEqual(ast.dump(a[name],include_attributes=False),ast.dump(b[name],include_attributes=False))
 def test_only_proven_owned_cache_locator_is_normalized(self):
  r=reader();a=result();b=copy.deepcopy(a)
  b["genuine_v_command"]["argv"][5]="pycache_prefix=/tmp/trnm-combined-carrier-pycache-1234abcd"
  self.assertEqual(encoded(r["binding"](a)),encoded(r["binding"](b)))
  self.assertNotEqual(a,b);self.assertIn("abcdefgh",a["genuine_v_command"]["argv"][5])
  for key in ("head","current_physical","genuine_v_verification","source_epoch"):
   b=copy.deepcopy(a);b[key]={"changed":True}
   self.assertNotEqual(encoded(r["binding"](a)),encoded(r["binding"](b)),key)

 def test_bad_cache_scope_command_or_type_is_refused(self):
  r=reader()
  values=[("returncode",True),("returncode",1),("cwd","relative"),
          ("isolated_bytecode_cache",{"created_fresh":True})]
  for key,v in values:
   a=result();a["genuine_v_command"][key]=v
   with self.subTest(key=key,value=v),self.assertRaises(ValueError):r["binding"](a)
  for value in ("pycache_prefix=/tmp/foreign-abcdefgh","pycache_prefix=relative","--ignored"):
   a=result();a["genuine_v_command"]["argv"][5]=value
   with self.subTest(value=value),self.assertRaises(ValueError):r["binding"](a)
 def test_full_source_and_stream_fields_are_not_dropped(self):
  r=reader();a=result()
  for field in ("current_physical","genuine_v_physical","genuine_v_verification","source_modes","source_epoch"):
   bad=copy.deepcopy(a);del bad[field]
   with self.subTest(field=field),self.assertRaises(ValueError):r["binding"](bad)
  b=copy.deepcopy(a);b["genuine_v_command"]["stdout"]=identity(b"different")
  self.assertNotEqual(encoded(r["binding"](a)),encoded(r["binding"](b)))
  b=copy.deepcopy(a);b["committed_sources_verified"]=1
  self.assertNotEqual(encoded(r["binding"](a)),encoded(r["binding"](b)))
 def test_current_before_after_comparison_remains_type_exact(self):
  raw=source("qualify_ordinary.py").decode()
  self.assertIn("upstream.encoded(current_coexist.binding_v2(before))==upstream.encoded(current_coexist.binding_v2(after))",raw)
  fn=functions(source("coexist.py"))["historical_snapshot"]
  calls=[n for n in ast.walk(fn) if isinstance(n,ast.Call)]
  self.assertTrue(any(ast.unparse(n.func)=="subprocess.run" and any(k.arg=="timeout" and isinstance(k.value,ast.Constant) and k.value.value==240 for k in n.keywords) for n in calls))
  self.assertTrue(any(ast.unparse(n.func)=="h.commit" for n in calls))
class CombinedBoundedOrdinaryControls(unittest.TestCase):
 def test_original_image_function_is_retained_in_full_combination(self):
  run=functions(source("qualify_ordinary.py"))["run"]
  old=next(n for n in ast.walk(run) if isinstance(n,ast.FunctionDef) and n.name=="images")
  new=copy.deepcopy(next(n for n in ast.walk(run) if isinstance(n,ast.FunctionDef) and n.name=="images_with_bounded"))
  class Inverse(ast.NodeTransformer):
   def __init__(self):self.assignments=0;self.fields=0
   def visit_Assign(self,node):
    if len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id=="bounded_proof":
     self.assignments+=1;return None
    return self.generic_visit(node)
   def visit_Dict(self,node):
    self.generic_visit(node);keep=[]
    for key,value in zip(node.keys,node.values):
     if isinstance(key,ast.Constant) and key.value=="complete_bounded_implementation":
      need(isinstance(value,ast.Name) and value.id=="bounded_proof","exact added proof field");self.fields+=1
     else:keep.append((key,value))
    node.keys=[p[0] for p in keep];node.values=[p[1] for p in keep];return node
  inverse=Inverse();new=inverse.visit(new);new.name="images"
  self.assertEqual((inverse.assignments,inverse.fields),(1,1))
  self.assertEqual(ast.dump(new,include_attributes=False),ast.dump(old,include_attributes=False))

 def test_complete_bounded_plus_Sub_child_six_commands_are_explicit(self):
  run=functions(source("qualify_ordinary.py"))["run"]
  wanted={"combined-bounded-all-targets","combined-bounded-strict-clippy"}
  calls=[n for n in ast.walk(run) if isinstance(n,ast.Call) and ast.unparse(n.func)=="command" and n.args and isinstance(n.args[0],ast.Constant) and n.args[0].value in wanted]
  self.assertEqual({n.args[0].value for n in calls},wanted);self.assertEqual(len(calls),2)
  for call in calls:
   keys={k.arg:ast.unparse(k.value) for k in call.keywords}
   self.assertEqual(keys["selected"],"'selfhost'");self.assertEqual(keys["extra"],"combined_profiles")
   self.assertNotIn("timeout",keys)
   self.assertIn("'--all-targets'",ast.unparse(call.args[1]))
  raw=source("qualify_ordinary.py").decode()
  for piece in ('combined_features=[*all_features,"worker-bounded-read-candidate"]',
   'combined_profiles={**all_profiles,bounded_gate.PROFILE:"selfhost"}',
   'combined_required=(*required,*bounded_gate.METHODS)',
   'images_with_bounded("combined-bounded-images",combined_features,combined_profiles)',
   'aarch64_bounded_subreaper_all_six_qualified=False'):
   self.assertIn(piece,raw)

 def test_actual_complete_method_counts_reject_every_skip_category(self):
  scope=definitions("qualify_ordinary.py")
  row={"actual_all_result_summaries":[{"status":"ok","passed":7,"failed":0,"ignored":0,"measured":0,"filtered":0}],
       "rust_execution":{"passed":7,"failed":0,"ignored":0,"filtered":0}}
  self.assertEqual(scope["complete_unfiltered_counts"](row),{"passed":7,"failed":0,"ignored":0,"measured":0,"filtered":0})
  for key in ("failed","ignored","measured","filtered"):
   bad=copy.deepcopy(row);bad["actual_all_result_summaries"][0][key]=1
   with self.subTest(key=key),self.assertRaises(AssertionError):scope["complete_unfiltered_counts"](bad)
  bad=copy.deepcopy(row);bad["actual_all_result_summaries"][0]["measured"]=False
  with self.assertRaises(AssertionError):scope["complete_unfiltered_counts"](bad)
  bad=copy.deepcopy(row);bad["rust_execution"]["passed"]=6
  with self.assertRaises(AssertionError):scope["complete_unfiltered_counts"](bad)

 def test_complete_bounded_step_and_transport_bytes_at_symbols_are_required(self):
  objects=("worker-bounded-read-step.o","worker-bounded-read-transport.o")
  symbols=("trnm_worker_bounded_read_exact_step_hia_v1","trnm_worker_bounded_read_exact_once_v1")
  texts={objects[0]:b"whole-step-implementation",objects[1]:b"full-transport"}
  def offset(raw,wanted):
   p=raw.find(texts[objects[symbols.index(wanted)]])
   return None if p<0 else p
  gate=types.SimpleNamespace(OBJECTS=dict.fromkeys(objects),SYMBOLS=symbols,executable_text=lambda raw:raw,symbol_offset=offset)
  scope=definitions("qualify_ordinary.py",{"bounded_gate":gate,"upstream":types.SimpleNamespace(identity=identity)})
  raw=texts[objects[0]]+b"separation"+texts[objects[1]]
  result=scope["bounded_image_proof"](raw,texts,True,True);self.assertEqual(set(result),set(symbols))
  for bad in (raw[:-1],b"x"+raw[1:],raw+texts[objects[0]]):
   with self.assertRaises(AssertionError):scope["bounded_image_proof"](bad,texts,True,True)
  with self.assertRaises(AssertionError):scope["bounded_image_proof"](raw,texts,False,True)
  with self.assertRaises(AssertionError):scope["bounded_image_proof"](raw,texts,True,False)

 def test_both_new_upstream_results_remain_in_the_typed_ordinary_interval(self):
  r=reader();value=result()
  for name in ("bounded_read_verification","aarch64_child_verification"):
   bad=copy.deepcopy(value);del bad[name]
   with self.assertRaises(ValueError):r["binding"](bad)
   bad=copy.deepcopy(value);bad[name]={"changed":True}
   self.assertNotEqual(encoded(r["binding"](bad)),encoded(r["binding"](value)))

class CurrentMainMixedDirectoryControls(unittest.TestCase):
 def test_new_directory_receipts_are_required_by_complete_binding(self):
  scope=reader();v=result()
  v.update(task_directory_arm_verification={},task_directory_verification={})
  expected=scope["binding_v2"](v)
  for field in ("task_directory_arm_verification","task_directory_verification"):
   bad=copy.deepcopy(v);del bad[field]
   with self.assertRaises(ValueError):scope["binding_v2"](bad)
   bad=copy.deepcopy(v);bad[field]={"changed":True}
   self.assertNotEqual(encoded(expected),encoded(scope["binding_v2"](bad)))
  bad=copy.deepcopy(v);bad["extra_native_role"]={}
  with self.assertRaises(ValueError):scope["binding_v2"](bad)

 def test_current_complete_directory_combination_uses_original_budgets(self):
  run=functions(source("qualify_ordinary.py"))["run"]
  labels={"combined-directory-all-targets","combined-directory-strict-clippy"}
  calls=[n for n in ast.walk(run) if isinstance(n,ast.Call) and ast.unparse(n.func)=="command" and n.args and isinstance(n.args[0],ast.Constant) and n.args[0].value in labels]
  self.assertEqual({n.args[0].value for n in calls},labels);self.assertEqual(len(calls),2)
  for call in calls:
   keys={k.arg:ast.unparse(k.value) for k in call.keywords}
   self.assertEqual(keys["extra"],"directory_profiles");self.assertEqual(keys["selected"],"'selfhost'")
   self.assertNotIn("timeout",keys);self.assertIn("'--all-targets'",ast.unparse(call.args[1]))
  raw=source("qualify_ordinary.py").decode()
  for token in ("directory_features=[*combined_features,task_gate.FEATURE]",
    'directory_profiles={**combined_profiles,task_gate.PROFILE:"selfhost"}',
    "directory_required=(*combined_required,*task_gate.NEW_TESTS)",
    'images_with_bounded("combined-directory-images",directory_features,directory_profiles)',
    'task_directory_artifact_count=bind_task_directory_artifacts(report["artifact_builds"])',
    "aarch64_task_directory_bounded_subreaper_all_six_qualified=False"):
   self.assertIn(token,raw)

 def test_private_and_public_helper_selection_and_typed_flags(self):
  raw=b"whole-private-step--whole-public-transport";step=b"whole-private-step"
  calls=[]
  def private(body):
   calls.append(body);need(body==raw,"complete linked private/transport data")
   return 0
  task=types.SimpleNamespace(private_step_offset=private,c=types.SimpleNamespace(SYMBOL="transport",STEP_SYMBOL="private",TEXT_PINS=(identity(step),identity(b"whole-public-transport"))))
  gate=types.SimpleNamespace(executable_text=lambda body:body,symbol_offset=lambda body,symbol:len(step)+2)
  p=definitions("qualify_ordinary.py",{"task_gate":task,"gate":gate,"upstream":types.SimpleNamespace(identity=identity,encoded=encoded)})
  result=p["task_directory_image_proof"](raw,True,True)
  self.assertEqual(result["private_step_offset"],0);self.assertTrue(result["original_owned_relocation_checked"]);self.assertEqual(calls,[raw])
  for body,selected,worker in ((raw,False,True),(raw,True,False),(raw,1,True),(raw,True,1),(raw[:-1],True,True)):
   with self.assertRaises((ValueError,AssertionError)):p["task_directory_image_proof"](body,selected,worker)

 def test_every_retained_artifact_keeps_its_complete_physical_identity(self):
  import tempfile
  def pin(path):
   s=path.lstat()
   return {**identity(path.read_bytes()),"physical":[s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns]}
  with tempfile.TemporaryDirectory(prefix="trnm-main-mixed-retained-") as tmp:
   directory=Path(tmp);artifacts=[]
   for n in range(4):
    path=directory/str(n);path.write_bytes(("full data "+str(n)).encode())
    artifacts.append({"retained":str(path),"identity":pin(path),"features":["directory"] if n<2 else [],"target":{"kind":["bin"] if n<2 else ["custom-build"]}})
   p=definitions("qualify_ordinary.py",{"pathlib":types.SimpleNamespace(Path=Path),"provenance":types.SimpleNamespace(pin=pin),"task_gate":types.SimpleNamespace(FEATURE="directory"),"upstream":types.SimpleNamespace(identity=identity)})
   called=[]
   p["task_directory_image_proof"]=lambda raw,selected,worker:called.append((raw,selected,worker)) or {"typed_data_only":True}
   self.assertEqual(p["bind_task_directory_artifacts"]([{"artifacts":artifacts}]),4)
   self.assertEqual(len(called),4)
   self.assertTrue(all(v[1:] == (True,True) for v in called[:2]))
   artifacts[0]["identity"]["sha256"]="0"*64
   with self.assertRaises(AssertionError):p["bind_task_directory_artifacts"]([{"artifacts":artifacts}])


if __name__=="__main__":unittest.main()
