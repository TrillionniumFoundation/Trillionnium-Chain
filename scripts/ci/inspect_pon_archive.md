# Inspect the original pon-v1 records and their published projections

Run this historical comparison from any directory with Python 3.9+ and Git.

```sh
python3 -ISB inspect_pon_archive.py /path/to/local/repository > comparison.json
python3 -ISB verify_pon_archive_report.py comparison.json --repo /path/to/local/repository
```

The commands read Git objects and do not check out files, enable lazy fetch, repair manifests or run historical programs. Supply a local repository containing the objects first. A shallow or incomplete clone may lack them. Output is limited to digests, public manifest paths and counts. The first command exits successfully when it completes the metadata comparison. The second confirms that the result agrees with this fixed observation. Neither command grants qualification or replaces the existing evidence gate.

The selected release tree is 660e56ddb933c9a30740599d86ea932d07dc6f5e. The checker reads the archive reference 5d59b9540268914794a62e8fa237caf999499314 used in scripts/ci/check_pon_evidence.py. It verifies all 43 archive file digests and all 704 historical source bindings. At the release tree, 581 of these source blobs are unchanged, while 123 differ. This comparison does not transfer historical execution to new source.

With the same manifest, 37 current evidence files retain their original digest. Six differ. The public projection index in docs/security/public-evidence-redaction-20261224-r004.json links the six paths to batch 026. Its source and derivative digests agree with the observed blobs. The metadata refers to source 821b87f24c26478a6a29614a90dbbebe47647d22, independently of the older archived tree. A count of changed lines is supplementary to the two byte comparisons. No inferred redaction rule or normalized digest replaces those checks.

The existing direct-byte check still fails at campaign-logs/native-probes.log. The report retains original_head_file_check_satisfied=false. Do not rewrite originals, copy private log paths back to a public checkout, update the old digest list, or promote a derivative to original evidence. A separate review is needed to decide whether the project should support distinct archival and publication contracts.
