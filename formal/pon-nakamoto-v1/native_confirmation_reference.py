"""Read a local native confirmation's active-chain score for a model replay.

Use a trusted native observation and a consistent, previously validated read-only
ledger snapshot. This adapter performs accounting only. It grants no authority.
"""
from copy import deepcopy


def require(value, reason):
    if not value:
        raise ValueError(reason)


def _work(value):
    require(type(value) is str and len(value) == 128, "native 512-bit score")
    raw = bytes.fromhex(value)
    require(len(raw) == 64, "score width")
    return int.from_bytes(raw, "big")


def active_segment(db, observation):
    """Project only public headers' IDs, heights and recorded cumulative scores."""
    require(db.in_transaction, "open a read transaction for the entire snapshot")
    [(tip, generation)] = db.execute("SELECT tip,generation FROM active")
    require((tip.hex(), generation) == (observation["observed_tip"], observation["active_generation"]),
            "observation belongs to active view")
    lo, hi = observation["included_height"], observation["observed_height"]
    require(type(lo) is int and type(hi) is int and 1 <= lo <= hi, "inclusion range")
    blocks = []
    current = tip
    for height in range(hi, lo - 2, -1):
        [(stored, parent, work)] = db.execute(
            "SELECT height,parent,chainwork FROM blocks WHERE id=?", (current,))
        require(stored == height, "contiguous native heights")
        blocks.append([height, current.hex(), parent.hex() if parent else None, work.hex()])
        current = parent
    return {"generation": generation, "tip": tip.hex(), "blocks": blocks[::-1]}


def reference(observation, segment):
    """Bind a positive installed-policy observation to its inclusion parent and tip."""
    require(observation["policy"] == "installed-depth-and-required-work", "installed policy")
    require(observation["confirmed"] is True and observation["reorged"] is False,
            "active inclusion")
    require(observation["finalized"] is False and observation["execution_authority"] is False,
            "observation only")
    lo, hi = observation["included_height"], observation["observed_height"]
    require(type(lo) is int and type(hi) is int and 1 <= lo <= hi, "heights")
    blocks = segment["blocks"]
    require(len(blocks) == hi - lo + 2, "parent through active tip")
    require(segment["generation"] == observation["active_generation"] and
            segment["tip"] == blocks[-1][1] == observation["observed_tip"], "active identity")
    require(blocks[1][1] == observation["included_block"], "included identity")
    if lo == 1:
        require(blocks[0][1] == observation["genesis"], "genesis parent")
    scores = []
    for i, (height, block, parent, score) in enumerate(blocks):
        require(height == lo - 1 + i and (i == 0 or parent == blocks[i - 1][1]), "parent chain")
        scores.append(_work(score))
        if i:
            require(scores[i] > scores[i - 1], "increasing cumulative score")
    unit = scores[1] - scores[0]
    delta = scores[-1] - scores[1]
    threshold = _work(observation["required_work_delta"])
    require(observation["depth"] == hi - lo and hi - lo >= 6, "six successors")
    require(delta == _work(observation["work_delta"]) and delta >= threshold == 6 * unit,
            "six inclusion-work units")
    return dict(reference_score=scores[-1], inclusion_parent_score=scores[0], inclusion_score=scores[1],
                inclusion_increment=unit, successor_delta=delta, required_delta=threshold,
                depth=hi-lo, confirmed_segment_score=scores[-1]-scores[0],
                reference_tip=segment["tip"], native_generation=segment["generation"],
                finalized=False, execution_authority=False)


def anchored_document(document, observation, segment):
    """Fill only the reference scalar. All lifecycle premises stay externally declared."""
    result = deepcopy(document)
    require(result["schema"] == "pon-dynamic-participation-v1", "declared lifecycle schema")
    bound = reference(observation, segment)
    initial = result["initial"]
    require(initial.get("reference_score") in (None, bound["reference_score"]),
            "declared reference must match")
    initial["reference_score"] = bound["reference_score"]
    return result
