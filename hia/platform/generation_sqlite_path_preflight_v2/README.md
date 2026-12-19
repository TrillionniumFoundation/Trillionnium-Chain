# M12 generation store path preflight

The retained generation owner calls
[`check_native_store_paths`](../../../trillionnium/crates/trnm-service-settlement/src/native_budget.rs)
before opening SQLite. This component ports that bounded policy to a native
HIA continuation. It checks the raw owned path and then the `-journal`,
`-wal`, and `-shm` paths in order. Each inspection is a no-follow stat
request to the pinned TaskKernel provider (operation 15). A present
regular file or ENOENT passes; symlinks (even dangling), other node types,
and every other errno refuse immediately. Successful inspection opens no
file descriptor and does not alter any fixture.

The qualification carrier only transports each request to a real provider
against disposable private fixtures. Both native emitters are tested
against missing and regular files, mixed regular sidecars, links in all
four positions, directory, FIFO, and ENOTDIR. The source
reads raw pathname bytes and refuses embedded NUL before any callback.
The private path/profile cap is 4096 bytes.

This is a separately qualified pre-open policy, not production SQLite
integration or a stable descriptor identity. As in the retained check,
subsequent path substitution is outside its guarantee. It does not check
parents, perform SQLite open, or grant permission to use a path.
