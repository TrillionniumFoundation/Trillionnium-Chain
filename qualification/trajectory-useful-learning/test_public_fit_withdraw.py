import unittest

import numpy as np

import public_fit_withdraw as w
import public_fit_quality as q


class ExactCells(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(41)
        self.x = rng.integers(-8,9,size=(12,w.N))
        self.y = np.array([-1,2,-1])
        self.files = [(1,w.L//5,self.x[:5],self.y),(2,w.L//7,self.x[5:],self.y)]
        self.models = rng.integers(-100,101,size=(5,3,3,w.N))

    def test_moments(self):
        a = w.first(self.files)
        b = w.first(list(reversed(self.files)))
        self.assertTrue(np.array_equal(a,b))
        g,h = w.equation(a.sum(axis=0))
        z = self.x/8
        weights = np.array([1/5]*5+[1/7]*7)
        np.testing.assert_allclose(g,(z.T*weights)@z,atol=1.e-13)
        np.testing.assert_allclose(h,np.outer((z.T*weights).sum(1),self.y/3),atol=1.e-13)
        for lam in q.LAMBDAS:
            raw = q.solve(z,np.tile(self.y/3,(12,1)),weights,lam)
            self.assertTrue(np.array_equal(w.solution(g,h,lam),raw))

    def test_center(self):
        x = w.targets(self.files,self.models)
        b = np.zeros((w.N,3))
        for k,_,z,y in self.files:
            t = []
            for model in self.models[k]:
                residual = z/8@model.T/1024-y/3
                t.append(-(residual*residual).sum(axis=1))
            t = np.stack(t,axis=1)
            b += (z.T/8)@(t-t.mean(1,keepdims=True))/len(z)
        np.testing.assert_allclose(x.astype(float)/float(8*27*w.S*w.S*w.L),b,atol=1.e-13)
        self.assertTrue(np.array_equal(x,w.unpack(w.packet(x),x.shape)))

    def test_high(self):
        z = np.full((156,w.N),8,dtype=np.int64)
        m = np.zeros_like(self.models)
        m[0,2] = 32767
        x = w.targets([(0,w.L//156,z,self.y)],m)
        self.assertTrue(np.all(x[:,2]<0))
        self.assertTrue(np.all(x.sum(1)==0))
        self.assertGreater(abs(x[0,2]),1<<100)
        self.assertTrue(np.array_equal(x,w.unpack(w.packet(x),x.shape)))
        with self.assertRaises(OverflowError):
            w.packet(np.array([1<<127],dtype=object))

    def test_invalid(self):
        row = dict(split="train",file="x",x=[1]*w.N,label=1)
        w.group([row])
        for change in (dict(split="consumer"),dict(x=[9]*w.N),dict(label=0)):
            with self.assertRaises(ValueError):
                w.group([row,dict(row,**change)])
        with self.assertRaises(ValueError):
            w.unpack(w.packet(np.array([0,2])),(3,))
