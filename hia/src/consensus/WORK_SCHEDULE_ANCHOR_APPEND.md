# Accepted research work-schedule anchor/receipt append v1

This bounded native foundation projects an already complete, original
`FullWorkCheck` and its associated header into the next private incremental
research point, exact checked cumulative-work bytes, and activation anchor.
It covers the branch in `IncrementalWorkSchedule::finish_append`, not
history/PoW verification, target arithmetic, application State, timestamp
acceptance, final cancellation, or publication. A raw frame is not a
verified receipt. Original Rust privately constructs the complete receipt and
verified header, computes work, and owns the final progress and commit.

Input, exactly 496 bytes, LE u64 scalars and opaque original hash/work bytes:
magic `NWSA0001` (0), policy 0=fixed/1=anchored (8), activation (16),
prior anchor tag (24), checked wire 1=PNH1/2=PGH2 (32), original profile
identity (40,32), receipt profile (72,32), checked block (104,32),
header height (136), timestamp (144), header target (152,32),
receipt required target (184,32), actual parent timestamp (216),
prior anchor fields (224..336), checked cumulative work (336,64),
checked block work (400,64), checked statement (464,32).
Prior anchor field order: profile hash, block hash, height, target hash,
parent timestamp. Work is copied from original Work::bytes without arithmetic
or byte-order reinterpretation.

Output, first 400 bytes: successor anchor tag (0), anchor fields (8..120),
point block (120,32), height (152), timestamp (160), target (168,32),
checked cumulative work (200,64), original receipt wire (264),
profile (272,32), block work (304,64), statement (368,32). A fixed
profile or preactivation prefix has no anchor and zero-filled anchor
fields. At exact anchored activation create anchor from original profile,
verified block, header height/target and actual parent time. After
activation copy the complete existing anchor exactly, independent of
candidate block/timestamp. Every successful projection carries all
receipt fields unchanged; it cannot mint or recalculate work.

Raw ABI guards in order: invalid exact frame/marker (1), short output (2),
invalid policy/activation/prior/wire/height tags (3), inconsistent projected
receipt profile or target (4), inconsistent prior anchor state (5).
Prior absence requires all-zero prior anchor fields; present anchor must
be the same profile and exact activation height, and requires postactivation
anchored policy. These are shape/consistency guards on the projected
private checked state, not new semantic admission rules. All ordinary
refusals leave input/output/scratch unchanged; success leaves input/scratch
and output suffix unchanged.

The differential adapter uses the actual locked original Node crate:
Node.make/admit and original complete PNH1/PGH2 checks produce genuine
FullWorkCheck receipts; original incremental append is the oracle for
published anchor, point and cumulative work. Anchored fixtures use a
large valid half-life retaining original targets, then test both exact
activation and postactivation retention. Alternate verified full packets at
activation form distinct research fork anchors. Original final cancellation
is observed before state publication, with exact unchanged prefix.
Only the original verified receipt fields are projected. Standalone
native Direct and Selfhost observations do not select a Node caller or
change production consensus authority.
