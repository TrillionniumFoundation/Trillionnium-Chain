# Scoped source review

The coordinating root agent independently read the complete first formatted
`hepta_head_retained_panel.rs`, SHA256
`b450bb1347badd6db41e09819fd8e625072d79d6dc1d7a3b7b7f1aaf27f9f1ee`.
This is an internal code-logic review, not an independent organizational security
audit or a claim that every repository file was semantically audited.

The reviewed reasoning covers the following conditional boundaries:

- A 256-bit OS-generated private secret binds the complete context, exact labels
  and exposure bytes; public receipts cannot construct a private phase.
- A successful IMMEDIATE reservation commits before the original target intent;
  the private borrow has no cold reconstruction or reverse transition.
- Grading holds an IMMEDIATE transaction, consumes the original private live
  `PersistedOwnedAttempt`, and commits Retired before any release.
- Final release checks current revocation and exact retained result identity.
  Revocation after disclosure cannot erase an already disclosed result.
- Crash/uncertain reservations deliberately sacrifice availability. Neither
  complete-host rollback nor an independent Evaluation-purpose source grant is
  solved by this module.

The final module SHA256 is
`f3e34a8b4f73f3a4677be41b4512472814c3c1a30dcd110cd1a17c5598a5c021`.
A complete byte diff against the reviewed version contains exactly the two
enum-variant renames `NumericalRefusal` → `ProcessRefusal`; it changes the public
classification and wire name, not the state transitions or private lineage.
The child agent reviewed that delta and actually recompiled/re-executed the
normal and refusal wire cases. The exact pre/post sources are retained in
[tested-campaign-v3-source](remote/tested-campaign-v3-source) and
[final-source](remote/final-source).

The root's review of logical ordering does not itself verify the OS alias,
concurrent writer, crash, revocation, numerical, or cold rollback observations.
Those claims are restricted to the actual campaign receipts and their exact
source/binary identities in [README.md](README.md). In particular, no successful
claim is substituted for the original v1 alias refusal, v2 writer race, unknown
transfer launch, or failed broad repository check.
