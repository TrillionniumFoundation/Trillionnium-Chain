"""Offline 129-block checkpoint continuation. Uses existing public development fixtures."""
from contextlib import closing
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from client_confirmation import confirmations, history_pages
from contract_wire import canonical, state_root, unique
from history_parent_reuse import import_history
from ledger import Ledger
from test_history_page_size import populate


def check(root):
    with closing(Ledger(root/'producer')) as producer:
        blocks, requests, now = populate(producer, 129)
        pages = list(history_pages(producer, blocks[-1], blocks_per_page=16))
        assert len(pages) == 9
        # Cross the stored checkpoint with one uninterrupted import.
        result = import_history(root/'consumer', BytesIO(b'\n'.join(pages)+b'\n'),
                                expected_tip=blocks[-1], observed_now=now)
        assert result.new_blocks == 129 and result.reused_parents == 128
        assert result.terminal['requested_tip_active']
        with closing(Ledger(root/'consumer')) as consumer:
            assert consumer.recover() == blocks[-1]
            assert consumer.read_active()[2] == producer.read_active()[2]
            assert all(consumer.block(bid) == producer.block(bid) for bid in blocks)
            # The unchanged reader must reconstruct the inactive height-128 state.
            checkpoint = consumer.db.execute('SELECT state FROM snapshots WHERE block=?',
                                             (blocks[128],)).fetchone()[0]
            snapshot = json.loads(checkpoint, object_pairs_hook=unique)
            assert state_root(snapshot) == consumer.block(blocks[128])[6]
            assert consumer.state_at(blocks[128]) == snapshot == producer.state_at(blocks[128])
            replies = []
            for offset in range(0, len(requests), 256):
                replies.extend(confirmations(consumer, requests[offset:offset+256], observed_now=now))
            assert len(replies) == len(requests)
            assert all(not r['execution_authority'] and not r['finalized'] for r in replies)
            assert [r['status'] for r in replies] == [
                'confirmed' if blocks.index(bid)+6 <= 129 else 'included' for _, bid in requests]
            return dict(blocks=result.new_blocks, reused=result.reused_parents,
                        peak_retained_bytes=result.peak_retained_bytes,
                        transfers=len(requests), confirmed=sum(r['status']=='confirmed' for r in replies),
                        tip=blocks[-1].hex(), checkpoint=blocks[128].hex(),
                        checkpoint_root=state_root(snapshot).hex(),
                        state_root=consumer.block(blocks[-1])[6].hex(),
                        reply_sha256=sha256(canonical(replies)).hexdigest(),
                        pages=list(map(len,pages)), reopened=True, all_blocks_equal=True,
                        public_tps=None, production=False)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    with TemporaryDirectory() as folder:
        print(json.dumps(check(Path(folder)), indent=2))
