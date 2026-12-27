"""Independent enumeration of relative clocks at every word boundary."""
from collections import deque
import itertools
import json
from pathlib import Path
import unittest
import envelope as e


def closure(menu,p,b,lead,h,budget):
    first=(0,max(0,b-lead))
    seen={first}
    todo=deque([first])
    largest=0
    while todo:
        state=todo.popleft()
        for a,w in menu.values():
            source,reader=state
            for x,y in zip(a,w,strict=True):
                source+=x
                reader=max(source+h,reader)+y
                largest=max(largest,reader)
                if reader>budget:
                    return None
                source=max(0,source-p)
                reader=max(0,reader-p)
            end=(source,reader)
            if end not in seen:
                todo.append(end)
                seen.add(end)
    return largest


class Shifts(unittest.TestCase):
    def test_independent_states(self):
        symbols=[]
        for n in (1,2):
            for a in itertools.product((1,3),repeat=n):
                for w in itertools.product((1,3),repeat=n):
                    symbols.append((a,w))
        cases=0
        for first,second in itertools.combinations(symbols,2):
            menu={"a":first,"b":second}
            for p,b,h in itertools.product(range(1,5),(0,5,11),(0,2)):
                found=closure(menu,p,b,2,h,20)
                actual=e.worst(menu,p,b,2,h)
                self.assertEqual(found,None if actual is None else actual[0])
                for limit in (4,7):
                    want=closure(menu,p,b,2,h,limit)
                    self.assertEqual(want is not None,actual is not None and actual[0]<=limit)
                cases+=1
        self.assertEqual(cases,4560)

    def test_frontiers(self):
        menu={"a":([2,4,1],[1,1,3]),"b":([2,3],[2,1])}
        for start in range(10):
            for d in range(2,15):
                for h in range(3):
                    self.assertEqual(e.period(menu,start,3,d,h),next(
                        (p for p in range(6)if closure(menu,p,start,3,h,d)is not None),None))
                for p in range(2,6):
                    self.assertEqual(e.allowance(menu,p,start,3,d),max(
                        (h for h in range(d+1) if closure(menu,p,start,3,h,d)is not None),default=None))

    def test_burst(self):
        m={"a":([1,1],[1,3]),"b":([1,1],[3,1])}
        for key in m:
            self.assertEqual(e.worst({key:m[key]},2,0,0)[0],4)
        self.assertEqual(e.worst(m,2,0,0)[0],5)
        self.assertEqual(e.period(m,0,0,4),3)
        self.assertEqual(e.allowance(m,2,0,0,5),0)

    def test_three_required(self):
        m={"a":([4,3,6,6],[4,1,5,4]),"b":([6,5,5,4],[6,1,2,3]),
           "c":([6,6,3,4],[1,5,5,6])}
        def exhaustive(n):
            return max(e.play(m,x,5,0,0,0)[0] for x in itertools.product(m,repeat=n))
        self.assertEqual([exhaustive(n) for n in range(2,7)],[15,16,16,16,16])
        self.assertEqual(e.worst(m,5,0,0),[16,["a","c","b"],8])
        self.assertEqual(e.allowance(m,5,0,0,18),2)
        self.assertEqual(e.worst(m,5,0,0,3)[0],19)

    def test_receipt(self):
        import menu
        self.assertEqual(menu.report(),json.loads(Path(__file__).with_name("summary.json").read_bytes()))

    def test_bad_costs(self):
        for m in ({},{"a":([],[])},{"a":([0],[1])},{"b":([1,2],[3])}):
            with self.assertRaises(ValueError):
                e.worst(m,1,1,1)


if __name__=="__main__":
    unittest.main()
