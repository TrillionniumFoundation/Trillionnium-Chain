"""Three additive base-three arrays for an exact static priority on known public identifiers."""
from collections import deque
from struct import Struct

from public_fit_dispatch import KEY,ROLES
from public_fit_order import ahead
from public_native_fit import require

HEADER = Struct(">cI3B")
ENTRY = Struct(">32sB")


def columns(key,width):
    require(type(key) is bytes and len(key)==KEY and width>=1,"content id")
    return tuple(i*width+int.from_bytes(key[8*i:8*i+8],"big")%width for i in ROLES)


def peel(keys,width):
    edges = [columns(key,width) for key in keys]
    incident = [set() for _ in range(width*3)]
    for j,edge in enumerate(edges):
        for v in edge:
            incident[v].add(j)
    available = deque(i for i,a in enumerate(incident) if len(a)==1)
    record = []
    while available:
        col = available.popleft()
        if len(incident[col])!=1:
            continue
        j, = incident[col]
        record.append((j,col))
        for v in edges[j]:
            incident[v].remove(j)
            if len(incident[v])==1:
                available.append(v)
    if len(record)==len(edges):
        return tuple((j,i,edges[j]) for j,i in reversed(record))
    return None


def layout(keys):
    n = len(keys)
    require(n and sorted(set(keys))==list(keys),"unique sorted keys")
    start,stop = (126*n+299)//300,(2*n+2)//3
    for width in range(start,stop+1):
        steps = peel(keys,width)
        if steps is not None:
            return width,steps
    raise ValueError("layout did not peel")


def pack(cells):
    require(all(x in ROLES for x in cells),"invalid trit")
    return bytes(sum(x*3**i for i,x in enumerate(cells[j:j+5])) for j in range(0,len(cells),5))


def unpack(payload,size):
    require(len(payload)==(size+4)//5 and size>0,"wrong array size")
    cells = [v//(3**i)%3 for v in payload for i in range(5)][:size]
    require(pack(cells)==payload,"noncanonical array")
    return cells


def build(keys,owners,order):
    require(tuple(sorted(order))==ROLES and len(keys)==len(owners),"build shape")
    require(all(label in ROLES for label in owners),"label")
    width,steps = layout(keys)
    entries = [0]*(width*3)
    for j,i,edge in steps:
        require(entries[i]==0 and i in edge,"duplicate column")
        entries[i] = (owners[j]-sum(entries[v] for v in edge))%3
    return HEADER.pack(b"T",width,*order)+pack(entries)


def load(packet):
    require(len(packet)>=HEADER.size,"short table")
    tag,width,*ranking = HEADER.unpack_from(packet)
    require(tag==b"T" and tuple(sorted(ranking))==ROLES,"priority header")
    entries = unpack(packet[HEADER.size:],3*width)
    def decide(key,x):
        return ahead(ranking,sum(entries[v] for v in columns(key,width))%3)
    return decide


def changes(keys,old,new):
    require(sorted(set(keys))==list(keys) and len(keys)==len(old)==len(new),"changes shape")
    require(all(y in ROLES for y in (*old,*new)),"owners")
    return b"D"+b"".join(ENTRY.pack(k,b) for k,a,b in zip(keys,old,new) if a!=b)


def update(decide,packet):
    require(packet[:1]==b"D" and (len(packet)-1)%ENTRY.size==0,"short changes")
    records = {}
    prev = b""
    for key,label in ENTRY.iter_unpack(packet[1:]):
        require(prev<key and label in ROLES,"unsorted update")
        records[key] = label
        prev = key
    def result(key,x):
        if key not in records:
            return decide(key,x)
        original = decide(key,x)
        return ahead(original,records[key])
    return result


def crossing(install_a,period_a,install_b,period_b):
    """Exact positive integer cycles with A strictly cheaper, upper=None means unbounded."""
    gap,rate = install_a-install_b,period_b-period_a
    if rate>0:
        return [max(1,gap//rate+1),None]
    if rate==0:
        return [1,None] if gap<0 else []
    upper = (-gap-1)//(-rate)
    return [1,upper] if upper>=1 else []
