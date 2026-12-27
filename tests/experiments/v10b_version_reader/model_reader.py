"""Optional single-owner consumer for an externally pinned, unchanged pair of releases."""
from dataclasses import dataclass
from time import perf_counter_ns
from types import MappingProxyType

COLUMNS,ROWS=257,3


@dataclass(frozen=True,slots=True)
class Binding:
    network: bytes
    family: bytes
    release: bytes
    artifact: bytes

    def __post_init__(self):
        if not all(type(k) is bytes and len(k)==32 for k in
                   (self.network,self.family,self.release,self.artifact)):
            raise ValueError("expected public identifiers")


@dataclass(frozen=True,slots=True)
class _Prepared:
    enabled: tuple
    matrices: tuple


def _prepare(values,mask):
    # Input comes exclusively from the original canonical ILM3 decoder.
    if type(values) is not tuple or len(values)!=3855:
        raise ValueError("immutable coefficients required")
    return _Prepared(tuple(i for i in range(3) if mask&(1<<i)),
                     tuple(values[i*771:(i+1)*771] for i in range(5)))


def _score(enabled,matrices,rows,require):
    result = []
    for features in rows:
        require(len(features) == COLUMNS and all(type(x) is int and -8 <= x <= 8 for x in features)
                and features[-1] == 8, 'MODEL_EVIDENCE_TASK')
        def logits(matrix):
            return [sum(w * x for w, x in zip(matrix[i * COLUMNS:(i + 1) * COLUMNS], features))
                    for i in range(ROWS)]
        router = logits(matrices[1])
        slot = max(enabled, key=router.__getitem__)
        output = [a + b for a, b in zip(logits(matrices[0]), logits(matrices[2 + slot]))]
        result.append(max(range(3), key=output.__getitem__))
    return result


class Reader:
    """Synchronous. Open from canonical bytes every time. Never reload a prepared object."""
    __slots__=("_oracle","_entries","_prepared","_times")

    def __init__(self,oracle,bindings,paths,prepared,clock=perf_counter_ns):
        if len(bindings)!=2 or len(paths)!=2 or any(type(k) is not Binding for k in bindings):
            raise ValueError("two externally approved bindings")
        if (bindings[0].network!=bindings[1].network or bindings[0].family!=bindings[1].family or
                bindings[0].release==bindings[1].release):
            raise ValueError("expected two versions of the same family")
        begin=clock()
        raw=tuple(p.read_bytes() for p in paths)
        read=clock()
        decoded=[]
        for record,data in zip(bindings,raw,strict=True):
            values,mask=oracle.decode_model(data,record.family)
            if oracle.artifact(record.family,values,mask)!=record.artifact:
                raise ValueError("artifact mismatch")
            decoded.append((values,mask))
        checked=clock()
        entries={key:_prepare(*item) if prepared else item
                 for key,item in zip(bindings,decoded,strict=True)}
        self._oracle=oracle
        self._prepared=prepared
        self._entries=MappingProxyType(entries)
        clock_end=clock()
        self._times=(read-begin,checked-read,clock_end-checked)

    @property
    def times(self):
        return self._times

    @property
    def closed(self):
        return self._entries is None

    def predict(self,key,rows):
        if self.closed:
            raise RuntimeError("closed reader")
        model=self._entries[key]
        if self._prepared:
            return _score(model.enabled,model.matrices,rows,self._oracle.require)
        return self._oracle.predictions(*model,rows)

    def close(self):
        self._entries=None
        self._oracle=None
