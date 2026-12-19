# Incomplete v4 output retention

The original producer left `host-source-after.json` empty. The failed command
and its unknown finalization remain recorded in the unchanged
[historical reconciliation](../general-worker-v4-reconciliation/report.json).
No terminal source receipt is inferred from the empty output.

The same zero-byte Git blob is now retained as
[host-source-after.json.raw](host-source-after.json.raw). The
[path mapping](retained-output-path-map.json) records the original name, current
name, exact byte count and digest. This classifies the unfinished output as raw
evidence, so the repository's unchanged JSON-document validation remains strict.

The historical reconciliation and complete v4/v5 archive retain their original
bytes and logical member names. Their old path references describe the original
run; this mapping supplies the current standalone export path. The earlier
command remains failed and its original finalization remains unknown.
