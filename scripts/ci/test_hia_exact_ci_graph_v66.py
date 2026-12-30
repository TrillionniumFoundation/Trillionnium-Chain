import copy,json,os,pathlib,sys,tempfile,unittest
P=pathlib.Path;sys.path.insert(0,str(P(__file__).resolve().parent))
import hia_exact_ci_graph_v66 as g
CAP=P(os.environ["HIA_V66_RETAINED_CAPTURE"]).resolve(strict=True)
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
  import ast,types
  F=P(os.environ["HIA_V66_SOURCE_PARENT_ROOT"]).resolve(strict=True)
  E=P(os.environ["HIA_V66_INCOMING_ROOT"]).resolve(strict=True)
  N=P(os.environ["HIA_V66_NODE_PARENT_ROOT"]).resolve(strict=True)
  current=P(os.environ["HIA_V66_CURRENT_ROOT"]).resolve(strict=True)
  cls.histories={"source_parent":{"authority_document":json.loads((F/"config/pon/hia-current-cargo-graph-v63.json").read_bytes())},
                 "incoming":{"authority_document":json.loads((E/"config/pon/hia-current-cargo-graph-v62.json").read_bytes())},
                 "node_parent":{"authority_document":json.loads((N/"config/pon/hia-current-cargo-graph-v64.json").read_bytes())}}
  tree=ast.parse((current/"hia/platform/worker_followup_main_profile_source_v1/source_history.py").read_bytes())
  values={}
  for node in tree.body:
   if isinstance(node,ast.Assign):
    for target in node.targets:
     if isinstance(target,ast.Name)and target.id in("SOURCE_NAMES","TASK_DIRECTORY_SOURCE_NAMES","OWN","ADDITIONAL_SOURCE_NAMES","CURRENT_SOURCE_COUNT","OUTPUT_NAMES"):
      values[target.id]=ast.literal_eval(node.value)
  cls.epoch=types.SimpleNamespace(**values)
 def test_both_real_source_domains_and_new_inputs_are_preserved(self):
  scope=g.source_scope(self.histories,self.epoch)
  for group in scope:
   for role in self.histories:self.assertLessEqual(set(self.histories[role]["authority_document"]["source_maps"]["current"][group]),set(scope[group]))
  self.assertLessEqual(set(g.NEW_INPUTS),set(scope["extra"]))
  self.assertIn("scripts/ci/test_hia_exact_ci_inputs_v66.py",scope["extra"])
 def test_downstream_permission_consumer_cannot_create_a_cycle(self):
  saved=g.NEW_INPUTS
  try:
   for name in g.DOWNSTREAM_MODE_PATHS:
    g.NEW_INPUTS=saved+(name,)
    with self.subTest(path=name):
     with self.assertRaises(ValueError):g.source_scope(self.histories,self.epoch)
  finally:g.NEW_INPUTS=saved
 def test_self_referential_authority_sources_are_refused(self):
  saved=g.NEW_INPUTS
  try:
   for name in(g.SELF,g.AUTHORITY,g.GRAPHS):
    g.NEW_INPUTS=saved+(name,)
    with self.subTest(path=name):
     with self.assertRaises(ValueError):g.source_scope(self.histories,self.epoch)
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
  with tempfile.TemporaryDirectory(prefix="v66-output-alias-")as temp:
   parent=P(temp).resolve();source=parent/"source";source.mkdir()
   alias=parent/"alias";alias.symlink_to(source,target_is_directory=True)
   with self.assertRaisesRegex(ValueError,"canonical"):g._fresh(alias/"proof",(source,))
   self.assertFalse((source/"proof").exists())

class ActualOfficialArchives(unittest.TestCase):
 def test_complete_archive_union_matches_both_original_frozen_domains(self):
  F=P(os.environ["HIA_V66_SOURCE_PARENT_ROOT"]).resolve(strict=True);E=P(os.environ["HIA_V66_INCOMING_ROOT"]).resolve(strict=True)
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
  roots=[P(os.environ["HIA_V66_"+key.upper()+"_ROOT"]).resolve(strict=True)for key in("baseline","source_parent","incoming","phase2")]
  actual=g._archives(roots,P(os.environ["HIA_V66_CARGO_HOME"]).resolve(strict=True))
  self.assertEqual(actual,expected)

