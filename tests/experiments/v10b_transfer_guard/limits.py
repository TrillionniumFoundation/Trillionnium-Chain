"""No target labels required. Extreme sums only, with no backtracking or sample assignments."""
from fractions import Fraction as F
from math import lcm


def extrema(rows,k,length):
    """Rows hold (size, low0, high0, low2, high2). Choose k type-2 files with the stated total length."""
    scale=lcm(*(x.denominator for record in rows for vec in record[1:] for x in vec))
    width=len(rows[0][1])
    zero=(0,)*width
    states={(0,0):(1,zero,zero)}
    for n,lo0,hi0,lo2,hi2 in rows:
        nxt={}
        for use,lo,hi in ((0,lo0,hi0),(1,lo2,hi2)):
            a=tuple(int(v*scale) for v in lo)
            b=tuple(int(v*scale) for v in hi)
            for (m,t),(count,lower,upper) in states.items():
                key=m+use,t+n*use
                if key[0]>k or key[1]>length:
                    continue
                l=tuple(x+y for x,y in zip(a,lower,strict=True))
                u=tuple(x+y for x,y in zip(b,upper,strict=True))
                if key in nxt:
                    c,prev,post=nxt[key]
                    count+=c
                    l=tuple(map(min,prev,l))
                    u=tuple(map(max,post,u))
                nxt[key]=count,l,u
        states=nxt
    count,l,u=states[k,length]
    return count,[(F(a,scale),F(b,scale)) for a,b in zip(l,u,strict=True)]


def paired(histograms,first_only=False):
    """Compare two distinct rows within one file to one from each of two distinct files."""
    candidates=[v for v in histograms if sum(v)>1]
    m=len(candidates)
    if m<2:
        return None
    within=F()
    between=F()
    for counts in zip(*candidates,strict=True):
        p=[F(c,sum(hist)) for c,hist in zip(counts,candidates,strict=True)]
        within+=sum(F(c*(c-1),sum(hist)*(sum(hist)-1)) for c,hist in zip(counts,candidates,strict=True))/m
        between+=(sum(p)**2-sum(v*v for v in p))/(m*(m-1))
        if first_only:
            break
    return within,between


def bucket(n):
    return sum(n>j for j in (1,4,8,16))


def conditional(held,transfer,classes,file_counts,row_counts):
    """Source standardization and partial identification under unknown joint target counts."""
    if file_counts[1]!=0 or row_counts[1]!=0 or sum(file_counts)!=len(transfer):
        raise ValueError("fixed transfer inventory")
    observed={}
    for src,c in zip(held,classes,strict=True):
        n=src["size"]
        v=[F(src["raw"],n),F(src["run"],n),F(src["run"]-src["raw"],n)]
        for key in ((c,None),(c,bucket(n))):
            observed.setdefault(key,[]).append(v)
    means={k:[sum(a)/len(a) for a in zip(*rows,strict=True)] for k,rows in observed.items()}
    counts=[classes.count(c) for c in range(3)]
    weights=[counts,[counts[0],0,counts[2]],file_counts]
    scenario=[[sum(m*means[c,None][j] for c,m in enumerate(w))/sum(w)
               for j in range(3)] for w in weights]
    items=[]
    gaps=set()
    for target in transfer:
        n=target["size"]
        options=[]
        for c in (0,2):
            key=c,bucket(n)
            if key in means:
                low=high=means[key]
            else:
                gaps.add(key)
                low=[F(0),F(0),-F(n-1,n)]
                high=[F(1),F(1),F(n-1,n)]
            reverse=F(target["reversed"][c]-target["sum_labels"][c],n)
            options.extend([low+[reverse],high+[reverse]])
        items.append((n,*options))
    count,bounds=extrema(items,file_counts[2],row_counts[2])
    return dict(n=counts,by_class=[means[k,None] for k in range(3)],scenarios=scenario,
                unknown=sorted(gaps),possible=count,
                bounds=[(a/len(transfer),b/len(transfer)) for a,b in bounds])
