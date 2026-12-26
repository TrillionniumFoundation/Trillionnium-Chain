"""Use the same sender, contracts, store, journal and valid task encoding as the window study."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
WINDOW=HERE.parent/"cell_budget_window"
sys.path.insert(0,str(WINDOW))
from source import BASE, driver as window, require, sha
from build import ROOT


def driver():
    raw=window()
    marker=b"// External scheduler for a single development publisher"
    require(raw.count(marker)==1,"funding helpers")
    return raw[:raw.index(marker)]+(HERE/"confirmation.rs").read_bytes()
