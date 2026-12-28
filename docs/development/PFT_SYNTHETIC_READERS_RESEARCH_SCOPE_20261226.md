# Synthetic PFT numerical and identity readers (research only)

These independently bounded Python readers and their original public synthetic
fixtures are retained from Chain checkpoint
`00c9afee30543d2ad3f995b1948c25d2f10292a4`. They are opt-in engineering
controls for candidate identity, bounded file input, conditional normal
equations, and reference multiplication of already-supplied features.

Run from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=scripts python3 -B -m unittest -v \
  test_pft_candidate_readback test_pft_file_inputs \
  test_pft_normal_equation_readback test_pft_reference_consumption
```

The exact 50 original controls ran successfully on the public synthetic
fixtures, including independent byte pins, real FIFO and in-place rewrite
refusals, residual and underflow checks, and output collision refusal.
The execution log SHA256 was
`6cb22508bec24714466db165044373b353ad14a16b02fb41d2a85569af3e4cc3`.

The retained fixture JSONs are the explicitly synthetic candidate/statistic/
feature examples and their local expectation and protocol descriptors only.
The old historical private-bundle drivers and their original private
materials, logs, and observations are not imported. No native PFT execution,
training, feature provenance, positive semidefiniteness, global optimality,
independent evaluation, model improvement, adoption, FinalUse, payment,
consensus authority, or production activation is granted. This source does not
change a default workflow, a native runtime, or any historical evidence pin.
