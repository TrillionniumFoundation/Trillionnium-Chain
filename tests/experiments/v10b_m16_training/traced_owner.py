"""Count executed gradient updates at the original source line. No edits to owner code."""
from pathlib import Path
import sys,runpy,json,hashlib,os
original=Path(sys.argv[1]).resolve()
receipt=Path(sys.argv[2]).resolve()
steps=[]
if hashlib.sha256(original.read_bytes()).hexdigest()!='aba522de7344ca3440f94ff5c2a06f28586e74516abb17b3a24addfecb1e4dcb':
    raise ValueError('owner source drift')
if os.environ.get('OPENBLAS_NUM_THREADS')!='1':raise ValueError('BLAS')
if 'w-=0.3*gradient' not in original.read_text().splitlines()[62]:raise ValueError('source line')
def trace(frame,kind,arg):
    if frame.f_code.co_name!='train' or frame.f_code.co_filename!=str(original):return None
    if kind=='call':
        d=frame.f_locals
        steps.append(dict(requested=d['steps'],examples=len(d['y']),executed=0,
            classes=[sum(int(x)==k for x in d['y']) for k in range(3)]))
    if kind=='line' and frame.f_lineno==63:steps[-1]['executed']+=1
    if kind=='return':
        if steps[-1]['executed']!=steps[-1]['requested']: raise ValueError('step mismatch')
    return trace
sys.argv=[str(original),*sys.argv[3:]]
sys.settrace(trace)
try: runpy.run_path(str(original),run_name='__main__')
finally: sys.settrace(None)
with receipt.open('x') as f:f.write(json.dumps(steps,sort_keys=True))
