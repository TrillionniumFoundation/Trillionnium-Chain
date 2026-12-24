from pathlib import Path
import json

for L in (4, 8):
    Q = 1 << (32 * L)
    T = Q // 3
    Z = T * T // Q
    A, n, acc = T, 0, 0
    while A:
        acc += A // (2 * n + 1)
        A = A * Z // Q
        n += 1
    exact = 2 * acc
    digits = [(exact >> (32 * i)) & 0xFFFFFFFF for i in range(L + 1)]
    stored = json.loads(Path(__file__).with_name("recurrence-constants.json").read_text())[str(32 * L)]
    assert stored == {"terms": n, "integer_hex": hex(exact), "digits_low_first": digits}
    assert len(digits) == L + 1 and digits[-1] == 0
print("exact original fixed-point recurrence constants verified")
