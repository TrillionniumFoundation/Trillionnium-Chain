"""Bounded per-record, offline replay of reference release-finality v2 decisions.

The caller supplies trusted initial context and membership, an expected last
height, and ordered (canonical entry, artifact bytes) pairs. Only decisions
and handoffs are consumed. The caller owns policy, application and storage.
"""
from hashlib import sha256

from protocol import (
    MAX_WIRE, canonical, check_context, context, decode, fields, integer,
    require, verify_decision, verify_handoff,
)
from verify_certificate import verify as separate_verify


def read_sequence(context_bytes, committee_bytes, last_height, entries):
    """Validate the whole requested interval before returning its successor pin."""
    ctx, members = decode(context_bytes), decode(committee_bytes)
    check_context(ctx, members)
    integer(last_height, ctx["height"])
    start = ctx["height"]
    handoffs = 0
    for raw, artifact in entries:
        require(ctx["height"] <= last_height, "INTERVAL_SIZE")
        item = decode(raw)
        fields(item, "bundle change")
        bundle, change = item["bundle"], item["change"]
        first = verify_decision(bundle, ctx, members)
        second = separate_verify(canonical(bundle), canonical(members), canonical(ctx))
        require(canonical(first) == canonical(second), "READERS")
        statement = bundle["statement"]
        require(type(artifact) is bytes and len(artifact) <= MAX_WIRE, "ARTIFACT_SIZE")
        require(sha256(artifact).hexdigest() == statement["model"], "ARTIFACT")
        if statement["next_committee"] is None:
            require(change is None, "NO_CHANGE")
            ctx = context(members, ctx["height"] + 1, first["value"], statement["model"])
        else:
            fields(change, "committee acknowledgments")
            require(statement["retention_height"] >= ctx["height"] + 1, "RETENTION")
            ctx = verify_handoff(bundle, ctx, members, change["committee"],
                                 change["acknowledgments"])
            members = change["committee"]
            handoffs += 1
    require(ctx["height"] == last_height + 1, "INTERVAL_END")
    return dict(first=start, last=last_height, changes=handoffs,
                next_context=ctx, next_committee=members,
                model_quality_accepted=False, long_term_availability_accepted=False,
                hepta_final_use=False, production_activation=False)
