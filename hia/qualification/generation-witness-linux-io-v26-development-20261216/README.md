# V26 native Linux physical I/O development evidence

This directory retains the actual successful ai395 execution of the V26 Linux syscall provider. The fresh formal job was 1a27dafde11-10ced-20088; it rebuilt both selfhost and direct HIA backends and completed six ordinary Unix socket cases per backend, for 12 actual exchanges.

Both retained native images are 13,440 bytes with SHA-256 a1c0a9d8d561afd9f7de40444a422a7232ec61fbc4d7922448c5b0e8b1f15b10. The HIA emitter generated the linked ISA object; the separately assembled reference was compared byte for byte and was not linked. Independent readback checked every linked text byte, relocation, five exports, zero undefined symbols and zero runtime library dependencies.

actual-unit-evidence.tar.xz contains both native images and emitter images, emitted and reference objects, all original build command records and raw streams, all 12 worker inputs and raw outputs, the original qualification and independent readback reports, the actual process supervisor receipts, and the exact source capture. retained-file-identities.json binds every regular archive member by byte count and SHA-256.

The actual producer base is 9b17377f28ed62c2ba2c285c28bbd5c755d152fb plus a 22-file source overlay. The qualification bound 23 source inputs before and after execution. The archive captures their union with the overlay, comprising 29 files; six supplemental V24/V25 HIA files were not V26 build inputs. The original compressed overlay and its manifest are retained. source-before.json is the initial map retained by the qualifier; source-after.json is an independent sealing rehash that matches it. The qualifier also checked equality after all native workers.

The source checkout used ordinary sparse checkout because its inherited Git object store lacked 32,705 historical paths under evidence/, qualification/, and hia/qualification/. The missing-path inventory is retained. No required source path was missing, no Git integrity check was disabled, and no object was fabricated. This delivery does not claim a complete historical repository object store.

A preceding run in the ChatGPT execution environment failed with EPERM during Python Unix socket construction, before native transport. Its raw logs remain on that currently offline environment and are not part of this archive. prior-local-failure.json records the observation and pending raw-log recovery without reconstructing or overriding those logs.

The result qualifies physical ordinary Unix stream I/O, constructor fd ownership, monotonic epoch, kernel entropy, bounded staged transfer, typed physical terminal outcomes, close, and release. It does not qualify owned authentication integration, all original error or signal domains, the full service deadline, Rust retirement, full-chain native execution, or production activation. All corresponding capability fields remain false.

The archive was re-read and every member matched its retained identity. An additional independent readback checked the retained evidence without rerunning native tests. No commit or publication is asserted by this directory; the parent integrates these exact source and evidence files.
