"""Build-only provenance admission for the private typed update boundary."""
import json
from pathlib import Path
from .authoring.generate_update import generate

REQUEST_MAGIC = b"WJIGFU01"
RESULT_MAGIC = b"WJIGFR01"
HEADER_BYTES = 96
WORKSPACE_BYTES = 256
STATUS = {"updated": 0, "unchanged": 1, "unknown_state": 2, "illegal_transition": 3,
          "malformed_private_input": 100, "short_output": 102, "short_workspace": 103}


def verify_authored(source, receipt):
    paths = [Path(source).absolute(), Path(receipt).absolute()]
    for path in paths:
        if (not path.is_file() or path.stat().st_nlink != 1
                or any(part.is_symlink() for part in (path, *path.parents))):
            raise ValueError("Ingress authoring input is missing or aliased")
    expected, metadata = generate()
    if paths[0].read_bytes() != expected or json.loads(paths[1].read_bytes()) != metadata:
        raise ValueError("Ingress update source or complete authoring provenance differs")
    return metadata
