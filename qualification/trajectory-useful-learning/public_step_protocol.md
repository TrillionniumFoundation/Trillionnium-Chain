# Forward and restore evidence on an isolated native checkpoint

Build a research-only consumer of ordered, opaque model-step records. Use
the existing V2 checkpoint Rust authority, its short-process probe and a
separate journal pin on every reopen. The caller must bind one fixed
episode, scope and two distinct authorized model identities. The model may
move from parent to candidate once and back once. Pending or unconfirmed
work never advances the frontier. Never copy a model, user, input record or
private service receipt into the public repository.

Accept only the next generation and exact expected current model. The same
logical ID and frozen proposal must acknowledge its historical version after
reopening even after a subsequent restoration. A conflicting proposal must
be rejected. Old proposals under a new ID may not advance from restored
bytes. Keep all reward, remote independence, authority, consensus and live
activation flags false.

Use new temporary directories. Exercise the empty prefix, forward only and
the two-step prefix. Compare same and different-key process races using the
same predecessor. Include an exit before native compare, loss of the caller
reply after compare and a stale export. Verify complete history on reload.
Repeat with independent fixtures. A separate private adapter may consume
authorized local service evidence and retain all nonpublic input there.
Independent beneficiary utility, a remote fault domain and live deployment
remain outside this experiment.
