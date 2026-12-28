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


def assemble(view, choice, *, approve, limit, pair, serial, chunk, exchange, prefix=None,
             fetch_page=None):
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
    options = {} if fetch_page is None else {"fetch": fetch_page}
    for start, stop in ranges:
        receipts.append(view.read(start, stop, pair=pair, serial=serial, chunk=chunk,
                                  exchange=exchange, write=buf.write, **options))
    model = buf.getvalue()
    _need(len(model) == n+b-a and sha256(model).hexdigest() == choice.model)
    _need(approve(view.epoch, choice) is True)
    return Assembly(view.epoch, model, n if prefix is not None else 0, tuple(receipts))


@dataclass(frozen=True)
class RowUpdate:
    """Ordered pairs (destination row number, source directory byte offset)."""
    directory: str
    parent: str
    result: str
    row_size: int
    changes: tuple


def update_rows(view, before, update, *, approve, limit, pair, serial, chunk, exchange,
                fetch_page=None):
    """Apply fixed-width rows to an immutable parent. Check both complete byte strings.

    The caller controls encoding, numerical profile, model identity and any
    publication. The parent is neither modified nor implicitly retained.
    """
    _need(type(update) is RowUpdate and update.directory == view.pin)
    width = update.row_size
    _need(type(before) is bytes and type(limit) is int and 0 < len(before) <= limit)
    _need(type(width) is int and width > 0 and len(before) % width == 0)
    _need(type(update.changes) is tuple and 0 < len(update.changes) <= len(before)//width)
    previous = -1
    for item in update.changes:
        _need(type(item) is tuple and len(item) == 2)
        pos, offset = item
        _need(type(pos) is int and previous < pos < len(before)//width)
        _need(type(offset) is int and 0 <= offset <= view.size-width)
        previous = pos
    _need(approve(view.epoch, update) is True)
    _need(sha256(before).hexdigest() == update.parent)
    result = bytearray(before)
    pair = tuple(pair)
    receipts = []
    options = {} if fetch_page is None else {"fetch": fetch_page}
    for pos, offset in update.changes:
        row = BytesIO()
        receipt = view.read(offset, offset+width, pair=pair, serial=serial, chunk=chunk,
                            exchange=exchange, write=row.write, **options)
        _need(row.tell() == width == receipt.delivered)
        result[pos*width:(pos+1)*width] = row.getvalue()
        receipts.append(receipt)
    model = bytes(result)
    _need(sha256(model).hexdigest() == update.result)
    _need(approve(view.epoch, update) is True)
    return Assembly(view.epoch, model, len(before)-width*len(update.changes), tuple(receipts))
