# Shared readout replay on Linux

This optional diagnostic compares two local computations for each of five
successful reads. It has no effect on which model is selected. Only the
ordinary single-model output goes into local observations. Nothing here
authorizes a release, pays a reward or estimates generalization.

## Running both variants

Use two fresh private projections with exactly the same inputs and flags from
[NATIVE_PEN.md](NATIVE_PEN.md). Run the ordinary command first and save the
test stdout in control.log. Repeat from the clean archive, substituting these
two staging steps for the native staging and copy. Keep the same original
loader and policy sources. Supply the reviewed new shared reader as a separate
file, and the directory containing decision.rs and decision_tests.rs.
Their required SHA-256 identities are in paired_pen.py. Retain the files and
build products only in the authorized private workspace.

```sh
python3 -B tools/diagnostics/selected_outputs/paired_pen.py \
  "$chain" "$here" "$loader" "$calibration" "$meter" \
  "$PEN_SHARED_SOURCE" "$PEN_DECISION_DIR" "$root/paired"
cp -R "$root/paired/." "$chain/"
```

Run the same cargo test and Clippy commands and save the second test stdout
in paired.log. The ordinary 286-entry projection is checked before extending
it. The new 290-entry projection adds four Rust files and changes only its
temporary test entry point. The original loader, manifest lock, authorization
and publishing code remain in place. Each capture consists of the exact
reassembled model, its pin and its calibrated tail descriptor. The first
receiver's capture is retained through the comparison, then dropped. This
extra copy, computation and logging change timing and memory demand.

## Checking outputs independently

Prepare a JSON array of three records in parent, first child, second child
order. Generate them separately from the test log using the same eight rows,
the approved original files and the reviewed adjustment policy. Each record
contains these lowercase SHA-256 hex fields.

* `input` covers eight consecutive 16-byte features without labels.
* `native` covers 688 bytes. For each row append the original parent result,
  then the current result. Each has a class byte, a two-byte little-endian
  spike count and ten little-endian IEEE 754 binary32 logits.
* `adjusted` covers 1,296 bytes. Calibrate each output with its own descriptor.
  For each row append agreement first and projection second, each a winner
  byte followed by ten little-endian IEEE 754 binary64 scores. Agreement keeps
  the candidate on a matching winner and the parent otherwise. Projection
  minimizes squared score change subject to the parent's winning class
  leading each other class by at least 1/4096 before rounding.

From this directory run

```sh
python3 -ISBO compare_paired.py reference.json control.log paired.log
```

More paired logs of the same inputs may follow. Operations 1, 2, 3, 12 and 4
refer to parent, first child, second child, a separate cold read of the second
child and republishing the parent. The checker matches the feature digest,
all ten observation digests per paired run and the order of the reads. It
also checks the underlying ordinary comparison per [OBSERVATIONS.md](OBSERVATIONS.md).
Forty compared rows per run are repetitions of eight examples. The shadow
digests are outside the four local receipts. An offline match assumes the
files, logs and reference were collected as described.
