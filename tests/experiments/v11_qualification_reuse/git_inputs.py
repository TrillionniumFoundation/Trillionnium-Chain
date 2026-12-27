"""Read two immutable Git trees and selected literal declarations. Never import candidate code."""
import ast
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
OLD = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
NEW = "66585be5b018df47fcc005ea9cb9ef544dd3e88d"
TREES = {OLD: "61d589a3f3803d3a5d2cf4dde7c6987d912e8c51",
         NEW: "d21ed868cdca076817ba0cdb8f004fd1bcda58ed"}


def need(test, why):
    if not test:
        raise ValueError(why)


def unique(rows):
    result = dict(rows)
    need(len(rows) == len(result), "duplicate key")
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)


def packed(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode()


def same(left, right, why):
    need(packed(left) == packed(right), why)


def digest(data):
    return sha256(data).hexdigest()


def tsv(header, rows):
    return ("".join("\t".join(row)+"\n" for row in [header, *rows])).encode()


class Repository:
    def __init__(self, repo):
        self.repo = repo
        self.seen = {}
        for rev, tree in TREES.items():
            need(self.git("rev-parse", rev+"^{tree}").decode().strip() == tree, "revision "+rev)

    def git(self, *args, feed=b""):
        env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="",
                   GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0")
        return subprocess.check_output(["git", "-C", str(self.repo), *args], input=feed, env=env)

    def fetch(self, identities):
        keys = sorted(set(identities)-self.seen.keys())
        if not keys:
            return
        raw = BytesIO(self.git("cat-file", "--batch", feed=("\n".join(keys)+"\n").encode()))
        for key in keys:
            fields = raw.readline().decode().strip().split()
            need(len(fields) == 3 and fields[1] == "blob", "missing local blob "+key)
            oid, _, n = fields
            body = raw.read(int(n))
            need(len(body) == int(n) and raw.read(1) == b"\n", "short read")
            if ":" not in key:
                need(oid == key, "wrong blob")
            self.seen[key] = (oid, body)
        need(not raw.read(), "extra data")

    def blob(self, key):
        self.fetch([key])
        return self.seen[key][1]

    def old(self, path):
        return self.blob(OLD+":"+path)

    def document(self, path, rev=OLD):
        return parse(self.blob(rev+":"+path))

    def inventory(self, rev, names):
        out = {}
        for line in self.git("ls-tree", "-r", rev, "--", *sorted(names)).decode().splitlines():
            stamp, name = line.split("\t")
            mode, kind, oid = stamp.split()
            need(mode in ("100644","100755") and kind == "blob", "file type "+name)
            out[name] = (mode, oid)
        need(set(out) == set(names), "source path coverage")
        return out

    def diff(self):
        found = []
        lines = self.git("diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--raw",
                         "--no-abbrev", OLD, NEW, "--").decode().splitlines()
        for line in lines:
            stamp, path = line[1:].split("\t")
            mode, target, before, after, status = stamp.split()
            need(status in ("A","M") and target in ("100644","100755"), "delta type")
            found.append([path, status, mode, before, target, after])
        return found


class Source:
    """Decode closed data literals. No eval, imports, checker calls or proof calculations."""
    def __init__(self, data, imported=None):
        self.root = ast.parse(data)
        self.names = {x.targets[0].id: x.value for x in self.root.body if isinstance(x, ast.Assign)
                      and isinstance(x.targets[0], ast.Name)}
        self.imported = imported or {}

    def read(self, name):
        if name in self.imported:
            return self.imported[name]
        return self.value(self.names[name])

    def value(self, node):
        if isinstance(node, ast.Name):
            return self.read(node.id)
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            return [self.value(a) for a in node.elts]
        if isinstance(node, ast.Dict):
            return unique([(self.value(k), self.value(v)) for k, v in zip(node.keys, node.values)])
        if isinstance(node, ast.BinOp):
            a, b = self.value(node.left), self.value(node.right)
            if isinstance(node.op, ast.Add) and type(a) is type(b) is str:
                return a+b
            if isinstance(node.op, ast.Mult) and type(a) is str and type(b) is int and b <= 128:
                return a*b
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            if node.func.id == "frozenset" and len(node.args) == 1:
                return sorted(self.value(node.args[0]))
            if node.func.id == "route":
                fields = ["effect_scope", "reachability_observation", "profile_boundary",
                          *self.read("SOURCE_FIELDS")]
                return dict(zip(fields, [self.value(q) for q in node.args], strict=True))
        raise ValueError("unsupported declaration "+type(node).__name__)

    def result_fields(self, fields):
        fn, = [x for x in self.root.body if isinstance(x, ast.FunctionDef) and x.name == "inspect"]
        node, = [x.value for x in fn.body if isinstance(x, ast.Return)]
        need(isinstance(node, ast.Dict), "return dictionary")
        raw = {k.value: v for k, v in zip(node.keys, node.values)}
        return {name: self.value(raw[name]) for name in fields}