class CombinedSourceProductBoundary(unittest.TestCase):
 @classmethod
 def setUpClass(cls):ExplicitSourceDomain.setUpClass.__func__(cls)
 def test_complete_combined_epoch_products_and_downstream_consumers(self):
  scope=g.source_scope(self.histories,self.epoch)
  self.assertEqual(len(set(g.declared_sources(self.epoch))),346)
  self.assertEqual(len(g.product_names(self.epoch)),128)
  self.assertLessEqual(set(g.declared_sources(self.epoch)),set(scope["extra"]))
  self.assertLessEqual(set(g.product_names(self.epoch)),set(scope["extra"]))
  self.assertLessEqual(set(g.MAIN_DOWNSTREAM),set(scope["extra"]))
  self.assertIn("scripts/ci/hia_exact_ci_inputs_v66.py",scope["extra"])
 def test_product_omission_and_output_in_upstream_roster_are_refused(self):
  import types
  wrong=types.SimpleNamespace(**vars(self.epoch));wrong.OUTPUT_NAMES=wrong.OUTPUT_NAMES[:-1]
  with self.assertRaisesRegex(ValueError,"roster"):g.product_names(wrong)
  wrong=types.SimpleNamespace(**vars(self.epoch));wrong.OWN=(*wrong.OWN,wrong.OUTPUT_NAMES[0])
  with self.assertRaisesRegex(ValueError,"upstream|source epoch"):g.product_names(wrong)
 def test_product_paths_must_remain_literal_native_files(self):
  import types
  wrong=types.SimpleNamespace(**vars(self.epoch));wrong.OUTPUT_NAMES=(*wrong.OUTPUT_NAMES[:-1],"config/unrelated.json")
  with self.assertRaisesRegex(ValueError,"native product"):g.product_names(wrong)
 def test_extra_source_domain_must_include_genuine_N(self):
  missing=dict(self.histories);missing.pop("node_parent")
  with self.assertRaises(KeyError):g.source_scope(missing,self.epoch)
 def test_ten_root_argument_mapping_keeps_four_branch_roles(self):
  values=tuple(P("/actual/"+str(n))for n in range(11))
  positional,keywords=g.epoch_arguments(P("/current"),"1"*40,values)
  self.assertEqual(positional,(P("/current"),"1"*40,*values[:5]))
  self.assertEqual(keywords,{**dict(zip(("bounded_root","arm_child_root","subreaper_parent_root","node_parent_root"),values[5:9])), "predecessor_root": values[10]})
  with self.assertRaises(ValueError):g.epoch_arguments(P("/current"),"1"*40,values[:-1])

class MainSourceSuccessorControls(unittest.TestCase):
 @classmethod
 def setUpClass(cls):ExplicitSourceDomain.setUpClass.__func__(cls)
 def test_all_four_literal_source_groups_are_required(self):
  import types
  self.assertEqual(len(g.declared_sources(self.epoch)),346)
  for name in ("SOURCE_NAMES","TASK_DIRECTORY_SOURCE_NAMES","OWN","ADDITIONAL_SOURCE_NAMES"):
   wrong=types.SimpleNamespace(**vars(self.epoch));setattr(wrong,name,list(getattr(wrong,name)))
   with self.subTest(group=name),self.assertRaises(ValueError):g.declared_sources(wrong)
 def test_source_count_is_exact_and_cannot_be_old_or_boolean(self):
  import types
  for count in (True,255,274,332,345,347):
   wrong=types.SimpleNamespace(**vars(self.epoch));wrong.CURRENT_SOURCE_COUNT=count
   with self.subTest(count=count),self.assertRaises(ValueError):g.declared_sources(wrong)
 def test_main_products_include_all_original_and_both_task_directory_families(self):
  names=g.product_names(self.epoch)
  self.assertEqual(len(names),128)
  self.assertEqual(len(self.epoch.OUTPUT_NAMES),125)
  self.assertEqual(len([name for name in names if "worker_task_directory_" in name]),9)
  self.assertFalse(set(names)&set(g.declared_sources(self.epoch)))
 def test_node37_and_node64_explicit_main_sources_are_complete(self):
  self.assertEqual(len(g.MAIN_NODE_INPUTS),7)
  self.assertIn("hia/platform/mempool_durable_node_v1/qualify_main_followups_v5.py",g.MAIN_NODE_INPUTS)
  self.assertIn("hia/platform/node_main_snapshot_v1/qualification_controller.py",g.MAIN_NODE_INPUTS)
  self.assertTrue(set(g.MAIN_NODE_INPUTS)<=set(g.source_scope(self.histories,self.epoch)["extra"]))
 def test_predecessor_is_not_accidentally_mapped_to_phase2(self):
  values=tuple(P("/actual/"+str(n)) for n in range(11))
  _,keywords=g.epoch_arguments(P("/current"),"1"*40,values)
  self.assertEqual(keywords["predecessor_root"],values[10])
  self.assertNotEqual(keywords["predecessor_root"],values[9])
  import inspect
  inspect.signature(g.verify_documents).bind(P("/current"),"1"*40,*values,{"fixture":True})
  inspect.signature(g.authority).bind(P("/current"),*values)
  for call in (g.generate,g.verify):
   inspect.signature(call).bind(P("/current"),"1"*40,*values,P("/cargo"),P("/output"))
 def test_old_current_inputs_and_all_original_new_inputs_remain_bound(self):
  self.assertTrue(set(g.RETAINED_INPUTS)<=set(g.NEW_INPUTS))
  self.assertIn("scripts/ci/hia_exact_ci_inputs_v65.py",g.RETAINED_INPUTS)
  self.assertIn("scripts/ci/hia_exact_ci_inputs_v66.py",g.NEW_INPUTS)
