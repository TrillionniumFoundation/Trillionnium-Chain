"""Immutable inputs and six already selected round-1 model identities."""
import hashlib
import io
import json
from pathlib import Path
import zipfile

import torch

from patch_models import model_factory
from video_metrics import parameters_digest


R1_RESULT_SHA256 = "48afa24464c757c77c57e8706e4848f12d162e587ae65137e3e5cafd15c53ced"
R1_SEAL_SHA256 = "b58633a2e9f60c46cbc010733ea571fb4d8485da3cd9215d6ac866d33124e800"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("per-file CPU600 artifact bound")
    with Path(path).open("xb") as handle:
        handle.write(raw)
    return {"bytes": len(raw), "sha256": sha(raw)}


def check_inputs(root):
    declaration = json.loads((root / "TASK_INPUT_MANIFEST.json").read_bytes())
    rows = {}
    for row in declaration["files"]:
        name = row["name"]
        if Path(name).name != name or name in rows:
            raise ValueError("invalid or duplicate input name")
        path = root / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("input must be an ordinary file")
        raw = path.read_bytes()
        if len(raw) != row["bytes"] or sha(raw) != row["sha256"]:
            raise ValueError("input identity changed: " + name)
        rows[name] = {"bytes": len(raw), "sha256": sha(raw)}
    return rows


def model_from_state(kind, raw):
    model = model_factory(kind)
    model.load_state_dict(torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True), strict=True)
    model.eval()
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    return model


def load_models(root):
    result_raw = (root / "R1_SELECTION_RESULT.json").read_bytes()
    seal_raw = (root / "R1_SEALED_MODELS.json").read_bytes()
    if sha(result_raw) != R1_RESULT_SHA256 or sha(seal_raw) != R1_SEAL_SHA256:
        raise ValueError("round-1 selection identity changed")
    result, seal = json.loads(result_raw), json.loads(seal_raw)
    if result["seal"]["sha256"] != sha(seal_raw) or seal["all_edits_and_selection_complete"] is not True:
        raise ValueError("round-1 selection incomplete")
    models, identities = {}, {}
    for seed in (2993, 2995):
        for kind in ("hcsn", "mlp"):
            archive = root / f"{kind}_{seed}.zip"
            step = {2993: 400, 2995: 200}[seed] if kind == "hcsn" else 400
            suffix = f"step_{step:04d}.pt"
            with zipfile.ZipFile(archive) as source:
                names = [name for name in source.namelist() if name == suffix or name.endswith("/" + suffix)]
                if len(names) != 1:
                    raise ValueError("ambiguous original checkpoint")
                raw = source.read(names[0])
            name = f"original_{kind}_{seed}"
            model = model_from_state(kind, raw)
            models[name] = model
            identities[name] = {"kind": kind, "seed": seed, "file": archive.name,
                "file_sha256": sha(archive.read_bytes()), "member": names[0], "state_file_sha256": sha(raw),
                "parameters_digest": parameters_digest(model)}
        name = f"edited_hcsn_{seed}"
        checkpoint = root / f"selected_hcsn_{seed}.pt"
        raw = checkpoint.read_bytes()
        selected = next(row for row in result["edits"] if row["seed"] == seed)
        if sha(raw) != selected["selected_file"]["sha256"]:
            raise ValueError("round-1 selected checkpoint changed")
        model = model_from_state("hcsn", raw)
        models[name] = model
        identities[name] = {"kind": "hcsn", "seed": seed, "file": checkpoint.name,
            "file_sha256": sha(raw), "state_file_sha256": sha(raw),
            "parameters_digest": parameters_digest(model)}
    for name, model in models.items():
        if parameters_digest(model) != seal["model_identities"][name]:
            raise ValueError("base model differs from round-1 seal: " + name)
    return models, identities
