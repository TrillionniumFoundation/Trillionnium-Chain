"""Which reads are indispensable for a fixed success set and for exact transcript reproduction?"""
from collections import Counter,defaultdict
from itertools import combinations
from pathlib import Path
import sys

from desk_check import PANELS,catalog,encode,execute,load,need,require,students
from desk_planner import information


def compile_policy(paths,demands):
    # At a prefix ending just before position t, only the next card varies.
    actions = defaultdict(dict)
    for p,commands in zip(paths,demands,strict=True):
        for t,a in enumerate(commands):
            require(type(a) is int and 0<=a<=4 and t<len(p),"command")
            key = (p[0],tuple(commands[:t]))
            require(actions[key].setdefault(p[t],a)==a,"noncausal demand")
            require(t+1==len(commands) or a==need(p[t])!=4,"suffix after failure")
    policy = {}
    for prefix,at in actions.items():
        ops = set(at.values())
        policy[prefix] = next(iter(ops)) if len(ops)==1 else at
    return policy


def decide(policy,first,previous,read):
    plan = policy.get((first,previous),4)
    if not isinstance(plan,dict):
        return plan
    require(len(previous)>0,"first card")
    j = read()
    return plan.get(j,(need(j)+1)%5)


def roll(policy,path):
    commands = []
    seen = []
    for j in path:
        def read():
            seen.append(j)
            return j
        a = decide(policy,path[0],tuple(commands),read)
        commands.append(a)
        if a==4 or a!=need(j):
            return tuple(commands),len(seen)
    raise ValueError("stop")


def required(paths,requests):
    policy = compile_policy(paths,requests)
    mandatory = {p for p,x in policy.items() if isinstance(x,dict)}
    bills = []
    for path,wanted in zip(paths,requests,strict=True):
        out,n = roll(policy,path)
        require(not wanted or tuple(wanted)==out,"reconstruction")
        require(n==sum((path[0],tuple(map(need,path[:t]))) in mandatory
                       for t in range(1,len(path))),"minimality")
        bills.append(n)
    counts = Counter(bills)
    return [sum(bills),max(bills),counts[3]]


def envelope(words):
    # One first observation. A prefix forces a read iff two required success words diverge.
    by_count = []
    by_cap = [0]*5
    for n in range(13):
        options = []
        for keep in combinations(range(12),n):
            demanded = defaultdict(set)
            for j in keep:
                w = words[j]
                for t,op in enumerate(w):
                    demanded[w[:t]].add(op)
            forks = {q for q,values in demanded.items() if len(values)>1}
            reads = [sum(w[:t] in forks for t in range(1,len(w))) for w in words]
            peak = max(reads)
            options.append((sum(reads),reads.count(3),peak,keep))
            for b in range(peak,5):
                by_cap[b] = max(by_cap[b],n)
        price = min(options)
        by_count.append([price[0],min(y[1] for y in options),price[2],list(price[3])])
    return by_count,by_cap


def combine(costs):
    value = [0]
    for _ in range(48):
        new = [10**9]*(len(value)+12)
        for i,old in enumerate(value):
            for k,v in enumerate(costs):
                new[i+k] = min(new[i+k],old+v)
        value = new
    require(len(value)==577 and value==sorted(value),"population frontier")
    return value


def convex(points):
    # Minimize expected reads at a specified expected success count by randomizing.
    stack = []
    for j,c in enumerate(points):
        while len(stack)>=2:
            a,x = stack[-2]
            b,y = stack[-1]
            if (y-x)*(j-b)<(c-y)*(b-a):
                break
            stack.pop()
        stack.append([j,c])
    return stack


def analyze(files):
    panels = catalog(files)
    names,table = students(files)
    words = information(panels["length"])
    groups = [envelope(words[a]) for a in range(4)]
    profile,caps = groups[0]
    require(all(m==caps and [r[:3] for r in s]==[r[:3] for r in profile] for s,m in groups),"symmetry")
    total,third = [combine([v[k] for v in profile]) for k in (0,1)]
    scores = {}
    for p in PANELS[1:]:
        paths = panels[p]
        information(paths)
        outcomes = []
        for reader in table:
            events = [execute(t,reader) for t in paths]
            fixed = [tuple(e[1]) for e in events]
            subset = [tuple(e[1]) if e[3] else () for e in events]
            wins = sum(e[3] for e in events)
            least = required(paths,subset)
            all_cost = required(paths,fixed)
            require(all(a<=b for a,b in zip(least,all_cost,strict=True)) and
                    least[0]>=total[wins] and least[2]>=third[wins],"ordering")
            outcomes.append([wins,least,all_cost])
        scores[p] = outcomes
    return dict(names=names,per_first=profile,cap_max=[48*v for v in caps],
                total=total,third=third,hull=convex(total),third_hull=convex(third),results=scores)


if __name__=="__main__":
    print(encode(analyze(load(Path(sys.argv[1])))).decode())
