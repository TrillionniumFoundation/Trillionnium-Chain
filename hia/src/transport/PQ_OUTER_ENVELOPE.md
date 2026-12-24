# Private PQ network outer-envelope decoder

[`pq_outer_envelope.hepta`](pq_outer_envelope.hepta) reproduces the structural
checks in the retained Node's
[`decode_wire`](../../../trillionnium/crates/trnm-pon-node/src/ingress/pq_network.rs).
It receives the full already-borrowed inner wire, not the TCP length prefix,
on a private `f0(input:readbuf, output:mutbuf, scratch:mutbuf) -> u32` ABI.
Live caller spans must be disjoint. Private input byte 0 encodes the already
selected profile and direction. The existing Node selects those from its
policy and admission context; this function must not use on-wire magic to
infer the profile.

| Profile | Request selector / magic | Response selector / magic |
| --- | --- | --- |
| Legacy | 0 / `PNQ2` | 1 / `PNP2` |
| Loopback TLS owner | 2 / `PQT1` | 3 / `PQS1` |
| Pinned TLS endpoint owner | 4 / `PQE1` | 5 / `PQR1` |

The rest of the input is the original wire without modifications:

| Wire offset | Bytes | Meaning |
| ---: | ---: | --- |
| 0 | 4 | Magic for the selected profile and direction |
| 4 | 4 | Payload size, unsigned big endian |
| 8 | 3,487 | Opaque signed TPQ1 frame |
| 3,495 | Declared size | Opaque payload |

On success, the function writes the validated payload size as a little-endian
u32 into the first four output bytes. The caller can locate both slices using
the fixed offsets above (add one when addressing the private input). No wire
or payload bytes are copied; the suffix of output and the entire input and
scratch spans remain unchanged. A refusal leaves all spans unchanged.

| Code | Meaning, in precedence order |
| ---: | --- |
| 100 | Original wire extent is outside 3,495 to 2,097,152 inclusive |
| 103 | Private profile/direction selector exceeds 5 |
| 101 | Original wire does not start with the selected profile and direction's magic |
| 100 | Declared payload length is not exactly the remaining extent |
| 102 | Private output span has fewer than four bytes |
| 0 | Structural envelope is valid |

An empty payload is structurally valid. No payload semantics, TPQ1 validity,
cryptographic signature, channel binding, policy, freshness, authorization or
replay state are checked. An accepted outer envelope does not create a verified
request or response. The original Node remains responsible for TLS and
transport, receive limits, frame verification and owner state.

The test extracts the exact retained Rust constants, policy magic selectors
and `decode_wire` body. A small fixture supplies presence of the original
TLS and endpoint fields and bridges checked results to I/O. It compares both
pinned HIA emitters across all 36 combinations of expected and observed magic,
mixed-error precedence, endianness and output canaries. The exact 2 MiB maximum and its one-byte overflow run on self-host;
the existing direct test wrapper caps borrowed input at 1 MiB. This is a
wrapper qualification limit, not a lower admitted protocol limit. No release
or production dispatch change is proposed.

```sh
python3 -B -m unittest -v hia.tests.test_pq_outer_envelope
```
