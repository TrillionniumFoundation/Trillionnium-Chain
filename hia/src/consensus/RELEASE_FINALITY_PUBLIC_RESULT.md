# Atomic public release-finality facts

One native call reconstructs the context and statement bindings and requires
both derived IDs to equal those in the prepared paired frame. It then runs
both linked certificate phases and publishes only after both pass. The
same roster is used by both phases. This prevents metadata appended to the
prepared frame from being published if it does not match the verified
context and statement identities.

Input is RLFP0001, the 145-byte context projection, the 201-byte statement
projection, and an exact RLF2P001 frame. The upstream caller still owns
admission provenance for that roster and the raw context pin. Scratch
requires 140800 bytes; its suffix is unchanged. The output needs 402 bytes:
statement ID (32), commit view and the two signer counts (24 bytes in
total), then the two projected subject values (346). Input and output
suffix are unchanged. Failure produces no output: controller status 1
malformed framing, 2 capacity, 4 allocation, 6 recomputed pin mismatch;
other failures propagate from the existing native gates. The unused
next-committee payload must be zero when the optional field is absent.

The encoded facts are compared with a disposable executable linked to the
actual locked default-feature Node library. The encoder is local, not a
new network or published CLI format, and no release activation, independent
trust, model quality, or retention-acceptance bit is returned.
