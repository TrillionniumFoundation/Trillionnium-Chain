"""V9 structural source admission negative controls, no runtime or authority claim."""
import hashlib,json
from pathlib import Path
import unittest
from hia.platform.node_initialization_successor_v9 import admission as v9,historical_worker_admission as worker

ROOT=Path(__file__).resolve().parents[2]
def canonical(x):return (json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
def sha(x):return hashlib.sha256(x).hexdigest()
class NodeInitializationSuccessorV9Tests(unittest.TestCase):
 def test_exact_source_review_and_unknown_historical_refusals(self):
  raw=(ROOT/v9.SCOPE).read_bytes();scope=json.loads(raw)
  a={"bytes":1,"sha256":"a"*64};b={"bytes":1,"sha256":"b"*64}
  review={"schema":v9.REVIEW_SCHEMA,"base_commit":scope["parent"],"scope_sha256":sha(raw),
      "modified":{n:{"before":a,"after":b} for n in scope["paths"]["modified"]},
      "added":{n:a for n in scope["paths"]["added"]},"admitted":{n:a for n in scope["paths"]["admitted"]},"relocated":scope["relocation"]}
  review["added"][v9.ARCHIVE]=scope["relocation"][v9.OLD]["identity"]
  good=canonical(review);v9.validate_review(raw,sha(raw),good,sha(good))
  for bad in ("unknown.py",v9.HELD_W1_REPORT,"hia/platform/node_initialization_successor_v8/rebind.py"):
   wrong=json.loads(good);wrong["added"][bad]=a;changed=canonical(wrong)
   with self.assertRaises(ValueError):v9.validate_review(raw,sha(raw),changed,sha(changed))
  wrong=json.loads(raw);wrong["current_role_holds"]=[];sr=canonical(wrong);rr=json.loads(good);rr["scope_sha256"]=sha(sr);rr=canonical(rr)
  with self.assertRaises(ValueError):v9.validate_review(sr,sha(sr),rr,sha(rr))
 def test_exact_historical_worker_lock_drift_and_current_hold(self):
  before={worker.LOCK:worker.OLD_LOCK,"retained":worker.OLD_LOCK}
  after={worker.LOCK:worker.CURRENT_LOCK,"retained":worker.OLD_LOCK}
  review={"modified":{worker.LOCK:{"before":worker.OLD_LOCK,"after":worker.CURRENT_LOCK}}}
  self.assertEqual(set(worker.exact_drift(before,after,review)),{worker.LOCK})
  for wrong in (before,{**after,"retained":worker.CURRENT_LOCK}):
   with self.assertRaises(ValueError):worker.exact_drift(before,wrong,review)
