"""Independent subset histories, including discard and reacquisition."""
from itertools import combinations,product
from pathlib import Path
import json
import rolling


def require(value, label):
    if not value:
        raise ValueError(label)


def supersets(mandatory, allowed):
    rest = sorted(allowed-mandatory)
    for size in range(len(rest)+1):
        for chosen in combinations(rest,size):
            yield mandatory.union(chosen)


def all_histories(kind, ready):
    # Explicit labels, deliberately allowing leftover and repeated items.
    parent = {"P.0","P.1","P.lane"}
    child = {"C.0","C.1","C.lane"}
    grand = {"G.lane"} | ({"G.0","G.1"} if kind=="new" else {"P.0","P.1"})
    available = parent | child
    active = [parent | child,child,child | grand]
    options = [list(supersets(needed,available | (grand if t>=ready else set())))
               for t,needed in enumerate(active,1)]
    for stages in product(*options):
        previous=parent
        seen=parent
        storage=[]
        moved=[]
        repeats=0
        for current in stages:
            storage.append(25610+sum(11447 if f.endswith("lane") else 4177 for f in current))
            arrival=current-previous
            moved.append(sum(11447 if f.endswith("lane") else 4212 for f in arrival))
            repeats+=sum(11447 if f.endswith("lane") else 4212 for f in arrival & seen)
            previous=current
            seen=seen|current
        yield ((sum(moved),max(storage),repeats),tuple(storage+moved))


def threshold_grid():
    # Every change in admissibility of a normalized schedule occurs at one
    # of these bounds. Also include failure just below each positive floor.
    sizes = (0,4177,8354,11447,15624,19801)
    bills = (0,4212,8424,11447,15659,19871)
    return ((65211,)+tuple(65212+x for x in sizes),
            (45410,)+tuple(45411+x for x in sizes),
            (65211,65212),
            (19870,)+tuple(19871+x for x in bills),
            bills,bills)


def exhaustive(kind, ready):
    # An independent oracle indexes all explicit paths. One bit per path.
    paths=sorted(all_histories(kind,ready))
    grid=threshold_grid()
    masks=[]
    for i,levels in enumerate(grid):
        masks.append({cap:sum(1<<j for j,(_,need) in enumerate(paths) if need[i]<=cap)
                      for cap in levels})
    formulas=list(rolling.choices(kind,ready))
    seen=feasible=clean=0
    for limits in product(*grid):
        admitted=(1<<len(paths))-1
        for mask,b in zip(masks,limits,strict=True):
            admitted &= mask[b]
        truth=paths[(admitted & -admitted).bit_length()-1][0] if admitted else None
        answers=[s for s in formulas if s.within(limits)]
        target=min(((*s.objective(),s.repeated*4212) for s in answers),default=None)
        require(truth==target,(kind,ready,limits,truth,target))
        seen+=1
        feasible+=bool(admitted)
        clean+=truth is not None and truth[2]==0
    require(seen==24696,"boundary grid")
    print(kind,ready,"explicit histories",len(paths),"budget tuples",seen,
          "feasible",feasible,"feasible without repeats",clean)
    return len(paths),seen


def common_gap():
    # One and the same intermediate choice has to serve either future.
    # The newly chosen bytes are unavailable until the last stage.
    parent={"a","b","P.lane"}
    child={"c","d","C.lane"}
    futures=({"e","f","G.lane"},{"a","b","G.lane"})
    both=parent|child
    def cost(labels,selected):
        return sum(11447 if f.endswith("lane") else 4177+35*selected for f in labels)
    count=0
    for k1,k2,k3,b1,b3 in product((65211,65212),(45410,45411,49587,49588,53764,53765,65212),
                                  (65211,65212),(19870,19871),(11447,15659,19870,19871)):
        cap=(k1,k2,k3,b1,0,b3)
        possible=[]
        if cost(both,False)+25610<=k1 and cost(child,True)<=b1:
            for gap in supersets(child,both):
                if cost(gap,False)+25610>k2:
                    continue
                if any(cost(f|child,False)+25610>k3 or cost(f-gap,True)>b3 for f in futures):
                    continue
                possible.append((cost((futures[1]-gap)&parent,True),cost(gap,False)+25610,
                                cost(futures[0]-gap,True),cost(futures[1]-gap,True)))
        answer=rolling.undecided(cap)
        got=None if answer is None else (answer["worst_repeated_B"],answer["gap_B"],
                                           answer["if_new_B"],answer["if_return_B"])
        require(min(possible,default=None)==got,"common gap "+str(cap))
        count+=1
    print("Unknown future, shared gap state",count,"additional budget comparisons")


def check_examples():
    original=json.loads(Path(__file__).with_name("report.json").read_text())
    require(original==json.loads(json.dumps(rolling.sample())),"deterministic report")
    require(original["initial_B"]==dict(storage_per_site=45411,in_per_site=45901,
            storage_all=136233,in_all=137703),"provisioning")
    trials=original["trials"]
    exact={
        "new_on_time":(195636,119226,0),
        "return_evicted":(195636,119226,25272),
        "return_held":(195636,93954,0),
        "return_one_piece":(195636,106590,12636),
        "return_lane_first":(195636,119226,25272),
        "return_lane_later":(195636,93954,0),
        "mixed_limits":(195636,102378,8424),
        "earlier_extra_paid":(208167,119226,0)
    }
    blocked={"mixed_blocked":[1],"separate_budgets":[0,1,2],
             "earlier_extra_needed":[0,1,2],"too_late":[0,1,2]}
    require(set(trials)==set(exact)|set(blocked),"scenario set")
    for name,data in trials.items():
        paths=list(all_histories(data["grandchild"],data["ready"]))
        site_answers=[]
        for limit in data["limits"]:
            site_answers.append([(score,needed) for score,needed in paths
                                 if all(x<=y for x,y in zip(needed,limit,strict=True))])
        unavailable=[i for i,options in enumerate(site_answers) if not options]
        if name in blocked:
            require(not data["feasible"] and unavailable==blocked[name]==data["blocked"],name)
            continue
        require(data["feasible"] and not unavailable,name)
        for record,options in zip(data["sites"],site_answers,strict=True):
            chosen=tuple(record["stored_B"]+record["in_B"])
            score=min(item[0] for item in options)
            require((score,chosen) in options and score[2]==record["repeated_pieces"]*4212,
                    "explicit witness "+name)
        require((data["peak_B"],data["post_setup_B"],data["repeated_B"])==exact[name],name)
        require(data["zero_repeat"]==(data["repeated_B"]==0),"reacquisition")
    print("All 12 scenarios and individual ceilings agree with labeled histories.")


if __name__=="__main__":
    check_examples()
    common_gap()
    counts=[exhaustive(kind,r) for kind,r in product(("new","return"),range(1,4))]
    print("Totals",sum(n for n,_ in counts),"labeled histories and",
          sum(m for _,m in counts),"independent budget comparisons")
