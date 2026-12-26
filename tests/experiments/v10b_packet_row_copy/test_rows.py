"""Check byte-accounting bounds, replay controls and the retained paired comparison."""
import copy
from itertools import product
import json
from pathlib import Path
import sys
import unittest

import prepare
from compare import (COUNTS, HERE, OLD, checked, copy_bounds, decode, identical, metrics, packed,
                     study, verified, work)


def audit_content(root):
    raw=(Path(root)/prepare.PATH).read_bytes()
    source=raw.decode()
    updated=prepare.render(raw)
    prepare.check(prepare.digest(updated)==prepare.PATCHED,"exact temporary reader")
    prefix="fn native_block_with_cache("
    suffix="// Match the existing state-root grammar:"
    old,inside=source.split(prefix,1)
    body,rest=inside.split(suffix,1)
    new=updated.decode()
    left,newpart=new.split(prefix,1)
    changed,right=newpart.split(suffix,1)
    prepare.check((left,right)==(old,rest),"no change outside native block read")
    for token in ("NATIVE_BLOCK_SQL","NATIVE_PARENT_SQL","packet.id()?",'sequence_root("transactions"',
                  "history.packet(","history.retain_packet(","NATIVE_STATE_GENESIS","NATIVE_STATE_PARENT",
                  "consensus::required_work(",".query_row(",".prepare_cached(",
                  "h.network == settings.network()","Some(h.parent) == parent","h.parameters == settings.parameters()",
                  "h.height == height","h.state == state","h.transactions == transactions","ensure(",
                  'hash(b"native-authenticated-packet-v1"'):
        prepare.check(body.count(token)>0 and body.count(token)==changed.count(token),token)
    prepare.check(changed.count('packet.ok_or("NATIVE_STATE_PACKET")?')==1 and
                  changed.count('packet.as_deref().ok_or("NATIVE_STATE_PACKET")?')==1 and
                  changed.count('"NATIVE_STATE_PACKET"')==1+body.count('"NATIVE_STATE_PACKET"'),
                  "missing packet and owned digest input")
    prepare.check(changed.count("row.get_ref(3)?")==1 and changed.count("raw.to_vec()")==1 and
                  changed.index("ValueRef::Blob")<changed.index("history.packet(")<changed.index("raw.to_vec()")
                  <changed.index("Packet::decode("),"borrow and miss path")
    prepare.check("unsafe" not in changed and "progress(" not in changed,"pure safe row path")
    return prepare.digest(updated)


class Methods(unittest.TestCase):
    def test_two_sizes(self):
        for n in (64,256):
            # Enumerate the exact feasible hit volumes, with each visit tagged by
            # input length and observed hit status. Include the all-empty set.
            by_case={}
            for size in range(8):
                for calls in product(range(4),repeat=size):
                    hits=sum(i%2 for i in calls)
                    lengths=[49508+201*n*(i//2) for i in calls]
                    total=sum(lengths)
                    hit_bytes=sum(k for k,i in zip(lengths,calls,strict=True) if i%2)
                    by_case.setdefault((hits,size-hits,total),[]).append(hit_bytes)
            for key,values in by_case.items():
                self.assertEqual(copy_bounds(n,*key),[min(values),max(values)])
            with self.assertRaises(ValueError):
                copy_bounds(n,1,0,49509)

    def test_pair_order_and_null_contrast(self):
        for pairs in (2,4):
            for n in (64,256):
                first=[i for k,i in study.PLAN[:pairs*2] if k==n]
                self.assertEqual(sorted(first),[0]*(pairs//2)+[1]*(pairs//2))
        equal=metrics([dict(base={"a":100},copy={"a":100})])
        self.assertEqual(equal["a"]["median_ratio"],1)
        self.assertEqual(equal["a"]["copy_faster"],0)

    def test_identity_and_work(self):
        self.assertEqual(len(COUNTS),52)
        records,_=verified(OLD)
        for n,rows in records[:2]:
            same=next(s for b,s in records[2:] if b==n)
            identical(rows,same)
            self.assertEqual(work(rows,n)["lookups"],25787)
            bad=copy.deepcopy(same)
            bad[0]["activate"]["packet_hits"]+=1
            with self.assertRaises(ValueError):
                identical(rows,bad)
            bad=copy.deepcopy(same)
            bad[-1]["pools"][-1][0]-=1
            with self.assertRaises(ValueError):
                identical(rows,bad)

    def test_full_compression(self):
        for i in range(4):
            raw=decode((OLD/f"sample-{i}.z64").read_bytes())
            self.assertEqual(decode(study.pack(raw)),raw)


class Retained(unittest.TestCase):
    def test_native_pairs(self):
        out=checked(HERE/"observations")
        self.assertEqual(out,json.loads((HERE/"summary.json").read_bytes()))
        self.assertEqual(out["processes"],4*packed(HERE/"observations/receipt.json")["pairs"])


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--source":
        print(audit_content(Path(sys.argv[2])))
    else:
        unittest.main()
