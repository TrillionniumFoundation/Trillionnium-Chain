"""Bottom-up verification with ordered interval codes and maximal counterexamples.

Each bit represents one proposed global cut set or one adaptive alphabet size.
No winning-graph lists or sufficient-cut recursion are taken from the solver.
"""
from functools import cache
import json

from label_check import PARTITIONS,catalog
from payout_check import ALL,BITS,PANELS,need,get
from sequential_check import price

MAX = 24
UNIVERSE = (1<<(MAX-1))-1
TARGETS = ("full","per_supply","worst","all_masks")
FEES = ((1,), (2,), (1,2))


def negatives(winners):
    # Exactly the maximal subsets containing none of the positive certificates.
    losing = {UNIVERSE}
    for w in winners:
        keep = set()
        for a in losing:
            if a&w!=w:
                keep.add(a)
                continue
            for i in range(MAX-1):
                if w>>i&1:
                    keep.add(a^(1<<i))
        losing = set()
        for a in sorted(keep,key=int.bit_count,reverse=True):
            if not any(a&b==a for b in losing):
                losing.add(a)
    return losing


def check_certificate(spec):
    for name in ("levels","bits","optimal","minimal","dynamic","dynamic_bits"):
        need(type(spec[name]) is int)
    for name in ("thresholds","optimal_masks","minimal_masks"):
        need(type(spec[name]) is list and all(type(i) is int for i in spec[name]))
    family = spec["minimal_masks"]
    need(family and all(type(x) is int and 0<=x<=UNIVERSE for x in family))
    need(family==sorted(set(family),key=lambda m:(m.bit_count(),m)))
    need(not any(a!=b and a&b==a for a in family for b in family))
    w = family[0]
    n = w.bit_count()
    opts = [v for v in family if v.bit_count()==n]
    need(spec["thresholds"]==[j+1 for j in range(MAX-1) if w>>j&1])
    need(spec["levels"]==n+1 and spec["bits"]==n.bit_length() and
         spec["optimal_masks"]==opts and spec["optimal"]==len(opts))
    need(spec["minimal"]==len(family) and type(spec["dynamic"]) is int and
         1<=spec["dynamic"]<=7 and spec["dynamic_bits"]==(spec["dynamic"]-1).bit_length())
    return set(family),negatives(family)


class Batch:
    def __init__(self,probes):
        self.probes = sorted(probes)
        self.index = {m:j+7 for j,m in enumerate(self.probes)}
        self.fixed = sum(1<<j for j in self.index.values())
        self.all = self.fixed|127
        self.slices = {c:sum(1<<j for m,j in self.index.items() if m>>(c-1)&1)
                       for c in range(1,MAX)}

    @cache
    def classes(self,amounts):
        """All exact preimages on positive tasks of each global/dynamic rule."""
        groups = {}
        for t,v in enumerate(amounts):
            if v>0:
                need(v<=MAX and type(v) is int)
                groups[v] = groups.get(v,0)|(1<<t)
        keys = sorted(groups)
        if not keys:
            return []
        states = {(groups[keys[0]],):self.fixed}
        for a,b in zip(keys,keys[1:]):
            sep = 0
            for k in range(a,b):
                sep |= self.slices[k]
            nxt = {}
            for g,r in states.items():
                nxt[g+(groups[b],)] = r&sep
                nxt[g[:-1]+(g[-1]|groups[b],)] = r&~sep
            states = nxt
        need(sum(states.values())==self.fixed)
        return [(g,r|((128-(1<<(len(g)-1)))&127)) for g,r in states.items()]

    def feasible(self,f,d):
        menus,w,x,tables = catalog(f-1)
        dp = {}
        # A child has one additional served buyer. Consider all legal
        # supply graphs in the independent enumeration, even suboptimal ones.
        for g,(scores,_,_) in sorted(menus[d].items(),
                key=lambda item:sum(a==b for a,b in zip(item[0],BITS,strict=True))):
            possible = {0:self.all}
            for t in PANELS:
                z = scores[t]
                if z!=w[d][t][15]:
                    continue
                for m in list(possible):
                    if all(not (m>>j&1) or scores[j]!=z or x[d][t]==x[d][j] for j in PANELS):
                        possible[m|1<<t] = self.all
            for i,buyer in enumerate(BITS):
                if g[i]!=buyer:
                    continue
                for bundle in range(1,16):
                    if bundle==buyer:
                        continue
                    h = g[:i]+(bundle,)+g[i+1:]
                    if h not in dp:
                        continue
                    after = dp[h]
                    amounts = tuple(price(p,i,bundle,f) for p in tables)
                    for groups,rules in self.classes(amounts):
                        products = {0:rules}
                        for block in groups:
                            add = {a:v for a,v in after.items() if a and not a&~block}
                            products.update({a|b:u&v for a,u in products.items()
                                             for b,v in add.items() if u&v})
                        for a,v in products.items():
                            possible[a] = possible.get(a,0)|v
            dp[g] = possible
        del dp[BITS][0]
        return dp[BITS]

    def check(self,record,frontiers,by_fee):
        roots = []
        limits = []
        for d in ALL:
            valid = [by_fee[f][d] for f in record["fees"]]
            usable = {}
            for m in set.intersection(*(set(r) for r in valid)):
                flags = self.all
                for r in valid:
                    flags &= r[m]
                need(flags>>6&1)
                usable[m] = flags
            need(len(usable)==record["valid_per_state"][d])
            all_masks = self.all
            for rule in usable.values():
                all_masks &= rule
            count = [0]*8
            for group in PARTITIONS:
                ok = self.all
                for m in group:
                    ok &= usable.get(m,0)
                count[len(group)] |= ok
            limits.append(next(n for n,b in enumerate(count) if b>>6&1))
            roots.append((all_masks,count))
        need(limits==record["labels"])
        goals = dict.fromkeys(TARGETS,self.all)
        for d,(all_masks,count) in enumerate(roots):
            goals["per_supply"] &= count[limits[d]]
            goals["all_masks"] &= all_masks
            if d==15:
                goals["full"] = count[limits[d]]
            union = 0
            for bits in count[:1+max(limits)]:
                union |= bits
            goals["worst"] &= union
        stats = {}
        for name,b in goals.items():
            positive,negative = frontiers[name]
            need(all((b>>self.index[m])&1 for m in positive))
            need(all(not ((b>>self.index[m])&1) for m in negative))
            levels = record[name]["dynamic"]
            need(b&127==128-(1<<(levels-1)))
            stats[name] = [len(positive),len(negative),levels]
        return stats


def verify(data):
    need(type(data["version"]) is int and data["version"]==1 and data["active"] is False and data["settlement"] is False)
    front = []
    probes = set()
    for fees,r in zip(FEES,data["results"],strict=True):
        need(tuple(r["fees"])==fees and all(type(i) is int for i in r["fees"]+r["labels"]+r["valid_per_state"]))
        need(len(r["valid_per_state"])==len(r["labels"])==16)
        f = {name:check_certificate(r[name]) for name in TARGETS}
        front.append(f)
        for p,n in f.values():
            probes |= p|n
    b = Batch(probes)
    roots = {f:[b.feasible(f,d) for d in ALL] for f in (1,2)}
    reports = [b.check(rec,t,roots) for rec,t in zip(data["results"],front,strict=True)]
    b.classes.cache_clear()
    return dict(boundary_queries=len(probes),global_rules=1<<(MAX-1),
                adaptive_sizes=7,tests=reports,settlement=False)


if __name__=="__main__":
    print(json.dumps(verify(get("feedback.json")),sort_keys=True,separators=(",",":")))
