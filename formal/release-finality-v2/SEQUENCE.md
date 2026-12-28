# Reading an ordered reference release interval

From this directory run `python3 -BO -m unittest -v test_sequence` on POSIX with
the same dependencies as the existing reference. This is offline reference code.
No service, release policy, signing domain, storage schema or application changes.

## Contract

Supply canonical bytes for the externally trusted initial context and committee,
the expected last height (inclusive), and an iterator of pairs. Each pair contains
a bounded canonical entry and the exact bytes of the artifact named by the decision.
The entry has two fields, `bundle` (existing decision format) and `change` (null at
an ordinary height, or a committee and its acknowledgments at a handoff). This
wrapper is local to the reader. Only the existing protocol messages are signed.
The caller determines the expected interval independently of the input stream.
No prefix state is published by this function. On success its two successor pins
are suitable for the next interval under the same assumptions.

The separate certificate verifier checks each decision. Handoffs use the reference
protocol verifier. Rechecking an already ordered interval does not perform the
application predicate, acquire data, prove computation, grant authority, or install
a model. An artifact can be just a descriptor. Its presence here says nothing about
the bytes it refers to. Trust and persistence of checkpoint pins remain external.

## Conditional prefix property

Assume a common trusted initial pin, unique binding of the identifiers, valid
authentication, persistent voter histories, and single-decision safety at each
fixed context for the lifetime of its committee. Consider two successful reads
from the same pin. For each height in their common interval the statements agree.

By induction, identical starting contexts and committees imply the same decision
statement by the single-context premise. Its identity and model digest fix both
parent fields. If there is no change, the height increments under the same
committee. Otherwise the decided manifest identity fixes the successor committee.
The verified acknowledgment set binds that committee to the predecessor and
old context. All acceptable subsets therefore give the same successor pin.
The next contexts agree, completing the induction. Individual certificate bytes,
views and signer subsets need not coincide. A rollback can name earlier artifact
bytes at a new height. There is no cross-committee intersection assumption.

For each new committee of size n with at most f faulty participants, any q
distinct acknowledgments include at least q-f correct signers at signing time.
This does not imply that all replicas loaded an artifact, that it remains
available, or that a successor will make progress. The fixture uses entirely
public test identities and a single process with separate SQLite stores.
Reopening stores tests orderly persistence, not concurrent operators or power loss.
