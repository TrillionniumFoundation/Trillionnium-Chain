"""A table-free, one-step reader for previously validated offline trees.

The returned amount is a simulation score. No order is transmitted.
"""
from dataclasses import dataclass


def require(value):
    if not value:
        raise ValueError("unexpected trade observation")


@dataclass(frozen=True)
class Purchase:
    buyer: int
    external: int


@dataclass(frozen=True)
class Close:
    total: int
    credits: tuple


def read(node,supply,mode,observations,total=None):
    """Replay a transcript. The runner must separately establish its provenance."""
    require(type(supply) is int and 0<=supply<=15 and mode in ("sign","net"))
    left = supply
    spent = used = 0
    events = iter(observations)
    missing = object()
    while set(node)=={"buy","next"}:
        i,m = node["buy"]
        require(type(i) is int and type(m) is int and 0<=i<4 and 0<m<15)
        b = 1<<i
        external = m^b
        require(m&b and not used&b and external and not external&~left)
        observed = next(events,missing)
        if observed is missing:
            require(total is None)
            return Purchase(i,external)
        require(type(observed) is int and observed>0 and (mode=="net" or observed==1))
        matches = [child for v,child in node["next"] if type(v) is int and v==observed]
        require(len(matches)==1)
        used |= b
        left ^= external
        spent += observed
        node = matches[0]
    require(set(node)=={"pay"} and next(events,missing) is missing)
    if total is None:
        return None
    require(type(total) is int and total>=0 and (mode=="sign" or spent==total))
    entries = [x for v,x in node["pay"] if type(v) is int and v==total]
    require(len(entries)==1)
    amounts = tuple(entries[0])
    require(len(amounts)==4 and all(type(v) is int and v>=0 for v in amounts))
    require(sum(amounts)==total)
    return Close(total,amounts)
