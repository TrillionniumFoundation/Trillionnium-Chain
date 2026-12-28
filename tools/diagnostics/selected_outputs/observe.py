"""Offline observation of a released pen batch. No signer, sponsor or ledger."""
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "reference/formal/pon-nakamoto-v1"))
from contract_wire import H, NETWORK, PARAMETER_HASH
from inference_receipt import receipt, verify


def fields(generation, pin, head, features, output):
    if generation not in range(1, 5) or len(pin) != 64 or len(head) != 32:
        raise ValueError("release")
    model = H("pen-local-model-v1", pin)
    request = H("pen-local-request-v1", head, bytes([generation]), model, features)
    return dict(network=NETWORK.hex(), parameters=PARAMETER_HASH.hex(),
                provider=H("pen-local-simulator-v1").hex(),
                quota=H("pen-local-quota-v1").hex(),
                model=model.hex(), request=request.hex(), units=8, provider_nonce=generation,
                input=features.hex(), output=output.hex())


def observe(mode, message):
    if len(message) < 101 or message[:4] != b"PNO1":
        raise ValueError("fixture")
    release = (message[4], message[5:69], message[69:101])
    body = message[101:]
    if mode == "encode" and len(body) == 128 + 984:
        return receipt(fields(*release, sha256(body[:128]).digest(), sha256(body[128:]).digest()))
    if mode == "compare" and 64 < len(body) <= 64 + 2048:
        return verify(body[64:], fields(*release, body[:32], body[32:64]))
    raise ValueError("input size or mode")


if __name__ == "__main__":
    sys.stdout.buffer.write(observe(sys.argv[1], sys.stdin.buffer.read(2214)))
