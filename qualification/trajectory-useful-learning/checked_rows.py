"""Verifier-local reuse for at most eight ordered feature rows, targets +/-4."""
from minimum_readout import verify,require,matrix


class CheckedRows:
    __slots__ = ("_a","_shift","_rows")

    def __init__(self,a,shift,q,den,table):
        require(type(a) is tuple and 1<=len(a)<=8 and type(a[0]) is tuple)
        require(type(shift) is int and 0<=shift<=40 and type(den) is int and 1<=den<1<<1024)
        r,p = len(a),len(a[0])
        require(1<=p<=384)
        matrix(a,r,p,1<<shift)
        matrix(q,r,r,(1<<1016)-1)
        require(type(table) is bytes and len(table)==(1<<r)*4*p)
        # Check each possible output across addresses, including complementary masks.
        for start in range(0,1<<r,28):
            ids = range(start,min(start+28,1<<r))
            y = tuple(tuple(4 if j>>i&1 else -4 for j in ids) for i in range(r))
            coeff = tuple(tuple(sum(y[i][j]*q[i][k] for i in range(r)) for k in range(r))
                          for j in range(len(ids)))
            verify(a,y,shift,coeff,den,table[4*p*start:4*p*ids.stop])
        self._a = a
        self._shift = shift
        self._rows = tuple(table[i:i+4*p] for i in range(0,len(table),4*p))

    def check(self,a,y,shift,wire):
        # Validate types before equality. True must never stand in for 1.
        require(type(shift) is int and shift==self._shift)
        r,p = len(self._a),len(self._a[0])
        matrix(a,r,p,1<<shift)
        require(a==self._a)
        require(type(y) is tuple and len(y)==r and type(y[0]) is tuple)
        k = len(y[0])
        require(1<=k<=28 and type(wire) is bytes and len(wire)==4*p*k)
        matrix(y,r,k,4)
        for j,col in enumerate(zip(*y,strict=True)):
            code = 0
            for i,v in enumerate(col):
                require(abs(v)==4)
                if v>0:
                    code |= 1<<i
            require(wire[4*p*j:4*p*(j+1)]==self._rows[code])
        return True
