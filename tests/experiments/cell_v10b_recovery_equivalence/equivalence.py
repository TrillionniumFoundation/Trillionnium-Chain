"""Compare two verified local recovery snapshots from the bounded fixture."""
import argparse
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent


def projection(r):
    # Only observations without intervening owner/budget changes reach this function.
    # Cumulative counters, provenance anchors and the root stay on the history side.
    active={k:r[k] for k in ("checkpoint","route","initial","states","events",
                               "sources","effects","operations","bindings","evidence",
                               "money","owner_checks","waiting")}
    active["balances"]=r["end"][3]
    active["choices"]=[x[:3] for x in r["decisions"]]
    active["posted_effects"]=[x[:7] for x in r["history"]]
    active["budgets"]={k:v for k,v in r["after"].items() if k not in ("sequence","journal_root")}
    return active


def compare(views,left,right):
    """Inputs must be the output of verify_eq.checked; no self-reported permission flags."""
    a,b=views[left],views[right]
    failed=[k for k in (left,right) if "reason" in views[k]]
    if failed:
        return dict(verdict="insufficient",reasons={k:views[k]["reason"] for k in failed})
    x,y=a["row"],b["row"]
    shared=(x["live"][:-1]==y["live"][:-1])
    if not shared:
        return dict(verdict="different_owner_head",same_owner_head=False)
    current=projection(x)==projection(y)
    local=x["live"]==y["live"]
    journal=x["after"]==y["after"]
    anchors=x["history"]==y["history"]
    events=a["events"]==b["events"]
    transitions=a["activations"]==b["activations"]
    if not current:
        category="different_business_state"
    elif not (local and journal and anchors and events):
        category="business_only"
    elif not transitions:
        category="same_owner_and_journal_different_activation"
    else:
        category="same_measured_history"
    return dict(verdict=category,same_owner_head=True,same_current_business=current,
                same_owner_generation=local,same_journal_report=journal,
                same_recorded_anchors=anchors,same_observed_event_trace=events,
                same_activation_trace=transitions)


def main():
    from verify_eq import checked
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("labels",nargs="*")
    p.add_argument("--records",type=Path,default=HERE/"records")
    p.set_defaults(candidate=None,cargo=None,deps=None,work=None)
    a=p.parse_args()
    views,_=checked(a)
    if not a.labels:
        print(json.dumps({k:v.get("reason","ready") for k,v in views.items()},sort_keys=True))
    else:
        if len(a.labels)!=2 or not all(k in views for k in a.labels):
            p.error("specify two verified labels, or omit labels for the complete list")
        print(json.dumps(compare(views,*a.labels),sort_keys=True))


if __name__=="__main__":
    main()
