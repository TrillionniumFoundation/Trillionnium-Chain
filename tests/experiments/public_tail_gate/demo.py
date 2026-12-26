"""Independent sorted-tail oracle and exhaustive synthetic checks."""
from collections import Counter
from dataclasses import replace
from fractions import Fraction as Q
from itertools import product
import json

from tail_gate import Gate, Plan, Pair, Slot


def example():
    x = (Pair(0,0,1,1), Pair(2,0,2,4), Pair(1,2,2,1))
    y = (Pair(1,1,6,1), Pair(0,2,3,2), Pair(2,1,1,6))
    z = (Pair(0,1,4,1), Pair(1,0,1,3), Pair(2,2,2,1))
    return Plan((Slot("a",1,"red",x), Slot("b",2,"",y),
                 Slot("c",1,"blue",z), Slot("d",2,"red",y),
                 Slot("e",1,"",z), Slot("f",2,"blue",x)),
                alpha=Q(3,10),risk=Q(1,2),price=Q(1,8),fee=Q(1,16),margin=Q(1,16))


def sorted_tail(losses, alpha):
    ordered = sorted(losses, reverse=True)
    size = alpha*len(ordered)
    whole = size//1
    partial = size - whole
    total = sum(ordered[:whole])
    if partial:
        total += partial*ordered[whole]
    return Q(total, size)


def reference(plan, labels):
    """Compute direct tail loss and return None when a protected group fails."""
    base, trial = [], []
    delta_calls = 0
    old = Counter()
    for s,i in zip(plan.slots,labels,strict=True):
        pair = s.outcomes[i]
        base.extend([pair.base]*s.mass)
        trial.extend([pair.trial]*s.mass)
        delta_calls += (pair.trial_calls-pair.base_calls)*s.mass
        if s.old:
            old[s.old] += (pair.base-pair.trial)*s.mass
    if any(d < 0 for d in old.values()):
        return None
    mean = Q(sum(base)-sum(trial),len(base))
    risk = sorted_tail(base,plan.alpha)-sorted_tail(trial,plan.alpha)
    return mean + plan.risk*risk - plan.price*delta_calls/len(base) - plan.fee


def require(ok, label):
    if not ok:
        raise AssertionError(label)


def traces(plan):
    return product(*(range(len(s.outcomes)) for s in plan.slots))


def oracle(plan):
    by_prefix = {}
    for trace in traces(plan):
        score = reference(plan,trace)
        for i in range(len(trace)+1):
            prefix = trace[:i]
            prev = by_prefix.setdefault(prefix,None)
            if score is not None and (prev is None or score > prev):
                by_prefix[prefix] = score
    return by_prefix


