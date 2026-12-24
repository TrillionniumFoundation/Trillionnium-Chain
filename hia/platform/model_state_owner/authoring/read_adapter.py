"""Read the committed emitter's literal bytes for authoring/disassembly only.

Final native builder independently runs the unchanged actual original emitter;
this authoring extraction is not its native execution or qualification.
"""
from pathlib import Path
import json
import re
import sys

root = Path(sys.argv[1])
source = (root / 'hia/platform/execution_state/linux_emitter.hepta').read_text()
out = bytearray(1560)
written = set()
for body in re.findall(r'(?ms)^fn el_chunk_\d+\([^\n]+\n(.*?)^end', source):
    values = {}
    for line in body.splitlines():
        match = re.fullmatch(r'  (v\d+):u64 = const\(\) (.*)', line)
        if match:
            values[match[1]] = json.loads(match[2])['value']
        match = re.fullmatch(r'  v\d+:u64 = call\(v0,(v\d+),(v\d+),(v\d+)\) \{"function":"el_put"\}', line)
        if match:
            at, value, width = (values[v] for v in match.groups())
            if not (width == 8 and 0 <= at <= len(out)-width):
                raise ValueError('Unexpected committed literal extent')
            if any(p in written for p in range(at, at + width)):
                raise ValueError('Duplicate committed literal position')
            out[at:at+width] = value.to_bytes(width, 'little')
            written.update(range(at, at+width))
if written != set(range(1560)):
    raise ValueError('Committed literal was not covered exactly')
(Path(sys.argv[2])/'original-adapter.literal').write_bytes(out)
