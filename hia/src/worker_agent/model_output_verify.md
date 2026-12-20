# Worker model output classification

`model_output_verify.hepta` implements the complete value decision of the
retained Worker `verify_model_output`, including its original
`is_invisible_filler` predicate. The native function reads the caller's original
UTF-8 span directly and requires no copied text or length-prefixed input frame.
It uses the canonical `value_utf8`, `or_character`, `or_char_size` and `or_space`
helpers already used elsewhere in this repository.

## Borrowed ABI

The entry is `f0(input: readbuf, output: mutbuf, scratch: mutbuf) -> u32`.
The three spans must satisfy the ordinary HIA byte ABI's disjointness and
lifetime contract. Input is the entire original string. The first eight scratch
bytes contain the original 64-bit `usize` maximum, in little-endian order.
Scratch is only read; it can have any additional tail, which remains unchanged.
Output needs one byte. No length field is prepended to the input and no
application-specific input-byte or character ceiling is imposed by this code.

| Entry return | Meaning | Writes |
| --- | --- | --- |
| `0` | Complete valid-input decision | Exactly `output[0]`; all other bytes unchanged |
| `1` | Fewer than eight configuration bytes or malformed UTF-8 | None |
| `2` | Valid UTF-8 and configuration, but no result byte | None |

| Published byte | Original return |
| --- | --- |
| `0` | `("accepted", "ok")` |
| `1` | `("rejected", "empty_output")` |
| `2` | `("rejected", "output_too_long")` |

A private ABI refusal is distinct from the original content decision. Invalid
UTF-8 cannot inhabit the original Rust `&str`. After checking the configuration
extent, the native entry validates **all** input bytes before classifying content
or refusing a short output. A malformed suffix therefore cannot be hidden by an
earlier visible character or an exceeded limit. Input, output and scratch are
unchanged on either refusal.

## Exact original semantics

Rust Unicode whitespace is trimmed only at the two boundaries. The empty-output
decision precedes the length decision: a string with no non-whitespace,
non-control, non-filler scalar is empty even when its limit is zero. Controls
are exactly U+0000–U+001F and U+007F–U+009F. The original 21 explicit invisible
fillers are preserved; adjacent unlisted scalars retain their original meaning.

The count is the number of Unicode scalars in the trimmed string after removing
controls and those fillers. Internal ordinary whitespace counts. A filler or a
non-whitespace control at a boundary stops Rust `trim`; whitespace behind it
must therefore not be trimmed merely because that boundary scalar is later
excluded from the count. For example, `"\u{200b} ok"` counts three scalars, and
`"👩\u{200d}💻"` counts two. This is scalar counting, not byte counting or grapheme
counting.

One scalar scan tracks whether original leading trimming has ended and the
latest count at a non-whitespace scalar. The latter removes only the original
trailing whitespace without storing or reversing the text. The complete UTF-8
validation and scalar scan take linear time and constant auxiliary space. Count
and cursor increments are checked; each is bounded by the actual input extent
on the qualified 64-bit target. No temporary string, normalization buffer or
output-size approximation is involved.

## Original differential and regression

After the repository preflight and pinned HIA compiler setup, run:

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest hia.tests.test_worker_model_output_verify -v
```

The test builds an actual Rust oracle from the byte-identical, hash-bound two
original declarations in Worker `main.rs`. Its adapter supplies only input
framing and the original three-result mapping. A second actual Rust executable
runs the complete unchanged original
`verify_model_output_enforces_trimmed_empty_and_char_limit_boundaries` test.
The required compiler is the repository's pinned Rust 1.95, with opt-level 0,
debug information, debug assertions, overflow checks and warnings denied.

Both Direct and pinned Selfhost execute Unicode/control/filler boundaries,
random full-width limits, malformed UTF-8, all configuration truncations, exact
result-capacity behavior and unchanged input/scratch/output tails. Separate
Selfhost calls exercise actual input spans larger than one MiB, including a late
malformed suffix and multibyte scalar counting. The Direct test wrapper retains
its existing one-MiB extent limit; this test does not remove or qualify that
wrapper limit. The ordinary Selfhost entry and this source impose no such text
cap. Finite large-span execution is distinct from testing every representable
64-bit allocation size.

The value kernel owns no model execution, process, filesystem, cryptographic
verification or durable state. Ordinary Worker consumer selection, complete
Worker acceptance, other targets and original package retirement retain their
own integration requirements.
