"""Deterministic textual HIA authoring; no native code or business oracle."""
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
DEFS = json.loads((HERE / "core-definitions.json").read_text())
TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|\b[A-Za-z_]\w*\b')
DECL = re.compile(r"([A-Za-z_]\w*):(?:u32|u64|u8|usize|bool|buffer|readbuf|mutbuf)\b")
BLOCK = re.compile(r"^@([A-Za-z_]\w*)\(([^)]*)\)\n", re.M)


def render(d):
    matches = list(BLOCK.finditer(d["body"]))
    names = {m.group(1) for m in matches}
    signature = re.sub(r"\b([A-Za-z_]\w*):", r"entry__\1:", d["args"])
    out = [f'fn {d["name"]}({signature}) -> ({d["ret"]}) effects({d["effects"]}) entry(entry)']
    for i, match in enumerate(matches):
        label, params = match.group(1, 2)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(d["body"])
        body = d["body"][match.end():end].rstrip()
        variables = set(re.findall(r"([A-Za-z_]\w*):", params))
        variables.update(DECL.findall(body))
        if variables & names:
            raise ValueError((d["name"], label, sorted(variables & names)))
        def rename(text):
            return TOKEN.sub(lambda m: label + "__" + m[0] if m[0] in variables else m[0], text)
        out.extend((f"block {label}({rename(params)})", rename(body)))
    out.append("end")
    return "\n".join(out) + "\n"


def source():
    return ("hia-asm.v1 hepta.hia.program.v8 trnm_generation_sqlite_prepare_make_v10\n"
            + "\n".join(render(d) for d in DEFS.values()))


if __name__ == "__main__":
    (HERE.parent / "core.hepta").write_text(source())
