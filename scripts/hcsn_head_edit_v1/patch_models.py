"""Causal 4-frame-to-4-frame patch forecasters with an exact copy submodel."""
import hashlib
import importlib.util
from pathlib import Path
import sys

import torch
from torch import nn

UPSTREAM = {
    "model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
    "config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
}
PATCH = 4
GRID = 8
CELLS = 64
RESIDUAL_SCALE = 0.1


def hcsn_types():
    folder = Path(__file__).with_name("pinned_upstream")
    for name, expected in UPSTREAM.items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != expected:
            raise ValueError("pinned HCSN dependency changed: " + name)
    package = "hepta_video_v2_pinned"
    if package not in sys.modules:
        import types
        module = types.ModuleType(package)
        module.__path__ = [str(folder)]
        sys.modules[package] = module
    for name in ("config", "model"):
        full = package + "." + name
        if full not in sys.modules:
            spec = importlib.util.spec_from_file_location(full, folder / (name + ".py"))
            module = importlib.util.module_from_spec(spec)
            sys.modules[full] = module
            spec.loader.exec_module(module)
        if Path(sys.modules[full].__file__).resolve() != (folder / (name + ".py")).resolve():
            raise ValueError("pinned module name collision")
    return sys.modules[package + ".config"].HCSNConfig, sys.modules[package + ".model"].HCSNStem


def patchify(frames):
    if frames.ndim != 5 or tuple(frames.shape[2:]) != (3, 32, 32):
        raise ValueError("frames must be [batch,time,3,32,32]")
    batch, steps = frames.shape[:2]
    return frames.reshape(batch, steps, 3, GRID, PATCH, GRID, PATCH).permute(
        0, 3, 5, 1, 2, 4, 6).reshape(batch * CELLS, steps, 48)


def unpatchify(patches, batch):
    if tuple(patches.shape) != (batch * CELLS, 48):
        raise ValueError("patch output dimensions")
    return patches.reshape(batch, GRID, GRID, 3, PATCH, PATCH).permute(
        0, 3, 1, 4, 2, 5).reshape(batch, 3, 32, 32)


def coordinates(batch, steps, like):
    grid = torch.linspace(-1, 1, GRID, device=like.device, dtype=like.dtype)
    y, x = torch.meshgrid(grid, grid, indexing="ij")
    return torch.stack((x, y), -1).reshape(1, CELLS, 1, 2).expand(
        batch, CELLS, steps, 2).reshape(batch * CELLS, steps, 2)


def events(frames):
    patches = patchify(frames)
    return torch.cat((patches - 0.5, coordinates(frames.shape[0], frames.shape[1], frames)), -1)


class PatchForecaster(nn.Module):
    def predict(self, state):
        delta = self.decode(state["neural"])
        batch = state["last"].shape[0]
        return (state["last"] + RESIDUAL_SCALE * torch.tanh(unpatchify(delta, batch))).clamp(0, 1)

    def forward(self, context, horizon=4, return_state=False):
        if horizon != 4 or context.shape[1] != 4:
            raise ValueError("frozen four context and four future frames")
        state = self.initialize(context)
        outputs = []
        for index in range(horizon):
            prediction = self.predict(state)
            outputs.append(prediction)
            if index + 1 < horizon:
                state = self.advance(state, prediction)
        result = torch.stack(outputs, 1)
        return (result, state) if return_state else result


class HCSNPatches(PatchForecaster):
    def __init__(self):
        super().__init__()
        Config, Stem = hcsn_types()
        self.stem = Stem(Config(input_dim=50, width=16, layers=2, heads={}, scan_mode="parallel"))
        self.head = nn.Sequential(nn.Linear(64, 32), nn.GELU(), nn.Linear(32, 48))
        nn.init.zeros_(self.head[-1].weight)
        nn.init.zeros_(self.head[-1].bias)

    def initialize(self, context):
        result = self.stem(events(context))
        neural = [(b.clone(), ready.clone()) for b, ready in result["state"]]
        return dict(neural=neural, last=context[:, -1].clone())

    def decode(self, neural):
        return self.head(torch.cat([x for pair in neural for x in pair], -1))

    def advance(self, state, prediction):
        result = self.stem(events(prediction[:, None]), state=state["neural"])
        neural = [(b.clone(), ready.clone()) for b, ready in result["state"]]
        return dict(neural=neural, last=prediction.clone())


class MLPPatches(PatchForecaster):
    def __init__(self):
        super().__init__()
        self.encoder = nn.Linear(194, 20)
        self.transition = nn.Linear(70, 20)
        self.head = nn.Linear(20, 48)
        nn.init.zeros_(self.head.weight)
        nn.init.zeros_(self.head.bias)

    def initialize(self, context):
        patches = patchify(context)
        xy = coordinates(context.shape[0], 1, context)[:, 0]
        neural = torch.nn.functional.gelu(self.encoder(torch.cat((patches.flatten(1) - 0.5, xy), -1)))
        return dict(neural=neural, last=context[:, -1].clone())

    def decode(self, neural):
        return self.head(neural)

    def advance(self, state, prediction):
        token = events(prediction[:, None])[:, 0]
        neural = torch.nn.functional.gelu(self.transition(torch.cat((state["neural"], token), -1)))
        return dict(neural=neural, last=prediction.clone())


def control_prediction(name, context):
    last, previous = context[:, -1], context[:, -2]
    if name == "copy_last":
        return last[:, None].expand(-1, 4, -1, -1, -1).clone()
    if name == "clipped_constant_velocity":
        return torch.stack([(last + k * (last - previous)).clamp(0, 1) for k in range(1, 5)], 1)
    raise ValueError("unknown non-neural control")


def controls(context):
    return {name:control_prediction(name,context) for name in ("copy_last","clipped_constant_velocity")}


def model_factory(kind):
    return {"hcsn": HCSNPatches, "mlp": MLPPatches}[kind]()


def state_bytes(state):
    if isinstance(state, torch.Tensor):
        return state.numel() * state.element_size()
    if isinstance(state, dict):
        return sum(state_bytes(value) for value in state.values())
    return sum(state_bytes(value) for value in state)
