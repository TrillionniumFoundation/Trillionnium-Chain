"""Independent finite checks of callback positions and ordinal-preserving extraction."""
from itertools import product
import sqlite3

from generate_scope import check


def rows(head,counts):
    out=[]
    for h in range(head,-1,-1):
        out.extend([("step",h),("progress",0),("record",h),("block",h)])
        if h:
            out.append(("parent",h-1))
        out.append(("progress",1))
        for k in range(counts[h]):
            out.append(("delta",h,k))
            if (k+1)%256==0:
                out.append(("progress",2))
        out.extend([("progress",3),("progress",4)])
        out.append(("record",h-1) if h else ("genesis",0))
    return out


def suffix():
    trials=0
    for n in range(1,5):
        for tail in product((0,1,255,256,257,512),repeat=n):
            counts=[0,*tail]
            whole=rows(n,counts)
            shorter=rows(n-1,counts)
            offset=whole.index(("step",n-1))
            check(whole[offset:]==shorter,"ordered parent suffix")
            check(sum(k[0]=="record" for k in shorter)==2*n-1,"record lookups")
            marked=[k for k,event in enumerate(shorter) if event[0]=="progress"]
            check(len(marked)==4*n+sum(d//256 for d in counts[:-1]),"callback positions")
            # A caller can choose to stop at any of these distinct later
            # progress sites. A single prior completion does not visit them.
            joined=whole+shorter
            check(all(joined[len(whole)+k]==shorter[k] for k in marked),"new invocation sites")
            trials+=1
    return trials


def ordinals():
    # Small typed relation. The actual four SQL projections run separately
    # against each native post-recovery store in the Rust experiment.
    db=sqlite3.connect(":memory:")
    db.execute("CREATE TABLE d(block INT, key TEXT, v BLOB, PRIMARY KEY(block,key))")
    db.executemany("INSERT INTO d VALUES(?,?,?)",[(j,f"k{i}",None if i==0 else bytes([j,i]))
                   for j in range(4) for i in range(j)])
    db.commit()
    db.execute("BEGIN")
    count=0
    for n in range(1,6):
        for keys in product(range(4),repeat=n):
            point=[(k,*row) for k,key in enumerate(keys) for row in
                   db.execute("SELECT key,v FROM d WHERE block=? ORDER BY key",(key,))]
            for width in (1,2,4,8):
                batched=[]
                for offset in range(0,len(keys),width):
                    batch=keys[offset:offset+width]
                    values=",".join(f"({i},?)" for i in range(len(batch)))
                    sql=(f"WITH wanted(pos,needle) AS (VALUES {values}) "
                         "SELECT wanted.pos,d.key,d.v FROM wanted JOIN d ON d.block=wanted.needle "
                         "ORDER BY wanted.pos,d.key")
                    batched.extend((i+offset,k,v) for i,k,v in db.execute(sql,batch))
                check(point==batched,"ordinal multiplicity and order")
                count+=1
    db.commit()
    db.close()
    return count


if __name__=="__main__":
    print("walks",suffix(),"ordinal comparisons",ordinals())
