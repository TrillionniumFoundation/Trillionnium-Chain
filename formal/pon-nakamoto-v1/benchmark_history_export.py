"""Compare history encoding with the fixed main implementation on one development ledger.

Usage: python3 -B benchmark_history_export.py /path/to/original/client_confirmation.py [--full-blocks]
Output describes this local Python process only. No public throughput is estimated.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

import client_confirmation as candidate
from ledger import GENESIS, Ledger
from test_history_page_size import populate

BASE_COMMIT = '660e56ddb933c9a30740599d86ea932d07dc6f5e'
BASE_DIGEST = 'a8c8af074104959eafdb1b077a541198beecfe402549cc43711cb2dbf84e0f22'


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def load_original(source_path, directory):
    original = source_path.read_bytes()
    if sha(original) != BASE_DIGEST:
        raise ValueError('expected pinned main client_confirmation.py')
    local = directory / 'baseline.py'
    local.write_bytes(original)
    spec = importlib.util.spec_from_file_location('baseline', local)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(ok):
    if not ok:
        raise AssertionError('history export parity failed')


def measure_export(module, source, tip, width):
    wall, cpu = perf_counter_ns(), process_time_ns()
    pages = list(module.history_pages(source, tip, blocks_per_page=width))
    return pages, [perf_counter_ns() - wall, process_time_ns() - cpu]


def run(original_file, full_blocks):
    if any(key.startswith('TRNM_NATIVE_') and value for key, value in os.environ.items()):
        raise ValueError('run without native overrides')
    report = dict(schema='local-history-encoding-1', base_commit=BASE_COMMIT,
                  baseline_sha256=BASE_DIGEST,
                  candidate_sha256=sha(Path(candidate.__file__).read_bytes()),
                  python=platform.python_version(), platform=platform.machine(),
                  qualified_tps=None, live_network=False, activation=False,
                  scope='single process, Python ledger, synthesized development transfers, logical clock',
                  timing_columns=['wall_ns', 'process_cpu_ns'], full_blocks=full_blocks,
                  blocks=16 if full_blocks else 48, exports={})
    with TemporaryDirectory() as private:
        root = Path(private)
        original = load_original(original_file, root)
        modules = {'main': original, 'candidate': candidate}
        source = Ledger(root / 'producer')
        try:
            ids, queries, now = populate(source, report['blocks'], full_blocks=full_blocks)
            tip = ids[-1]
            state = source.read_active()[2]
            report.update(transfers=len(queries), tip=tip.hex(), state_root=source.block(tip)[6].hex())
            check(len(set(tx for tx, _ in queries)) == len(queries))
            orders = [('main', 'candidate'), ('candidate', 'main')] * 4
            report['orders'] = orders
            for width in (1, 4, 16):
                pages = list(original.history_pages(source, tip, blocks_per_page=width))
                check(pages == list(candidate.history_pages(source, tip, blocks_per_page=width)))
                check(all(len(p) <= original.MAX_PAGE_BYTES for p in pages))
                if width == 16 and full_blocks:
                    check(len(pages) > 1)
                rows = {key: [] for key in modules}
                for order in orders:
                    for name in order:
                        current, cost = measure_export(modules[name], source, tip, width)
                        check(current == pages)
                        rows[name].append(cost)
                report['exports'][width] = dict(page_count=len(pages), total_bytes=sum(map(len, pages)),
                    page_sha256=[sha(page) for page in pages], measurements=rows,
                    medians={arm: list(map(median, zip(*values))) for arm, values in rows.items()})
            # Keep sender-only timing separate from the full verified receiver pass.
            # The original and proposed iterators produced exactly these same bytes.
            stream = list(candidate.history_pages(source, tip, blocks_per_page=16))
            target = Ledger(root / 'fresh_receiver')
            try:
                cursor = GENESIS
                wall, cpu = perf_counter_ns(), process_time_ns()
                for p in stream:
                    result = original.receive_page(target, p, expected_tip=tip, after=cursor, observed_now=now)
                    cursor = bytes.fromhex(result['next_after'])
                imported = [perf_counter_ns()-wall, process_time_ns()-cpu]
                check(cursor == tip and target.read_active()[2] == state)
                rows = []
                for offset in range(0, len(queries), 256):
                    rows.extend(original.confirmations(target, queries[offset:offset+256],
                                                       observed_now=now))
                check(all(not row['finalized'] and not row['execution_authority'] for row in rows))
                check(all(row['status']==('confirmed' if ids.index(bid) + 6 <= report['blocks'] else 'included')
                          for row, (_, bid) in zip(rows, queries)))
                check(len(rows)==len(queries))
                report['receiver'] = dict(import_only=imported, state_match=True,
                    confirmed=sum(row['status']=='confirmed' for row in rows),
                    included_only=sum(row['status']=='included' for row in rows))
            finally:
                target.close()
        finally:
            source.close()
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('--full-blocks', action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(args.original, args.full_blocks), indent=2))
