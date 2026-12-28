"""Synthetic adapter packaging study. Requires one T4. No data or model downloads."""
import base64
import json
from pathlib import Path
import time

import numpy as np

N, D, R, TRAIN, HOLD, STEPS = 16, 512, 4, 1024, 256, 160
SEED = 251225


def signs(g, shape, scale=1):
    return (g.integers(0, 2, shape, dtype=np.int8) * 2 - 1).astype(np.float32) / np.float32(scale)


def inputs(seed):
    g = np.random.Generator(np.random.PCG64(seed))
    x = signs(g, (TRAIN+2*HOLD, D))
    teacher_a = signs(g, (D, R), 32)
    teacher_b = signs(g, (R, D), 8)
    noise = signs(g, x.shape, 16)
    init = signs(g, teacher_a.shape, 64)
    return x, teacher_a, teacher_b, noise, init


def base():
    # Counter-based fixture W0. Exact binary fractions simplify the readback.
    j = np.arange(D * D, dtype=np.uint64)
    m = ((j * 1664525 + 1013904223) & 0xffffffff) >> 16
    return ((m.astype(np.int32)-32768).astype(np.float32) / np.float32(524288)).reshape(D, D)


def run():
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise RuntimeError("T4 required")
    device = torch.device("cuda:0")
    torch.backends.cuda.matmul.allow_tf32 = False
    data = tuple(torch.from_numpy(np.stack(arr)).to(device)
                 for arr in zip(*(inputs(SEED+i) for i in range(N))))
    x, ta, tb, noise, init = data
    signal = x.bmm(ta).bmm(tb)
    # Paired tasks use the same input, noise and initialization. Fit the
    # residual after subtracting the fixed common base on both sides.
    y = torch.cat([signal+noise, noise], dim=0)
    z = torch.cat([x, x], dim=0)
    a = torch.cat([init, init], dim=0).requires_grad_()
    b = torch.zeros(2*N, R, D, device=device, requires_grad=True)
    optimizer = torch.optim.Adam([a, b], lr=0.01, foreach=False)
    torch.cuda.synchronize()
    t0 = time.monotonic()
    for _ in range(STEPS):
        optimizer.zero_grad(set_to_none=True)
        error = z[:, :TRAIN].bmm(a).bmm(b) - y[:, :TRAIN]
        error.square().mean((1, 2)).sum().backward()
        optimizer.step()
    torch.cuda.synchronize()
    elapsed = time.monotonic()-t0
    if not a.is_cuda or not b.is_cuda:
        raise RuntimeError("wrong device")
    a, b = a.detach(), b.detach()
    pred = z.bmm(a).bmm(b)
    decision = slice(TRAIN, TRAIN+HOLD)
    check = slice(TRAIN+HOLD, None)
    c = torch.from_numpy(base()).to(device)
    selected = ((pred[:, decision]-y[:, decision]).square().mean((1, 2))
                <= 0.95 * y[:, decision].square().mean((1, 2)))
    dense = z[:, check].bmm(c[None, :, :] + a.bmm(b))
    factored = z[:, check].matmul(c) + pred[:, check]
    rows = []
    for i in range(2*N):
        block = b"".join(t[i].contiguous().cpu().numpy().astype("<f4").tobytes() for t in (a, b))
        row = dict(seed=SEED+i%N, condition="shift" if i < N else "stationary",
                   action="adopt" if selected[i].item() else "no_update",
                   fp32_max_discrepancy=float((dense[i]-factored[i]).abs().max()),
                   factors=base64.b64encode(block).decode("ascii"))
        for label, cut in [("train", slice(0, TRAIN)), ("selection", decision), ("test", check)]:
            row[label] = [float(y[i, cut].square().mean()),
                          float((pred[i, cut] - y[i, cut]).square().mean())]
        rows.append(row)
    return dict(schema="cell-adapter-layout-v1", device=torch.cuda.get_device_name(0),
                cuda=torch.version.cuda, torch=str(torch.__version__), numpy=np.__version__,
                elapsed_training_s=elapsed, steps=STEPS, rank=R, rows=rows,
                hepta_execution=False, independent_operator=False, production_activation=False)


if __name__ == "__main__":
    with Path("result.json").open("x") as output:
        json.dump(run(), output, separators=(",", ":"), allow_nan=False)
        output.write("\n")
