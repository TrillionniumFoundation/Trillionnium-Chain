# Private cold-adoption replay evidence check

The retained SQLite original orders decisions by revision. After decoding the
same held row and finding its candidate, it compares the row's persisted
evidence bytes against that candidate's typed observation set, before choosing
the historical action or reconstructing the receipt.

This bounded, read-only HIA kernel mirrors that original evidence predicate.
Its private RAE1 loan contains the literal magic, a little-endian u16 original
evidence byte count, a u8 retained count, a reserved zero byte, the unmodified
persisted evidence byte span, then the exact original candidate's sorted 64-byte
observation IDs. The retained side allows 0–16 IDs and must be sorted and
unique. The persisted span allows up to 1088 bytes to represent the original
16-word count rejection; accepted rows contain 1–16 complete 64-byte IDs.
The scan advances only through the two checked extents; each accepted member
consumes its retained slot, thereby refusing duplicates and descending order.

Status 0 is the predicate match only, 10 is the original evidence count error,
11 is its membership/order error, and 256 is unsupported private transport.
Neither output nor scratch are changed. The Rust fixture retains acquisition,
typed roster ownership, original error/result and all transaction and recovery
behavior. It observes the existing predicate invocation on the real frozen
SQLite replay of four actions and the lost-acknowledgement recovery. Both HIA
backends compare those exact observed loans and ordinary original helper
boundaries, not live data or a new database owner.

This does not train or independently evaluate a model, reinterpret local
Retain as NoUpdate, adopt anything, authorize execution, or change the service
budget or production selection. It does not close the model-loop gate.
