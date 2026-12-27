"""Offline minimum-norm readout check with an independently supplied coefficient witness.

Only for small, already authorized integer arrays. No access, receipt or value decision.
"""
import struct


def require(ok):
    if not ok:
        raise ValueError("invalid minimum-norm evidence")


def matrix(a,r,c,bound):
    require(type(a) is tuple and len(a)==r)
    for row in a:
        require(type(row) is tuple and len(row)==c)
        require(all(type(v) is int and abs(v)<=bound for v in row))


def units(word):
    # Positive binary32 magnitude counted in units of the smallest subnormal.
    # The successor of the last finite number is a formal 2^128 here.
    e,f = divmod(word,1<<23)
    return f if e==0 else ((1<<23)+f)<<(e-1)


def nearest(word,n,d):
    """Check candidate bits against exact neighboring midpoints. Ties choose even."""
    sign = word>>31
    w = word&0x7fffffff
    if w>=0x7f800000 or sign!=int(n<0):
        return False
    t = abs(n)<<150
    m = units(w)
    hi = d*(m+units(w+1))
    if t>hi or (t==hi and w%2):
        return False
    if w:
        lo = d*(m+units(w-1))
        if t<lo or (t==lo and w%2):
            return False
    return True


def verify(a,y,shift,coeff,den,wire):
    """X=A/2^shift, target Y. Check output-major f32le W from W*=2^shift C A / den.

    Return only after all entries of the rational interpolation and wire image pass.
    Callers bind the authorized ordered inputs and the chosen feature representation.
    """
    require(type(a) is type(y) is tuple and 1<=len(a)<=8 and len(a)==len(y))
    require(type(a[0]) is type(y[0]) is tuple)
    r,p,k = len(a),len(a[0]),len(y[0])
    require(1<=p<=384 and 1<=k<=28 and type(shift) is int and 0<=shift<=40)
    require(type(den) is int and 1<=den<1<<1024)
    require(type(wire) is bytes and len(wire)==4*p*k)
    matrix(a,r,p,1<<shift)
    matrix(y,r,k,16)
    matrix(coeff,k,r,(1<<1024)-1)
    # No inverse, determinant, iterative training, floating arithmetic or file access.
    cols = tuple(zip(*a,strict=True))
    for j,c in enumerate(coeff):
        u = [sum(x*z for x,z in zip(c,col,strict=True)) for col in cols]
        for i,row in enumerate(a):
            require(sum(x*z for x,z in zip(u,row,strict=True))==den*y[i][j])
        for h,n in enumerate(u):
            word, = struct.unpack_from("<I",wire,4*(j*p+h))
            require(nearest(word,n<<shift,den))
    return True
