# Authenticated update experiment v1: frozen research source

The original experiment is preserved at commit
`981349d35344e634872d94e9421b74a4f1170342`, with the original native
experiment source tree at `d6f28c92f59918220945f8051fffff5f4a69e8f8`.
It constructs a synthetic image and compares direct Group, Component and
Stripe transfers through the authenticated directory and materializer.
This directory retains the exact original [native child test](shard.rs),
[runner](run.sh), [reader](analyze.py) and [reader tests](test_analyze.py).
It neither registers a current service nor grants production authority.

The original runner intentionally requires the old pinned workspace, config,
formal and test-fixture trees. The three original observation files
(`observed.jsonl`, `first_suite.jsonl`, `repeat.jsonl`) and the original
full report remain in the historical commit; they are not copied into
the maintained checkout or regenerated from a synthetic substitute.
Reproduce the original commands on that exact ancestor with its source and
fixtures. In particular, do not run this retained runner against a changed
workspace or expect the reader's default input files to be present here.

Independent review of the original exact three files ran all six reader
tests successfully (raw output SHA-256
`347843d972723c7897d4de139ef8a51197014b2cf8ad34e111024a68c0aaf0e8`).
The original reader independently reconstructed the historical 54-row
matrix, including both full-suite readbacks, with no clock equality claim.
The original first suite's 942 passes and one failure in
`authenticated_v3_real_tcp_receipt_time_equivocation_survives_later_source_expiry`
remain part of the history; the original unchanged repeat passed 943/943.

A separate exact-current-source test used the unchanged native child
(SHA-256 `4cc9b4c64ff7d75c22825b92a015949cb4f6678fe2644d692714917cbd6b0b00`)
on `fa05dd75f36d77383e0fc600a974b5e2063e31f2`, with the native test module
appended in a disposable checkout. One filtered native test passed and
produced 54 newly observed rows (18 per arm; raw test log SHA-256
`e40fda2af985bef96554d5eca926f288212c12e7c2d8dc876d1fcf38252ec15d`;
rows SHA-256 `559de3a02e127e50a126b1d5417db55cffc7a2a045162295392e8529aa8870bc`).
This current scoped experiment is not the old full-suite replay,
a performance or WAN claim, or production qualification.