def verify(plan, cap, oracle_table):
    gate = Gate(plan)
    n = len(plan.slots)
    fallback = slack = peak = 0
    cuts, hist = set(), Counter()
    for prefix,value in oracle_table.items():
        result = gate.bound(prefix,cap)
        upper = result.upper
        require(result.peak <= cap, "map capacity")
        peak = max(peak,result.peak)
        require((upper is None) == (value is None), "retention feasibility")
        if result.exact:
            require(upper == value, "exact bound")
        else:
            require(upper >= value, "unsafe relaxation")
            fallback += 1
            slack += int(upper > value)
        if upper is None or upper <= plan.margin:
            cuts.add(prefix)
    accepted = calls = used = full_calls = count = early = 0
    reasons = Counter()
    witness = None
    for labels in traces(plan):
        target = oracle_table[labels]
        passed = target is not None and target > plan.margin
        earliest = next((i for i in range(n+1) if labels[:i] in cuts),n)
        seen = []

        def read(name):
            i = len(seen)
            require(i < earliest, "read past sufficient stopping point")
            require(name == plan.slots[i].name, "wrong slot order")
            seen.append(labels[i])
            return labels[i]

        decision = gate.run(read,cap)
        require(decision.passed == passed, "decision mismatch")
        require(decision.reads == len(seen) == earliest, "stopping mismatch")
        require(not decision.passed or decision.reads == n, "early acceptance")
        if not fallback:
            first_failure = next((k for k in range(n+1)
                if oracle_table[labels[:k]] is None or oracle_table[labels[:k]] <= plan.margin),n)
            require(decision.reads == first_failure, "missed exact stopping point")
        work = [s.outcomes[i].base_calls+s.outcomes[i].trial_calls
                for s,i in zip(plan.slots,labels,strict=True)]
        require(decision.work_calls == sum(work[:earliest]), "work count")
        if decision.reads < n:
            reason = "retention" if decision.final_bound.upper is None else "joint_net"
            reasons[reason] += 1
            if reason == "joint_net" and witness is None and target is not None:
                witness = dict(labels=labels, observed=seen, upper=decision.final_bound.upper,
                               full_net=target, work_calls=decision.work_calls, full_calls=sum(work))
        accepted += int(passed)
        count += 1
        early += int(decision.reads < n)
        calls += decision.work_calls
        used += decision.reads
        full_calls += sum(work)
        hist[decision.reads] += 1
    return dict(cap=cap, full_traces=count, prefixes=len(oracle_table), passed=accepted,
                early_rejections=early, early_reasons=dict(reasons), observed_pairs=used,
                full_pairs=n*count, work_calls=calls, full_calls=full_calls,
                peak_entries_per_map=peak, fallback_prefixes=fallback, loose_prefixes=slack,
                completion_bound_violations=0, decision_mismatches=0, reads=dict(hist),
                first_joint_net_example=witness)


def nonadditive():
    # Every individual slot is deterministic. Pooling and tail extraction do not commute.
    a = Q(1,2)
    base, trial = (2,2), (0,3)
    mean = Q(sum(base)-sum(trial),2)
    pooled = sorted_tail(base,a) - sorted_tail(trial,a)
    local = sum(sorted_tail([b],a)-sorted_tail([c],a) for b,c in zip(base,trial))/2
    require(mean + pooled < 0 < mean + local, "nonadditive control")
    return dict(base=base,trial=trial,alpha=a,risk_weight=1,mean_gain=mean,
                pooled_tail_gain=pooled,averaged_local_tail_gain=local,
                correct_net=mean+pooled,incorrect_net=mean+local)


def stress():
    # The product is deliberately too large to enumerate. Check three fixed paths.
    unit = example()
    plan = replace(unit,slots=tuple(replace(s,name=f"{j}-{s.name}")
                                   for j in range(8) for s in unit.slots))
    gate = Gate(plan)
    cap = 16
    result = []
    for block in [(0,1,0,0,0,1),(1,2,1,2,1,1),(2,1,1,2,1,1)]:
        trace = block*8
        full = reference(plan,trace)
        remaining = iter(trace)
        d = gate.run(lambda name: next(remaining),cap)
        require(d.passed == (full is not None and full > plan.margin), "stress decision")
        result.append(dict(block=block,reads=d.reads,passed=d.passed,full_net=full))
    initial = gate.bound((),cap)
    require(not initial.exact and initial.peak <= cap,"stress cap")
    return dict(scope="three synthetic paths only",paths=result, initial_relaxed=initial.upper,
                cap=cap,slots=len(plan.slots),product_size=str(3**len(plan.slots)))


def main():
    plan = example()
    table = oracle(plan)
    checks = [verify(plan,cap,table) for cap in (512,1)]
    require(checks[0]['fallback_prefixes']==0 and checks[1]['loose_prefixes']>0,
            'exercise both modes')
    return dict(scope='synthetic exhaustive enumeration',checks=checks,nonadditive=nonadditive(),
                margin_ties=sum(table[t]==plan.margin for t in traces(plan)),stress=stress())


if __name__ == '__main__':
    print(json.dumps(main(),indent=2,sort_keys=True,default=str))
