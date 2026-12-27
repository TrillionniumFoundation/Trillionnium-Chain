# Decision lock and additional readback

The [design](DESIGN.md) produced the following selections before the current evaluation readback. Historical panel outcomes were already public and inspected in previous experiments.

| Trial | Three experts | Router | Recommendation from calibration |
|---|---|---:|---|
| Main | 0, 2, 4 | 8 | Yes |
| Cycle 1 | 0, 2, 4 | 8 | Yes |
| Cycle 2 | 0, 4, 7 | 0 | No |
| Cycle 3 | 0, 2, 4 | 0 | No |

The evaluation step must restore coverage_fit.py with SHA256 fc76c30e2bc3d7c0a31dc178b9ccb4c357c2cd0adad28769720a4fa9ff36a3ab and fit.json with SHA256 51c44b07d6abe77430ca52b0aa0f5e671e59aada47ed0c69061a7b7ea0fa51b6.

Report all four choices. Additional descriptive diagnostics show the largest anchor-error file count possible among the 21 pairs on each evaluation panel, the full eight-member pool count, fixed correctable files improved or missed by the router, and the number of newly regressed files. No panel-specific substitution is allowed. The previous main model is the sole earlier model with a guaranteed equal anchor. For all other trials only compare earlier realized accuracies and the common training budget.
