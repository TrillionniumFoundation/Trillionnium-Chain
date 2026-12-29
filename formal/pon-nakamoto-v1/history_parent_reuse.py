"""Opt-in, single-owner Python reference history import.

The ordinary Ledger and its database are authoritative. During one receive_stream
call keep at most one locally derived parent, never a peer-supplied state. No
default CLI, activation policy, on-disk format or confirmation rules change.
"""
from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
import json
from pathlib import Path
from typing import BinaryIO

from client_confirmation import receive_stream
from contract_wire import canonical, state_root, unique
from ledger import GENESIS, Ledger, require

MAX_PARENT_BYTES = 512 * 1024
MAX_PARENT_KEYS = 256


@dataclass(frozen=True)
class ImportResult:
    # The terminal receipt describes the last page, including on an exact retry.
    terminal: dict
    new_blocks: int
    reused_parents: int
    peak_retained_bytes: int


class _StreamLedger(Ledger):
    """One private owner per import. No cache references escape its lifetime."""

    def __init__(self, directory: Path, byte_limit: int):
        self._byte_limit = byte_limit
        self._previous: tuple[bytes, bytes] | None = None
        self._pending: dict | None = None
        self.new_blocks = 0
        self.reused_parents = 0
        self.peak_retained_bytes = 0
        super().__init__(directory)

    def state_at(self, tip, progress=None):
        previous, self._previous = self._previous, None
        if (previous is None or previous[0] != tip or progress is not None
                or self.active()[0] == tip):
            return super().state_at(tip, progress)
        state = json.loads(previous[1], object_pairs_hook=unique)
        require(state_root(state) == self.block(tip)[6], 'ROOT')
        self.reused_parents += 1
        return state

    def execute_application(self, parent_state, transactions, height, miner, parent_id):
        state, receipts = super().execute_application(parent_state, transactions, height, miner, parent_id)
        self._pending = state
        return state, receipts

    def admit(self, hb, txs, proof, observed_now):
        self._pending = None
        try:
            # Parent selection, work, execution, roots and commit use Ledger.admit.
            # A duplicate returns before execution and invalidates the prior hint.
            bid = super().admit(hb, txs, proof, observed_now)
            self._previous = None
            if self._pending is not None:
                self.new_blocks += 1
                if self._byte_limit and len(self._pending) <= MAX_PARENT_KEYS:
                    data = canonical(self._pending)
                    if len(data) <= self._byte_limit:
                        self._previous = (bid, data)
                        self.peak_retained_bytes = max(self.peak_retained_bytes, len(data))
            return bid
        except BaseException:
            self._previous = None
            raise
        finally:
            self._pending = None

    def close(self):
        self._previous = self._pending = None
        super().close()


def import_history(directory: Path, stream: BinaryIO, *, expected_tip: bytes,
                   observed_now: int, after: bytes = GENESIS,
                   byte_limit: int = MAX_PARENT_BYTES) -> ImportResult:
    """Run the standard offline receiver with bounded, one-use parent reuse.

    The cap applies to retained encoded state, not overall application memory.
    A zero cap selects ordinary parent reads. The caller supplies the same
    local observation time and trusted destination as the reference client.
    Interrupted imports may leave an admitted prefix. As in the CLI, ordinary
    recovery on the next open can select that locally verified prefix.
    """
    require(type(byte_limit) is int and 0 <= byte_limit <= MAX_PARENT_BYTES, 'PARENT_BYTE_LIMIT')
    with closing(_StreamLedger(directory, byte_limit)) as receiver:
        receiver.recover()
        terminal = receive_stream(receiver, stream, expected_tip=expected_tip,
                                  after=after, observed_now=observed_now)
        return ImportResult(terminal, receiver.new_blocks, receiver.reused_parents,
                            receiver.peak_retained_bytes)
