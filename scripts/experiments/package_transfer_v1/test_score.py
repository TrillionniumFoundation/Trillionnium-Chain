"""Independent readback and boundary controls for package_transfer_v1."""
import itertools
import json
import unittest

from corpus import digest
from fit import np, choose, encode, factors, integer, distributed, controls, arrays, predict
from score import FILE, ORDER, fold, measure, render
from test_corpus import pinned

PIN = "efc63aef5cc55ffb1195a86b643054f4dd7128af218b60ebba5325d2bd76c958"


def matrix(truth, guesses):
    return [[sum(y==str(i) and p==str(j) for y,p in zip(truth,guesses,strict=True))
             for j in range(3)] for i in range(3)]


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows,cls.folds = pinned()
        cls.raw = FILE.read_bytes()
        cls.header,*cls.records = [json.loads(line) for line in cls.raw.splitlines()]

    def test_full_replay(self):
        self.assertEqual(digest(self.raw),PIN)
        self.assertEqual(render(measure(self.rows,self.folds)),self.raw)

    def test_all_predictions_including_choices(self):
        for row,(_,part) in zip(self.records,self.folds,strict=True):
            truth = "".join(str(self.rows[i]["label"]) for i in part[3])
            self.assertEqual(row["labels"],truth)
            self.assertEqual(set(row["predictions"]),set(ORDER))
            for key in ORDER:
                self.assertEqual(matrix(truth,row["predictions"][key]),row["outer"][key])
            selected = "proposal" if row["choice"]=="Adopt" else "parent"
            self.assertEqual(row[selected]["artifact"],row["artifact"])
            self.assertEqual(row["predictions"][selected],row["predictions"]["chosen"])

    def test_choices_cannot_see_outer_labels(self):
        for i,(names,part) in enumerate(self.folds):
            flipped = list(self.rows)
            for j in part[3]:
                flipped[j] = dict(flipped[j],label=(flipped[j]["label"]+1)%3)
            alt,_ = fold(i+1,names,part,flipped)
            record = self.records[i]
            for k in ("choice","predictions","review","artifact","parent","proposal"):
                self.assertEqual(record[k],alt[k])
            self.assertNotEqual(record["labels"],alt["labels"])

    def test_loss_and_small_support(self):
        before = [[0,50,0],[0,12,0],[0,0,1]]
        self.assertTrue(choose(before,[[3,47,0],before[1],before[2]]))
        self.assertFalse(choose(before,[[2,48,0],before[1],before[2]]))
        self.assertFalse(choose(before,[[50,0,0],[1,11,0],before[2]]))
        self.assertFalse(choose(before,before))

    def test_margins_include_ties(self):
        w = np.zeros((3,257))
        w[1:,0]=0.5
        w[:,1]=0.25
        w[0,2]=1
        q,n = integer(w)
        x = np.array([[*v]+[0]*253+[8] for v in itertools.product(range(-1,2),repeat=3)])
        y = predict(x,(q,n))
        expected = [max(range(3),key=lambda i:sum(int(a)*int(b) for a,b in zip(v,q[i],strict=True))) for v in x]
        self.assertEqual(expected,y.tolist())
        self.assertEqual(len(encode(n)),7756)
        self.assertEqual(len(factors(np.zeros_like(n),n)),520)

    def test_range_boundaries(self):
        w = np.zeros((3,257))
        w[0,0]=32
        with self.assertRaises(ValueError):
            integer(w)
        w[0,0]=16
        w[1,0]=-16
        with self.assertRaises(ValueError):
            integer(w)
        n = np.zeros_like(w,dtype=np.int64)
        with self.assertRaises(ValueError):
            factors(n,n)
        n[1,0]=16384
        with self.assertRaises(ValueError):
            factors(-n,n)

    def test_controls_primal(self):
        for _,(a,b,_,e) in self.folds:
            t = [self.rows[i] for i in a+b]
            x,y = arrays(t)
            x=x/8
            z,_=arrays([self.rows[i] for i in e])
            weights = 1/(3*np.bincount(y)[y,None])
            w = np.linalg.solve(x.T@(weights*x)+0.01*np.eye(257),x.T@(weights*np.eye(3)[y]))
            self.assertEqual(controls(t,z)["ridge"].tolist(),np.argmax(z@w,axis=1).tolist())

    def test_per_package_reordering(self):
        for _,(a,b,_,_) in self.folds:
            for indices in [a,a+b]:
                t = [self.rows[i] for i in indices]
                p,k = distributed(t)
                r,j = distributed(t[::-1])
                self.assertEqual((k,j),(4,4))
                self.assertTrue(np.array_equal(integer(p)[0],integer(r)[0]))


if __name__=="__main__":
    unittest.main()
