"""Preserve the existing Schedule semantics and explicit target selection."""
import ast,hashlib,re,unittest
from pathlib import Path
from hia.platform.executor_schedule_aarch64_v1 import common as c,build as b,borrowed_extents as entry
from hia.platform.executor_schedule_aarch64_v1.source_roster import SOURCES
ROOT=c.ROOT
def functions(raw):
 return {node.name:ast.dump(node,include_attributes=False)for node in ast.parse(raw).body if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef))}
def tokens(raw):
 raw=re.sub(r"(?m)^//![^\n]*\n","",raw)
 values=re.findall(r'"(?:\\.|[^"\\])*"|[A-Za-z_]\w*|0x[0-9A-Fa-f]+|\d+|[^\s]',raw)
 return [v for i,v in enumerate(values)if not(v==","and i+1<len(values)and values[i+1]in(")","]","}"))]
class ScheduleArmSources(unittest.TestCase):
 def test_original_hia_and_shared_direct_sources_unchanged(self):
  for name,pin in{**b.SOURCE_PINS,**c.API_SOURCE_PINS}.items():
   self.assertEqual(hashlib.sha256(c.read_file(ROOT/name)).hexdigest(),pin,name)
  self.assertEqual(b.CORE_SHA256,"0dcf22c3cdbac3969313df7ad87ae73dca17c3341b221548a65da9e9e6cdc627")
 def test_all_nine_actual_slice_entry_helpers_preserved(self):
  before=c.read_file(ROOT/"hia/platform/worker_decisions_aarch64_v1/borrowed_extents.py").decode().replace("trnm.worker-decisions.","trnm.executor-schedule.")
  after=c.read_file(ROOT/b.PREFIX/"borrowed_extents.py").decode()
  self.assertEqual(len(functions(before)),9);self.assertEqual(functions(after),functions(before))
  contract=entry.entry_contract()
  self.assertIsNone(contract["fixed_business_input_cap"]);self.assertEqual(contract["length_representation_max"],(1<<63)-1)
  self.assertFalse(contract["rejected_calls_enter_core"]);self.assertFalse(contract["rejected_calls_touch_caller_memory"])
 def test_existing_typed_bridge_and_three_original_tests_preserved(self):
  before=c.read_file(ROOT/"trillionnium/crates/trnm-executor/src/schedule_native.rs").decode()
  after=c.read_file(ROOT/"trillionnium/crates/trnm-executor/src/schedule_aarch64_native.rs").decode()
  before=before.replace("M06_NATIVE","M06_ARM").replace("trnm_executor_schedule_hia_v1","trnm_executor_schedule_aarch64_hia_v1")
  self.assertEqual(tokens(before),tokens(after))
  for name in("selected_public_operations_execute_native_even_for_empty_domains",
              "reader_high_water_keeps_later_writer_out_of_earlier_reader_group",
              "transaction_indices_preserve_duplicate_ids_and_opaque_payloads"):
   self.assertIn("fn "+name+"(",after)
 def test_existing_c_cpp_and_rust_protocol_consumers_preserved(self):
  for name in("c_consumer.c","rust_consumer.rs"):
   before=c.read_file(ROOT/"hia/platform/executor_schedule_native_v1"/name).decode()
   after=c.read_file(ROOT/b.PREFIX/name).decode()
   before=before.replace("trnm_executor_schedule_hia_v1","trnm_executor_schedule_aarch64_hia_v1")
   self.assertEqual(before.count('"x86-64 ABI required"'),1)
   self.assertEqual(after.count('"LP64 AArch64 ABI required"'),1)
   before=before.replace('"x86-64 ABI required"','"LP64 AArch64 ABI required"')
   before=re.sub(r"\A/\*[\s\S]*?\*/","",before);after=re.sub(r"\A/\*[\s\S]*?\*/","",after)
   self.assertEqual(tokens(before),tokens(after),name)
 def test_target_feature_selection_preserves_original_implementations(self):
  crate=ROOT/"trillionnium/crates/trnm-executor"
  manifest=c.read_file(crate/"Cargo.toml").decode();build=c.read_file(crate/"build.rs").decode();owner=c.read_file(crate/"src/lib.rs").decode()
  self.assertIn("hia-schedule-native = []",manifest);self.assertIn("hia-schedule-aarch64 = []",manifest)
  self.assertIn('mod schedule;',build);self.assertIn('mod schedule_aarch64;',build)
  self.assertIn('schedule::run();',build);self.assertIn('schedule_aarch64::run();',build)
  self.assertEqual(len(re.findall(r'not\s*\(\s*any\s*\(\s*feature\s*=\s*"hia-schedule-native"\s*,\s*feature\s*=\s*"hia-schedule-aarch64"\s*,?\s*\)\s*\)',owner)),19)
  self.assertIn('compile_error!("select exactly one native scheduler target");',owner)
  self.assertIn("pub use schedule_native::{",owner);self.assertIn("pub use schedule_aarch64_native::{",owner)
 def test_original_comparison_and_production_budgets_are_retained(self):
  source=c.read_file(ROOT/b.PREFIX/"qualify.py").decode();ordinary=c.read_file(ROOT/b.PREFIX/"qualify_ordinary.py").decode()
  for call in("historical_view","corpus","protocol","decode_results","compare_original"):
   self.assertIn("original_qualification."+call+"(",source)
  self.assertIn('large[0]["count"]==8192',source);self.assertIn('timeout=900,cwd=historical',source)
  self.assertGreaterEqual(source.count("timeout=240"),4);self.assertGreaterEqual(ordinary.count("timeout=1800"),4)
  self.assertIn('all eighteen original ordinary-loader controls preserved',ordinary)
  self.assertIn('combined source rosters must include all four loaders',ordinary)
  self.assertFalse(set(SOURCES)&{"trillionnium/crates/trnm-executor/native/executor_schedule_aarch64_slices.hex"})
if __name__=="__main__":unittest.main()
