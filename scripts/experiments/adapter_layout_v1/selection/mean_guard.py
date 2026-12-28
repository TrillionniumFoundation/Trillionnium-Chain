"""A synthetic second-moment envelope for the *uncapped* paired gain."""
from math import isfinite
import numpy as np


def moments(teacher, estimate, coefficient):
    size = teacher.shape[0]
    target = coefficient*teacher
    a = (-0.05*target@target.T + target@estimate.T + estimate@target.T
         - estimate@estimate.T)
    h = (estimate-0.05*target)/16
    mean = np.trace(a)/size-0.05/256
    off = a.copy()
    np.fill_diagonal(off,0)
    var = 2*(np.square(off).sum()+2*np.square(h).sum())/size**2
    return float(mean), float(var+mean**2)


def parameters(teacher, estimate):
    pos = moments(teacher,estimate,1)
    neg = moments(teacher,estimate,-3)
    width = pos[0]-neg[0]
    slope = max(0.0,(neg[1]-pos[1])/width) if width else 0.0
    intercept = max(0.0,pos[1]+slope*pos[0],neg[1]+slope*neg[0])+1.e-12
    ref = max(pos[0],neg[0])
    rate = min(2*ref/intercept if ref>0 else 1.,3.6/slope if slope else 1.e6)
    if not 0 < rate <= 1.e6 or rate*slope > 4:
        raise ValueError("invalid stake")
    return dict(positive=pos,negative=neg,slope=slope,intercept=intercept,rate=rate)


def test_path(gains, params, batch, threshold):
    lam = params["rate"]
    unit = 1+params["intercept"]*lam**2/4
    value = peak = 1.0
    for n,g in enumerate(gains,1):
        if not isfinite(g):
            raise ValueError("nonfinite gain")
        value *= max(0.,1+lam*g/2)**2/unit
        if not isfinite(value):
            raise ArithmeticError("out of range")
        if n%batch==0:
            peak = max(value,peak)
            if value>=threshold:
                return True,n,peak
    return False,len(gains),peak
