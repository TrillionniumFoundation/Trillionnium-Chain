# Pre-campaign checks for a frozen PN5 pair plan

This optional local tool checks necessary conditions before collecting observations. It does not start a campaign or emit a receipt. The production and acceptance flags stay false. A successful result keeps HOLD_NO_GO and local_checks_met=false. The only positive design flag is design_consistent.

## Offline use

Use Python 3.10+ and the original pinned project scripts. From the repository root, use the checked-in scripts and your own independently frozen inputs. The profile input is the already frozen profile object from the local PN5 review sidecar. Do not pass outcome rows. Use the registration and pair plan canonical digests from independent custody and the existing raw content-addressed object directory.

    bash scripts/project-preflight.sh
    DESIGN="$PWD/scripts/cell_transition"
    export PYTHONDONTWRITEBYTECODE=1
    export PYTHONPATH="$DESIGN"
    python3 -BO "$DESIGN/pn5_design.py" manifest.json profile.json registration.json pairs.json \
        --registration-sha256 "$REG_PIN" --pairs-sha256 "$PAIRS_PIN" --objects "$OBJECTS"
    python3 -B -m unittest -v test_pn5_design test_pn5_paired
    python3 -BO -m unittest -v test_pn5_design test_pn5_paired

Exit 2 indicates malformed input or a known blocker. Exit 0 means no contradiction was found by the implemented necessary conditions. Preserve the original frozen inputs. A revised design is a new plan requiring its own independent registration. This tool cannot authorize a deployment.

## Checks and limits

The existing pn5_paired.py stops before evaluating its six pairs when the observed campaign is incomplete. This design check reuses check_pn5_receipts.review and WAN V4 with zero observations, no monitor claims and an empty event list. It separates the necessarily pending campaign checks from static blockers, keeps unknown failure codes blocking and checks the two retained document digests. Registration, qualification, grant and manifest objects are still required. A missing reconciliation target alone is listed under unavailable_objects and deferred to the mandatory post-run pass. No later credit is granted without its bytes.

Every interruption whose reconciliation is required must have a failed original row. For each operator, cohort and window, if N operations are scheduled and I of them are such interruptions, at most N − I can succeed. This bounds both timely and eligible tail counts. Reject a group if this bound falls below either its exact integer timely floor or its separate tail minimum. Also check scheduled spans of at least 259,200,000 ms, sample floors and a possible non-interrupted retrieval and repair for both manifest IDs at each of the three operators. Keep the original four-second service and separate thirty-second pressure policies. A literal 72-hour envelope alone cannot contain a 72-hour span of start times plus the last positive deadline.

Each registered provider loss needs one read and repair for each of the two versions. Check distinct scheduled IDs, matching typed payload identities, the exact two survivors against the V4 control map and forbidden sources, the operator assignment and interruption conflicts. Since repair cannot finish before it is scheduled, the repair schedule minus the read schedule is a lower bound on paired time. Negative gaps violate the pair order. Positive gaps exceeding the frozen bound cannot be recovered later. No optimistic I/O, CPU, queueing, payment, retransmission or execution estimate is assigned.

The optional common_extra_exclusions field is the intersection of declared forbidden operators outside the chosen triple across six reads. An empty intersection does not establish a simultaneous origin outage. An operator label does not identify an author. The independent owner must separately verify the origin, actual losses, complete model and environment bytes, restart and repair, signed duties, hosting, credentials, time and physical control. Distinct service keys, machines, replicas or erasure fragments cannot replace this evidence.

## After the run

Retain the full denominator, original event journal, complete sidecar and observations. The authoritative local post-run checks are unchanged.

    python3 -BO scripts/cell_transition/pn5_paired.py \
        manifest.json observations.jsonl sidecar.json registration.json journal.json pairs.json \
        --registration-sha256 "$REG_PIN" --pairs-sha256 "$PAIRS_PIN" --objects "$OBJECTS"

The in-memory repository fixtures use 49 scheduled actions, one planned interruption, an upper bound of 48 timely successes and six pairs. A 500 ms synthetic schedule gap can pass a 500 ms design bound while an observed 1,000 ms pair misses it. A 499 ms design bound is already impossible. The interrupted group with N=3 and I=1 cannot meet 666,667 ppm or three eligible tail samples. These are arithmetic tests only. No campaign was observed.
