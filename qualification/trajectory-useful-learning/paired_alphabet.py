"""Exact finite alphabet for synchronized paired-outcome packets."""
from math import comb


def require(value):
    if not value:
        raise ValueError("invalid count, rank or packet")


def size(n,full):
    require(type(n) is int and 0<=n<=65535 and type(full) is bool)
    return (n+1)*comb(n+3,3) if full else comb(n+2,2)


def rank(n,full,record):
    limit=size(n,full)
    require(len(record)==(5 if full else 3) and all(type(v) is int and v>=0 for v in record))
    a,b,c=record[:3]
    require(a+b+c==n)
    code=a+comb(a+c+1,2)
    if full:
        h,s=record[3:]
        require(c<=h<=n-a and s<=n)
        code=(code+comb(a+h+2,3))*(n+1)+s
    require(0<=code<limit)
    return code


def unrank(n,full,code):
    upper=size(n,full)
    require(type(code) is int and 0<=code<upper)
    if full:
        code,s=divmod(code,n+1)
    k=3 if full else 2
    positions=[0]*k
    ceiling=n+k
    for j in range(k,0,-1):
        lo,hi=j-1,ceiling
        while hi-lo>1:
            mid=(lo+hi)//2
            if comb(mid,j)<=code:
                lo=mid
            else:
                hi=mid
        code-=comb(lo,j)
        positions[j-1]=lo
        ceiling=lo
    require(code==0)
    a=positions[0]
    c=positions[1]-a-1
    base=(a,n-a-c,c)
    return base+(positions[2]-a-2,s) if full else base


def width(product):
    require(type(product) is int and product>0)
    return ((product-1).bit_length()+7)//8


def pack(rows):
    """Rows are triples (length, full, record), with a fixed out-of-band schedule."""
    word=0
    product=1
    for n,full,record in rows:
        word+=rank(n,full,record)*product
        product*=size(n,full)
    return word.to_bytes(width(product),"big")


def unpack(schedule,raw):
    product=1
    table=[]
    for n,full in schedule:
        radix=size(n,full)
        product*=radix
        table.append((n,full,radix))
    require(isinstance(raw,bytes) and len(raw)==width(product))
    word=int.from_bytes(raw,"big")
    require(word<product)
    result=[]
    for n,full,radix in table:
        word,digit=divmod(word,radix)
        result.append(unrank(n,full,digit))
    require(word==0)
    return result
