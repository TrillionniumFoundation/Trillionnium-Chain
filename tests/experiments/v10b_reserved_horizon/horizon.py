"""Double the live suffix again. Preserve the original reservation formula and each restart."""
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_reserved_service"))
import reserve as c

BASE,previous,scaling=c.BASE,c.previous,c.scaling
check,digest=c.check,c.digest
PIN="523c49b10e547e4c9b637b9168aff7cba428872980968cdbdac2b1fe25dc16ca"

# Prefix, final height, offered interval, gated, writes version two from the second switch.
STAGES={
    "smoke":(16,80,0,1,1),
    "middle_cap":(128,448,160_000_000,1,1),
    "middle_free":(128,448,160_000_000,0,1),
    "short_bound":(128,448,268_867_925,0,1),
    "long_bound":(128,448,286_363_637,0,1),
}


def generate():
    source=c.generate()
    check(digest(source)==c.PIN,"prior service driver")
    text=source.decode()
    for old,new in [
            ("last<=288","last<=448"),
            ("assert_eq!(last,n+2*stride);","assert_eq!(last,n+4*stride);"),
            ("let version=if upgrade {epoch} else {1};","let version=if upgrade && epoch>=2 {2} else {1};"),
            ("assert_eq!(progress.len(),2);","assert_eq!(progress.len(),4);")]:
        check(text.count(old)==1,"one exact external driver substitution")
        text=text.replace(old,new)
    return text.encode()
