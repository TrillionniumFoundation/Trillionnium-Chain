# Exact-source Dot HIA parity slices

Run on a clean **full** checkout, using the pinned Hepta toolchain and the
original locked Rust inputs. Build and log directories must be outside the
checkout. Run the suites separately if Node's disposable Rust overlay needs a
separate disk or compute budget.

```bash
env -u GIT_PAGER python3 -B scripts/ci/qualify_dot_native_slice.py \
  --expected-head "$(git rev-parse HEAD)" \
  --suite finality \
  --output /absolute/new/path
```

Available suites are `finality`, `settlement`, `state-import`, `bench`,
`worker`, `node`, and `all`. The runner
hashes every tracked file against the Git tree before and after. It requires
each named test to run exactly once without skips or expected failures, and
retains combined stdout/stderr with a digest and the exit/timeout outcome.
An absent receipt or a false `passed` field is not a passing observation.

These are bounded parity and transaction tests, not the hosted CI matrix,
four-second business acceptance, or evidence of production activation or
Rust package retirement. Use a disposable local SQLite journal only.
