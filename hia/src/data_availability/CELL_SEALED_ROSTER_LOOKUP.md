# Exact sealed member roster lookup

This private native test component selects an ordinal within a single
already-admitted sealed-loader bundle. It opens no paths, holds no file
descriptor, and does not select between model and environment or confer
any authority. The frozen Rust owner still checks complete-version scope
and all other authorization, owns the sealed members, and constructs the
borrowed `CellSealedLoaderFileV1` at the selected ordinal. Its real original
positional consumer and authenticated fixture are unchanged.

The frame starts with u16 little-endian row count, u8 requested original
role, u8 request byte count and a 255-byte request slot. Every row contains
a u8 path length, u8 role, and 255-byte path slot. The private fixture
supports 1..=256 rows, 1..=255 declared path bytes, 0..=255 request bytes
and roles 1 through 6; the inactive padding has no semantics. Native
validation checks exact physical extent and strict raw-byte increasing
row names before returning a result. There is no path normalization.
The maximum input extent is 66,051 bytes. Both writable loans are
untouched. Return values 0..255 select a zero-based original ordinal;
256 is undeclared name, 257 is declared-name role mismatch and 258 is
unsupported private framing. No original verdict is available outside
the private frame.

The real locked CHB1/CPV4 model and environment memfd fixture runs without
delegation, then with both stock images in a reversible test-only overlay.
At each observed lookup the old Rust result independently agrees with
the exact native ordinal or named refusal. On success the original
constructor uses that native ordinal, and the original fixture reads
those same held bytes. Byte-prefix ordering, last ordinal and framing
controls do not emulate the original authenticated fixture. No SCM_RIGHTS
or process launch is migrated; it is not a production dispatch route.
