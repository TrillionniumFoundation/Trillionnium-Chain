# When an exact readout check can be reused

[Implementation](checked_rows.py) · [Exhaustive and invalidation tests](test_checked_rows.py) · [Independent word check](minimum_readout.md)

The premise is a small **fixed ordered** feature matrix, up to eight rows, label magnitudes exactly four, and a linear minimum-norm readout. The holder of an authorized local copy may pay a preparation cost once.

Each possible column of the label matrix is uniquely represented by a bit mask. Bit i indicates the positive sign at row i. Let the feature matrix in integer units be A. A supplier gives the receiver a square coefficient witness Q, positive denominator d, and proposed rounded readout for every mask. For each label column y construct the row witness \(y^T Q\). The [minimum-norm test](minimum_readout.py) checks interpolation and all nearest-even bits. It suffices that these checks succeed. The receiver does not have to assume Q was made by any particular solver. All masks must pass, including those absent in current labels.

The squared Frobenius norm and the interpolation constraints split by output. Concatenating the verified rows selected by the current label columns therefore gives exactly the required rounding of the unique minimum-norm solution. The receiver validates shapes, exact element types, feature values and scale before comparing bytes, and scans all authorized current labels. Feature withdrawal invalidates the prepared object. This code rejects a different address set when represented by changed ordered features. Inputs that are numerically identical are indistinguishable to it. Provenance, rights, cancellation, controller state and trusted storage belong to the caller.

With r addresses, p features and k outputs, each prepared copy contains \(4p2^r\) bytes of table body plus the features and runtime overhead. Verification of a new proposed matrix reads \(rp+rk\) input elements and \(4pk\) bytes, excluding upstream preparation. It cannot imply a gain in inference, learning or consumer utility. The exponential table is inappropriate at large r. Keep the table and witness within an authorized scope. No real service, network or settlement path uses this module.

From the project root run

~~~sh
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
python -B -m unittest test_minimum_readout test_checked_rows
~~~

The seven checks passed locally and in five isolated project-boundary reproductions. Tests include the full eight-bit code space, a changed feature, reversed row order, fewer addresses, nonintegral values, invalid transfer length and a last-byte preparation error.
