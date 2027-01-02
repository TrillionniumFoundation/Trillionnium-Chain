"""Fresh-process API import probe; no field evaluation, fit or readback."""
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

HERE=Path(__file__).resolve().parent
CHAIN=HERE.parents[2]
sys.path[:0]=[str(CHAIN/'scripts'),str(HERE.parent/'vector_readback_study_v1'),str(HERE)]
mode=sys.argv[1]
start=time.perf_counter()
if mode=='original_vector':
    import vector_readback_v1
elif mode=='context':
    import context_readback_v1
elif mode=='producer':
    import pft_field_task_v1
    source=CHAIN.parent/'private_ci/tools/parameter_field/gaussian_decoupling_field.py'
    pft_field_task_v1.load_gaussian_executor(source,'a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad')
else:
    raise ValueError('UNKNOWN_COLD_IMPORT_MODE')
elapsed=time.perf_counter()-start
print(json.dumps(dict(mode=mode,import_seconds=elapsed,process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    fit_calls=0,numerical_readback_calls=0,field_query_calls=0,storage_page_cache_cleared=False)),flush=True)
