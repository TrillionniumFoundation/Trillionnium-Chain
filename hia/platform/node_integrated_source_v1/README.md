# Integrated Node source publication

This producer rebuilds the six Node archive groups from the integrated checkout:
initialization (29 objects), directory sync, database metadata, owner metadata,
path primitives, and existing owner locking. It preserves the union of the
4,363 source paths bound by `1851ea037388` and the 2,725 paths bound by
`9e081861ec1b`, totaling 4,615 distinct parent inputs, and adds the integration
producer and its new Worker leaf interface dependencies.

The original versioned installers and their parent admission rules remain
unchanged. Every archive is freshly emitted by its existing production builder
using the exact pinned self-hosted compiler. Existing strict validators check
object bytes, complete executable text, symbols, relocations, and compiler
receipts before the generated Cargo bindings are replaced.

The source map is captured before compilation and checked again after all six
builds. Generated Node metadata is excluded from its own input map. Worker
publication must finish first; its generated bindings are part of the Node map.
The eleven active Worker manifests are also checked against their actual source
files, and their transitive dependencies are included in the Node capture.
Unexpected absolute manifest values are refused. Only actual compiler output
locators are projected to relative paths, after matching the emitted object to
its receipt. The path-primitives producer's four standard `/usr/bin` tool paths
are retained after checking their actual executable identities. All other
receipt fields remain unchanged.

Run from the repository root, with a new output directory outside the checkout:

```sh
python3 -B -m hia.platform.node_integrated_source_v1.publish \
  --compiler /absolute/path/to/native-compiler \
  --output /absolute/path/to/new-publication \
  --install
```

The external output retains raw compiler receipts and a concise `result.json`.
The installed metadata records emission and source identity. Native execution,
Cargo feature matrices, source-mutation refusal, and release acceptance remain
separate verification steps. Publication does not set activation or retirement
flags.
