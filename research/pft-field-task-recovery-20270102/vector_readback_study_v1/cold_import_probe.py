"""Fresh-process import probe; no numerical model task is executed."""
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

ROOT = Path('/workspace/scratch/05110bb45cdf/pft_continuation/chain')
STUDY = Path(__file__).resolve().parent
BASE = Path('/workspace/scratch/05110bb45cdf/pft_continuation/private_ci/tools/parameter_field/gaussian_decoupling_field.py')
FEEDBACK = Path('/workspace/scratch/05110bb45cdf/pft_continuation/private_ci/tools/parameter_field/gaussian_feedback_fbsde.py')
sys.path[:0] = [str(ROOT/'scripts'), str(STUDY)]
mode = sys.argv[1]
started = time.perf_counter()
if mode == 'scalar_api':
    import pft_field_task_v1
elif mode == 'vector_api':
    import vector_readback_v1
elif mode == 'producer_api_and_pinned_sources':
    import pft_field_task_v1
    import pft_gaussian_adapter_v1
    module = pft_gaussian_adapter_v1.load_gaussian_executor(
        BASE, hashlib.sha256(BASE.read_bytes()).hexdigest())
    wrapper = pft_gaussian_adapter_v1.load_feedback_executor(
        FEEDBACK, hashlib.sha256(FEEDBACK.read_bytes()).hexdigest(), module)
else:
    raise ValueError('UNRECOGNIZED_IMPORT_PROBE')
elapsed = time.perf_counter() - started
print(json.dumps(dict(mode=mode, import_seconds=elapsed,
    process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    python=sys.version, numpy_imported='numpy' in sys.modules, scipy_imported='scipy' in sys.modules,
    fit_calls=0, field_query_calls=0, numeric_verification_passes=0,
    storage_page_cache_cleared=False)))
