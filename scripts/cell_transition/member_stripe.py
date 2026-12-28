"""Experimental scope-aligned, independent 2-of-3 storage objects."""
from hashlib import sha256
import struct

from pair_stripe import encode, restore

# Fixed order: environment, model base, seven configuration/tokenizer files, head.
ALL = tuple(range(10))
SCOPES = ((0,), (1,), tuple(range(2, 9)), (9,))
LAYOUTS = (
    tuple((i,) for i in ALL),
    (ALL,),
    SCOPES,
)
NAMES = ('member', 'version', 'scope')
ROW = struct.Struct('>BH32s')
TICKET = struct.Struct('>4s7B32s32s')
PARTIAL = struct.Struct('>4s7B')


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def manifest(mode, records):
    entries = b''.join(ROW.pack(i, n, bytes.fromhex(h)) for i, n, h in records)
    return b'HCT1' + bytes((mode,len(records))) + entries


def parse(mode, data):
    need(data[:5] == b'HCT1'+bytes((mode,)), 'catalog profile')
    rows = [(i,n,h.hex()) for i,n,h in ROW.iter_unpack(data[6:])]
    need(len(rows)==data[5], 'catalog count')
    return rows


def parts(mode, rows):
    """Return complete, disjoint units inside a caller's jointly granted member set."""
    keys = tuple(i for i,n,h in rows)
    chosen = [group for group in LAYOUTS[mode] if set(group).issubset(keys)]
    need(tuple(i for group in chosen for i in group) == keys, 'grant must comprise whole units')
    result = []
    for group in chosen:
        entry = [row for row in rows if row[0] in group]
        result.append((digest(manifest(mode,entry)),group,sum(n for i,n,h in entry)))
    return result


def complete(mode, op, version, model_hash, catalog):
    return TICKET.pack(b'HTK1',mode,op,version,255,0,1,2,bytes.fromhex(model_hash),sha256(catalog).digest())


def subset(mode, op, version, scope, rows):
    return PARTIAL.pack(b'HPT1',mode,op,version,scope,0,1,2)+manifest(mode,rows)


def recover(n, missing, load):
    """Always decode a whole approved unit, no adjacent source ranges."""
    return restore(n, [(0,n)], missing, load)[0]
