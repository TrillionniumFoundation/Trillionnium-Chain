# Retained v9 normal component evidence

normal01/ contains unchanged raw outputs from the one real fresh-provider,
four-profile normal gate. The original normal.json reports
NORMAL_PHYSICAL_READBACK_PASS, 18 histories, nine original public fields and
76 actual native invocations. Its 38 observed traces include the final actual
CLOSE and agree between backends; unknown IDs first read the same full history.

The original public Rust writer/readback reference and original provider were
freshly built. Shared libraries and large build artifacts remain at their
original owned absolute paths and are identified in capture-manifest.json;
this copied evidence directory is not a reusable provider build. The original
four build receipts and native-emitted carrier objects are retained unchanged.

source-capsule.json.zlib contains the exact 76 bound source inputs from the
successful source interval, with byte lengths and SHA256. It is a compressed
JSON byte capsule, not an additional registered HIA source tree.

authoring/ preserves the first authoring failure (the original helper has a
void return, so the typed authoring call needed an explicit real-write wrapper)
and subsequent successful authoring/setup outputs. That earlier failure was
not native business execution. The one native normal gate succeeded.

operator/ records actual tool responses and a separately labelled independent
read-only source-review summary. The latter is not runtime or fault evidence.
No original checker, frozen source, runtime budget or failure qualification was
changed. This is historical private-ABI component evidence, without production
activation, live currentness, recovery authorization or Rust retirement.
