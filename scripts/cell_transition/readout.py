"""Assemble a bounded small model from one approved HCX1 view and one readout."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO


def _need(condition):
    if not condition:
        raise ValueError("expected an approved complete model and directory selection")


@dataclass(frozen=True)
class Selection:
    directory: str
    prefix_size: int
    start: int
    stop: int
    model: str


@dataclass(frozen=True)
class Assembly:
    epoch: int
    model: bytes
    reused: int
    receipts: tuple


def assemble(view, choice, *, approve, limit, pair, serial, chunk, exchange, prefix=None):
    """Return complete bytes after the model pin and current approval both match.

    The caller manages reader scope, prefix lifetime, transport, source and
    release authorization. No model or prefix is implicitly retained here.
    """
    _need(type(choice) is Selection and choice.directory == view.pin)
    n, a, b = choice.prefix_size, choice.start, choice.stop
    _need(all(type(x) is int for x in (n, a, b, limit)))
    _need(0 < n <= a < b <= view.size and n+b-a <= limit)
    _need(prefix is None or (type(prefix) is bytes and len(prefix) == n))
    _need(approve(view.epoch, choice) is True)
    pair = tuple(pair)
    buf = BytesIO()
    receipts = []
    if prefix is not None:
        buf.write(prefix)
        ranges = [(a, b)]
    elif a == n:
        ranges = [(0, b)]
    else:
        ranges = [(0, n), (a, b)]
    for start, stop in ranges:
        receipts.append(view.read(start, stop, pair=pair, serial=serial, chunk=chunk,
                                  exchange=exchange, write=buf.write))
    model = buf.getvalue()
    _need(len(model) == n+b-a and sha256(model).hexdigest() == choice.model)
    _need(approve(view.epoch, choice) is True)
    return Assembly(view.epoch, model, n if prefix is not None else 0, tuple(receipts))
