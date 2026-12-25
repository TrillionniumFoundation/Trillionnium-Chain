"""Read retained development payment contents without granting monetary authority.

Only the native owner verifies signatures, replays transitions and checks current
membership. These bounded read-only checks bind archived JSON statements to the
original PNX1 wire contents; they do not dispatch or settle a transaction.
"""
import re

import cell_learning_business_economics as economics

require = economics.native.require

# Existing producer namespaces in native_task_operation_v2/circuit_evaluation.rs.
# The target-operation identity is deliberately distinct from a reservation tx-id.
NAMESPACES = {
    "trnm-isolated-circuit-evaluation-request-v1": b"dev-circuit-evaluation",
    "trnm-isolated-historical-evaluation-request-v1": b"dev-historical-evaluation",
    "trnm-isolated-plain-paired-evaluation-request-v1": b"dev-plain-paired-intake-evaluation",
    "trnm-isolated-bound-paired-evaluation-request-v2": b"dev-bound-paired-loop-evaluation-v2",
    "trnm-isolated-bound-paired-evaluation-request-v3": b"dev-bound-paired-loop-evaluation-v2",
    "trnm-isolated-circuit-evaluation-request-v2": b"dev-circuit-evaluation",
    "trnm-isolated-plain-paired-evaluation-request-v2": b"dev-plain-paired-intake-evaluation",
    "trnm-isolated-bound-paired-evaluation-request-v4": b"dev-bound-paired-loop-evaluation-v2",
    "trnm-isolated-bound-paired-evaluation-request-v5": b"dev-bound-paired-loop-evaluation-v2",
    "trnm-isolated-circuit-evaluation-request-v3": b"dev-circuit-owned-timeval-v1",
    "trnm-isolated-plain-paired-evaluation-request-v3": b"dev-plain-paired-owned-timeval-v1",
    "trnm-isolated-bound-paired-evaluation-request-v6": b"dev-bound-paired-owned-timeval-v1",
    "trnm-isolated-bound-paired-evaluation-request-v7": b"dev-bound-paired-owned-timeval-v1",
}


def signed_development_envelope(value, *, tag, network, sender, payload, height, nonce=None):
    """Compare exact PNX1 contents without interpreting a signature as verified.

    This is the retained development Envelope grammar in pon_wire.rs. Other
    signature profiles need their own reader. A tx-id hash alone does not bind
    an export's claimed contract, beneficiary or amount to these wire bytes.
    """
    require(type(value) is str and 318 <= len(value) <= 4096 and
            len(value) % 2 == 0 and re.fullmatch("[0-9a-f]+", value) is not None,
            "signed development envelope encoding differs")
    raw = bytes.fromhex(value)
    require(raw[:4] == b"PNX1" and len(raw) == 159 + int.from_bytes(raw[93:95], "little"),
            "signed development envelope framing differs")
    sequence = int.from_bytes(raw[68:76], "little")
    expiry = int.from_bytes(raw[76:84], "little")
    fee_limit = int.from_bytes(raw[84:92], "little")
    require(sequence > 0 and fee_limit <= 10_000_000 and type(height) is int and
            0 <= height <= expiry and (nonce is None or sequence == nonce),
            "signed development envelope nonce or bounds differ")
    require(raw[4:36].hex() == network and raw[36:68].hex() == sender and
            raw[92] == tag and raw[95:-64] == payload,
            "signed development envelope context or payload differs")
    return raw


