# Fitting record

The scoring calculation must first regenerate every recorded calibration hit. The stronger rule enables accumulation only in the following cells. The weaker rule retains every cell with strictly positive calibration gain. The comparison based only on agreement always enables cells 1, 3 and 5. The decision reads no variable from a scored label.

| Trial | Robust cells | Positive-total cells |
|---|---|---|
| Outer 0 | None | 3, 5 |
| Outer 1 | None | 0, 2, 5 |
| Outer 2 | 1, 2, 5 | 1, 2, 3, 5 |
| Outer 3 | 1 | 0, 1, 3, 5 |
| Outer 4 | 3 | 3, 4, 5 |
| Main and transfer | 5 | 1, 2, 4, 5 |

Cell 5 means both first predictions are class M10. The main calibration has 19 files in that cell. The other five cells have zero, two, two, one and two files respectively. The historical transfer regression and source mix were exposed before this trial.

* The fit_guard.py SHA256 is c11dc619e8397142c8dff4200d4b5ba05c2970bbd5c3a31256460c5a2f9ff2a0.
* The calibration.json SHA256 is 06be84be712bbf1fd17236e582b87f0a1e41ede84feb5fb49663d26faf66f237.
