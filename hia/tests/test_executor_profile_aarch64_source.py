"""Finite data and retained-source controls; never native/ordinary qualification."""
import ast,hashlib,json,os,re,struct,tempfile,unittest
from pathlib import Path
from hia.platform.executor_profile_aarch64_v1 import common as c,build as b,borrowed_extents as ext,publish,qualify,original_oracle
from hia.platform.executor_profile_aarch64_v1.source_roster import SOURCES
class ProfileAarch64SourceTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.retained=Path(os.environ.get("TRNM_PROFILE_RETAINED_SOURCE_ROOT",str(c.ROOT)))
 def old(self,name):return (self.retained/name).read_text()
 def current(self,name):return c.read_file(c.ROOT/name).decode()
 def functions(self,text):
  return {n.name:ast.dump(n,include_attributes=False)for n in ast.parse(text).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
 def sample(self):
  return {"archive":{"bytes":4096,"sha256":"1"*64},"object":{"bytes":3072,"sha256":"2"*64},"core_sha256":b.CORE_SHA256}
 def test_01_actual_module_origin(self):
  self.assertEqual(Path(c.__file__).resolve(),c.ROOT/"hia/platform/executor_profile_aarch64_v1/common.py")
  self.assertEqual(Path(ext.__file__).resolve(),c.ROOT/ext.SELF)
 def test_02_entry_derivation_retains_original_emitter(self):
  old=self.old("hia/platform/worker_decisions_aarch64_v1/borrowed_extents.py")
  new=self.current(ext.SELF).replace("GroupingProfile-only","Decisions-only").replace("executor-profile","worker-decisions").replace("executor_profile_aarch64_v1","worker_decisions_aarch64_v1")
  new=new.replace("from . import common as support","from hia.platform.worker_clock_aarch64_v1 import static_build as support").replace("from . import elf_binding as elf","from hia.platform.worker_process_aarch64_v1 import elf_binding as elf")
  self.assertEqual(ast.dump(ast.parse(new)),ast.dump(ast.parse(old)))
 def test_03_original_hia_and_log_sources(self):
  for name,pin in b.SOURCE_PINS.items():self.assertEqual(hashlib.sha256((self.retained/name).read_bytes()).hexdigest(),pin,name)
 def test_04_original_corpus_and_pure_comparisons(self):
  old=self.functions(self.old("hia/platform/executor_profile_native_v1/qualify.py"));new=self.functions(self.current(b.PREFIX+"qualify.py"))
  for name in("Commands","profiles","frame","status","cases","request","parse_reply","parse_original","original_math_environment"):self.assertEqual(new[name],old[name],name)
 def test_05_six_consumers_original_argv_budgets(self):
  old=self.old("hia/platform/executor_profile_native_v1/qualify.py").replace("trnm_executor_profile_v1","trnm_executor_profile_aarch64_v1")
  self.assertEqual(self.functions(old)["compile_consumers"],self.functions(self.current(b.PREFIX+"qualify.py"))["compile_consumers"])
 def test_06_genuine_original_oracle_functions(self):
  self.assertEqual(self.functions(self.old("hia/platform/executor_profile_native_v1/original_oracle.py")),self.functions(self.current(b.PREFIX+"original_oracle.py")))
 def test_07_bridge_only_changes_public_symbol(self):
  old=self.old("hia/platform/executor_profile_native_v1/bridge.rs")
  self.assertEqual(self.current(b.PREFIX+"bridge.rs").replace("trnm_executor_profile_aarch64_hia_v1","trnm_executor_profile_hia_v1"),old)
 def test_08_fifty_ordinary_methods_overflow_retained(self):
  old=self.old("trillionnium/crates/trnm-executor/src/profile_native.rs")
  new=self.current("trillionnium/crates/trnm-executor/src/profile_aarch64_native.rs").replace("executor_profile_aarch64_v1/bridge.rs","executor_profile_native_v1/bridge.rs")
  self.assertEqual(new,old);self.assertEqual(len(re.findall(r"pub fn \w+\(&self\)",new)),50)
 def test_09_original_four_configurations(self):
  self.assertEqual(original_oracle.CONFIGS,(("debug","0","on","on"),("release","3","off","off"),("debug-wrapping","0","on","off"),("release-checked","3","off","on")))
 def test_10_complete_profile_case_matrix(self):
  values=qualify.profiles();rows=qualify.cases(values)
  self.assertEqual(sum("profile"in row for row in rows),len(values)*50*2);self.assertGreater(len(rows),len(values)*100+512)
 def test_11_binding_roundtrip_scope(self):
  value=self.sample();raw=publish.binding_bytes(value);self.assertEqual(publish.parse_binding(raw),value)
  self.assertIn(b"ORDINARY_QUALIFIED: bool = false;",raw);self.assertIn(b"SCHEDULE_CO_SELECTION_QUALIFIED: bool = false;",raw)
 def test_12_binding_mutations_refused(self):
  raw=publish.binding_bytes(self.sample())
  for data in(raw+b"\n",raw.replace(b"false;",b"true;",1),raw.replace(b"50;",b"49;",1),raw.replace(b"4096;",b"04096;",1),raw.replace(b'"'+b"1"*64+b'"',b'"'+b"A"*64+b'"',1)):
   with self.subTest(data=data[:80]),self.assertRaises(ValueError):publish.parse_binding(data)
 def test_13_literal_source_roster_no_cycle(self):
  self.assertEqual(publish.source_names(c.ROOT),SOURCES);self.assertFalse(set(SOURCES)&set(publish.OUTPUTS));self.assertEqual(SOURCES,tuple(sorted(set(SOURCES))))
 def test_14_output_link_and_parent_boundaries(self):
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);real=root/"real";real.mkdir();link=root/"link";link.symlink_to(real,target_is_directory=True)
   for p in(real,link/"new",real/".."/"new",c.ROOT/"inside"):
    with self.assertRaises(ValueError):b.fresh_output(p)
   self.assertFalse((real/"new").exists())
 def test_15_descriptor_link_hardlink_refusals(self):
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);p=root/"regular";p.write_bytes(b"ok");self.assertEqual(c.read(p)[0],b"ok")
   link=root/"link";link.symlink_to(p)
   with self.assertRaises(ValueError):c.read_file(link)
   os.link(p,root/"hard")
   with self.assertRaises(ValueError):c.read_file(p)
 def test_16_no_synthetic_commit_admission(self):
  with tempfile.TemporaryDirectory()as d:
   with self.assertRaises(ValueError):c.snapshot(Path(d))
 def test_17_wrong_compiler_before_output(self):
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);p=root/"not-compiler";p.write_bytes(b"x");out=root/"output"
   with self.assertRaisesRegex(ValueError,"compiler identity"):b.build(out,p)
   self.assertFalse(out.exists())
 def test_18_unqualified_archive_identity_rejected(self):
  for raw in(b"",b"not-ELF",b"!<arch>\n",bytes(200)):
   with self.assertRaisesRegex(ValueError,"archive identity"):b.inspect_archive(raw,self.sample())
 def test_19_exact_archive_index_extent(self):
  def header(name,n,mode="0"):
   return (name.ljust(16)+"0".ljust(12)+"0".ljust(6)+"0".ljust(6)+mode.ljust(8)+str(n).ljust(10)+"\x60\n").encode()
  obj=b"not-native-data-only";length=8+len(b.SYMBOL)+1;length+=(length&1)
  offset=8+60+length;index=struct.pack(">II",1,offset)+b.SYMBOL.encode()+b"\0";index+=b"\0"*(length-len(index))
  archive=b"!<arch>\n"+header("/",len(index))+index+header("profile.o/",len(obj),"644")+obj+(b"\n"if len(obj)&1 else b"")
  self.assertEqual(b.archive_member(archive),obj)
  for pos in(8+60+3,8+60+7,8+60+8):
   bad=bytearray(archive);bad[pos]^=1
   with self.assertRaises(ValueError):b.archive_member(bad)
 def test_20_profile_only_scope(self):
  text=self.current(b.PREFIX+"qualify_ordinary.py")
  self.assertNotIn("schedule_publish",text);self.assertNotIn("inspect_schedule_image",text);self.assertNotIn("hia-schedule-native",text)
  self.assertIn("schedule_co_selection_qualified=False",text);self.assertIn("ARM_PROFILE_ONLY_50_FOUR_CONFIGURATIONS_EXACT_PASS",text)
  loops=[n for n in ast.walk(ast.parse(text))if isinstance(n,ast.For)and isinstance(n.target,ast.Name)and n.target.id=="key"and isinstance(n.iter,ast.Tuple)]
  self.assertEqual(len(loops),1);self.assertIn("TRNM_EXECUTOR_SCHEDULE_AARCH64",ast.literal_eval(loops[0].iter))
 def test_21_all_new_python_parse(self):
  names=[n for n in SOURCES if n.endswith(".py")and "executor_profile_aarch64"in n];self.assertGreaterEqual(len(names),10)
  for name in names:ast.parse(self.current(name),filename=name)
 def test_22_original_status_precedence(self):
  good=qualify.frame(0,0,[0]*17)
  self.assertEqual(qualify.status(good[:-1],0,0),1);self.assertEqual(qualify.status(b"BADMAGIC"+good[8:],0,0),2)
  self.assertEqual(qualify.status(qualify.frame(50,2,[0]*17),0,0),3);self.assertEqual(qualify.status(qualify.frame(50,2,[0]*17),24,2048),4)
  self.assertEqual(qualify.status(qualify.frame(0,2,[0]*17),24,2048),5)
 def test_23_original_overflow_metric_local(self):
  words=[0]*17;words[12]=(1<<64)-1;words[14]=1
  self.assertEqual(qualify.status(qualify.frame(38,1,words),24,2048),6);self.assertEqual(qualify.status(qualify.frame(0,1,words),24,2048),0)
  self.assertEqual(qualify.status(qualify.frame(38,0,words),24,2048),0)
 def test_24_eight_native_three_typed_cases(self):
  old=ast.parse(self.old("hia/tests/test_executor_profile_native.py"));newtext=self.current("hia/tests/test_executor_profile_aarch64_native.py");new=ast.parse(newtext)
  methods=lambda tree:{n.name for n in ast.walk(tree)if isinstance(n,ast.FunctionDef)and n.name.startswith("test_")}
  self.assertEqual(methods(old),methods(new));self.assertEqual(len(methods(new)),8);self.assertEqual(newtext.count("#[test]"),3)
  for i in range(4):self.assertIn("ACTUAL_ARM_ORIGINAL_"+str(i),newtext)
  self.assertNotIn("0xc42a40c4caf19c51",newtext);self.assertNotIn("0xc443dfd149d46067",newtext)
 def test_25_transaction_all_publication_controls(self):
  old=self.functions(self.old("hia/platform/executor_profile_native_v1/publish.py"));new=self.functions(self.current(b.PREFIX+"publish.py"))
  for name in("historical_owner","output_state","previous_files","atomic_bytes","install_files"):self.assertEqual(new[name],old[name],name)
  methods=lambda text:{n.name for n in ast.walk(ast.parse(text))if isinstance(n,ast.FunctionDef)and n.name.startswith("test_")}
  old_methods=methods(self.old("hia/tests/test_executor_profile_native_publication.py"));new_methods=methods(self.current("hia/tests/test_executor_profile_aarch64_publication.py"))
  self.assertTrue(old_methods<=new_methods);self.assertEqual(new_methods-old_methods,{"test_self_consistent_all_three_products_rejected_by_source_owned_pin"})
 def test_26_actual_slice_not_one_mib_policy(self):
  x=ext.entry_contract();self.assertEqual(x["length_representation_max"],(1<<63)-1);self.assertIsNone(x["fixed_business_input_cap"])
  self.assertFalse(x["pointer_provenance_or_allocation_liveness_proved"])
  self.assertEqual(x["guard_statuses"],{"extent":0x80000001,"null":0x80000002,"address":0x80000003,"alias":0x80000004})
  self.assertIn("(1u<<20)+1",self.current(b.PREFIX+"extent_probe.c"))
 def test_27_explicit_image_phase(self):
  from hia.platform.executor_profile_aarch64_v1 import image_identity as image
  if image.STATUS=="UNFROZEN":
   with self.assertRaisesRegex(ValueError,"not frozen"):image.qualified()
  else:
   value=image.qualified();self.assertEqual(set(value),{"archive","object"})
   self.assertRegex(image.SOURCE_HEAD,"^[0-9a-f]{40}$")
   for row in value.values():self.assertGreater(row["bytes"],0);self.assertRegex(row["sha256"],"^[0-9a-f]{64}$")
 def test_28_ordinary_source_admission_is_not_shadowed(self):
  from hia.platform.executor_profile_aarch64_v1 import qualify_ordinary as ordinary
  self.assertIs(ordinary.admission_common,c)
  self.assertNotIn("admission_common",ordinary.run.__code__.co_varnames)
  tree=ast.parse(self.current(b.PREFIX+"qualify_ordinary.py"))
  calls=[n for n in ast.walk(tree)if isinstance(n,ast.Call)and n.args and isinstance(n.args[0],ast.Constant)and n.args[0].value=="cargo-default-clippy"]
  self.assertEqual(len(calls),1);row=calls[0]
  self.assertNotIn("--features",ast.literal_eval(row.args[1]))
  kwargs={kw.arg:kw.value for kw in row.keywords}
  self.assertEqual(ast.dump(kwargs["env"]),ast.dump(ast.Name(id="default_env",ctx=ast.Load())))
  self.assertEqual(ast.literal_eval(kwargs["timeout"]),900)
 def stream_fixture(self,root,with_input):
  folder=root/"commands"/"001-original-observer";folder.mkdir(parents=True)
  row={"name":folder.name,"argv":["/bin/true"],"cwd":str(c.ROOT),"timeout":120,"returncode":0}
  for key,raw in(("stdout",b"actual stdout"),("stderr",b"actual stderr"),*([("stdin",b"actual request")]if with_input else[])):
   (folder/(key+".raw")).write_bytes(raw);row[key]=c.identity(raw)
  (folder/"command.json").write_bytes(c.encoded(row));return folder,row
 def test_29_freezer_reads_actual_request_stream(self):
  from hia.platform.executor_profile_aarch64_v1 import freeze_image
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);folder,row=self.stream_fixture(root,True)
   observed=freeze_image.command_streams(root,[row])
   self.assertEqual(observed,[{"name":row["name"],"streams":{s:row[s]for s in("stdout","stderr","stdin")}}])
   (folder/"stdin.raw").write_bytes(b"mutated request")
   with self.assertRaisesRegex(ValueError,"command stream: stdin"):freeze_image.command_streams(root,[row])
 def test_30_freezer_complete_record_and_command_roster(self):
  from hia.platform.executor_profile_aarch64_v1 import freeze_image
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);folder,row=self.stream_fixture(root,False)
   self.assertEqual(len(freeze_image.command_streams(root,[row])),1)
   (folder/"stdin.raw").write_bytes(b"undeclared input")
   with self.assertRaisesRegex(ValueError,"command file roster"):freeze_image.command_streams(root,[row])
   (folder/"stdin.raw").unlink()
   (folder/"command.json").write_bytes(c.encoded(dict(row,timeout=121)))
   with self.assertRaisesRegex(ValueError,"command record"):freeze_image.command_streams(root,[row])
   (folder/"command.json").write_bytes(c.encoded(row))
   with self.assertRaisesRegex(ValueError,"unique canonical"):freeze_image.command_streams(root,[row,row])
   with self.assertRaisesRegex(ValueError,"unique canonical"):freeze_image.command_streams(root,[dict(row,name="../escape")])
 def test_31_both_production_paths_bootstrap_fixed_compiler_before_emitter(self):
  build_tree=ast.parse(self.current(b.PREFIX+"build.py"));freeze_tree=ast.parse(self.current(b.PREFIX+"freeze_image.py"))
  for tree,owner,emitter in((build_tree,"build","build"),(freeze_tree,"prepare","verify_emission")):
   fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name==owner)
   api_calls=[n for n in ast.walk(fn)if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and n.func.attr=="compiler_api"]
   emission=[n for n in ast.walk(fn)if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and n.func.attr==emitter and isinstance(n.func.value,ast.Attribute)and n.func.value.attr=="borrowed_extents"]
   if owner=="build":emission=[n for n in ast.walk(fn)if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and n.func.attr=="build"and isinstance(n.func.value,ast.Name)and n.func.value.id=="borrowed_extents"]
   self.assertEqual(len(api_calls),1);self.assertEqual(len(emission),1);self.assertLess(api_calls[0].lineno,emission[0].lineno)
   self.assertEqual(ast.dump(api_calls[0].args[0]),ast.dump(ast.Name(id="compiler",ctx=ast.Load())))
  common_tree=ast.parse(self.current(b.PREFIX+"common.py"))
  bootstrap=next(n for n in common_tree.body if isinstance(n,ast.FunctionDef)and n.name=="compiler_api")
  calls=[n.func.attr for n in ast.walk(bootstrap)if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)]
  self.assertEqual(calls,["_direct_target_contract","_direct_target_checkout"])

 def contract_fixture(self):
  expected=[
   {"name":"001-preflight","argv":["bash","scripts/project-preflight.sh","--dev"],"cwd":str(c.ROOT),"timeout":120,"environment":{"PATH":"/usr/bin:/bin"}},
   {"name":"002-actual-original-debug","argv":["/data/original-debug"],"cwd":str(c.ROOT),"timeout":240,
    "environment":{"PATH":"/usr/bin:/bin"},"stdin":c.identity(b"complete method input")}]
  rows=[]
  for item in expected:
   row={key:item[key]for key in("name","argv","cwd","timeout")}
   if "stdin"in item:row["stdin"]=item["stdin"]
   row.update(returncode=0,stdout=c.identity(b"full stdout"),stderr=c.identity(b""))
   rows.append(row)
  return rows,expected
 def test_32_complete_contract_rejects_empty_omitted_duplicate_reordered(self):
  from hia.platform.executor_profile_aarch64_v1 import freeze_image as freeze
  rows,expected=self.contract_fixture();freeze.validate_command_plan(rows,expected)
  for bad in([],rows[:1],[rows[0],rows[0]],list(reversed(rows)),rows+[rows[-1]]):
   with self.subTest(names=[r["name"]for r in bad]),self.assertRaisesRegex(ValueError,"ordered qualification"):
    freeze.validate_command_plan(bad,expected)
 def test_33_exact_argv_cwd_budget_and_result_are_required(self):
  import copy
  from hia.platform.executor_profile_aarch64_v1 import freeze_image as freeze
  rows,expected=self.contract_fixture()
  for key,value in(("argv",["/bin/true"]),("cwd","/foreign"),("timeout",241),("timeout",True),("returncode",1),("returncode",False)):
   bad=copy.deepcopy(rows);bad[1][key]=value
   with self.subTest(key=key,value=value),self.assertRaises(ValueError):freeze.validate_command_plan(bad,expected)
 def test_34_complete_original_input_presence_and_identity(self):
  import copy
  from hia.platform.executor_profile_aarch64_v1 import freeze_image as freeze
  rows,expected=self.contract_fixture()
  variants=[]
  bad=copy.deepcopy(rows);del bad[1]["stdin"];variants.append(bad)
  bad=copy.deepcopy(rows);bad[0]["stdin"]=c.identity(b"injected");variants.append(bad)
  bad=copy.deepcopy(rows);bad[1]["stdin"]=c.identity(b"truncated");variants.append(bad)
  for bad in variants:
   with self.assertRaises(ValueError):freeze.validate_command_plan(bad,expected)
 def test_35_actual_cpp_command_name_and_streams(self):
  from hia.platform.executor_profile_aarch64_v1 import freeze_image as freeze
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);folder,row=self.stream_fixture(root,True)
   target=folder.with_name("001-c++17-O0-000000");folder.rename(target);row["name"]=target.name
   (target/"command.json").write_bytes(c.encoded(row))
   self.assertEqual(freeze.command_streams(root,[row])[0]["name"],target.name)
   for bad in("001-../escape","001-a/b","001-a\\b","/001-absolute","001-c++\n"):
    with self.assertRaises(ValueError):freeze.command_name(bad)
 def audited_fixture(self,root):
  import sys
  env=dict(os.environ);env["PYTHONDONTWRITEBYTECODE"]="1"
  report={"commands":[]};command=qualify.AuditedCommands(root,env,report)
  self.assertEqual(command("data-only-observer",[sys.executable,"-I","-B","-S","-c","print('DATA_ONLY')"],
                           input=b"data control input",timeout=10),b"DATA_ONLY\n")
  row=report["commands"][0]
  expected=[{key:row[key]for key in("name","argv","cwd","timeout","stdin")}]
  expected[0]["environment"]=qualify.execution_environment(env)
  return report,expected
 def test_36_actual_record_and_complete_directory_roster(self):
  from hia.platform.executor_profile_aarch64_v1 import freeze_image as freeze
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);report,expected=self.audited_fixture(root)
   freeze.validate_command_plan(report["commands"],expected)
   self.assertEqual(len(freeze.execution_records(root,report,expected)),1)
   rogue=root/"commands"/"999-foreign";rogue.mkdir()
   with self.assertRaisesRegex(ValueError,"command directory roster"):freeze.execution_records(root,report,expected)
   rogue.rmdir()
   extra=root/"execution-records"/"999-foreign.json";extra.write_bytes(b"{}")
   with self.assertRaisesRegex(ValueError,"execution record directory roster"):freeze.execution_records(root,report,expected)
 def test_37_self_consistent_receipt_cannot_replace_actual_tool(self):
  from hia.platform.executor_profile_aarch64_v1 import freeze_image as freeze
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);report,expected=self.audited_fixture(root)
   receipt=root/"execution-records"/(expected[0]["name"]+".json")
   value=json.loads(receipt.read_bytes());value["tool_before"]["sha256"]="0"*64
   value["tool_after"]=dict(value["tool_before"]);raw=c.encoded(value);receipt.write_bytes(raw)
   report["execution_records"][0]={"name":expected[0]["name"],**c.identity(raw)}
   with self.assertRaisesRegex(ValueError,"executable complete physical interval"):
    freeze.execution_records(root,report,expected)
 def test_38_missing_or_extra_original_command_input_refused(self):
  from hia.platform.executor_profile_aarch64_v1 import freeze_image as freeze
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);report,expected=self.audited_fixture(root);row=report["commands"][0]
   folder=root/"commands"/row["name"];(folder/"stdin.raw").unlink()
   with self.assertRaisesRegex(ValueError,"command file roster"):freeze.command_streams(root,report["commands"])
   (folder/"stdin.raw").write_bytes(b"data control input");(folder/"foreign.raw").write_bytes(b"not declared")
   with self.assertRaisesRegex(ValueError,"command file roster"):freeze.command_streams(root,report["commands"])
 def test_39_full_real_role_and_budget_contract(self):
  from hia.platform.executor_profile_aarch64_v1 import freeze_image as freeze
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);(root/"native").mkdir();(root/"native/result.json").write_bytes(b"data-only native report")
   (root/"typed-original-entropy.json").write_bytes(b"data-only typed report")
   image={"runtime_targets":{name:{"route":name+"@plt"}for name in b.elf_binding.IMPORTS}}
   consumers=("c11-O0","c++17-O0","c11-O2","c++17-O2","rust-O0","rust-O3")
   plan=freeze.expected_commands(root,{"PATH":"/usr/bin:/bin","RUSTC":"/data/actual-rustc"},
       root/"cargo-target/debug/deps/libtrnm_types_fixture.rlib",[str(root/"cargo-target/debug/deps")],
       {name:image for name in consumers},image)
   labels=[row["name"][4:]for row in plan]
   self.assertEqual(len(qualify.profiles()),626);self.assertEqual(len(qualify.cases(qualify.profiles())),63388)
   self.assertEqual(len(plan),52)
   self.assertEqual(labels[:11],["preflight","rustc","original-types",
       "compile-original-debug","compile-original-release","compile-original-debug-wrapping","compile-original-release-checked",
       "actual-original-debug","actual-original-release","actual-original-debug-wrapping","actual-original-release-checked"])
   self.assertEqual(labels[11:17],["compile-"+name for name in consumers])
   self.assertEqual(labels[-5:],["actual-arm-original-typed-entropy","archive-and-source-controls",
       "compile-actual-slice-boundaries","actual-slice-boundaries-runtime-plt","run-actual-slice-boundaries"])
   for label in consumers:
    self.assertEqual([name for name in labels if name.startswith(label+"-")],
       [label+"-runtime-plt",*(label+f"-{start:06d}"for start in(0,16000,32000,48000))])
   budgets={row["name"][4:]:row["timeout"]for row in plan}
   self.assertEqual(budgets["original-types"],600);self.assertEqual(budgets["preflight"],120)
   self.assertTrue(all(row["timeout"]==240 for row in plan if "stdin"in row))
   self.assertTrue(all(row["timeout"]==60 for row in plan if row["name"].endswith("runtime-plt")))
 def test_40_native_build_cannot_be_a_partial_command_list(self):
  from hia.platform.executor_profile_aarch64_v1 import freeze_image as freeze
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);(root/"native").mkdir()
   result={"source_admission":{"data":True},"native":{"data":True}}
   value={"status":"EMITTED_AND_VALIDATED_ARM_PROFILE_ACTUAL_SLICES_NOT_EXECUTED",
      "source_interval_unchanged":True,**result,"commands":[]}
   (root/"native/result.json").write_bytes(c.encoded(value))
   with self.assertRaisesRegex(ValueError,"ordered native build command roster"):
    freeze.native_command_streams(root,result)
 def test_41_current_production_and_freeze_use_complete_contract(self):
  tree=ast.parse(self.current(b.PREFIX+"qualify.py"))
  run=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=="run")
  calls=[n.func.id for n in ast.walk(run)if isinstance(n,ast.Call)and isinstance(n.func,ast.Name)]
  self.assertIn("AuditedCommands",calls);self.assertNotIn("Commands",calls)
  tree=ast.parse(self.current(b.PREFIX+"freeze_image.py"))
  run=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=="prepare")
  calls={n.func.id:n.lineno for n in ast.walk(run)if isinstance(n,ast.Call)and isinstance(n.func,ast.Name)}
  for name in("original_inputs","expected_commands","validate_command_plan","command_streams",
              "execution_records","native_command_streams","method_observations"):self.assertIn(name,calls)
  fresh=[n.lineno for n in ast.walk(run)if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and n.func.attr=="fresh_output"]
  self.assertEqual(len(fresh),1);self.assertTrue(all(calls[n]<fresh[0]for n in("original_inputs","expected_commands","validate_command_plan","command_streams","execution_records","native_command_streams","method_observations")))
 def test_42_actual_executable_path_resolution_is_explicit(self):
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);first=root/"first";second=root/"second";first.mkdir();second.mkdir()
   for folder,raw in((first,b"first tool"),(second,b"second tool")):
    (folder/"same-tool").write_bytes(raw);(folder/"same-tool").chmod(0o755)
   selected=qualify.executable_identity("same-tool",{"PATH":str(first)+os.pathsep+str(second)},root)
   self.assertEqual(selected["resolved_path"],str(first/"same-tool"));self.assertEqual(selected["sha256"],c.identity(b"first tool")["sha256"])
   alias=root/"tool-alias";alias.symlink_to(second/"same-tool")
   selected=qualify.executable_identity(str(alias),{"PATH":str(first)},root)
   self.assertEqual(selected["resolved_path"],str(second/"same-tool"));self.assertEqual(selected["selected_path"],str(alias))
   with self.assertRaises(ValueError):qualify.executable_identity("missing-tool",{"PATH":str(first)},root)

 def test_43_combined_owner_execution_leaves_remain_source_bound(self):
  required=(
   "trillionnium/crates/trnm-executor/Cargo.toml",
   "trillionnium/crates/trnm-executor/build.rs",
   "trillionnium/crates/trnm-executor/build_profile_native.rs",
   "trillionnium/crates/trnm-executor/build_schedule_native.rs",
   "trillionnium/crates/trnm-executor/build_profile_aarch64_native.rs",
   "trillionnium/crates/trnm-executor/build_schedule_aarch64_native.rs",
   "trillionnium/crates/trnm-executor/src/lib.rs",
   "trillionnium/crates/trnm-executor/src/profile_native.rs",
   "trillionnium/crates/trnm-executor/src/schedule_native.rs",
   "trillionnium/crates/trnm-executor/src/profile_aarch64_native.rs",
   "trillionnium/crates/trnm-executor/src/schedule_aarch64_native.rs",
  )
  self.assertTrue(set(required)<=set(SOURCES))
  self.assertEqual(publish.source_names(c.ROOT),SOURCES)
  raw=c.read_file(c.ROOT/publish.LOADER)
  for name in required:
   self.assertIn(name.encode(),raw)
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);path=root/publish.LOADER;path.parent.mkdir(parents=True)
   for name in (
    "trillionnium/crates/trnm-executor/build_schedule_aarch64_native.rs",
    "trillionnium/crates/trnm-executor/src/schedule_aarch64_native.rs",
   ):
    row=('    "'+name+'",\n').encode();self.assertEqual(raw.count(row),1)
    for changed in(raw.replace(row,b"",1),raw.replace(row,row+row,1)):
     path.write_bytes(changed)
     with self.assertRaisesRegex(ValueError,"exact complete ARM source roster"):
      publish.source_names(root)

if __name__=="__main__":unittest.main()
