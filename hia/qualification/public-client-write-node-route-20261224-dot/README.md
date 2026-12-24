# Actual ordinary Node public raw client-write routes

The isolated public-client-write delta following R2 was built and run as
actual ordinary Node library test executables, not only standalone native
objects. Under the exact normal loader, both default Rust and separately
selected TCP-native profiles passed V2 and V3 route tests (2/2 each).
Each test sends raw bytes exceeding the ordinary 2 MiB frame bound, with
the original public deadline/error behavior and no new prefix. Actual ELF
and raw log identities are retained in the observation. The remaining
1,579 unit tests were filtered; M15 native profile was not selected.
The earlier full test-crate compile refusal (missing exact tracked Q4
fixture) remains a refusal separate from this narrow runtime result.
No whole Node, whole-chain native, retirement or production activation
claim is asserted. Private raw paths/logs omitted.
