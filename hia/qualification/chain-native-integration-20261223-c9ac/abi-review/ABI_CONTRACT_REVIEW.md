# Selfhost ABI review correction — 2026-12-23

The prior production packed-status truncation claim is withdrawn. Do not integrate the29-export u64/high32 patch. Existing29 decision and two lib.rs u32 declarations match their actual Selfhost contract.

Primary source: hia/tools/toolchain.py build_native documents the legacy f0(readbuf,mutbuf,mutbuf)->u32 contract and rejects any other result type before invoking the pinned native compiler. Only its direct branch calls build_program_machine(foreign_buffer_exports=...). The pinned toolchain hepta/hia_native_byte_abi.py explicitly implements direct wrappers with status<<32 rejection paths.

The inventory covers29 old decisions, task-state, payload-digest and the first-batch format object. All32 f0 source results are u32. All32 actual exported wrappers have offset0,size78 and identical SHA256 a88230429addb82750741c6d89181ef7469052a0cb6c82064101912f7055ca65. Each calls its internal Core function then loads the Core result slot into RAX and returns. No separate high-word ABI status is defined. A legitimate full Core u64 is excluded by the mandatory production source admission.

The previous155/930 injected high-word observations establish only behavior under a mock stipulated protocol; they are not production Selfhost defect evidence. Generic NativeModule decoding was insufficient producer evidence. Its earlier use to infer this contract was my error.

Keep the previous patch and observations frozen, unsubmitted. Correct the new format boundary/mock to the actual u32 contract; retain illegal low values and guard mutations. Root, migration_audit and node_migration were notified. No shared production source was changed during this review.

Evidence: all-32-producer-abi-inventory.json contains per-source/object/symbol/wrapper identities. object-evidence.json and task_state-entry.asm/payload_digest-entry.asm record the optional objects. Inverse objcopy renaming did not reproduce pristine whole-object hashes; that failed observation is retained and is not used as reproduction proof.
