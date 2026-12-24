# Worker journal raw append line-break selection

Only the exact retained first raw CR or LF scan is exported, with input length if absent. Status one means a raw CR/LF exists, zero means absent. The helper returns immediately at the first such byte; it never parses JSON or accesses the filesystem. Rust retains complete JSON validation/error text, record/byte limits, ownership, locking and publication. Escaped backslash-n/backslash-r and Unicode line separators are not raw CR/LF. Default and feature-only remain Rust. No cross-target, whole-worker, authority or retirement claim.
