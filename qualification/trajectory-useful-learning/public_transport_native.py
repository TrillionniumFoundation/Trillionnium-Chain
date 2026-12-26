"""Numerical interfaces for the public three-class transport experiment."""
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

import hia_full_residual_probe as hrv
import hia_residual_probe as loader
from public_transport_source import HERE, PLAN, canonical, digest, require

Q = 1 << 24
N = 65
SIZE = N*(N+1)//2 + 3*N
BINS = dict(head_contract_merge="1f5098568cffbb3c0de96063686229b9d1fd921517a3d015c1584b7f943e84fe",
            replay="08938b55fdc4cd150ac7282fdc2bee10c6bd20c74a0484af0afcdd3072855b35")
KERNEL = "396db997536ab629f1def8faa6f788df72bcf55c0146180f6bb28e0e6a4e28f1"
SCHEMA = "trnm.public.cell-transport.v1"
ACTIONS = {"visibility": ["public", "restricted", "implicit"],
           "codec": ["zlib9", "bzip9", "xz0"]}


def contract(kind):
    tags = {"encoder":"identity-binary", "feature_schema":kind, "normalization":"binary-one",
            "target_units":"one-hot", "objective":"unit-sse", "prior":"ridge-four-bias-included"}
    pins = {k+"_digest":digest(canonical([SCHEMA, PLAN, k, v])) for k,v in tags.items()}
    return dict(**pins, generation=1, feature_width=64, action_ids=ACTIONS[kind])


def identity(kind):
    c = contract(kind)
    data = bytearray(b"hepta.head-learning.q24.unit-weight.bias-one.v1\0")
    for field in ("encoder", "feature_schema", "normalization", "target_units", "objective", "prior"):
        data.extend(bytes.fromhex(c[field+"_digest"]))
    data.extend(struct.pack(">QQQ", 1, 64, 3))
    for action in c["action_ids"]:
        data.extend(struct.pack(">Q",len(action)))
        data.extend(action.encode())
    return digest(data)


def observations(rows):
    require(0 < len(rows) < 32768, "size")
    require(all(type(x) is bytes and len(x)==64 and max(x)<=1 and type(v) is int and 0<=v<3
                for x,v in rows), "feature or target")
    x = np.array([list(raw)+[1] for raw,_ in rows], dtype=np.int64)
    y = np.eye(3,dtype=np.int64)[[v for _,v in rows]]
    return np.vstack((x.T@x, y.T@x))


def execute(folder, name, request):
    binary = folder/name
    require(digest(binary.read_bytes())==BINS[name], "unexpected Rust executable: "+name)
    proc = subprocess.run([str(binary)],input=canonical(request),capture_output=True,timeout=90,check=True)
    require(not proc.stderr, "native diagnostics")
    return json.loads(proc.stdout)


