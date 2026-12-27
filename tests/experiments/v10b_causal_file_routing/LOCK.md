# Calibration-only action lock

The earlier v10b_route_capacity fit is unchanged. Negative one means run the ordinary current router. The other numbers are expert slot indices. The three entries are the actions for pooled prefix winners 0, 1 and 2. Exact ties always use the ordinary router. All rules stay in the trial.

| Fit | Actions | Calibration before | Calibration after |
|---|---|---:|---:|
| Outer 0 | 1, −1, −1 | 88.614% | 89.551% |
| Outer 1 | −1, −1, 2 | 84.490% | 85.001% |
| Outer 2 | −1, 2, −1 | 88.797% | 89.164% |
| Outer 3 | −1, 1, 2 | 91.612% | 93.030% |
| Outer 4 | 1, −1, 2 | 85.930% | 87.948% |
| Main | 1, 2, −1 | 84.453% | 85.605% |

These decisions are locked before the current trial's evaluation readback. Prior exposure is documented in DESIGN.md.

* The fit_stream.py SHA256 is a10200a5ff453147bc4883f2898f71147abad8e2597a9cc7f2b5d50aa2e33aec.
* The stream.py SHA256 is eb4786594b87b4f7c084bd7901a239adccef619140a2ae2698780d536d2e745b.
* The decisions.json SHA256 is 8301a46013728707de36b1fd9b4eaca1be744228878a8e4c6c1ec71eab519e76.
