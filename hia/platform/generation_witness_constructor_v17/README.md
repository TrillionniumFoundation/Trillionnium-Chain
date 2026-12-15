# Generation Witness owned constructor v17

This component constructs one native owner from a generation binding request,
three independently supplied authority pins, an actual native signing owner,
and an owned physical-provider context. It composes the canonical V15 primitive,
the V16 private request owner, and the existing native PQ ownership interfaces.
The new admission decisions execute HIA; the ownership carrier is emitted by an
actual HIA program and its complete linked machine code is read back.

The final image contains all 55 existing native PQ exports plus six constructor
exports. Its internal native calls bind to definitions in the same image. The
supplied signer must be created by that image's PQ exports. Both generation
backends are built; the PQ dependency is explicitly built with `selfhost` in both.

## Independent authority and construction

`api.h` is the public ABI. `new` accepts the exact V15 `GWB15V1` operation-zero
wrapper and three separate pins: binding ID (64 bytes), witness key ID (32), and
writer key ID (32). The caller obtains these from its independent authority owner.
Deriving these pins from the incoming request would remove that authority check.

The canonical HIA primitive validates generation/context, strict ML-DSA-65 SPKI,
role separation, canonical bytes, and key IDs. The new private HIA admission
program compares its complete binding result with all three pins and with the
actual signing owner's public key ID. Only successful admission emits the private
`WCN1` constructor packet. The carrier then creates two actual native verifier
owners and the private V16 owner. The outer owner retains the canonical binding
and the native handles throughout its lifetime.

`binding_id` and `canonical` return read-only borrowed views. Their lifetimes end
at close; callers must copy the bytes if they need them afterward. The input
wrapper, descriptor and pin buffers remain caller storage and are not modified.
The live-pointer, exclusive-use and returning-callback requirements in `api.h`
apply. This ABI does not validate arbitrary foreign pointers.

## Ownership and cleanup

The descriptor supplies a live PQ value, physical callback/context, destructor,
and optional borrowed audit callback/context. A malformed descriptor returns 199
before any ownership transfer. Every other constructor result consumes the
supplied live PQ value and physical context, including business rejection and
allocation failure. A wrong-kind live PQ value is consumed and rejected.

Successful close destroys the private V16 owner first, then the native signing
and verifier owners, and finally the physical context. Scratch and owned memory
are erased before release. The audit context is borrowed and must remain live
until close returns. An enclosing owner should close any readback client before
closing this owner, and should keep its wrapper allocation separate from the
consumed physical-context allocation.

| Return | Meaning |
| --- | --- |
| 0 | Success; a successful constructor returns a live owner |
| 100–106, 109 | V15 wire, binding, strict-key, identity, primitive or capacity result |
| 105 | Bound writer identity differs from the actual native signing owner |
| 110 | Wrong-kind live PQ value |
| 111 | Allocation failure |
| 112 / 113 / 114 | Independent witness / writer / binding pin differs |
| 115 / 116 | Native witness / writer verifier construction refused |
| 117 | Private V16 owner construction refused |
| 118 | Internal native PQ/cleanup contract failed |
| 199 | Descriptor refused; caller retains its key and physical context |

A close result of 107 retains the live owner. Close results 0 and 118 consume it;
118 must not be retried. Constructor and request statuses are separate contracts.

## Actual request execution

`request` accepts the unchanged V16 `WRQ1` 168-byte packet and a 72-byte checkpoint
output. Its private protocol state preserves last-verified and unavailable state.
Only physical actions 1 (clock), 2 (entropy) and 4 (transport) reach the supplied
provider. Action 3 invokes the actual native signer with self-verification;
action 5 invokes the actual native witness verifier. No external signing,
verification or Current callback decides the native result.

The provider keeps one immutable monotonic epoch and passes the supplied deadline
unchanged to transport. Public Current executes nine HIA stages; ordinary matching
advance executes eight and retains the original matching-CAS final-clock rule.
Current is not a lease. Inherited deadlines and late-receipt composition are not
qualified by this component's ordinary service profile.

## Fresh repository build and qualification

The builder imports the actual repository toolchain, native PQ builder, V15 source
binding and V16 builder. It does not copy predecessor drivers or reuse their old
native images. Every build emits the canonical and admission objects, executes the
native carrier emitter, builds its actual PQ/request dependencies, and links nine
objects. All object text and every relocation target are checked in the final
image, including binding internal calls to the same image. The assembler output
is an independent carrier reference and is never the linked carrier.

With the repository's pinned compiler and ordinary environment configured:

```sh
python3 -B -m hia.platform.generation_witness_constructor_v17.build \
  --backend selfhost --output /absolute/fresh/native-output
python3 -B -m hia.platform.generation_witness_constructor_v17.qualify \
  --original-root /absolute/genuine-original-node-checkout \
  --output /absolute/fresh/normal-evidence
```

The existing PQ environment and source guards apply unchanged. `TRNM_HIA_RUSTC`
and `TRNM_HIA_CARGO` select the genuine original Rust tools for the independent
reference graph. Unbound compiler, Cargo or dynamic-loader overrides are refused
by the existing native dependency builder.

The native producer and the original Node reference have separate source roots.
`--original-root` (or `HIA_GENERATION_WITNESS_CONSTRUCTOR_V17_ORIGINAL_ROOT`) selects
a genuine original checkout whose complete Rust tree is
`590c080d68b458b7cfc574ed368bb7bfc271a63c`. Public CI uses the genuine public commit
`8ea9306294c7afead9f3e34ea0ead65d10cb2ea6`. The original helper is imported in a
separate process from that actual checkout, with its original whole-tree guard
unchanged; every original Rust blob and file mode is also checked against Git.
The current producer's complete Rust inputs and native source lineage are bound
separately. Both source roots are checked again after native and original runs.
No original helper root is overridden or replaced with current source bytes.

The ordinary gate compiles a fresh original Node graph with that unchanged build
helper, links the separately bound current external observer against its actual libraries, and
provisions only common inputs. Both native scenarios finish before the original
acceptance comparison process. Each native scenario executes seven Current calls,
three matching advances and three actual owner/context closes against real
UnixStream and DurableWitness. It includes a real cold service reopen authorized
by a separate original authenticated pin.

The two native scenarios require 174 HIA stages, 40 native cryptographic effects,
114 physical-only calls and six owner/context closes. Including the independent
original scenario, the gate observes 33 actual service exchanges and three cold
reopens. Complete checkpoints, complete durable state, signatures, challenges,
transport bytes, clock observations, private audit states and output guards are
checked. Raw commands, transcripts, source intervals and failed attempts remain
in the external evidence directory.

`frozen-inputs.json` retains the exact qualified draft Core, carrier, image and
service-observer identities. Fresh repository images record whether they are
byte-identical to those draft images; no earlier result substitutes for a fresh
run. The original formal inputs are checked through the actual V16 public CI
lineage helper. Public CI additionally requires the exact
producer commit and a clean complete source interval.

## Retained boundaries

The service implementation, independent authority administration, external key
provisioning, monotonic clock, entropy source and transport remain explicit
providers. Public deterministic keys are fixtures. Ordinary execution does not
qualify all constructor or error domains, inherited/late-receipt composition,
constant-time behavior, node activation or whole-chain retirement. The foundation
therefore keeps `node_integration_complete` and `retirement_accepted` false.
