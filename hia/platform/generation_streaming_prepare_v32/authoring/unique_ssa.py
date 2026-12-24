"""Mechanically name authored block-local values; Core remains authoritative."""
from __future__ import annotations
import re


def _args(text, mapping):
    return ",".join(mapping.get(v.strip(), v.strip()) for v in text.split(",")) if text else ""


def _typed(text, mapping):
    return re.sub(r"\b([A-Za-z_][A-Za-z_0-9]*)(?=:)", lambda m: mapping.get(m[1], m[1]), text)


def unique_blocks(source):
    pieces = re.split(r"(?m)(?=^fn )", source)
    result = [pieces[0]]
    for function in pieces[1:]:
        lines = function.splitlines()
        starts = [i for i, line in enumerate(lines) if line.startswith("block ")]
        if not starts:
            raise ValueError("Authored function has no blocks")
        maps = []
        for offset, start in enumerate(starts):
            end = starts[offset + 1] if offset + 1 < len(starts) else len(lines)
            match = re.fullmatch(r"block (\w+)\(([^)]*)\)", lines[start])
            if match is None:
                raise ValueError("Unsupported authored block")
            names = re.findall(r"\b(\w+):", match[2])
            for line in lines[start + 1:end]:
                if " = " in line:
                    names.extend(re.findall(r"\b(\w+):", line.split(" = ", 1)[0]))
            if len(names) != len(set(names)):
                raise ValueError("Value duplicated inside authored block")
            mapping = {name: match[1] + "__" + name for name in names}
            maps.append(mapping)
            lines[start] = "block " + match[1] + "(" + _typed(match[2], mapping) + ")"
            for at in range(start + 1, end):
                line = lines[at]
                if " = " in line:
                    left, right = line.split(" = ", 1)
                    op = re.fullmatch(r"([^()]*)\(([^)]*)\)(.*)", right)
                    if op is None:
                        raise ValueError("Unsupported authored operation")
                    line = _typed(left, mapping) + " = " + op[1] + "(" + _args(op[2], mapping) + ")" + op[3]
                elif line.startswith("  branch "):
                    line = re.sub(r"^(  branch )(\w+)", lambda m: m[1] + mapping.get(m[2], m[2]), line)
                    line = re.sub(r"\(([^)]*)\)", lambda m: "(" + _args(m[1], mapping) + ")", line)
                elif line.startswith(("  jump ", "  ret(")):
                    line = re.sub(r"\(([^)]*)\)", lambda m: "(" + _args(m[1], mapping) + ")", line)
                lines[at] = line
        declaration = re.fullmatch(r"(fn \w+)\(([^)]*)\)(.*)", lines[0])
        if declaration is None:
            raise ValueError("Unsupported authored function declaration")
        lines[0] = declaration[1] + "(" + _typed(declaration[2], maps[0]) + ")" + declaration[3]
        result.append("\n".join(lines) + "\n")
    return "".join(result)
