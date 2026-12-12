# Fixed original SQLite fresh-directory scan fixture

The two stock HIA emitters reproduce the same private Linux x86-64 image.
The external assembly is an independent byte check, never the executable
used in the fixture. The actual small disposable smoke admits only the
ordinary private 0700 directory containing the parent's held owner.lock.
The variant with a benign notes.txt is refused. No file is opened or written
by the image, and it reports only an exit status after closing its FD0 copy.

The private scan admits at most four getdents64 calls (including EOF/EINTR),
4,096 bytes each, and exactly the literal two dot directory entries and
owner.lock. Status 0 is the supported positive, 71 the ordinary unexpected
entry, and 70 a refused/unsupported OS or fixture state. The original writer
lock is never passed to the image; only a separately opened O_RDONLY
directory descriptor is inherited by the owned child.

The opt-in original Node runner source instruments the exact original fresh
directory loop, retaining it for disarmed or owner-marker modes. Its private
caller keeps one absolute test budget, binds the newly held directory to the
original directory identity, and does not relocate any write, lock or SQLite
operation. The original frozen integration needs its separate actual run.

`python3 -B -m hia.tests.sqlite_node_init_fresh_scan_probe` runs the small
physical fixture. Add `--original-node` only for a supported pinned locked
Rust workspace and the genuine original comparison. This is no general
read-directory API, production authority, or whole system-I/O qualification.
