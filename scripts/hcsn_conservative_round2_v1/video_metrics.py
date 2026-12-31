"""Frozen capture-level scoring and independent state-only reload probes."""
import hashlib
import io
import json
from pathlib import Path
import time

import numpy as np
import torch
from torch import nn

from patch_models import controls, model_factory, patchify, unpatchify, state_bytes


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as target:
        target.write(raw)
    return dict(bytes=len(raw), sha256=sha(raw))


def cloned(value):
    if isinstance(value, torch.Tensor):
        return value.detach().contiguous().clone()
    if isinstance(value, dict):
        return {key: cloned(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        items = [cloned(item) for item in value]
        return tuple(items) if isinstance(value, tuple) else items
    return value


def tensor_bytes(value):
    buffer = io.BytesIO()
    torch.save(cloned(value), buffer)
    raw = buffer.getvalue()
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("bounded private tensor artifact")
    return raw


def save_tensors(path, value):
    raw = tensor_bytes(value)
    with Path(path).open("xb") as target:
        target.write(raw)
    return dict(bytes=len(raw), sha256=sha(raw))


def windows(private_root, split, manifest):
    record = manifest["files"][split + ".npz"]
    raw = (Path(private_root) / (split + ".npz")).read_bytes()
    if len(raw) != record["bytes"] or sha(raw) != record["sha256"]:
        raise ValueError("frozen split tensor identity")
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        if set(data.files) != {"frames"}:
            raise ValueError("split contains undeclared arrays")
        frames = data["frames"]
    names = manifest["splits"][split]
    if frames.dtype != np.uint8 or frames.shape != (len(names), 24, 32, 32, 3):
        raise ValueError("capture tensor shape or dtype")
    source = torch.from_numpy(frames.copy()).permute(0, 1, 4, 2, 3).contiguous().float() / 255
    chunks = torch.stack([source[c, start:start + 8] for c in range(len(names)) for start in range(17)])
    return chunks[:, :4], chunks[:, 4:], names


@torch.no_grad()
def score(predictor, inputs, targets, captures, batch=8, retain_examples=False):
    rows, examples = [], []
    started = time.perf_counter()
    for start in range(0, len(inputs), batch):
        predicted = predictor(inputs[start:start + batch])
        if predicted.shape != targets[start:start + batch].shape or not bool(torch.isfinite(predicted).all()):
            raise ValueError("prediction shape or finite output")
        errors = (predicted.double() - targets[start:start + batch].double()).square().mean((2, 3, 4))
        rows.extend(errors.tolist())
        if retain_examples:
            for local in range(len(predicted)):
                if (start + local) % 17 == 0:
                    examples.append(predicted[local].clone())
    matrix = np.asarray(rows, dtype=np.float64).reshape(len(captures), 17, 4)
    return dict(mse=float(matrix.mean()), per_horizon_mse=matrix.mean((0, 1)).tolist(),
                capture_mse={name:float(matrix[i].mean()) for i,name in enumerate(captures)},
                per_capture_horizon_mse={name:matrix[i].mean(0).tolist() for i,name in enumerate(captures)},
                window_horizon_mse=rows, windows=len(inputs), captures=len(captures),
                inference_seconds=time.perf_counter()-started), examples


def parameters_digest(model):
    digest = hashlib.sha256()
    for name, value in sorted(model.state_dict().items()):
        digest.update(name.encode() + b"\0")
        digest.update(str((str(value.dtype), tuple(value.shape))).encode() + b"\0")
        digest.update(value.detach().contiguous().cpu().numpy().tobytes())
    return digest.hexdigest()


def group_name(name):
    parts = name.split(".")
    if parts[:2] == ["stem", "blocks"]:
        return ".".join(parts[:4])
    return ".".join(parts[:-1])


def changes(model, initial):
    result = {}
    for name, value in model.state_dict().items():
        group = group_name(name)
        result[group] = result.get(group, 0.0) + float((value.detach().double()-initial[name].double()).abs().sum())
    return result


class Meter:
    def __init__(self, model, kind):
        self.rows = dict(dense_macs=0, root_neural_calls=0, hcsn_cell_events=0)
        self.handles = []
        def linear(module, args, output):
            self.rows["dense_macs"] += output.numel() * module.in_features
        def root(module, args):
            self.rows["root_neural_calls"] += 1
        def event(module, args):
            self.rows["hcsn_cell_events"] += args[0].shape[0] * args[0].shape[1]
        for module in model.modules():
            if isinstance(module, nn.Linear):
                self.handles.append(module.register_forward_hook(linear))
        roots = (model.stem, model.head) if kind == "hcsn" else (model.encoder, model.transition, model.head)
        for module in roots:
            self.handles.append(module.register_forward_pre_hook(root))
        if kind == "hcsn":
            self.handles.append(model.stem.register_forward_pre_hook(event))

    def close(self):
        for handle in self.handles:
            handle.remove()


@torch.no_grad()
def initial_qualification(model, kind, inputs):
    recovered = unpatchify(patchify(inputs[:, :1])[:, 0], len(inputs))
    meter = Meter(model, kind)
    model(inputs[:1])
    meter.close()
    predicted = model(inputs)
    state = model.initialize(inputs[:1])
    per_item = dict(meter.rows)
    exact = dict(hcsn=dict(dense_macs=2193408,root_neural_calls=8,hcsn_cell_events=448),
                 mlp=dict(dense_macs=762880,root_neural_calls=8,hcsn_cell_events=0))[kind]
    checks = dict(patch_round_trip=torch.equal(recovered, inputs[:, 0]),
                  exact_zero_head_copy=torch.equal(predicted, controls(inputs)["copy_last"]),
                  executed_forward_profile=per_item==exact,
                  finite_prediction=bool(torch.isfinite(predicted).all()),
                  declared_allocated_parameters=sum(p.numel() for p in model.parameters())=={"hcsn":6656,"mlp":6328}[kind],
                  declared_state_bytes=state_bytes(state)=={"hcsn":28672,"mlp":17408}[kind])
    return dict(passed=all(checks.values()),gates=checks,actual_per_item=per_item,
                logical_state_bytes=state_bytes(state),allocated_parameters=sum(p.numel() for p in model.parameters()),
                task_active_parameters={"hcsn":6112,"mlp":6328}[kind],
                initial_zero_body_gradient_is_expected=True,
                scope="Executed dense MAC/root calls/cell events only; wall clock includes other work.")


@torch.no_grad()
def resume_from_state(model, envelope):
    state = envelope["state"]
    outputs = [envelope["first_output"]]
    for index in range(3):
        prediction = model.predict(state)
        outputs.append(prediction)
        if index < 2:
            state = model.advance(state, prediction)
    return torch.stack(outputs, 1)


def qualified_selected(model, kind, selected_step, initial, inputs, targets, folder):
    identity_before = parameters_digest(model)
    parameter_changes = changes(model, initial)
    probe = inputs.clone().requires_grad_(True)
    model.zero_grad(set_to_none=True)
    predictions = model(probe)
    (predictions-targets).square().mean().backward()
    gradients = probe.grad.detach().abs().sum((0, 2, 3, 4)).tolist()
    inactive = {"stem.blocks.1.gate", "stem.blocks.1.out"} if kind == "hcsn" else set()
    active_change = all(delta>0 for group,delta in parameter_changes.items() if group not in inactive)
    active_gradient_parameters = sum(p.numel() for p in model.parameters() if p.grad is not None)
    model.zero_grad(set_to_none=True)
    with torch.no_grad(), torch.random.fork_rng(devices=[]):
        original = model(inputs)
        reversed_past = inputs.clone()
        reversed_past[:, :3] = inputs[:, :3].flip(1)
        swapped_past = inputs.clone()
        swapped_past[:, :3] = inputs[:, :3].roll(1, 0)
        reverse_delta = float((model(reversed_past)-original).abs().max())
        swap_delta = float((model(swapped_past)-original).abs().max())
        state = model.initialize(inputs)
        first = model.predict(state)
        zero_state = cloned(state)
        if kind == "hcsn":
            zero_state["neural"] = [(torch.zeros_like(b),torch.zeros_like(r)) for b,r in state["neural"]]
        else:
            zero_state["neural"] = torch.zeros_like(state["neural"])
        state_effect = float((model.predict(zero_state)-first).abs().max())
        envelope = dict(state=model.advance(state,first),first_output=first)
        snapshot = tensor_bytes(envelope)
        with (folder/"selected_state_only.pt").open("xb") as handle:
            handle.write(snapshot)
        fresh = model_factory(kind)
        fresh.load_state_dict(cloned(model.state_dict()),strict=True)
        fresh.eval()
        reloaded_delta = float((fresh(inputs)-original).abs().max())
        restored = resume_from_state(fresh,torch.load(io.BytesIO(snapshot),map_location="cpu",weights_only=True))
        restored_delta = float((restored-original).abs().max())
    checks = dict(selected_checkpoint_trained=selected_step>0,active_parameter_groups_changed=active_change,
                  active_gradient_parameters=active_gradient_parameters=={"hcsn":6112,"mlp":6328}[kind],
                  all_context_frames_causal=all(x>1e-12 for x in gradients),past_reversal_effect=reverse_delta>1e-8,
                  past_swap_effect=swap_delta>1e-8,independent_model_reload=reloaded_delta<=1e-6,
                  state_only_resume=restored_delta<=1e-6,weights_unchanged_by_qualification=parameters_digest(model)==identity_before)
    return dict(passed=all(checks.values()),gates=checks,selected_step=selected_step,
                per_context_frame_input_abs_gradient=gradients,parameter_group_abs_changes=parameter_changes,
                parameters_with_gradient_tensor=active_gradient_parameters,
                past_reverse_max_abs_delta=reverse_delta,past_swap_max_abs_delta=swap_delta,
                removed_neural_state_max_abs_delta=state_effect,reload_max_abs_delta=reloaded_delta,
                state_resume_max_abs_delta=restored_delta,state_snapshot=dict(bytes=len(snapshot),sha256=sha(snapshot)),
                restored_in_fresh_model_object=True,restored_in_fresh_os_process=False,
                raw_context_passed_to_resume=False,historical_v1_models_retrained=False)
