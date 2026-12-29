import copy,json,os,pathlib,sys,tempfile,unittest
P=pathlib.Path;sys.path.insert(0,str(P(__file__).resolve().parent))
import hia_exact_ci_graph_v64 as g
CAP=P(os.environ["HIA_V64_RETAINED_CAPTURE"]).resolve(strict=True)
class RetainedCommandContract(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.capture=json.loads((CAP/"capture.json").read_bytes());cls.root=P(cls.capture["root"]);cls.baseline=P(cls.capture["historical_root"])
 def test_original_twelve_metadata_and_two_versions_are_preserved(self):
  self.assertEqual(g.readback_commands(CAP,self.capture,self.root,self.baseline),{"commands":14,"metadata_commands":12,"raw_streams":28})
 def test_selected_roles_keep_real_consumer_manifests_and_feature_arguments(self):
  roles=g.command_roles()
  for key,role in g.SELECTED_KEYS.items():
   consumer,both=g.SELECTED_ROLES[role];row=roles[key]
   self.assertEqual(row["manifest"],"trillionnium/crates/"+consumer+"/Cargo.toml")
   self.assertEqual(row["workspace_default_members"],["local:crates/"+consumer+"@0.1.0"])
   expected=["hia-profile-native"]+(["hia-schedule-native"]if both else[])
   self.assertEqual(row["features_argument"],",".join(n if consumer=="trnm-executor"else"trnm-executor/"+n for n in expected))
 def test_missing_and_duplicate_command_receipts_are_refused(self):
  for rows in(self.capture["commands"][:-1],self.capture["commands"][:-1]+[self.capture["commands"][0]]):
   with self.subTest(count=len(rows)):
    with self.assertRaises(ValueError):g.readback_commands(CAP,{"commands":rows},self.root,self.baseline)
 def test_boolean_exit_status_is_not_integer_success(self):
  rows=copy.deepcopy(self.capture);rows["commands"][0]["returncode"]=False
  with self.assertRaises(ValueError):g.readback_commands(CAP,rows,self.root,self.baseline)
 def test_wrong_real_cwd_and_changed_budget_are_refused(self):
  for field,value in(("cwd",str(self.baseline)),("timeout_seconds",True)):
   rows=copy.deepcopy(self.capture);rows["commands"][0][field]=value
   with self.subTest(field=field):
    with self.assertRaises(ValueError):g.readback_commands(CAP,rows,self.root,self.baseline)
 def test_selected_feature_omission_and_wrong_manifest_are_refused(self):
  for suffix in(("--features","wrong"),("--manifest-path","/tmp/unrelated/Cargo.toml")):
   rows=copy.deepcopy(self.capture);row=next(r for r in rows["commands"]if r["key"]=="current_bench_native_both")
   row["argv"][row["argv"].index(suffix[0])+1]=suffix[1]
   with self.subTest(field=suffix[0]):
    with self.assertRaises(ValueError):g.readback_commands(CAP,rows,self.root,self.baseline)
 def test_raw_extent_hash_and_escape_are_refused(self):
  for field,value in(("bytes",True),("sha256","0"*64),("path","../stdout.raw")):
   rows=copy.deepcopy(self.capture);rows["commands"][0]["stdout"][field]=value
   with self.subTest(field=field):
    with self.assertRaises(ValueError):g.readback_commands(CAP,rows,self.root,self.baseline)
class ExplicitSourceDomain(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  F=P(os.environ["HIA_V64_SOURCE_PARENT_ROOT"]).resolve(strict=True)
  E=P(os.environ["HIA_V64_INCOMING_ROOT"]).resolve(strict=True)
  cls.histories={"source_parent":{"authority_document":json.loads((F/"config/pon/hia-current-cargo-graph-v63.json").read_bytes())},
                 "incoming":{"authority_document":json.loads((E/"config/pon/hia-current-cargo-graph-v62.json").read_bytes())}}
 def test_both_real_source_domains_and_new_inputs_are_preserved(self):
  scope=g.source_scope(self.histories)
  for group in scope:
   for role in self.histories:self.assertLessEqual(set(self.histories[role]["authority_document"]["source_maps"]["current"][group]),set(scope[group]))
  self.assertLessEqual(set(g.NEW_INPUTS),set(scope["extra"]))
  self.assertIn("scripts/ci/test_hia_exact_ci_inputs_v64.py",scope["extra"])
 def test_downstream_permission_consumer_cannot_create_a_cycle(self):
  saved=g.NEW_INPUTS
  try:
   for name in g.DOWNSTREAM_MODE_PATHS:
    g.NEW_INPUTS=saved+(name,)
    with self.subTest(path=name):
     with self.assertRaises(ValueError):g.source_scope(self.histories)
  finally:g.NEW_INPUTS=saved
 def test_self_referential_authority_sources_are_refused(self):
  saved=g.NEW_INPUTS
  try:
   for name in(g.SELF,g.AUTHORITY,g.GRAPHS):
    g.NEW_INPUTS=saved+(name,)
    with self.subTest(path=name):
     with self.assertRaises(ValueError):g.source_scope(self.histories)
  finally:g.NEW_INPUTS=saved
 def test_unfrozen_candidate_cannot_claim_committed_authority(self):
  saved=g.AUTHORITY_SHA
  try:
   g.AUTHORITY_SHA="UNFROZEN"
   with self.assertRaisesRegex(ValueError,"unfrozen"):g._document(P("/this/path/must/not/be/read"))
  finally:g.AUTHORITY_SHA=saved
  self.assertEqual(g.AUTHORITY_SHA,saved)
 def test_no_boolean_coercion_or_duplicate_keys(self):
  self.assertFalse(g.same({"metadata_commands":12},{"metadata_commands":12.0}))
  self.assertFalse(g.same({"native":False},{"native":0}))
  with self.assertRaises(ValueError):g.strict_json(b'{"head":"a","head":"a"}')
 def test_evidence_output_cannot_alias_a_source_directory(self):
  with tempfile.TemporaryDirectory(prefix="v64-output-alias-")as temp:
   parent=P(temp).resolve();source=parent/"source";source.mkdir()
   alias=parent/"alias";alias.symlink_to(source,target_is_directory=True)
   with self.assertRaisesRegex(ValueError,"canonical"):g._fresh(alias/"proof",(source,))
   self.assertFalse((source/"proof").exists())

class ActualOfficialArchives(unittest.TestCase):
 def test_complete_archive_union_matches_both_original_frozen_domains(self):
  F=P(os.environ["HIA_V64_SOURCE_PARENT_ROOT"]).resolve(strict=True);E=P(os.environ["HIA_V64_INCOMING_ROOT"]).resolve(strict=True)
  left=json.loads((F/"config/pon/hia-current-cargo-graph-v63.json").read_bytes())["registry_archives"]
  right=json.loads((E/"config/pon/hia-current-cargo-graph-v62.json").read_bytes())["registry_archives"]
  expected={}
  for domain in (left,right):
   self.assertEqual(set(domain),{"old_workspace","old_fuzz","current_workspace","current_fuzz","union"})
   reconstructed={}
   for group in ("old_workspace","old_fuzz","current_workspace","current_fuzz"):
    self.assertEqual(len(domain[group]),142 if group.endswith("_fuzz")else 162)
    for name,pin in domain[group].items():
     if name in reconstructed:self.assertEqual(reconstructed[name],pin)
     reconstructed[name]=pin
   self.assertEqual(reconstructed,domain["union"])
   for name,pin in reconstructed.items():
    if name in expected:self.assertEqual(expected[name],pin)
    expected[name]=pin
  roots=[P(os.environ["HIA_V64_"+key.upper()+"_ROOT"]).resolve(strict=True)for key in("baseline","source_parent","incoming","phase2")]
  actual=g._archives(roots,P(os.environ["HIA_V64_CARGO_HOME"]).resolve(strict=True))
  self.assertEqual(actual,expected)
