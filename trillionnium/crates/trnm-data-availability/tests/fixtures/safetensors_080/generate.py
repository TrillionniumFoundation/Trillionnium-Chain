"""Regenerate the public reference with python -IB generate.py > tensors.hex."""
import sys

import numpy as np
import safetensors
import safetensors.numpy as st

if safetensors.__version__ != "0.8.0" or sys.byteorder != "little":
    raise RuntimeError("requires safetensors 0.8.0 on little-endian Python")

# Reverse key insertion order. The matrix also carries a signed zero.
arrays = {
    "z_matrix": np.array([[-2.25, 0.5, 7.25], [1.125, -4.5, -0.0]], dtype="<f4"),
    "a_vector": np.array([3.75, -1.0, 0.0], dtype="<f4"),
}
wire = st.save(arrays)
decoded = st.load(wire)
if decoded.keys() != arrays.keys():
    raise ValueError("tensor roster")
for name, expected in arrays.items():
    actual = decoded[name]
    if (actual.dtype != expected.dtype or actual.shape != expected.shape
            or actual.tobytes("C") != expected.tobytes("C")):
        raise ValueError("F32 roundtrip")
print(wire.hex())
