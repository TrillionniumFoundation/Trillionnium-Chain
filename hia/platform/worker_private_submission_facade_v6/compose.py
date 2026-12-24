"""Compose the three complete safe entries over the frozen single custodian."""
from pathlib import Path
import json

from hia.platform.worker_private_automatic_continuation_v5 import compose as automatic_compose

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def parent_source():
    return automatic_compose.parent_source()


def modules(parent):
    paths = {
        'private_owner': ROOT / 'trillionnium/crates/trnm-worker-task-state-boundary/src/private_owner.rs',
        'custody_boundary': Path(parent),
        'pending_error_bridge': HERE.parent / 'worker_private_pending_error_bridge/adapter.rs',
        'manual_pending_error_bridge': HERE.parent / 'worker_private_manual_pending_error_bridge/adapter.rs',
        'automatic_poison_error_bridge': HERE.parent / 'worker_private_automatic_poison_error_bridge/adapter.rs',
        'private_submission_facade': HERE / 'entry.rs',
    }
    text = '\nextern crate self as trnm_worker_task_state_boundary;\n'
    for name, path in paths.items():
        text += '#[path=' + json.dumps(str(path), ensure_ascii=False) + ']\npub mod ' + name + ';\n'
    text += ('pub use custody_boundary::automatic_v5 as private_automatic_continuation;\n'
             'pub use custody_boundary::manual as private_manual_continuation;\n')
    return text.encode()
