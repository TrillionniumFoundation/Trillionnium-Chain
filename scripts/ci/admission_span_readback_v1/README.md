# Original admission-span offline readback V1

This isolated diagnostic preserves the original reader and synthetic controls
from `c31597ff587c356568753db3e0e98a25f8e368cd`,
`evidence/pon-admission-commit-attribution-20261130/`. Their original Git
blobs are `32336efe7be2a453eabb165af3d3d2d72dce3231` (reader)
and `06e6f2fcd881e56dd341cab048ce9e3e12d03f82` (tests). No historical report,
native executable, source archive or private material is included.

Run only against an independently obtained, reviewed observation whose
complete input digest is known:

```bash
python3 -B scripts/ci/admission_span_readback_v1/audit_admission_spans.py \
  INPUT --expected-input-sha256 EXPECTED_DIGEST --source-identity REVIEWED_LABEL
python3 -B scripts/ci/admission_span_readback_v1/test_audit_admission_spans.py -v
```

The input digest is checked; the source identity label is caller-supplied and
is **not authenticated execution**. The four originally recorded admission
substeps are diagnostic wall and thread-CPU intervals. Missing data, failure,
unwind, overlap and unqualified clock relationships must not be hidden,
reconstructed, promoted to zero or granted service/consensus authority. This
reader executes no native work and grants no transaction success, durability,
cost, confirmation, payment or production qualification.

The current Rust attribution owner retains the same serialized observation
schemas and the previous exact source blobs for the attribution and admission
owners at reviewed candidate `de06a86c832d77d5f5dafac4e0f4157b6630d286`.
All 12 original synthetic controls were independently run against these two
unchanged Python source files. This is a source and synthetic-reader
observation only, not a replay of historical raw captures or proof of current
native execution. The reader is not registered as an active authority or
required live gate.
