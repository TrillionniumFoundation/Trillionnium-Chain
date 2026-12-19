"""Qualification-only pipeline for independent native append frames."""
from __future__ import annotations

import os
import selectors
import struct
import time
from itertools import islice

from hia.platform.execution_state.build import identity
from hia.platform.execution_state.native_io import command, decode


def append_rows(child, op, handle, payloads, *, progress, window=32):
    """Every append keeps its ordinary wire frame and individually checked reply."""
    if op not in (3, 11) or not 1 <= window <= 32:
        raise ValueError("Invalid append pipeline")
    if child.finished or child.closed or child.buffer or child.instrumentation["trace"]:
        raise RuntimeError("Append pipeline requires an idle untraced native child")
    inputs = iter(payloads)
    count = 0
    while True:
        rows = list(islice(inputs, window))
        if not rows:
            return count
        frames = [command(op, a=handle, data=row) for row in rows]
        if any(len(frame) > 256 for frame in frames):
            raise ValueError("Qualification append frame exceeds pipeline envelope")
        wire = b"".join(frames)
        begin = time.monotonic_ns()
        offset = received = expected_written = 0
        child.attempted += len(wire)
        child.stdin_log.write(wire)
        child.selector.register(child.process.stdin, selectors.EVENT_WRITE, "stdin")
        try:
            while received < len(frames):
                left = child.deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError("Actual native child budget expired")
                while len(child.buffer) >= 8 and received < len(frames):
                    # Successful row append replies contain a header and no payload.
                    if struct.unpack_from("<Q", child.buffer)[0] != 64:
                        raise ValueError("Unexpected native append response extent")
                    if len(child.buffer) < 72:
                        break
                    expected_written += len(frames[received])
                    if offset < expected_written:
                        raise ValueError("Native append replied before its full request was written")
                    response = bytes(child.buffer[8:72])
                    del child.buffer[:72]
                    actual = decode(response)
                    child.sequence += 1
                    if actual["sequence"] != child.sequence:
                        raise ValueError("Native response sequence differs")
                    actual["elapsed_ns"] = time.monotonic_ns() - begin
                    child.commands.append({
                        "request": identity(frames[received]),
                        "response": identity(response),
                        "actual": actual,
                    })
                    received += 1
                    count += 1
                    if (actual["op"], actual["status"], actual["result"]) != (op, 0, count):
                        raise ValueError(("Native append response differs", op, count, actual))
                    progress(count)
                if received == len(frames):
                    if child.buffer or offset != len(wire):
                        raise ValueError("Unexpected trailing native append response")
                    break
                left = child.deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError("Actual native child budget expired")
                events = child.selector.select(min(left, 1.0))
                if not events and child.process.poll() is not None:
                    raise RuntimeError("Native exited before its complete append response")
                for key, _mask in events:
                    if key.data == "stdin":
                        try:
                            written = os.write(key.fileobj.fileno(), wire[offset:])
                        except BlockingIOError:
                            continue
                        if written <= 0:
                            raise RuntimeError("Nonpositive native stdin write")
                        offset += written
                        child.written += written
                        if offset == len(wire):
                            child.selector.unregister(child.process.stdin)
                    else:
                        child._read_ready(key)
            if time.monotonic() >= child.deadline:
                raise TimeoutError("Actual native child budget expired")
        except BaseException as error:
            child.failure = repr(error)
            try:
                child.selector.unregister(child.process.stdin)
            except KeyError:
                pass
            raise
