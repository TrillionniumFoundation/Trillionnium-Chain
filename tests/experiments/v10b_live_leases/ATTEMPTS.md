# Attempt log

The native baseline smoke process returned success. The first offline receipt pass then encountered `AttributeError` for an unavailable helper named `natural` in a sibling verification module. That verifier had SHA-256 `2a6c8c2b1d4bca349beacc52b7137f1a3d38a923fb3d29638e790a1ff514de4a`. A pending functional-test launcher still had the earlier Python module in memory and stopped at the same readback step before starting any Rust test compilation.

The corrected expression directly checks that a field has integer type and is nonnegative. No Rust function, driver, schedule or measurement changed. Neither smoke process was rerun. Both original outputs from those successful processes were retained. The subsequent functional-test launcher used a fresh Python process.

Retained process stdout hashes

* Native smoke `627e41a159fccd28a9642ef084ae87fc994f6280c60f06aca61283aad50a8f33`
* Leased smoke `91ceac8279536ddfcd50225db00eeba0d90a8deea0eb2e66c6329b1302ca55ab`

The separate functional build succeeded. A disk headroom guard stopped the first functional launcher before invoking any test and again stopped the long-series launcher before its first timed case. After confirming the small footprint of individual unit fixtures, the functional run used the already-built executable with more than 12.75 GiB available. It passed all twelve invocations. The long-series launcher initially required 14 GiB. It also reserved an alternate 13.25 GiB start threshold with exclusive output file creation, keeping a further 1.25 GiB over the 12 GiB host reserve. The same disk-backed database location was required throughout. No benchmark ran on a memory filesystem. No native input, verification, deadline or assertion was changed for capacity.
