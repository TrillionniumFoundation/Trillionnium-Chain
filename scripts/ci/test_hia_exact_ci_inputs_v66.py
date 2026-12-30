import copy,gzip,json,os,pathlib,sys,unittest
P=pathlib.Path;sys.path.insert(0,str(P(__file__).resolve().parent))
import hia_exact_ci_inputs_v66 as i
import hia_exact_current_graph_v66 as b
ROOTS={role:str(P(os.environ["HIA_V66_"+argument.upper()]).resolve(strict=True)) for role,argument,_ in i.ROOT_PARAMETERS}
class ExplicitMergedInputs(unittest.TestCase):
 def fixture(self):
  graph={"schema":b.GRAPH_SCHEMA,"workspace_members":30,"historical_root":ROOTS["baseline"],"historical_roots":dict(ROOTS),"native_execution_qualified":False}
  report={"producer_graph":copy.deepcopy(graph),"workspace_members":30,"env":{}}
  for role,argument,env in i.ROOT_PARAMETERS:
   report["graph_"+argument]=ROOTS[role];report["env"][env]=ROOTS[role]
  return graph,report
 def test_explicit_four_root_receipt_preserves_exact_values(self):
  graph,report=self.fixture();i.require_graph_receipt(report,graph)
  self.assertEqual(i.producer_schema(graph),"trnm.hia-public-exact-ci-inputs.v12")
 def test_missing_history_and_wrong_environment_are_refused(self):
  for role,argument,env in i.ROOT_PARAMETERS:
   graph,report=self.fixture();report["env"][env]=ROOTS["incoming"]if role!="incoming"else ROOTS["baseline"]
   with self.subTest(role=role):
    with self.assertRaises(ValueError):i.require_graph_receipt(report,graph)
 def test_boolean_count_and_noncanonical_root_are_refused(self):
  graph,report=self.fixture();report["workspace_members"]=True
  with self.assertRaises(ValueError):i.require_graph_receipt(report,graph)
  graph,report=self.fixture();bad=ROOTS["baseline"]+"/."
  graph["historical_roots"]["baseline"]=bad;graph["historical_root"]=bad
  report["producer_graph"]=copy.deepcopy(graph);report["graph_baseline_root"]=bad;report["env"][i.BASELINE_ENV]=bad
  with self.assertRaises(ValueError):i.require_graph_receipt(report,graph)
 def test_old_domain_or_native_claim_cannot_be_relabelled(self):
  for schema in("trnm.current-native-input-source-graph.v63","trnm.generation-current-producer-graph.v48-v62"):
   graph,_=self.fixture();graph["schema"]=schema
   with self.subTest(schema=schema):
    with self.assertRaises(ValueError):i.producer_schema(graph)
  graph,_=self.fixture();graph["native_execution_qualified"]=True
  with self.assertRaises(ValueError):i.producer_schema(graph)
 def test_nested_metadata_bool_integer_mismatch_is_refused(self):
  report={"producer_metadata":{"ok":False,"nested":{"count":1}}};i.require_metadata_receipt(report,copy.deepcopy(report["producer_metadata"]))
  for observed in({"ok":0,"nested":{"count":1}},{"ok":False,"nested":{"count":True}}):
   with self.subTest(observed=observed):
    with self.assertRaises(ValueError):i.require_metadata_receipt(report,observed)
 def test_incomplete_root_roster_is_refused(self):
  graph,report=self.fixture();del graph["historical_roots"]["phase2"];report["producer_graph"]=copy.deepcopy(graph)
  with self.assertRaises(ValueError):i.require_graph_receipt(report,graph)
