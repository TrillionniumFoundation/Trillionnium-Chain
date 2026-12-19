"""Construct the reviewed resource-only ISA object with the pinned HIA emitter."""
from pathlib import Path
import argparse
import importlib.util

from hia.platform.worker_private_automatic_submission_v2.generate_owner import (
    GENERATOR_BLOB, V1, pinned,
)

HERE = Path(__file__).resolve().parent
REQUEST = b"WPCUSTB3"


def constructor():
    template = V1 / "authoring/generate_emitter.py"
    pinned(template, GENERATOR_BLOB)
    spec = importlib.util.spec_from_file_location("trnm_private_custody_constructor_v3", template)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.HERE = HERE
    module.REQUEST = REQUEST
    return module


def reference(retained=None):
    return constructor().reference(retained)


def generate():
    old = b"trnm_worker_private_automatic_constructor_v1\n"
    source = constructor().generate()
    if source.count(old) != 1:
        raise ValueError("Frozen constructor program declaration changed")
    return source.replace(old, b"trnm_worker_private_resource_custody_constructor_v3\n", 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = generate()
    path = HERE / "emitter.hepta"
    if args.check:
        if path.read_bytes() != expected:
            raise ValueError("Resource custody constructor is stale")
    else:
        with path.open("xb") as stream:
            stream.write(expected)
