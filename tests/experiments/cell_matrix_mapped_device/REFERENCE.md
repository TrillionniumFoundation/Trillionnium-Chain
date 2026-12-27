# CPU reference for mapped transfers

The frozen receipt agrees with all **864 integer counters** generated
independently for two precisions, four archive layouts, six version
pairs, three transfer policies and six counters per policy. A second
CPU run wrote temporary MGS2 files, read the selected extents using
the earlier public reader and reconstructed all 144 complete targets.
These checks concern file and transfer accounting. They cannot repeat
CUDA execution or establish a performance result on another device.

## Offline checks

The first command uses only this directory and the Python standard
library. An explicit second path accepts a different raw capture with
the same schema and workload. The archived path additionally requires
the original file digest, platform labels and exact source. Neither
command imports the device program or PyTorch.

```sh
python3 -B validate.py
python3 -B validate.py /path/to/new-receipt.json
```

For regeneration keep the published
[weight profiles](../cell_matrix_weight_profiles/) directory alongside
this one. The first command recomputes the CPU reference directly.
The second adds real temporary files and a separate reconstruction
using the previous writer and reader. Use Linux with Python 3.10+
and the standard library including lzma. The optional temporary root
must have room for one layout.

```sh
nice -n 15 python3 -B validate.py --reference-only
nice -n 15 python3 -B reference.py --files --temp /dev/shm | cmp - reference.json
```

The original receipt names a Tesla T4 and torch 2.14.1+cu130. It
omitted its Python and compressor versions. The independent reference
used Python 3.12.16 with zlib 1.4. A changed compressor can affect
exact byte lengths. The validator compares every integer strictly.

## Derivation

Each version contains three matrices with separate 88 B headers,
a 44 B rules file and a 30 B runtime. For page size u and scalar
width w, the matrix page count is
`P = 3 × ceil((88 + 131072 × w) / u)`.
Pages start afresh at each file. Only matrix pages contribute to P.
A page is stored at the first occurrence of its exact unpadded
contents. Bundle encodes all new pages of one release together.
Page encodes each separately. Each XZ stream at preset 1 yields two
equal data lanes and a parity lane. The reader takes one data lane
and parity.

The CPU oracle groups consecutive references with a common encoded
extent and constant decoded offset minus logical file-stream offset.
This generates MGS2 runs of a two-byte count and 29 B of fields,
preceded by one 12 B map header. It recompresses each map with zlib
level 9 and compares lengths against the published CPU records. The
oracle determines changed references by raw page equality. Each
request starts with a fresh target directory and empty decoded
extent cache. The source pages and source map are already available
to the two selective policies. Prior transitions do not warm the
next request.

Each reference row contains source generation, target generation,
page size, mode and three counter vectors. The device receipt appends
three vectors of seven clock samples. Counter positions, in order,
are as follows.

1. Compressed target map bytes.
2. Bytes read from two lanes, summed once per distinct required extent.
3. Two range calls per required extent.
4. Expanded bytes of those entire extents.
5. Selected matrix pages, including any header and tail pages.
6. Nominal host-to-device input bytes.

The full policy selects every page, including both metadata files for
retrieval, and sends P × u matrix bytes. Host assembly retrieves
only changed pages but sends P × u bytes after reassembly. Indexed
assembly retrieves the same changed pages and sends J × (u + 8)
bytes for J changed matrix pages and 64-bit positions. Metadata
remains on the host. The last field excludes device-local copies,
allocations, an already resident parent, result checking and transport
overheads. The device script checks the materialized bytes, original
parent and selected outputs before and after its timed sequence.

For example the F32 move 3 to 4 uses 16 changed matrix pages at
16 KiB. Both selective methods need four range calls and 1,571,400 B
of lane input with bundles. With per-page streams they need 34 calls
and 245,864 B. In either layout their respective device inputs are
1,622,016 and 262,272 B. The latter equals 16 × (16,384 + 8).
Only map and lane bytes can be added to obtain file input. Decoded
bytes and device input describe subsequent stages.

The validator checks generation and layout order, all three counter
vectors on every row, and the shape of 1,008 positive timing values.
Their sum must be below the full elapsed interval. The receipt stores
one set of counters per policy. The device program compares each
timed call with those counters internally. No per-call tensor bytes
or probe outputs were exported.
