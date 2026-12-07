# M12 native journal append value candidate

This HIA component takes a 32-byte journal identity, 32-byte prior
root, prior sequence LE u64, maximum record count LE u32, and then
the exact encoded event payload. It reproduces the append branch's
bounded arithmetic: reject a payload larger than 16,384 bytes, reject
sequence overflow, enforce the original maximum-record-count times
12 limit, and compute the original chained event root.

The 80-byte success output is old sequence and root, then new sequence
and root (both sequence values LE u64). The former are exactly the
fields used as the comparison expectation in the Rust metadata UPDATE.
No output is written on refusal. Output capacity is 80 and scratch
capacity 1,328 disjoint bytes. Status 1 means sequence overflow, 2
journal limit, 101 framing/size, 102 capacity and 103 internal.

Original Rust commits three events in each of two disposable journals,
then cold-reopens them. Tests compare the actual persisted roots and
sequence pairs against both native outputs. Synthetic arithmetic and
framing controls do not represent original database executions. Zero
payload and out-of-open-range configuration are synthetic value
observations only. The native code does not encode or validate an
event, acquire a transaction, check recovery trust, run the CAS,
publish a row, or confer authority.

Initial local assembly refused duplicate SSA names before native execution.
Those names were corrected; the rejected attempt confers no qualification.
