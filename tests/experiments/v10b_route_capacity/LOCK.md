# Frozen choices before scoring

The five fit-only trials and the restored historical fit produced the following menu indices. Index zero is always the original construction. Keep all six and do not fit a replacement using the scored outcomes.

| Trial | Fitting rows | Calibration rows | Locked reference | Narrow | Expanded |
|---|---:|---:|---|---:|---:|
| Outer 0 | 644 | 145 | pooled | 0 | 1739 |
| Outer 1 | 565 | 295 | pooled | 4 | 1779 |
| Outer 2 | 482 | 228 | best_single | 76 | 251 |
| Outer 3 | 656 | 121 | best_single | 73 | 73 |
| Outer 4 | 668 | 216 | pooled | 0 | 1702 |
| Main | 1005 | 321 | best_single | 63 | 2266 |

The SHA256 of fit_menu.py is 4716c977fec473843738b4e0b5d207e4b768d2c1165339036982c62669f62070. The SHA256 of selection.json is f4bcd2e923cb997a7b2f8929503231ac262c53ba67d395a1c2812b814023de4d. All six constructions select experts 0, 2 and 4 using the earlier design. They have distinct fitted matrices. The masked input does not include file or label at inference time.
