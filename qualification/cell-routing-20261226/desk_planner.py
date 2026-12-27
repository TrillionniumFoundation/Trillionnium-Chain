"""Exact per-episode feedback budget. All probabilities are uniform within a first observation."""
from collections import Counter,defaultdict
from functools import lru_cache
from itertools import product
from pathlib import Path
import sys

from desk_check import PANELS,catalog,digest,encode,load,need,require

OBJECTIVES = ("wins","net")


def rank(obj,x):
    require(obj in OBJECTIVES,"objective")
    w,c,r = x
    return (w if obj=="wins" else 100*w-c),-c,-r


def plus(x,y):
    return tuple(a+b for a,b in zip(x,y,strict=True))


def split(rows):
    sets = defaultdict(list)
    for path in rows:
        sets[path[0]].append(path)
    return {j:tuple(v) for j,v in sorted(sets.items())}


def optimizer(obj):
    @lru_cache(None)
    def best(rows,b,can_read):
        require(len(rows)>0 and type(b) is int and b>=0,"state")
        size = len(rows)
        # Node encodes information set size, operation (5 = read), and child if needed.
        wins = sum(path[0]==4 for path in rows)
        choices = [((wins,0,0),[size,4])]
        for a in range(4):
            survivors = tuple(p[1:] for p in rows if p[0]==a)
            if survivors:
                v,node = best(survivors,b,True)
                choices.append((plus(v,(0,size,0)),[size,a,node]))
        if can_read and b:
            parts = split(rows)
            val = (0,0,size)
            branches = [None]*5
            for k,portion in parts.items():
                value,child = best(portion,b-1,False)
                val = plus(val,value)
                branches[k] = child
            choices.append((val,[size,5,branches]))
        return max(choices,key=lambda choice:rank(obj,choice[0]))
    return best


def replay(node,path,b):
    used = 0
    for t,card in enumerate(path):
        op = need(card)
        if node[1]==5:
            used+=1
            require(t>0 and used<=b and node[2][op] is not None,"read")
            node = node[2][op]
        action = node[1]
        require(type(action) is int and 0<=action<5,"wire instruction")
        if action==4:
            return int(op==4),t,used
        if action!=op:
            return 0,t+1,used
        node = node[2]
    raise ValueError("unterminated plan")


def check_tree(node,rows,b,allow):
    require(node[0]==len(rows) and len(rows)>0,"information set")
    op = node[1]
    if op==5:
        require(b>0 and allow and len(node)==3 and len(node[2])==5,"observation")
        parts = split(rows)
        for j,child in enumerate(node[2]):
            require((child is not None)==(j in parts),"observation support")
            if j in parts:
                check_tree(child,parts[j],b-1,False)
    elif op==4:
        require(len(node)==2,"stop")
    else:
        require(0<=op<4 and len(node)==3,"action")
        check_tree(node[2],tuple(p[1:] for p in rows if p[0]==op),b,True)


def blind(rows,obj):
    options = []
    for n in range(5):
        for stream in product(range(4),repeat=n):
            wins = calls = 0
            for path in rows:
                wins+=int((*stream,4)==path)
                for t,a in enumerate(stream):
                    calls+=1
                    if a!=path[t]:
                        break
            options.append((wins,calls,0))
    require(len(options)==341,"all open-loop plans")
    return max(options,key=lambda v:rank(obj,v))


def information(episodes):
    # The first card fixes the style, distractor shift and starting side.
    # Each subsequent read is equivalent to learning the current required symbol.
    starts = split(episodes)
    require(len(starts)==48 and {len(v) for v in starts.values()}=={12},"starts")
    codes = {}
    for first,paths in starts.items():
        projection = {}
        for p in paths:
            for t,j in enumerate(p):
                require(projection.setdefault((t,need(j)),j)==j,"extra observation")
        words = tuple(sorted(tuple(map(need,p)) for p in paths))
        require(len(set(words))==12 and codes.setdefault(need(first),words)==words,"suffix sets")
    require(set(codes)==set(range(4)),"first tool")
    return codes


def run(panels):
    words = information(panels["length"])
    require(words==information(panels["novel"]),"panel symmetry")
    curves,trees,states = {},{},{}
    for obj in OBJECTIVES:
        f = optimizer(obj)
        plans = []
        data = []
        for b in range(5):
            rules = []
            total = (0,0,0)
            for a in range(4):
                optimum,tree = f(words[a],b,False)
                if b==0:
                    require(optimum==blind(words[a],obj),"enumeration")
                check_tree(tree,words[a],b,False)
                total = plus(total,tuple(12*x for x in optimum))
                rules.append(tree)
            profiles = []
            for p in PANELS[1:]:
                events = [replay(rules[need(seq[0])],seq,b) for seq in panels[p]]
                require(tuple(map(sum,zip(*events,strict=True)))==total,"lower bound")
                profiles.append(dict(histogram=sorted(Counter(r[2] for r in events).items()),
                                     outcomes=digest(events)))
            require(profiles[0]==profiles[1],"panels")
            data.append(dict(wins=total[0],calls=total[1],reads=total[2],net=100*total[0]-total[1],
                             **profiles[0]))
            plans.append(rules)
        curves[obj] = data
        trees[obj] = plans
        states[obj] = f.cache_info().currsize
    return dict(support=digest(words),curves=curves,states=states,policy=trees)


if __name__=="__main__":
    print(encode(run(catalog(load(Path(sys.argv[1]))))).decode())
