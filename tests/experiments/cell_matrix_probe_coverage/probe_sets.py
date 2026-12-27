"""Zero-based public regression coordinates for the 384 by 1024 test matrices."""
LEGACY=(0,5,21,32,63,101,132,205,256,345,491,512,767,868,919,1023)
ONE=(1002,)
EXTENDED=(234,490,746,1002)
AUGMENTED=LEGACY+ONE
SAME_BUDGET=tuple(range(42,1024,64))
STRIDE=tuple(range(10,1024,32))
DOUBLE=tuple(range(10,1024,16))
SETS={"legacy":LEGACY,"one":ONE,"extended":EXTENDED,"augmented":AUGMENTED,"same_budget":SAME_BUDGET,
      "stride":STRIDE,"double":DOUBLE}
