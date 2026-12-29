#!/usr/bin/env python3
"""Exhaust the public PenDigits coordinate domain against exact rational rounding."""
from fractions import Fraction
import json

Q = 1 << 24
differences = []
for coordinate in range(101):
    numerator = Q * (coordinate - 50)
    exact = Fraction(numerator, 50)
    integer = ((abs(numerator) + 25) // 50) * (-1 if numerator < 0 else 1)
    floating = round((coordinate / 50 - 1) * Q)
    if integer != round(exact) or floating != round(exact):
        differences.append(coordinate)
    assert exact.denominator != 2
print(json.dumps(dict(schema='hepta-pendigits-coordinate-domain-control-v1',
    possible_coordinates=101, q=Q,
    integer_vs_fraction_vs_binary64_differences=differences,
    maximum_uniform_affine_export_bound=9.5 / Q,
    maximum_accumulator_absolute_bound=136 * Q * Q,
    bound_below_signed_i64=136 * Q * Q < 2**63,
    scope='coordinate conversion and derived arithmetic bounds; no fitting or native inference rerun'),
    sort_keys=True))
