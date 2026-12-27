# Checks before sharing additive training statistics

The input is a proposed list of source sets for one recipient, never the data or a training trace. Test whether each unknown source can be separately identified by linear combinations of the proposed sums. Explicitly account for sources whose values the recipient already knows. This is a design check for an experimental schedule. No live service, credentials, or publication of source counts is involved.

Use exact rational linear algebra. For eight sources, compare a single release to each member, leave-one-out calibration, disjoint stable groups of two and four, and one additional known member. Evaluate all recipients. Compare with an independent test based on indistinguishable group memberships for fixed partitions. Include repeated releases and mixed partitions, empty and malformed inputs, and small exhaustive validation. Keep the release disabled when the screen fails. A pass only certifies ambiguity in the unrestricted linear model. It is not evidence of consent, differential privacy, confidential computation, legal compliance, independent evaluation, or entitlement to a reward.

The screen must consider prior releases in the same observation scope. The utility of suppressing a release and the quality of group-level calibration require separate evidence.
