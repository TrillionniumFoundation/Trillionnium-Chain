"""Publication data and owned-file controls; no native execution claim."""
from contextlib import contextmanager
import copy,os
from pathlib import Path
import tempfile,unittest
from unittest.mock import patch
from hia.platform.executor_schedule_aarch64_v1 import build as b,publish as p,common as c,image_identity
from hia.platform.executor_schedule_aarch64_v1.source_roster import SOURCES

class ScheduleArmPublication(unittest.TestCase):
 def setUp(self):
  temp=tempfile.TemporaryDirectory(prefix="schedule-arm-publication-");self.addCleanup(temp.cleanup)
  self.root=Path(temp.name);(self.root/p.NATIVE).mkdir(parents=True)
  self.files={name:("fixture-original-"+str(i)).encode()for i,name in enumerate(p.OUTPUTS)}
  for name,raw in self.files.items():(self.root/name).write_bytes(raw);(self.root/name).chmod(0o644)
  self.replacement={name:("fixture-replacement-"+str(i)).encode()for i,name in enumerate(p.OUTPUTS)}
 def binding(self):
  return {"archive":{"bytes":4096,"sha256":"1"*64},"object":{"bytes":3072,"sha256":"2"*64},"core_sha256":b.CORE_SHA256}
 def assert_original(self,except_name=None):
  for name,raw in self.files.items():
   if name!=except_name:
    self.assertEqual((self.root/name).read_bytes(),raw);self.assertEqual((self.root/name).stat().st_mode&0o777,0o644)
 def test_binding_complete_roundtrip_and_scope(self):
  value=self.binding();raw=p.binding_bytes(value);self.assertEqual(p.parse_binding(raw),value)
  self.assertEqual(len(raw.splitlines()),14)
  self.assertIn(b"CORE_FUNCTIONS: usize = 57;",raw);self.assertIn(b"OPERATIONS: usize = 3;",raw)
  self.assertIn(b"STRATEGIES: usize = 7;",raw);self.assertIn(b"REQUIRED_LOADER_CONTROLS: usize = 18;",raw)
  self.assertIn(b"ORDINARY_QUALIFIED: bool = false;",raw);self.assertIn(b"PROFILE_CO_SELECTION_QUALIFIED: bool = false;",raw)
 def test_binding_tail_scope_and_domain_rejections(self):
  raw=p.binding_bytes(self.binding())
  for bad in(raw+b"\n",raw.replace(b"\n",b"\r\n"),raw.replace(b"false;",b"true;"),
             raw.replace(b"57;",b"56;"),raw.replace(b"7;",b"6;"),raw.replace(b"40;",b"39;")):
   with self.subTest(bad=bad[-100:]),self.assertRaises(ValueError):p.parse_binding(bad)
 def test_binding_canonical_size_and_hash_rejections(self):
  value=self.binding()
  for size in(True,0,-1,67108865):
   bad=copy.deepcopy(value);bad["archive"]["bytes"]=size
   with self.assertRaises(ValueError):p.binding_bytes(bad)
  raw=p.binding_bytes(value)
  for bad in(raw.replace(b"4096;",b"04096;"),raw.replace(b"1"*64,b"A"*64),raw.replace(b"1"*64,b"1"*63)):
   with self.assertRaises(ValueError):p.parse_binding(bad)
 def test_unfrozen_image_is_a_required_refusal(self):
  if image_identity.STATUS=="UNFROZEN":
   with self.assertRaisesRegex(ValueError,"not frozen"):image_identity.qualified()
  else:
   value=image_identity.qualified()
   self.assertTrue(value["archive"]["bytes"]>0)
   with patch.object(image_identity,"ARCHIVE",{"bytes":0,"sha256":"UNFROZEN"}),self.assertRaises(ValueError):image_identity.qualified()
 def test_complete_literal_source_roster(self):
  self.assertEqual(p.source_names(c.ROOT),SOURCES)
  self.assertEqual(tuple(sorted(set(SOURCES))),SOURCES);self.assertFalse(set(SOURCES)&set(p.OUTPUTS))
  self.assertIn(p.LOADER,SOURCES);self.assertIn(b.PREFIX+"source_roster.py",SOURCES)
 def test_roster_omission_duplicate_cycle_and_foreign_rejected(self):
  path=self.root/p.LOADER;path.parent.mkdir(parents=True,exist_ok=True)
  raw=c.read_file(c.ROOT/p.LOADER);needle=('    "'+b.PREFIX+'abi.h",\n').encode()
  self.assertEqual(raw.count(needle),1)
  for replacement in(b"",needle+needle,needle+('    "'+p.OUTPUTS[0]+'",\n').encode(),needle+b'    "foreign.rs",\n'):
   path.write_bytes(raw.replace(needle,replacement))
   with self.assertRaises(ValueError):p.source_names(self.root)
 def test_regular_source_missing_link_and_hardlink_refused(self):
  path=self.root/"source";path.write_bytes(b"actual")
  self.assertEqual(c.read_file(path),b"actual")
  path.unlink()
  with self.assertRaises(OSError):c.read_file(path)
  path.symlink_to(self.root/p.OUTPUTS[0])
  with self.assertRaisesRegex(ValueError,"linked"):c.read_file(path)
  path.unlink();path.write_bytes(b"actual");os.link(path,self.root/"second-name")
  with self.assertRaisesRegex(ValueError,"regular"):c.read_file(path)
 def test_noncanonical_external_output_refused(self):
  with self.assertRaises(ValueError):c.fresh_output(c.ROOT/"publication")
  with self.assertRaises(ValueError):c.fresh_output(self.root)
  target=self.root/"target";target.mkdir();alias=self.root/"alias";alias.symlink_to(target,target_is_directory=True)
  with self.assertRaises(ValueError):c.fresh_output(alias/"new")
 def test_three_product_success(self):
  before=p.previous_files(self.root,p.OUTPUTS);called=[]
  p.install_files(self.root,self.replacement,before,lambda:called.append(True))
  self.assertEqual(called,[True])
  for name,raw in self.replacement.items():self.assertEqual((self.root/name).read_bytes(),raw)
 def test_failure_restores_all_original_products(self):
  before=p.previous_files(self.root,p.OUTPUTS)
  def fail():raise ValueError("injected verification failure")
  with self.assertRaisesRegex(ValueError,"verification failure"):p.install_files(self.root,self.replacement,before,fail)
  self.assert_original();self.assertFalse(list((self.root/p.NATIVE).glob(".schedule-*")))
 def test_rollback_preserves_conflicting_owner_and_restores_other_products(self):
  before=p.previous_files(self.root,p.OUTPUTS);conflict=p.OUTPUTS[-1]
  def fail():(self.root/conflict).write_bytes(b"concurrent-owner");raise ValueError("injected conflict")
  with self.assertRaisesRegex(RuntimeError,"preserved conflicting"):p.install_files(self.root,self.replacement,before,fail)
  self.assertEqual((self.root/conflict).read_bytes(),b"concurrent-owner");self.assert_original(conflict)
  self.assertFalse(list((self.root/p.NATIVE).glob(".schedule-*")))
 def test_changed_baseline_refuses_before_any_install(self):
  before=p.previous_files(self.root,p.OUTPUTS);changed=p.OUTPUTS[0]
  (self.root/changed).write_bytes(b"new-owner")
  with self.assertRaisesRegex(ValueError,"changed before install"):p.install_files(self.root,self.replacement,before,lambda:None)
  self.assertEqual((self.root/changed).read_bytes(),b"new-owner");self.assert_original(changed)
 def test_initially_absent_products_removed_only_on_owned_rollback(self):
  for name in p.OUTPUTS:(self.root/name).unlink()
  before=p.previous_files(self.root,p.OUTPUTS);self.assertTrue(all(v is None for v in before.values()))
  def fail():raise ValueError("final rejection")
  with self.assertRaisesRegex(ValueError,"final rejection"):p.install_files(self.root,self.replacement,before,fail)
  self.assertTrue(all(not(self.root/name).exists()for name in p.OUTPUTS))
 def test_noncanonical_predecessor_mode_refused_before_writes(self):
  path=self.root/p.OUTPUTS[0];path.chmod(0o600);before=p.previous_files(self.root,p.OUTPUTS)
  with self.assertRaisesRegex(ValueError,"mode"):p.install_files(self.root,self.replacement,before,lambda:None)
  self.assertEqual(path.read_bytes(),self.files[p.OUTPUTS[0]]);self.assertEqual(path.stat().st_mode&0o777,0o600)
 def test_hardlinked_baseline_refused_before_writes(self):
  before=p.previous_files(self.root,p.OUTPUTS);path=self.root/p.OUTPUTS[0];os.link(path,self.root/"hardlink")
  with self.assertRaisesRegex(ValueError,"regular"):p.install_files(self.root,self.replacement,before,lambda:None)
  self.assert_original()
 def test_postcheck_owner_change_preserved(self):
  before=p.previous_files(self.root,p.OUTPUTS);changed=p.OUTPUTS[1]
  def check():(self.root/changed).write_bytes(b"postcheck-owner")
  with self.assertRaisesRegex(RuntimeError,"preserved conflicting"):p.install_files(self.root,self.replacement,before,check)
  self.assertEqual((self.root/changed).read_bytes(),b"postcheck-owner");self.assert_original(changed)


