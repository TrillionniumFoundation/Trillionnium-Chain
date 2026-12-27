"""Extend only the external observation limit to the 160-arrival control."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_pinned_delivery"))
import frozen as v
check,digest,BASE,previous,scaling=v.check,v.digest,v.BASE,v.previous,v.scaling
PIN="1e1ed8ad1c2eda2f311d3b90087f6f65b77ae09c52d6e4359589749a619f8532"


def generate():
    data=v.generate()
    check(digest(data)==v.PIN and data.count(b"last<=208")==1,"external caller")
    return data.replace(b"last<=208",b"last<=288")
