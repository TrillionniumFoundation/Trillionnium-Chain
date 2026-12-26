"""Small public-shape fixtures. Exercise real pipe framing, fits, cache membership and refresh."""
import unittest

import numpy as np

import public_fit_compact as compact
import public_fit_compact_run as run
import public_fit_withdraw as w
import public_fit_withdraw_cells as raw
from public_fit_compact_cells import running
from public_native_fit import CLASSES,FEATURE,SOURCE
from model_contract import FAMILY


def fixture():
    rng = np.random.default_rng(751)
    shards = {}
    for cell in run.IDS:
        records = []
        for k in range(5):
            n = 1+(k+cell)%3
            x = rng.integers(-8,9,size=(n,w.N))
            x[:,-1] = 8
            label = 3*np.eye(3,dtype=np.int64)[(k+cell)%3]-1
            records.append((k,w.L//n,x,label))
        shards[cell] = records
    base = dict(schema="hepta-source-owner-linear-256-v1",family=FAMILY.hex(),source=SOURCE,
                classes=CLASSES.copy(),scale=1024,feature=FEATURE,base=[[0]*w.N for _ in range(3)])
    return shards,base


class Compact(unittest.TestCase):
    def test_exact(self):
        shards,base = fixture()
        files = [f for a in shards.values() for f in a]
        totals = compact.exact(files)
        restored = w.unpack(w.packet(totals),compact.STATS)
        np.testing.assert_array_equal(totals,restored)
        heads,all_heads,g = compact.from_integer(totals)
        old,full = w.heads(w.first(files))
        np.testing.assert_array_equal(heads[:,:3],old)
        np.testing.assert_array_equal(all_heads[:3],full)
        np.testing.assert_array_equal(compact.expanded_heads(compact.compact_heads(heads)),heads)
        rhs = compact.restore(compact.targets(files,heads))
        for i,ids in enumerate(compact.ORDER):
            np.testing.assert_array_equal(rhs[i],w.targets(files,heads[:,list(ids)]))
        pair = compact.export(base,g,all_heads,rhs.astype(float)/float(216*w.L*w.S*w.S))
        self.assertEqual(compact.local_fit(files,base),pair)
        cache = sum(compact.fold_dense(shard) for shard in shards.values())
        self.assertEqual(compact.local_fit(files,base,cache),pair)

    def test_eager(self):
        shards,base = fixture()
        with running() as pool:
            active = run.Active(pool,"eager",base)
            inputs = {j:raw.encode(v) for j,v in shards.items()}
            active.install(inputs)
            active.full(run.IDS)
            full = active.model
            active.anticipate()
            self.assertEqual(len(active.spares),7)
            active.withdraw(3)
            self.assertEqual(active.spares,{})
            self.assertNotIn(3,active.dense)
            self.assertNotIn(3,active.rows)
            self.assertEqual(active.model,compact.local_fit([f for i,v in shards.items() if i!=3 for f in v],base))
            active.install({3:inputs[3]})
            active.full([3])
            self.assertEqual(full,active.model)
            active.clear()
            pool.audit()
        self.assertEqual(len(pool.procs),7)
        self.assertTrue(all(not p.is_alive() for p in pool.procs))


if __name__=="__main__":
    unittest.main()
