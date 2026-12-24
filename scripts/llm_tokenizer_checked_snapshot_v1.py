"""One complete v3 tokenizer check, followed by three immutable readbacks.

A point-in-time observation in the original trusted single-owner profile.
A stored snapshot grants no use and is not a future-validity cache.
"""
from dataclasses import dataclass
import hashlib

import llm_base_material as base
import llm_tokenizer_contract_v3 as v3


PROFILE = 'trnm-tokenizer-single-check-snapshot-v1'


@dataclass(frozen=True, slots=True)
class CheckedTokenizerSnapshotV1:
    """Immutable recorded bytes; decoded dictionaries are fresh caller copies."""
    contract_raw: bytes
    contract_hash: str
    state_hash: str
    profile: str = PROFILE

    def contract(self):
        return base.decode(self.contract_raw)


def checked_snapshot(tokenizer):
    """Validate actual backend/wrapper once; never reuse a previous check.

    Semantic material/state profiles and domains remain those of v3. This
    readback API is new. Composition must retain every real guard point.
    """
    if type(tokenizer) is not v3.CapturedTokenizerV3:
        raise ValueError('TOKENIZER_SNAPSHOT_V1_EXACT_V3_TYPE')
    state_hash = tokenizer.check()
    raw = tokenizer.contract_raw
    if type(raw) is not bytes:
        raise ValueError('TOKENIZER_SNAPSHOT_V1_CONTRACT_BYTES')
    contract_hash = hashlib.sha256(v3.CONTRACT_DOMAIN + raw).hexdigest()
    return CheckedTokenizerSnapshotV1(raw, contract_hash, state_hash)
