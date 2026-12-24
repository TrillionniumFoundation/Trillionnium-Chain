#!/usr/bin/env python3
"""Execute the complete retained unsigned gate under its separate V41 namespace."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
if str(root) not in sys.path:
    sys.path.insert(0, str(root))
from hia.platform.release_unsigned_current_graph_v5 import contract

contract.execute_derived("driver", globals())