def payment_wire_bindings(admission, reservation, current, effects, output):
    """Bind the original three wire bodies to the exported development payment.

    Only the native owner can verify signatures, replay state and authenticate
    current membership. This reader computes structural relations and never
    upgrades hash-consistent JSON into a verified payment or reward.
    """
    native = economics.native
    native.fields(current, economics.REPORT_FIELDS, "development current fields differ")
    require(current["schema"] == economics.NATIVE_SCHEMA and
            current["native_status"] == "settled" and current["output"] == output and
            current["scope"] == "CURRENT_PAID_NATIVE_TASK_OBSERVATION",
            "development native observation scope differs")
    native.integer(current["remaining_native_escrow"], maximum=0)
    native.integer(current["chainwork_awarded"], maximum=0)
    require(current["current_branch_delivery_membership"] is True and
            current["current_branch_payment_membership"] is True,
            "development native membership statement differs")
    record = current["original_full_contract"]
    terms = economics._terms(reservation["terms"], wire=True)
    require(current["target_scope_commitment"] == terms["evaluation_protocol"] ==
            admission["source_listing_sha256"], "development evaluation scope binding differs")
    network, parameters, payer = (native.nonzero_native_digest(record[key])
                                  for key in ("network", "parameters", "payer"))
    require(terms["arbitrator"] != payer, "development arbitrator equals payer")
    nonce = native.integer(record["reservation_nonce"], minimum=1)
    context = dict(network=network, parameters=parameters,
                   genesis=native.nonzero_native_digest(current["observed_anchor"]["genesis"]))
    contract, task = economics._contract_identities(terms, context, payer, nonce)
    require(task == reservation["task"] == current["task"] and
            contract == native.nonzero_native_digest(record["contract_digest"]),
            "signed development contract or task identity differs")
    namespace = NAMESPACES[admission["schema"]]
    claim = economics._native_hash(namespace + b"-claim", bytes.fromhex(task))
    operation = economics._native_hash(namespace + b"-operation", bytes.fromhex(task),
                                      bytes.fromhex(terms["request"]))
    require(reservation["claim"] == current["claim"] == claim and
            reservation["operation"] == current["operation"] == operation,
            "development reservation owner identity differs")
    encoded_terms = b"".join(bytes.fromhex(terms[key]) for key in economics.TERM_DIGESTS)
    encoded_terms += b"".join(terms[key].to_bytes(8, "little") for key in economics.TERM_NUMBERS)
    signed_development_envelope(reservation["signed_reservation"], tag=2, network=network,
        sender=payer, nonce=nonce, height=record["reserved_at"],
        payload=b"TSC1" + bytes.fromhex(task) + encoded_terms)
    service = dict(task=task, output=output, payer=payer, reservation_nonce=nonce,
                   contract_digest=contract, payment_operation=current["current_payment"]["operation"])
    economics._observation({key: current[key] for key in economics.OBSERVATION_FIELDS.split()}, context)
    economics._record(record, context, service, terms, current["observed_anchor"])
    require(record["resolution"]["kind"] == "arbitrator_paid" and
            native.nonzero_native_digest(record["resolution"]["evidence"]) ==
            current["target_receipt_commitment"], "signed development arbitration outcome differs")
    delivery = signed_development_envelope(effects["signed_delivery"], tag=4, network=network,
        sender=terms["provider"], height=record["receipt_height"],
        payload=bytes.fromhex(task + output))
    arbitration = signed_development_envelope(effects["signed_arbitration"], tag=5,
        network=network, sender=terms["arbitrator"], nonce=record["resolution"]["nonce"],
        height=record["resolution"]["height"],
        payload=b"TSD1" + bytes.fromhex(task + contract + output + current["target_receipt_commitment"]) + b"\x01")
    require(economics._native_hash(b"tx-id", delivery) == current["original_delivery_operation"] and
            economics._native_hash(b"tx-id", arbitration) == service["payment_operation"],
            "signed operation differs")
    for key in ("historical_payment", "current_payment"):
        economics._payment(current[key], context, service, terms)
    # These are the existing economics reader's structural continuity checks.
    # They do not authenticate either anchor or establish chain ancestry.
    historical, present = current["historical_payment"], current["current_payment"]
    anchor = current["observed_anchor"]
    require(present["anchor"] == anchor and
            historical["anchor"]["generation"] <= anchor["generation"] and
            (historical["anchor"]["generation"] != anchor["generation"] or
             historical["anchor"] == anchor), "development payment anchors differ")
    old_delivery = economics._anchor(current["historical_delivery_anchor"], context)
    now_delivery = economics._anchor(current["current_delivery_anchor"], context)
    require(old_delivery["height"] <= historical["anchor"]["height"] and
            old_delivery["generation"] <= historical["anchor"]["generation"] and
            now_delivery["height"] == record["receipt_height"] and
            now_delivery["height"] <= anchor["height"] and
            now_delivery["generation"] == anchor["generation"] and
            (now_delivery["height"] != anchor["height"] or now_delivery == anchor),
            "development delivery anchors differ")
    for key in economics.FALSE_NATIVE_FIELDS:
        require(current[key] is False, "development native authority scope differs")
    require(type(reservation["reserved_units"]) is int and reservation["reserved_units"] == terms["budget"],
            "signed development reservation amount differs")
    return dict(scope="signed_development_wire_contents_and_export_consistency_only",
                contract_and_task_recomputed=True, signed_reservation_terms_matched=True,
                signed_delivery_and_arbitration_contents_matched=True,
                historical_and_current_payment_terms_matched=True,
                signatures_verified=False, native_transition_replayed=False,
                current_branch_membership_authenticated=False, native_payment_verified=False,
                settlement_authorized=False, consensus_credit_authorized=False)