def moments(folder, kind, rows):
    expected = observations(rows)
    values = [dict(sample_id=digest(canonical([SCHEMA,kind,i,x.hex(),y])),
                   features_q24=[v*Q for v in x],targets_q24=[int(j==y)*Q for j in range(3)])
              for i,(x,y) in enumerate(rows)]
    shard = dict(contract=contract(kind), rows=values)
    reply = execute(folder, "head_contract_merge", [shard])
    require(reply["profile"]=="hepta.head-learning.moments.q48.v1" and
            reply["contract_digest"]==identity(kind) and reply["sample_count"]==len(rows),
            "stats contract")
    values = reply["gram_q48_decimal"]+reply["rhs_q48_decimal"]
    require(values==[str(int(v)*Q**2) for v in expected.ravel()], "Q48 mismatch")
    return np.array([int(v)//Q**2 for v in values], dtype=np.int64).reshape(N+3,N)


def validate(matrix, limit=64):
    require(isinstance(matrix,np.ndarray) and matrix.shape==(N+3,N) and
            matrix.dtype==np.int64, "shape")
    g, r = matrix[:N], matrix[N:]
    n = int(g[-1,-1])
    require(1<=n<=limit and 0<=matrix.min() and matrix.max()<=n, "range")
    require(np.array_equal(g,g.T) and np.array_equal(g.diagonal(),g[-1]) and
            np.array_equal(r.sum(axis=0),g[-1]), "binary support")
    require((g<=g[-1]).all() and (g >= g[-1,None,:]+g[-1,:,None]-n).all() and
            (r<=r[:,[-1]]).all(), "inconsistent margins")


def compact(matrix):
    validate(matrix)
    data = np.concatenate([matrix[:N][np.triu_indices(N)],matrix[N:].ravel()]).astype(np.uint8)
    require(data.size==SIZE, "packed length")
    return data.tobytes()


def restore(raw):
    require(type(raw) is bytes and len(raw)==SIZE, "matrix length")
    a = np.frombuffer(raw, dtype=np.uint8)
    matrix = np.empty((N+3,N), dtype=np.int64)
    i,j = np.triu_indices(N)
    matrix[i,j] = matrix[j,i] = a[:-3*N]
    matrix[N:] = a[-3*N:].reshape(3,N)
    validate(matrix)
    return matrix


def solve(matrix):
    # Preserve the established two-output exact solver, cross-check its repeated coordinate.
    from public_transfer_math import solve as exact
    validate(matrix,32767)
    lhs = (matrix[:N]+4*np.eye(N,dtype=np.int64)).tolist()
    rhs = matrix[N:].T*Q
    a,b = exact(lhs,rhs[:,:2].tolist())
    c,d = exact(lhs,rhs[:,1:].tolist())
    require(b==c, "shared solve discrepancy")
    head = [a,b,d]
    require(np.array_equal(np.rint(np.linalg.solve(lhs,rhs)).T,head), "float discrepancy")
    return head


def replay(folder, kind, head, features):
    require(features and all(type(x) is bytes and len(x)==64 and max(x)<=1 for x in features),
            "score inputs")
    values = []
    for start in range(0,len(features),2048):
        xs = features[start:start+2048]
        packet = dict(encoder=contract(kind)["encoder_digest"],rows=head,
                      features=[[v*Q for v in x] for x in xs])
        observed = execute(folder, "replay", packet)["logits"]
        expected = [[sum(w*v for w,v in zip(row,x+b"\1",strict=True)) for row in head] for x in xs]
        require(observed==expected, "native scores")
        values.extend(observed)
    return [max(range(3), key=row.__getitem__) for row in values], digest(canonical(values))


def verify_hia(toolchain, compiler, cases):
    source = (HERE/"head_residual_q72_d65.hepta").read_bytes()
    require(digest(source)==KERNEL, "HRV1 source")
    _, executable, _ = loader.pinned_source(HERE.parents[1], toolchain.resolve(), compiler)
    checks = []
    for label,(matrix,head) in cases.items():
        validate(matrix,32767)
        case = hrv.make_case(label, (matrix[:N]*Q**2).tolist(),(matrix[N:]*Q**2).tolist(),
                             head,[[0]*N for _ in range(3)],4*Q,"public transport experiment")
        independently = np.array(head)@(matrix[:N]+4*np.eye(N,dtype=np.int64))-Q*matrix[N:]
        require([int(x)*Q**2 for x in independently.ravel()]==case["residues"],"HRV1 scaling")
        wrong = next(x for x in hrv.refusal_cases(case) if x["name"]=="last-coordinate-claim-differs")
        wrong["name"] = "altered-"+label
        checks.extend([case,wrong])
    with TemporaryDirectory() as tmp:
        library,build = loader.build_kernel(source,executable,Path(tmp))
        require(not build["fallback_used"] and not build["python_emitter_used"], "native backend")
        request = dict(library=str(library),artifact_sha256=build["artifact_sha256"],cases=[
            dict(name=c["name"],wire_hex=c["wire"].hex(),output_capacity=c["output_capacity"],
                 scratch_capacity=c["scratch_capacity"],coordinate_count=3*N) for c in checks])
        proc = subprocess.run([sys.executable,"-I","-S","-B",hrv.__file__,"--native-worker"],
                              input=canonical(request),capture_output=True,check=True,timeout=90)
        data = json.loads(proc.stdout)
        require(not proc.stderr and not data["hepta_modules_loaded"] and
                data["artifact_sha256"]==build["artifact_sha256"], "HRV1 execution identity")
    summary, elapsed = {},0
    for c,y in zip(checks,data["cases"],strict=True):
        require(y["abi_status"]==0 and y["status"]==c["expected_status"] and y["name"]==c["name"]
                and y["input_and_guards_unchanged"] and y["scratch_suffix_unchanged"], "native guard")
        expected = b"" if y["status"] else hrv.pack128(c["residues"])
        require(bytes.fromhex(y["output_hex"])==expected.ljust(c["output_capacity"],b"\xa5"),
                "native output")
        summary[c["name"]] = dict(status=y["status"],coordinates=len(expected)//16,
                                  vector=digest(expected),frame=digest(c["wire"]))
        elapsed += y["native_call_wall_ns"]
    return dict(kernel=KERNEL,compiler=loader.COMPILER_SHA256,build=build,results=summary), elapsed
