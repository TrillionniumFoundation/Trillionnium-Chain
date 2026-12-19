"""Emit the reviewed continuation platform object through the pinned HIA tool."""
from pathlib import Path
import argparse
import importlib.util

from hia.platform.worker_private_automatic_submission_v2.generate_owner import (
    GENERATOR_BLOB, V1, pinned,
)
from .derive import adapter

HERE = Path(__file__).resolve().parent
REQUEST = b"WPMCONB4"


def constructor():
    template = V1 / "authoring/generate_emitter.py"
    pinned(template, GENERATOR_BLOB)
    spec = importlib.util.spec_from_file_location("trnm_private_manual_continuation_constructor_v4", template)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.HERE, module.REQUEST = HERE, REQUEST
    return module


def reference(retained=None):
    if (HERE / "adapter_linux_x64.S").read_bytes() != adapter():
        raise ValueError("Continuation platform object differs from pinned derivation")
    return constructor().reference(retained)


def generate():
    original = b"trnm_worker_private_automatic_constructor_v1\n"
    source = constructor().generate()
    if source.count(original) != 1:
        raise ValueError("Frozen constructor declaration changed")
    return source.replace(original, b"trnm_worker_private_manual_continuation_constructor_v4\n", 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = HERE / "adapter_linux_x64.S"
    if args.check:
        if path.read_bytes() != adapter():
            raise ValueError("Continuation platform source is stale")
    else:
        with path.open("xb") as stream:
            stream.write(adapter())
    expected = generate()
    path = HERE / "emitter.hepta"
    if args.check:
        if path.read_bytes() != expected:
            raise ValueError("Continuation constructor is stale")
    else:
        with path.open("xb") as stream:
            stream.write(expected)