class CompleteGraphDescriptors(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  source=P(ROOTS["source_parent"])/"hia/qualification/current-cargo-graph-v63/normalized-graphs.json.gz"
  cls.graphs=json.loads(gzip.decompress(source.read_bytes()))
 def test_actual_twelve_graphs_preserve_four_real_consumers(self):
  result=b.graph_descriptors(self.graphs,b.GRAPH_KEYS)
  self.assertEqual(result["authority_graph_count"],12)
  self.assertEqual(set(result["selected_consumers"]),set(b.SELECTED_GRAPHS))
 def test_missing_role_and_wrong_consumer_are_refused(self):
  graphs=copy.deepcopy(self.graphs);graphs.pop("current_bench_profile_only")
  with self.assertRaises(ValueError):b.graph_descriptors(graphs,b.GRAPH_KEYS)
  graphs=copy.deepcopy(self.graphs);graphs["current_bench_profile_only"]["resolve"]["root"]="local:crates/trnm-executor@0.1.0"
  with self.assertRaises(ValueError):b.graph_descriptors(graphs,b.GRAPH_KEYS)
 def test_default_member_and_schedule_selection_are_refused(self):
  graphs=copy.deepcopy(self.graphs);graphs["current_executor_native_both"]["workspace_default_members"]=[]
  with self.assertRaises(ValueError):b.graph_descriptors(graphs,b.GRAPH_KEYS)
  graphs=copy.deepcopy(self.graphs)
  row=next(n for n in graphs["current_bench_native_both"]["resolve"]["nodes"]if n["id"]=="local:crates/trnm-executor@0.1.0")
  row["features"]=["hia-profile-native"]
  with self.assertRaises(ValueError):b.graph_descriptors(graphs,b.GRAPH_KEYS)
 def test_boolean_graph_version_is_refused(self):
  graphs=copy.deepcopy(self.graphs);graphs["current_executor_profile_only"]["version"]=True
  with self.assertRaises(ValueError):b.graph_descriptors(graphs,b.GRAPH_KEYS)
 def test_external_candidate_cannot_qualify_the_historical_checkout(self):
  with self.assertRaises(ValueError):
   b.BoundAuthority(P(ROOTS["source_parent"]),"b2db49104fc746e3af1fffae045edd2bee45eb9d",*(P(ROOTS[role])for role,_,_ in i.ROOT_PARAMETERS))

class TenRootRefusalControls(unittest.TestCase):
 fixture=ExplicitMergedInputs.fixture
 def test_every_prepared_historical_root_is_required(self):
  for role,argument,env in i.ROOT_PARAMETERS:
   graph,report=self.fixture();del report["graph_"+argument]
   with self.subTest(role=role):
    with self.assertRaises(ValueError):i.require_graph_receipt(report,graph)
 def test_unknown_historical_role_is_refused(self):
  graph,report=self.fixture();graph["historical_roots"]["unrelated"]=ROOTS["baseline"];report["producer_graph"]=copy.deepcopy(graph)
  with self.assertRaises(ValueError):i.require_graph_receipt(report,graph)
 def test_existing_N_descriptor_cannot_claim_combined_current(self):
  graph,_=self.fixture();graph["schema"]="trnm.current-native-input-source-graph.v64"
  with self.assertRaises(ValueError):i.producer_schema(graph)

class MainInputNamespaceControls(unittest.TestCase):
 fixture=ExplicitMergedInputs.fixture
 def test_v65_combined_descriptor_cannot_claim_v66_main(self):
  graph,_=self.fixture();graph["schema"]="trnm.current-native-input-source-graph.v65"
  with self.assertRaises(ValueError):i.producer_schema(graph)
 def test_predecessor_is_required_in_both_data_and_environment(self):
  graph,report=self.fixture()
  self.assertEqual(len(i.ROOT_PARAMETERS),11)
  self.assertEqual(i.ROOT_PARAMETERS[-1],("predecessor","predecessor_root","TRNM_HIA_CURRENT_GRAPH_PREDECESSOR_ROOT"))
  del report["graph_predecessor_root"]
  with self.assertRaises(ValueError):i.require_graph_receipt(report,graph)
