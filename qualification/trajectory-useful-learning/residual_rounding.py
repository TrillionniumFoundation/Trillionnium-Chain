"""Forward error for an ordered binary32 residual head, in exact rationals."""
from fractions import Fraction as Q

U = Q(1,2**24)
ETA = Q(1,2**149)


def gamma(n):
    if type(n) is not int or not 0<n<2**24:
        raise ValueError("rounding depth")
    return n*U/(1-n*U)


def dot_error(width,rows,frob,norm):
    """Bound the vector 2-norm of rounding in an ordinary matrix-vector product."""
    g = gamma(width+1)
    return g*frob*norm+rows*(2*width)*ETA*(1+g)


def radius(a,b,x=Q(1001,1000),w=7,c=1):
    """Fixed 384,4,384,1, Euclidean/Frobenius upper bounds only."""
    if any(type(v) not in (int,Q) or v<0 or v>1024 for v in (a,b,x,w,c)):
        raise ValueError("norm caps")
    # h=A x
    eh = dot_error(384,4,a,x)
    h = a*x+eh
    # t=B h
    et = b*eh+dot_error(4,384,b,h)
    t = b*a*x+et
    # z=x+t
    ez = et+U*(x+t)+384*ETA
    z = x+b*a*x+ez
    # y=dot(W_j,z)+c_j
    er = w*ez+dot_error(384,1,w,z)
    r = w*(x+b*a*x)+er
    return er+U*(r+c)+ETA
