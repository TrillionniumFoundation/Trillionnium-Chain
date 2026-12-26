"""A one-shot shared application-byte serializer for the experiment's own local workers."""
from collections import deque
import contextlib
import select
import socket
import threading
import time

IP = "127.0.0.1"
BUFFER = 512*1024
BURST = 16*1024
NS = 10**9


class Relay:
    def __init__(self, sources, rate):
        if len(sources) not in (1, 2) or not all(0 < p < 65536 for p in sources):
            raise ValueError("active local fixture providers")
        self.rate = rate
        self.stack = contextlib.ExitStack()
        self.inlets = {}
        self.ports = []
        self.rows = []
        self.error = self.receipt = None
        for number, port in enumerate(sources):
            listener = self.stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_STREAM))
            listener.bind((IP, 0))
            listener.listen(1)
            self.inlets[listener] = number
            self.ports.append(listener.getsockname()[1])
            self.rows.append({"provider": port, "relay": self.ports[-1],
                              "admitted": [0, 0], "sent": [0, 0], "segments": [0, 0]})
        self.worker = threading.Thread(target=self.run)
        self.worker.start()

    def run(self):
        try:
            with self.stack:
                self.receipt = self.forward()
        except BaseException as e:
            self.error = e

    def finish(self):
        self.worker.join(timeout=65)
        if self.worker.is_alive():
            raise TimeoutError("bounded relay")
        if self.error is not None:
            raise self.error
        return self.receipt

    def forward(self):
        channels, pending = {}, deque()
        speed = self.rate * 1048576
        accounted = peak = queued = late = 0
        first = cursor = last = None
        cpu = time.thread_time_ns()
        deadline = time.monotonic_ns()+60*NS
        while self.inlets or channels or pending:
            now = time.monotonic_ns()
            if now >= deadline:
                raise TimeoutError("original relay interval")
            while pending and pending[0][0] <= now:
                due, payload, output, idx, direction = pending.popleft()
                if payload:
                    output.sendall(payload)
                    last = time.monotonic_ns()
                    late = max(late, last-due)
                    self.rows[idx]["sent"][direction] += len(payload)
                    queued -= len(payload)
                else:
                    output.shutdown(socket.SHUT_WR)
                now = time.monotonic_ns()
            if not self.inlets and not channels and not pending:
                break
            ready = list(self.inlets)
            if queued < BUFFER:
                ready.extend(channels)
            wait = 0.25 if not pending else max(0, (pending[0][0]-now)/NS)
            for fd in select.select(ready, [], [], wait)[0]:
                if fd in self.inlets:
                    idx = self.inlets.pop(fd)
                    child, address = fd.accept()
                    self.stack.enter_context(child)
                    if address[0] != IP:
                        raise ValueError("loopback required")
                    upstream = self.stack.enter_context(socket.create_connection(
                        (IP, self.rows[idx]["provider"]), timeout=3))
                    fd.close()
                    for s in (child, upstream):
                        s.settimeout(3)
                        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    channels[child] = (upstream, idx, 0)
                    channels[upstream] = (child, idx, 1)
                    self.rows[idx].update(client=address[1], uplink=upstream.getsockname()[1])
                    continue
                if queued == BUFFER:
                    continue
                output, idx, direction = channels[fd]
                packet = fd.recv(min(BURST, BUFFER-queued))
                stamp = time.monotonic_ns()
                if not packet:
                    del channels[fd]
                    pending.append((max(stamp, cursor or stamp), b"", output, idx, direction))
                    continue
                if first is None:
                    first = cursor = stamp
                debit = (len(packet)*NS+speed-1)//speed if speed else 0
                cursor = max(stamp, cursor)+debit
                accounted += debit
                self.rows[idx]["admitted"][direction] += len(packet)
                self.rows[idx]["segments"][direction] += 1
                queued += len(packet)
                peak = max(peak, queued)
                pending.append((cursor, packet, output, idx, direction))
        if queued or any(row["admitted"] != row["sent"] for row in self.rows):
            raise ValueError("incomplete relay")
        return {"flows": self.rows, "host": IP, "rate": self.rate, "peak_bytes": peak,
                "start_ns": first, "end_ns": last, "charge_ns": accounted,
                "idle_ns": cursor-first-accounted, "last_overrun_ns": last-cursor,
                "maximum_overrun_ns": late, "cpu_ns": time.thread_time_ns()-cpu}
