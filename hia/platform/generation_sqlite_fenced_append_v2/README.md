# Joined filesystem preflight and checked SQLite CAS (M12)

The verified native append gate still checks Borsh structure, configuration
capacity, sequence, and the original event hash before the physical flow.
One native continuation retains the proof-bound append bytes and pathname,
requests ordered no-follow stats on main, journal, WAL, and SHM paths, and
moves the same pathname into write-mode SQLite open only after all four
inspections pass. A physical nonregular entry or unexpected filesystem
error refuses before open. The existing checked CAS then retains its
original metadata admission, write ordering, commit, and closure.

The disposable qualification uses the pinned native provider and both
HIA emitters. It checks retained original Rust cold readback after a real
successful append, cuts after INSERT, CAS, and COMMIT, and verifies real
forbidden links at each pathname position for a Borsh- and hash-valid
proposal. It does not infer rollback from cutting after COMMIT.

This does not prevent lstat/open races, establish descriptor identity, or
supply a production activation, authoritative owner, full state replay,
or recovery authorization.
