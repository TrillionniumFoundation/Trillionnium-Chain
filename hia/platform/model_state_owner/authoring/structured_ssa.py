"""Small authoring translator for a closed Python-shaped HIA statement subset.

Not an execution engine. Every emitted function must still pass actual HIA Core
admission. State variables become explicit parameters on every control-flow edge;
register and label identities are monotonically allocated within each function.
"""
from __future__ import annotations
import ast
import json
import re

SCALARS = {"u8", "u16", "u32", "u64", "usize", "i16", "i32", "i64", "bool"}
BUFFERS = {"readbuf", "mutbuf"}


def signatures(raw: str) -> dict:
    result = {}
    for match in re.finditer(r"(?m)^fn ([A-Za-z_][A-Za-z_0-9]*)\(([^\n]*)\) -> \(([^)]*)\)", raw):
        name, args, returns = match.groups()
        if name in result:
            raise ValueError("Duplicate function: " + name)
        result[name] = ([x.rsplit(":", 1)[1].strip() for x in args.split(",") if x],
                        [x.strip() for x in returns.split(",") if x.strip()])
    return result


class Function:
    def __init__(self, node, api):
        self.node, self.api = node, api
        self.params = [(a.arg, a.annotation.id) for a in node.args.args]
        if node.args.defaults or node.args.kwonlyargs or node.args.vararg or node.args.kwarg:
            raise ValueError("Unsupported function arguments")
        self.return_type = node.returns.id
        self.types = dict(self.params)
        for item in ast.walk(node):
            if isinstance(item, ast.AnnAssign):
                if not isinstance(item.target, ast.Name) or not isinstance(item.annotation, ast.Name):
                    raise ValueError("Explicit simple local required")
                name, kind = item.target.id, item.annotation.id
                if name in self.types and self.types[name] != kind:
                    raise ValueError("Conflicting local type")
                self.types[name] = kind
            elif isinstance(item, ast.Assign):
                for target in item.targets:
                    if not isinstance(target, ast.Name):
                        raise ValueError("Simple assignment required")
                    self.types.setdefault(target.id, "u64")
        if any(t not in SCALARS | BUFFERS for t in self.types.values()):
            raise ValueError("Unknown type")
        for name, kind in self.types.items():
            if name not in dict(self.params) and kind in BUFFERS:
                raise ValueError("Buffer locals require explicit ownership support")
        self.order = list(self.types)
        self.lines, self.state, self.loops = [], {}, []
        self.serial = self.labels = 0
        self.terminal = False
        args = []
        for name, kind in self.params:
            value = self.fresh(kind)
            self.state[name] = value
            args.append(self.typed(value))
        self.lines.append(f"fn {node.name}({','.join(args)}) -> ({self.return_type}) effects(read,write,trap) entry(b0)")
        self.lines.append("block b0(" + ",".join(args) + ")")
        for name in self.order:
            if name not in self.state:
                self.state[name] = self.constant(False if self.types[name] == "bool" else 0, self.types[name])

    def fresh(self, kind):
        value = (f"v{self.serial}", kind)
        self.serial += 1
        return value

    @staticmethod
    def typed(value):
        return value[0] + ":" + value[1]

    def emit(self, kind, opcode, args=(), attrs=None):
        result = self.fresh(kind)
        text = "  " + self.typed(result) + " = " + opcode + "(" + ",".join(x[0] for x in args) + ")"
        if attrs is not None:
            text += " " + json.dumps(attrs, separators=(",", ":"))
        self.lines.append(text)
        return result

    def effect(self, opcode, args=()):
        self.lines.append("  _ = " + opcode + "(" + ",".join(x[0] for x in args) + ")")

    def constant(self, value, kind="u64"):
        return self.emit(kind, "const", attrs={"value": value})

    def cast(self, value, kind):
        if value[1] == kind:
            return value
        if value[1] not in SCALARS or kind not in SCALARS or "bool" in (value[1], kind):
            raise ValueError("Unsupported cast: " + str((value, kind)))
        return self.emit(kind, "int.cast", [value], {"mode": "wrap"})

    def label(self):
        self.labels += 1
        return "b" + str(self.labels)

    def edge(self, label):
        return label + "(" + ",".join(self.state[x][0] for x in self.order) + ")"

    def jump(self, label):
        self.lines.append("  jump " + self.edge(label))
        self.terminal = True

    def block(self, label):
        self.state = {name: self.fresh(self.types[name]) for name in self.order}
        self.lines.append("block " + label + "(" + ",".join(self.typed(self.state[x]) for x in self.order) + ")")
        self.terminal = False

    def branch(self, condition, yes, no):
        if condition[1] != "bool":
            raise ValueError("Condition must be bool")
        self.lines.append("  branch " + condition[0] + " " + self.edge(yes) + " " + self.edge(no))
        self.terminal = True

    def expression(self, node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, bool):
            return self.constant(node.value, "bool" if type(node.value) is bool else "u64")
        if isinstance(node, ast.Name):
            return self.state[node.id]
        if isinstance(node, ast.BinOp):
            op = {ast.Add:"int.add.wrap", ast.Sub:"int.sub.wrap", ast.Mult:"int.mul.wrap", ast.FloorDiv:"int.div.checked", ast.Mod:"int.rem.checked", ast.BitAnd:"bit.and", ast.BitOr:"bit.or", ast.BitXor:"bit.xor", ast.LShift:"int.shl.checked", ast.RShift:"int.shr.checked"}.get(type(node.op))
            if not op:
                raise ValueError("Unsupported binary operation")
            a, b = self.expression(node.left), self.expression(node.right)
            if a[1] != b[1] or a[1] not in SCALARS - {"bool"}:
                raise ValueError("Binary operand types differ")
            return self.emit(a[1], op, [a, b])
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            value = self.expression(node.operand)
            if value[1] != "bool":
                raise ValueError("not needs bool")
            return self.emit("bool", "bool.not", [value])
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            op = {ast.Eq:"eq", ast.NotEq:"ne", ast.Lt:"lt", ast.LtE:"le", ast.Gt:"gt", ast.GtE:"ge"}.get(type(node.ops[0]))
            a, b = self.expression(node.left), self.expression(node.comparators[0])
            if not op or a[1] != b[1]:
                raise ValueError("Invalid comparison")
            return self.emit("bool", "compare." + op, [a, b])
        if isinstance(node, ast.IfExp):
            c, a, b = self.expression(node.test), self.expression(node.body), self.expression(node.orelse)
            if c[1] != "bool" or a[1] != b[1]:
                raise ValueError("Invalid select")
            return self.emit(a[1], "select", [c, a, b])
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            name = node.func.id
            if name in SCALARS - {"bool"} and len(node.args) == 1:
                return self.cast(self.expression(node.args[0]), name)
            args = [self.expression(a) for a in node.args]
            if name == "length" and len(args) == 1 and args[0][1] in BUFFERS:
                return self.cast(self.emit("usize", "buffer.len", args), "u64")
            if name == "byte" and len(args) == 2 and args[0][1] in BUFFERS:
                return self.cast(self.emit("u8", "buffer.load", [args[0], self.cast(args[1], "usize")]), "u64")
            if name == "store_byte" and len(args) == 3 and args[0][1] == "mutbuf":
                self.effect("buffer.store", [args[0], self.cast(args[1], "usize"), self.cast(args[2], "u8")])
                return self.constant(0)
            if name == "fill" and len(args) == 4 and args[0][1] == "mutbuf":
                self.effect("buffer.fill_range", [args[0], self.cast(args[1], "usize"), self.cast(args[2], "usize"), self.cast(args[3], "u8")])
                return self.constant(0)
            if name == "all_bits" and len(args) == 2 and [x[1] for x in args] == ["bool", "bool"]:
                return self.emit("bool", "bool.and", args)
            if name == "any_bits" and len(args) == 2 and [x[1] for x in args] == ["bool", "bool"]:
                return self.emit("bool", "bool.or", args)
            expected, returns = self.api[name]
            if expected != [x[1] for x in args] or len(returns) != 1:
                raise ValueError("Call type mismatch: " + name + " " + repr(([x[1] for x in args], expected, returns)))
            return self.emit(returns[0], "call", args, {"function": name})
        raise ValueError("Unsupported expression: " + ast.dump(node))

    def statements(self, nodes):
        for node in nodes:
            if self.terminal:
                raise ValueError("Unreachable authoring statement")
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                names = [x.id for x in node.targets] if isinstance(node, ast.Assign) else [node.target.id]
                if node.value is None:
                    continue
                value = self.expression(node.value)
                for name in names:
                    if value[1] != self.types[name]:
                        raise ValueError("Assignment type mismatch: " + name)
                    self.state[name] = value
            elif isinstance(node, ast.Expr):
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    continue
                self.expression(node.value)
            elif isinstance(node, ast.Return):
                value = self.cast(self.expression(node.value), self.return_type)
                self.lines.append("  ret(" + value[0] + ")")
                self.terminal = True
            elif isinstance(node, ast.If):
                yes, no, join = self.label(), self.label(), self.label()
                self.branch(self.expression(node.test), yes, no)
                self.block(yes)
                self.statements(node.body)
                yes_terminal = self.terminal
                if not yes_terminal:
                    self.jump(join)
                self.block(no)
                self.statements(node.orelse)
                no_terminal = self.terminal
                if not no_terminal:
                    self.jump(join)
                if not (yes_terminal and no_terminal):
                    self.block(join)
            elif isinstance(node, ast.While) and not node.orelse:
                head, body, done = self.label(), self.label(), self.label()
                self.jump(head)
                self.block(head)
                self.branch(self.expression(node.test), body, done)
                self.block(body)
                self.loops.append((head, done))
                self.statements(node.body)
                self.loops.pop()
                if not self.terminal:
                    self.jump(head)
                self.block(done)
            elif isinstance(node, ast.Break) and self.loops:
                self.jump(self.loops[-1][1])
            elif isinstance(node, ast.Continue) and self.loops:
                self.jump(self.loops[-1][0])
            else:
                raise ValueError("Unsupported statement: " + ast.dump(node))

    def compile(self):
        self.statements(self.node.body)
        if not self.terminal:
            raise ValueError("Function does not return on every path")
        return "\n".join(self.lines + ["end"]) + "\n"


def compile_source(source, external, program="trnm_model_state_owner_rebuilt_v1"):
    nodes = ast.parse(source).body
    if any(not isinstance(n, ast.FunctionDef) for n in nodes):
        raise ValueError("Authoring input must contain functions only")
    names = [n.name for n in nodes]
    if len(names) != len(set(names)):
        raise ValueError("Duplicate authoring function")
    api = dict(external)
    for n in nodes:
        if n.name in api:
            raise ValueError("Authoring shadows original function: " + n.name)
        api[n.name] = ([a.annotation.id for a in n.args.args], [n.returns.id])
    return "hia-asm.v1 hepta.hia.program.v8 " + program + "\n" + "".join(Function(n, api).compile() for n in nodes)
