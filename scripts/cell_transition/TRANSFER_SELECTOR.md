# Choosing between whole pieces and transport leaves

Use this offline calculator for small, already verified layouts. It reads one
numeric JSON object from standard input and writes a transfer plan. It has no
network, cache, loader or activation side effects.

Run from this directory with Python 3.10 or newer.

```sh
python3 -B transfer_selector.py --p 1/2 <<'JSON'
{
  "width": 32768,
  "sizes": [32769, 32769, 32769, 32769],
  "ranges": [[2,32764,32769],[1,32766,32769],[2,16382,16386],[0,32768,32769]],
  "complete": [[0,0],[0,1],[1,0],[1,1],[2,1],[3,0],[3,1]]
}
JSON
python3 -B test_transfer_selector.py
```

The sole missing piece covers two leaves. One whole reply costs 32,768 bytes.
Two leaves plus their proofs and a fresh mapping bundle cost 33,706 bytes.
The chosen plan saves 938 bytes. With one verified leaf already present, add
`"maps_cached": true` and `"held": [[2,0,0]]` to the object. The other leaf
and proof then cost 16,557 bytes.

## Inputs

- `width` is the common power-of-two storage piece length in bytes, from 16 KiB
  through 4 MiB. `sizes` lists positive file lengths, including all files
  needed if the release is later consumed in full.
- `ranges` holds zero-based triples [file, start, stop]. The end is exclusive.
  Repeated or overlapping requests share leaves.
- Optional `complete` holds verified [file, piece] pairs. Optional `held` lists
  verified [file, piece, leaf within piece] triples for incomplete pieces.
  Held leaves require the current mapping and `maps_cached` set to true.
  Identity matching across releases is the caller's responsibility.
- Each storage piece is independently retrievable. The alternate path uses
  16 KiB leaves, one CBL2 proof per leaf, and one shared CBM2 mapping bundle.
  Each proof costs 109 + 32 times the file tree depth, in bytes. A fresh
  bundle costs 84 bytes per file including a 32-byte pin, plus 32 bytes per
  piece. Each whole piece, proven leaf, or bundle costs one request.

## Decisions

The `selected` fields `now` and `add` each give [bytes, requests]. The latter
is incremental if a full fetch follows. Every action corresponds to one
[file, piece] in `order`. `block` gets the entire piece. `leaves-all` fills
a piece with its missing leaves. `leaves-rest` and `leaves-block` first
acquire only requested leaves, then fetch remaining leaves or refetch the
whole piece. `later-*` defers the transfer. `complete-early` finishes a piece
before held leaves expire. `hit` uses a complete piece. `assemble` still
requires local assembly and verification.

With `--fee F` and `--p P`, minimize initial bytes plus F per request plus
P times the additional cost. F defaults to zero. P is the probability of
full consumption, supplied as a fraction or decimal. Without P, minimize
the worst excess cost over the best plan at each probability. The default
interval is [0, 1]. Use `--interval 1/3 2/3` to narrow it. Each fixed plan
is affine in P, so maximum regret occurs at an endpoint. `bands` gives the
optimal intervals if P is known. Plans may tie at a boundary.

Use `--discard` if incomplete leaf buffers expire between phases. The
calculator assumes fixed prices and no request coalescing. Common version
metadata, retries, time, disk space and compute are excluded. Exact search
can retain many candidate schedules. Use measured request costs before
choosing an operational policy. Partial data remains staging material.
A caller must still verify complete pieces and the full release under its
existing authority before use.
