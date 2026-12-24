"""All 20-bit packed coefficients: exact strict public norm interval."""
import json
width=1<<20
accepted=0
for x in range(width):
    original=196<x<1048380
    reduced=((x-197)&((1<<64)-1))<1048183
    assert original==reduced
    accepted+=original
print(json.dumps({"schema":"trnm.public-ml-dsa65-norm-interval-proof.v1","values":width,"matched":width,"accepted":accepted,"rejected":width-accepted},sort_keys=True))
