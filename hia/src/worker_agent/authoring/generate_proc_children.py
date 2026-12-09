"""Render the closed authoring subset; both actual native emitters verify it."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from hia.platform.model_state_owner.authoring.structured_ssa import compile_source, signatures

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SOURCE = HERE / 'proc_children.py'
TARGET = HERE.parent / 'proc_children.hepta'

BRIDGES = '''fn wpc_token(input:readbuf,start:u64,end:u64) -> (u64) effects(read,trap) entry(entry)
block entry(input:readbuf,start:u64,end:u64)
  s:usize = int.cast(start) {"mode":"wrap"}
  e:usize = int.cast(end) {"mode":"wrap"}
  begin:usize,finish:usize = call(input,s,e) {"function":"wpi_next"}
  a:u64 = int.cast(begin) {"mode":"wrap"}
  b:u64 = int.cast(finish) {"mode":"wrap"}
  shift:u64 = const() {"value":32}
  high:u64 = int.shl.checked(a,shift)
  result:u64 = bit.or(high,b)
  ret(result)
end
fn wpc_number(input:readbuf,start:u64,end:u64) -> (u64) effects(read,trap) entry(entry)
block entry(input:readbuf,start:u64,end:u64)
  s:usize = int.cast(start) {"mode":"wrap"}
  e:usize = int.cast(end) {"mode":"wrap"}
  maximum:u64 = const() {"value":4294967295}
  code:u32,value:u64 = call(input,s,e,maximum) {"function":"wpi_unsigned"}
  c:u64 = int.cast(code) {"mode":"wrap"}
  shift:u64 = const() {"value":32}
  high:u64 = int.shl.checked(c,shift)
  result:u64 = bit.or(high,value)
  ret(result)
end
'''


def generate():
    authoring = SOURCE.read_bytes()
    api = signatures(BRIDGES)
    api['value_utf8'] = (['readbuf', 'u64', 'u64'], ['u64'])
    rendered = compile_source(authoring.decode(), api, program='trnm_worker_proc_children_v1')
    return (rendered + BRIDGES).encode(), {
        'authoring_sha256': hashlib.sha256(authoring).hexdigest(),
        'bridge_sha256': hashlib.sha256(BRIDGES.encode()).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    generated, _ = generate()
    if args.check:
        if TARGET.read_bytes() != generated:
            raise ValueError('Authored Worker children source differs')
    else:
        TARGET.write_bytes(generated)


if __name__ == '__main__':
    main()
