# Ordinary Worker complete display templates

The selected Worker decisions profile also owns the complete strings returned
by `workflow_ops::commit_template` and `workflow_ops::reveal_template`. Their
existing callers in the ordinary workflow commands, `build_run_once_output`,
manual submission records and automatic submission records reach the selected
entry through those same public Rust functions.

The [complete template kernel](../../src/worker_agent/workflow_templates.md)
emits every template byte. The fourth static symbol is
`trnm_worker_workflow_templates_hia_v1`. Its input is the existing `WFTMPL01`
frame with full-width task/nonce values and the two complete UTF-8 strings.
The typed boundary constructs that frame with checked lengths and allocates
an output bound of four times the combined input width plus a fixed framing
margin. It does not format literals, quote strings, or convert decimal values.

The wrapper checks the native return code, length prefix, UTF-8 output,
unchanged input and scratch, unused output suffix, and a guard outside the
published output extent. It returns the exact template in the existing public
`String` result. A native-contract or allocation error is explicit; it cannot
return a partial template or choose the original Rust formatter. Allocation
failure parity with the original formatter is not a qualified claim.

There is no fixed input-byte ceiling. The host's representable buffer sizes
and successful allocation bound the call. The selected ordinary Worker test
uses inputs above one MiB. Display templates are never executed by this code.

## Retained original

The original token function and both template bodies remain in `workflow_ops.rs`.
The template helpers have explicit `_original` names and compile for the
default profile and tests. The existing public names select HIA only under
`worker_decisions_hia`; the default profile calls the retained helpers.

The shared original observer reverses only the stated helper renames, three
configuration attributes, exact marked dispatch insertion before the original
test module, and appended selected tests. It requires the exact
original whole-file SHA256
`4f77f09be956af006e3d240297b34dabdf2a0a5131f22c72bc0e2bfb47cda2e5`
and the three original declaration hashes. The selected implementation is
separately bound by the current static source manifest. Existing template,
token and automatic-submission observers retain their original identity pins.
For automatic-submission inputs, the shared reader delegates the retained
Worker main to the separate retry-original reader; its historical main pin also
remains unchanged.

## Verification

After repository preflight and the pinned compiler/toolchain setup:

```sh
python3 -B -m unittest -v hia.tests.test_worker_workflow_original
python3 -B -m unittest -v hia.tests.test_worker_workflow_templates
python3 -B -m unittest -v hia.tests.test_worker_workflow_display_token
```

The ordinary qualification adds exactly three selected tests: complete string
parity with the retained original, complete run-once output fields, and inputs
above one MiB. Existing template tests remain unchanged and also execute the
selected public callers. Both complete native text regions from the previous
decisions and the retry/template entries must pass the same ordinary Worker
and unit-test ELF inspection. A successful native build by itself is not an
ordinary consumer qualification.
