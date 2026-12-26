"""Calendar-only necessary conditions for a single active V5 parent sequence."""
from collections import Counter
from itertools import product
import json
import re

from mixed import ROOT, VECTOR, require, sha

RULES = {
    "pon_executor.rs": "86365541647e8ded120c87c43959074578ad78c933baeab4e4b0b9387b2c5059",
    "public_evaluation.rs": "cb2d527090ad4a2cf119a778b9854bde35fc12ee8e82f7f7d3218fc91fd5eca1",
    "public_evaluation/quorum_v2.rs": "2a5bad8cd045ffd65a18a811c813cd948feef130d975eb6b34acb334f43d4757",
}


def bound(height):
    """Upper count from genesis, assuming a stable branch and at least six successors."""
    if type(height) is not int or height < 0:
        raise ValueError("nonnegative integer height required")
    return max(0, 1 + (height-62)//128)


def windows(first):
    """Only placement, phase and lifetime screens. These do not predict success."""
    return [(s, t) for s in range(int(first), 16) for t in range(56, s+65)]


def inspect():
    root = ROOT/"trillionnium/crates/trnm-mvcc-fee/src"
    require(all(sha(root/k) == v for k,v in RULES.items()), "phase source")
    raw = (root/"public_evaluation.rs").read_text()
    constants = dict(re.findall(r"pub const ([A-Z_]+): u64 = ([0-9]+);", raw))
    require([int(constants[k]) for k in ("CANDIDATE_END","COMMIT_END","REVEAL_END",
            "ADOPTION_START")] == [15,31,47,56], "phase constants")
    params = json.loads((ROOT/VECTOR).read_bytes())["context"]["params"]
    require(params["candidate_round_blocks"] == 128 and params["candidate_lifetime_blocks"] == 64,
            "installed lifetime")
    first, later = windows(True), windows(False)
    gaps = Counter(128+u-t for (_,t),(_,u) in product(first,later))
    return dict(necessary_phase_pairs_round_zero=len(first), necessary_phase_pairs_later=len(later),
                pair_combinations=sum(gaps.values()), placement_gap_min=min(gaps),
                placement_gap_max=max(gaps), upper_confirmed_count_at_190=bound(190),
                upper_confirmed_count_at_318=bound(318), confirmed_spacing_fixed_schedule=128,
                guaranteed_success=False)
