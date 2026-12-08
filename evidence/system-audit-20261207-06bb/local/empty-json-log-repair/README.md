# Retained empty diagnostic stdout

The inherited attempt02 metadata diagnostic failed with exit 1 because its installed libtorrent binding lacked `pad_file_at`. Its stdout contains exactly zero bytes. The archive is now named `attempt02-metadata-diagnostic.stdout` instead of `.stdout.json`, so a repository-wide JSON parser does not treat the empty raw stream as a JSON document.

The original failed receipt, stderr, collector and their Git identities are unchanged. The collector still records the filename used during that historical execution. The [rename receipt](rename-receipt.json) binds both archive paths to the same empty Git blob and SHA-256. No output was replaced by `{}`, no failed result was removed, and no new interoperability or availability qualification follows from this filename repair.
