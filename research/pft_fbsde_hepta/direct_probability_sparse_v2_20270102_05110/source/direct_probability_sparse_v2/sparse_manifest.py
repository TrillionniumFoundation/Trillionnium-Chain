"""Read the entire vocabulary mapping; byte validity is not semantic trust."""
import base64
import binascii
from common_dyadic_heat_v1.heat_independent_budget import require_budget
from .sparse_types import VOCAB_SCHEMA, MAX_VOCAB_BYTES
from .sparse_codec import keys, small, load_object


def verify_vocabulary_bytes(raw, encoder, vocabulary_size, expected_sha, budget):
    b = require_budget(budget)
    obj, digest = load_object(raw, MAX_VOCAB_BYTES, b, "vocabulary",
                              maximum_bytes=MAX_VOCAB_BYTES)
    keys(obj, ("schema", "encoder_sha256", "vocabulary_size", "entries"), b, "vocabulary")
    b.require(digest == expected_sha and obj["schema"] == VOCAB_SCHEMA and
              obj["encoder_sha256"] == encoder and type(obj["vocabulary_size"]) is int and
              obj["vocabulary_size"] == vocabulary_size,
              "sparse_vocabulary_binding", "vocabulary", "actual complete source identity")
    entries = obj["entries"]
    b.require(type(entries) is list and len(entries) == vocabulary_size,
              "sparse_vocabulary_coverage", "entries", "complete ID range")
    decoded_bytes = 0
    for index, item in enumerate(entries):
        keys(item, ("id", "token_bytes_base64", "role"), b, "vocabulary.entry")
        small(item["id"], index, index, b, "vocabulary.id")
        b.require(item["role"] in ("ordinary", "special"),
                  "sparse_vocabulary_role", "role", "declared role only")
        token = item["token_bytes_base64"]
        b.require(type(token) is str and token.isascii() and len(token) <= 4096,
                  "sparse_vocabulary_token", "token_bytes_base64", "bounded ASCII")
        b.start("vocabulary_base64_decode", 8)
        try:
            decoded = base64.b64decode(token, validate=True)
        except (ValueError, binascii.Error):
            b.fail("sparse_vocabulary_base64", "token", "invalid base64")
        b.finish("vocabulary_base64_decode", None)
        b.start("vocabulary_base64_encode", 8)
        canonical = b.finish("vocabulary_base64_encode", base64.b64encode(decoded).decode("ascii"))
        b.require(canonical == token, "sparse_vocabulary_base64", "token", "canonical padding/bits")
        decoded_bytes = b.add(decoded_bytes, len(decoded))
    return {"vocabulary_manifest_sha256": digest, "covered_ids": vocabulary_size,
            "actual_bytes": len(raw), "decoded_token_bytes": decoded_bytes,
            "token_mapping_bytes_verified": True, "tokenizer_behavior_authenticated": False,
            "encoder_semantics_authenticated": False, "semantic_claims_authenticated": False}
