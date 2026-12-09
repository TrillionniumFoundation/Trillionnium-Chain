"""Generate new reviewable HIA controller; preserve original helper bodies."""
from pathlib import Path
import hashlib
import json
import os
import re
import sys
from structured_ssa import compile_source, signatures
from admission_templates import source as admission_templates

SOURCE_DIR = Path(__file__).resolve().parent
WORK = Path(sys.argv[2]).resolve()
ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT))
sys.path.insert(0, os.environ['HIA_TOOLCHAIN_ROOT'])
from hepta.hia_agent_assembly import assemble_program
from hia.platform.execution_state.build import compose, declarations

old, captured = compose()
old_functions = declarations(old['owner'])
api = signatures(old['owner'].decode())
api.pop('f0')

source = (SOURCE_DIR / 'controller_source.py').read_text() + '\n' + admission_templates()
own = compile_source(source, api).encode()
own_names = set(declarations(own))
selected = set()
pending = set(re.findall(rb'"function":"([A-Za-z_][A-Za-z_0-9]*)"', own))
pending = {v.decode() for v in pending} - own_names
while pending:
    name = pending.pop()
    if name in selected:
        continue
    raw = old_functions[name]
    selected.add(name)
    pending.update({v.decode() for v in re.findall(rb'"function":"([A-Za-z_][A-Za-z_0-9]*)"',raw)} - selected - own_names)
sources = {}
for path in captured:
    if path.startswith('hia/') and path.endswith('.hepta'):
        for name, body in declarations((ROOT/path).read_bytes()).items():
            if name in selected:
                if name in sources and sources[name] != (path,body):
                    raise ValueError('Ambiguous original helper: '+name)
                if body != old_functions[name]:
                    raise ValueError('Selected helper differs from verified original owner')
                sources[name] = (path,body)
if set(sources) != selected:
    raise ValueError('Selected helper missing from exact original capture')
combined = own + b''.join(old_functions[name] for name in sorted(selected))
assemble_program(combined)
rows = {}
for name in sorted(selected):
    rows.setdefault(sources[name][0][4:],[]).append(name)
includes = [{'source':source, 'functions':names} for source,names in sorted(rows.items())]
target = WORK
target.mkdir(exist_ok=True)
(target/'controller.hepta').write_bytes(own)
(WORK/'controller.expanded.py').write_text(source)
(WORK/'controller-composed.hepta').write_bytes(combined)
(WORK/'controller-includes.json').write_text(json.dumps(includes,sort_keys=True,indent=2)+'\n')
report = {'status':'CORE_ADMITTED','new_implementation':True,
          'owned_bytes':len(own),'owned_sha256':hashlib.sha256(own).hexdigest(),
          'combined_bytes':len(combined),'combined_sha256':hashlib.sha256(combined).hexdigest(),
          'selected_original_functions':sorted(selected),'original_owner_sources':captured}
(WORK/'controller-core.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='original_owner_sources'},sort_keys=True))
