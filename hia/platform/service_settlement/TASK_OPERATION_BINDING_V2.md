# Native Task operation BindingV2 value

This component implements the immutable value boundary of
[NativeTaskOperationBindingV2](../../../trillionnium/crates/trnm-service-settlement/src/native_budget/task_operation_v2.rs):
Borsh decoding, the original binding validity rule, canonical encoding, and
the original domain-separated SHA-256 ID.

The entry returns a canonical value and ID in caller-owned storage. It does
not create a journal or an execution owner. The one-time begin gate, funding
and target authorization, durable Event state, contract observations, payment
readback, and production Node integration remain separate obligations. A
valid binding is not itself permission to execute its target.

## Private borrowed interface

The checked entry is
[f0](../../src/service_settlement/task_operation_binding_v2.hepta):

~~~text
f0(input: readbuf, output: mutbuf, work: mutbuf) -> u32
~~~

All three spans follow the existing private, disjoint borrowed-buffer
contract. Input is the complete candidate Borsh encoding, without a transport
header. Output requires at least 249 bytes and work requires at least 4096
bytes. Input validation precedes both capacity checks; output capacity
precedes workspace capacity.

On success, the first 249 output bytes are:

| Output range | Content |
| --- | --- |
| 0 through 7 | Canonical byte length 209, little-endian u64 |
| 8 through 39 | Original binding ID, 32 bytes |
| 40 through 248 | Complete canonical Borsh encoding |

The remaining output bytes retain their initial contents. Input is immutable.
Every refusal leaves the complete output unchanged. Parse, validity and
capacity refusals also leave work unchanged. Work contents after hashing are
scratch data and are not a stored value or an authority token.

## Original encoding and checks

The first 192 bytes contain six consecutive 32-byte fields: claim, task,
contract digest, operation, beneficiary, and target scope. Every field must
contain at least one nonzero byte.

The resource variant tag is at byte 192. The original resource enum has six
syntactically recognized alternatives:

| Tag | Variant | Resource u64 fields | Complete binding bytes | Binding admissible |
| --- | --- | --- | --- | --- |
| 0 | Mining | verified work units, CPU ns | 209 | No |
| 1 | Contribution | training CPU ns, parameter bytes | 209 | Yes |
| 2 | Evaluation | evaluation CPU ns, evaluated examples | 209 | Yes |
| 3 | Storage | retained bytes, retained byte blocks | 209 | No |
| 4 | Repair | CPU ns, download bytes, upload bytes, attempts | 225 | No |
| 5 | Serving | inference CPU ns, output tokens | 209 | No |

All resource words use Borsh little-endian u64 encoding. An admitted lane
must have at least one positive resource word. Both words may independently
equal u64::MAX; this value's original rule does not sum them or impose a
monetary cap.

The decoder first rejects inputs longer than 512 bytes with the original
binding validity error. Otherwise, it completes Borsh syntax validation
before semantic validation. Missing fields, unknown enum tags and trailing
bytes therefore retain their original error priority even when a hash is
zero or the resource lane is inadmissible. Repair's four-word payload must
be parsed completely before its semantic rejection. The returned encoding
is exactly the original 209-byte canonical value.

The private status mapping preserves the original error distinction:

| Status | Original result or private boundary |
| --- | --- |
| 0 | Valid value, canonical encoding and ID published |
| 1 | Invalid("TASK_OPERATION_BINDING_V2") |
| 2 | Borsh InvalidData: "Unexpected length of input" |
| 3 | Borsh InvalidData: "Not all bytes read" |
| 1000 + tag | Borsh InvalidData: "Unexpected variant tag: tag", tag 6 through 255 |
| 100 | Valid input with output capacity below 249 |
| 101 | Valid input and sufficient output with work capacity below 4096 |
| 102 | Internal SHA helper refusal; no output value is published |

## ID framing

The native SHA-256 helper consumes the following exact 260-byte message:

~~~text
"pon-native-task-operation-v2"
|| LE64(7) || "binding"
|| LE64(209) || canonical_binding
~~~

The namespace is 28 bytes. The framing prefix is 51 bytes. All hashing runs
in the existing HIA SHA-256 component; the host does not supply an expected
digest, a verifier outcome, or a cached binding identity.

Composition explicitly imports only tr_get, tr_put, tr_sha_compress,
tr_sha_feed_limit, tr_sha_final_full, tr_sha_final_limit, tr_sha_init,
tr_sha_update_work_full and tr_sha_update_work_limit from the original
[SHA component](../../src/crypto/sha256_stream.hepta). The SHA component is
independently admitted by Core before the binding composition.

## Differential qualification

The persistent
[test module](../../tests/test_task_operation_binding_v2.py) builds the
unchanged original Service crate under the locked Cargo graph and pinned
Rust compiler. Its
[Rust transport](../../tests/rust_task_operation_binding_v2_reference.rs)
calls the actual public decode, validate, encode and id methods. It does not
reimplement their rules.

The same corpus runs against both Direct and Selfhost native machine
artifacts. It covers all 256 resource tags, every truncation of Contribution,
Evaluation and Repair, the 512/513-byte outer limit, all six hash fields and
their byte positions, both resource words' complete bit positions and
maximum values, exact canonical encoding and IDs, output/workspace
boundaries, unchanged refusal buffers, and retained output tails. A separate
Python SHA calculation checks the stated framing; the primary differential
uses the actual Rust ID.

After this component is registered in the canonical source graph, run:

~~~sh
bash scripts/project-preflight.sh
python3 -B -m unittest hia.tests.test_task_operation_binding_v2 -v
~~~

These tests establish this finite value boundary. They do not replace the
complete Service qualification, its allocation and integrity controls, its
original test suite, or its independent full-stream reader.
