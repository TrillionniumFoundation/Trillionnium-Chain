import json
from itertools import permutations
from pathlib import Path
import os
import unittest

from memory_credit import (encode, decode, frontier, grouped, order_plan, replay,
                           run, select, sizes, states, decompose)


def sample(values):
    return {i:(tuple(row),i.bit_count(),0,0) for i,row in enumerate(values)}


class Pricing(unittest.TestCase):
    def test_labels(self):
        self.assertEqual([encode(decode(x)) for x in range(256)],list(range(256)))
        with self.assertRaises(ValueError):
            encode([0,1,4,0])

    def test_tied_history(self):
        # At state 3 one history has a smaller dip. Once state 7 dominates
        # both losses, the history with greater total can win instead.
        data = sample([(5,5),(5,5),(4,11),(6,8),(0,0),(0,0),(0,0),(3,7)])
        best,value = order_plan(data,7)
        self.assertEqual(value,2)
        self.assertEqual(best,(1,0,2))
        self.assertEqual(grouped(data,7),None)

    def test_atomic(self):
        data = sample([(5,5),(3,8),(7,4),(5,6)])
        self.assertEqual(grouped(data,3),(2,(3,)))
        self.assertEqual(grouped(data,0),(0,()))
        self.assertEqual(replay(data,10,[3])["largest_step_pp"],"0")
        self.assertEqual(order_plan(data,3)[1],1)

    def test_price(self):
        data = sample([(0,),(2,),(1,),(5,)])
        # Both singletons lose on the upper envelope.
        self.assertEqual(frontier(data,10),[[decode(3),"0","25600"],[decode(0),"25600",None]])
        self.assertEqual(frontier(sample([(4,),(4,)]),10)[0][0],decode(1))

    def test_complementarity(self):
        data = {x:((int((x&3)==3),),x.bit_count()+int((x&3)==3),0,0) for x in range(256)}
        report = decompose(data,1,[1<<j for j in range(8)])
        self.assertEqual(report["shares"][0]["pp"],"50")
        self.assertEqual(report["shares"][1]["removed_pp"],"100")
        self.assertEqual(report["shares"][0]["charged_bytes"],"3/2")


@unittest.skipUnless("PUBLIC_LINKS" in os.environ,"Hepta tables")
class Replay(unittest.TestCase):
    folder = Path(os.getenv("PUBLIC_LINKS","."))

    def read(self,n):
        return json.loads((self.folder/n).read_bytes())

    def test_report(self):
        self.assertEqual(run(self.folder),json.loads(Path(__file__).with_name("memory_credit.json").read_bytes()))

    def test_reprice_and_all_orders(self):
        for d in ("airline","retail"):
            packet = self.read(f"link_packets_{d}.json")
            receipts = self.read("link_receipts.json")[d]
            costs = sizes(d,packet,receipts)
            panel = self.read(f"link_dev_{d}.json")
            data,scale = states(panel,costs,3)
            self.assertEqual(panel["budget"],select(data))
            base = data[0][0]
            # Exhaustive, using separate direct prefix scoring.
            total = [sum(data[x][0])-sum(base) for x in range(256)]
            losses = [max(0,max(a-b for a,b in zip(base,data[x][0],strict=True))) for x in range(256)]
            def score(order):
                now,drop,gain = 0,0,0
                for i in order:
                    now += 1<<i
                    gain += total[now]
                    drop = max(drop,losses[now])
                return drop,-gain,order
            check = min(map(score,permutations(range(8))))
            path,value = order_plan(data,255)
            self.assertEqual((path,value),(check[-1],check[0]))
            panel["rows"][1][1] -= 1
            with self.assertRaisesRegex(ValueError,"state price"):
                states(panel,costs,3)


if __name__=="__main__":
    unittest.main()
