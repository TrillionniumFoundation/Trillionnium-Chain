"""Small synthetic checks of training math, without evaluation rows."""
import unittest

import numpy as np

import public_fit_specialists as s


class Specialists(unittest.TestCase):
    def fixture(self):
        rng = np.random.default_rng(1888)
        x = rng.integers(-8,9,size=(70,12))/8
        x[:,-1] = 1
        y = np.eye(3)[rng.integers(0,3,size=len(x))]-1/3
        d = 1/(1+rng.integers(0,10,size=len(x)))
        return x,y,d

    def test_joint_equations(self):
        x,y,d = self.fixture()
        _,z,_,r = s.directions(x,d)
        answers,center,_,_ = s.specialists(z,y,d,r)
        # Independent least-squares design with one joint row per region and training example.
        n = z.shape[1]
        rows,targets = [],[]
        for j in range(3):
            k = slice((j+1)*n,(j+2)*n)
            for i,row in enumerate(z):
                v = np.zeros(4*n)
                v[k] = row
                factor = np.sqrt(d[i]*r[i,j])
                rows.append(v*factor)
                targets.append(y[i]*factor)
            for basis in np.eye(n):
                v = np.zeros(4*n)
                v[:n],v[k] = basis,-basis
                rows.append(v*np.sqrt(s.LOCAL))
                targets.append(np.zeros(3))
        for basis in np.eye(n):
            rows.append(np.r_[basis,np.zeros(3*n)]*np.sqrt(s.GLOBAL))
            targets.append(np.zeros(3))
        direct = np.linalg.lstsq(np.stack(rows),np.stack(targets),rcond=None)[0]
        np.testing.assert_allclose(direct,np.vstack([center,*answers]),atol=1.e-11)

    def test_geometry(self):
        x,y,d = self.fixture()
        scale,z,route,r = s.directions(x,d)
        np.testing.assert_allclose(r.sum(axis=1),1)
        np.testing.assert_array_equal((x@route.T).argmax(1),r.argmax(1))
        model,_,_,_ = s.specialists(z,y,d,r)
        np.testing.assert_allclose((x/scale)@model[0],(z@model[0])*np.linalg.norm(x/scale,axis=1)[:,None])
        duplicate = np.repeat(x,2,axis=0)
        _,_,other,_ = s.directions(duplicate,np.repeat(d/2,2))
        np.testing.assert_array_equal(route,other)

    def test_unlabeled_router(self):
        x,y,d = self.fixture()
        scale,z,route,r = s.directions(x,d)
        p = s.specialists(z,y,d,r)[0]
        swapped = s.specialists(z,y[:,::-1],d,r)[0]
        np.testing.assert_allclose(p[:,:,::-1],swapped,atol=1.e-12)
        with self.assertRaises(ValueError):
            s.fit([{"split":"evaluation_b"}],{})