class ScheduleCompleteCommandReadback(unittest.TestCase):
 """Real files and command records only; these fixtures execute no native code."""
 def setUp(self):
  temporary=tempfile.TemporaryDirectory(prefix="schedule-command-readback-");self.addCleanup(temporary.cleanup)
  self.root=Path(temporary.name).resolve(strict=True);self.serial=0
 def fixture(self):
  from hia.platform.executor_schedule_aarch64_v1 import qualify as q
  self.serial+=1;base=self.root/str(self.serial);base.mkdir()
  work=base/"work";work.mkdir();tools=base/"tools";tools.mkdir()
  executable=tools/"probe-tool";executable.write_bytes(b"#!/bin/sh\nexit 0\n");executable.chmod(0o755)
  env={"PATH":"../tools"};directory=base/"commands";directory.mkdir()
  plan=[];rows=[]
  for index,name in enumerate(("first-command","second-command")):
   spec={"name":name,"argv":["probe-tool",str(index)],"cwd":str(work),"timeout_seconds":120,
         "environment":dict(env)}
   spec["tool"]=q.command_tool(spec["argv"],work,env)
   if index:spec["stdin"]=b"complete\0original\xffinput\n"
   folder=directory/name;folder.mkdir();row={k:copy.deepcopy(v)for k,v in spec.items()if k!="stdin"}
   row.update(returncode=0,timed_out=False,elapsed_seconds=0.5,passed=True)
   payloads={"stdout":("all output "+name+"\n").encode(),"stderr":b""}
   if "stdin"in spec:payloads["stdin"]=spec["stdin"]
   for stream,raw in payloads.items():(folder/(stream+".raw")).write_bytes(raw);row[stream]=c.identity(raw)
   plan.append(spec);rows.append(row)
  return base,directory,rows,plan
 def read(self,directory,rows,plan):
  from hia.platform.executor_schedule_aarch64_v1 import freeze_image as f
  return f.read_command_receipts(directory,rows,plan)
 def reject(self,directory,rows,plan):
  with self.assertRaises((OSError,ValueError)):self.read(directory,rows,plan)
 def test_complete_ordered_streams_and_actual_cwd_path_tool(self):
  from hia.platform.executor_schedule_aarch64_v1 import freeze_image as f,qualify as q
  base,directory,rows,plan=self.fixture();streams,observation=self.read(directory,rows,plan)
  self.assertEqual(streams["second-command"]["stdin"],plan[1]["stdin"])
  self.assertEqual(set(observation["files"]),{str(directory/n/x)for n in("first-command","second-command")
     for x in(("stdout.raw","stderr.raw")if n=="first-command"else("stdin.raw","stdout.raw","stderr.raw"))})
  self.assertEqual(plan[0]["tool"]["path"],str(base/"tools/probe-tool"))
  self.assertEqual(q.command_tool(["../tools/probe-tool"],base/"work",{"PATH":"/missing"}),plan[0]["tool"])
  f.revalidate_command_receipts(observation)
 def test_empty_omitted_extra_duplicate_and_reordered_commands_refused(self):
  _base,directory,rows,plan=self.fixture()
  variants=([],rows[:1],rows[1:],rows+rows[:1],[rows[0],rows[0]],list(reversed(rows)))
  for value in variants:
   with self.subTest(value=[x["name"]for x in value]):self.reject(directory,value,plan)
  self.reject(directory,rows,[])
 def test_replaced_argv_cwd_environment_and_original_budget_refused(self):
  base,directory,rows,plan=self.fixture()
  for key,value in(("argv",["probe-tool","changed"]),("cwd",str(base)),("environment",{"PATH":"/changed"}),
                    ("timeout_seconds",119),("timeout_seconds",True)):
   bad=copy.deepcopy(rows);bad[0][key]=value
   with self.subTest(key=key,value=value):self.reject(directory,bad,plan)
 def test_missing_changed_and_unexpected_stdin_refused(self):
  for mutation in("missing-row","missing-file","changed-body-and-pin","unexpected-row","unexpected-file"):
   _base,directory,rows,plan=self.fixture()
   if mutation=="missing-row":rows[1].pop("stdin")
   elif mutation=="missing-file":(directory/"second-command/stdin.raw").unlink()
   elif mutation=="changed-body-and-pin":
    raw=b"replacement input";(directory/"second-command/stdin.raw").write_bytes(raw);rows[1]["stdin"]=c.identity(raw)
   elif mutation=="unexpected-row":rows[0]["stdin"]=c.identity(b"")
   else:(directory/"first-command/stdin.raw").write_bytes(b"")
   with self.subTest(mutation=mutation):self.reject(directory,rows,plan)
 def test_missing_extra_and_linked_command_directories_refused(self):
  for mutation in("extra-command","extra-stream","missing-command","linked-command"):
   base,directory,rows,plan=self.fixture();folder=directory/"first-command"
   if mutation=="extra-command":(directory/"foreign").mkdir()
   elif mutation=="extra-stream":(folder/"ignored.raw").write_bytes(b"")
   else:
    target=base/"moved-command";folder.rename(target)
    if mutation=="linked-command":folder.symlink_to(target,target_is_directory=True)
   with self.subTest(mutation=mutation):self.reject(directory,rows,plan)
 def test_changed_missing_symlinked_and_hardlinked_original_streams_refused(self):
  for mutation in("changed","missing","symlink","hardlink"):
   base,directory,rows,plan=self.fixture();path=directory/"first-command/stdout.raw"
   if mutation=="changed":path.write_bytes(b"replacement")
   elif mutation=="missing":path.unlink()
   elif mutation=="symlink":
    target=base/"foreign.raw";target.write_bytes(path.read_bytes());path.unlink();path.symlink_to(target)
   else:os.link(path,base/"hardlink.raw")
   with self.subTest(mutation=mutation):self.reject(directory,rows,plan)
 def test_untyped_success_flags_timeout_and_nonfinite_duration_refused(self):
  _base,directory,rows,plan=self.fixture()
  for key,value in(("returncode",True),("returncode",1),("timed_out",0),("timed_out",True),
                   ("passed",1),("passed",False),("elapsed_seconds",True),("elapsed_seconds",-1),
                   ("elapsed_seconds",float("nan")),("elapsed_seconds",float("inf"))):
   bad=copy.deepcopy(rows);bad[0][key]=value
   with self.subTest(key=key,value=value):self.reject(directory,bad,plan)
 def test_incomplete_unknown_fields_stream_pins_and_tool_replacement_refused(self):
  _base,directory,rows,plan=self.fixture()
  for mutation in("missing-argv","missing-tool","unknown-field","bool-size","negative-size","upper-hash","short-hash","tool-path","tool-body"):
   bad=copy.deepcopy(rows)
   if mutation=="missing-argv":bad[0].pop("argv")
   elif mutation=="missing-tool":bad[0].pop("tool")
   elif mutation=="unknown-field":bad[0]["extra"]=0
   elif mutation=="bool-size":bad[0]["stdout"]["bytes"]=True
   elif mutation=="negative-size":bad[0]["stdout"]["bytes"]=-1
   elif mutation=="upper-hash":bad[0]["stdout"]["sha256"]="A"*64
   elif mutation=="short-hash":bad[0]["stdout"]["sha256"]="a"*63
   elif mutation=="tool-path":bad[0]["tool"]["path"]="/foreign-tool"
   else:bad[0]["tool"]["identity"]["sha256"]="f"*64
   with self.subTest(mutation=mutation):self.reject(directory,bad,plan)
 def test_postread_stream_directory_and_actual_executable_changes_refused(self):
  from hia.platform.executor_schedule_aarch64_v1 import freeze_image as f
  for mutation in("same-bytes-new-inode","mode","command-directory","executable"):
   base,directory,rows,plan=self.fixture();_streams,observation=self.read(directory,rows,plan)
   path=directory/"first-command/stdout.raw"
   if mutation=="same-bytes-new-inode":
    body=path.read_bytes();path.unlink();path.write_bytes(body)
   elif mutation=="mode":path.chmod(0o600)
   elif mutation=="command-directory":(directory/"first-command/late.raw").write_bytes(b"")
   else:(base/"tools/probe-tool").write_bytes(b"#!/bin/sh\nexit 1\n")
   with self.subTest(mutation=mutation),self.assertRaises((OSError,ValueError)):f.revalidate_command_receipts(observation)


 def test_original_seven_build_commands_require_complete_unchanged_records(self):
  from hia.platform.executor_schedule_aarch64_v1 import freeze_image as f
  for mutation in("valid","empty","subset","duplicate","argv","cwd","budget","returncode","stream-path","stream-body"):
   base,directory,rows,plan=self.fixture();_streams,observation=self.read(directory,rows,plan)
   native=base/"native";native.mkdir();obj=native/"schedule.o";archive=native/b.ARCHIVE_NAME
   commands=[
    ("preflight",["bash","scripts/project-preflight.sh","--dev"]),
    ("export",["objcopy","--redefine-sym","f0="+b.SYMBOL,"--keep-global-symbol="+b.SYMBOL,native/"actual-slice.o",obj]),
    ("undefined",["nm","--undefined-only",obj]),("symbols",["nm","--defined-only","--extern-only",obj]),
    ("relocations",["readelf","-rW",obj]),("archive",["ar","crsD",archive,obj]),("members",["ar","t",archive])]
   result={"source_admission":{"fixture":"not-native-qualified"},"native":{"fixture":"data-only"}}
   built={"status":"EMITTED_AND_VALIDATED_ARM_SCHEDULE_ACTUAL_SLICES_NOT_EXECUTED",
      "source_interval_unchanged":True,"source_admission":result["source_admission"],
      "native":result["native"],"commands":[]}
   for name,argv in commands:
    row={"name":name,"argv":list(map(str,argv)),"cwd":str(c.ROOT),"timeout":120,"returncode":0}
    stdout={"undefined":b" U abort\n U memset\n","symbols":("00000000 T "+b.SYMBOL+"\n").encode(),
            "members":b"schedule.o\n"}.get(name,b"complete original output\n")
    for stream,data in(("stdout",stdout),("stderr",b"")):
     filename=name+"."+stream+".raw";(native/filename).write_bytes(data);row[stream]={"path":filename,**c.identity(data)}
    built["commands"].append(row)
   if mutation=="empty":built["commands"]=[]
   elif mutation=="subset":built["commands"]=built["commands"][:3]
   elif mutation=="duplicate":built["commands"][1]=copy.deepcopy(built["commands"][0])
   elif mutation=="argv":built["commands"][0]["argv"]=["bash","replaced.sh"]
   elif mutation=="cwd":built["commands"][0]["cwd"]=str(base)
   elif mutation=="budget":built["commands"][0]["timeout"]=119
   elif mutation=="returncode":built["commands"][0]["returncode"]=True
   elif mutation=="stream-path":built["commands"][0]["stdout"]["path"]="../preflight.stdout.raw"
   elif mutation=="stream-body":(native/"preflight.stdout.raw").write_bytes(b"replacement")
   result["build_result"]=built;(native/"result.json").write_bytes(c.encoded(built))
   with self.subTest(mutation=mutation):
    if mutation=="valid":
     outputs=f.verify_build_commands(native,result,observation)
     self.assertEqual(set(outputs),{x[0]for x in commands});f.revalidate_command_receipts(observation)
    else:
     with self.assertRaises((OSError,ValueError)):f.verify_build_commands(native,result,observation)

if __name__=="__main__":unittest.main()
