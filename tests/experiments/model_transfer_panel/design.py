"""Controlled ASCII task generator. The recording revision supplies later nonce labels."""
import hashlib
import re

ACTIONS = (("load", "store", "flush"), ("acquire", "persist", "drain"))
REGIONS = ("cedar", "hazel", "oak")
SHIFTS = ("aligned", "next", "previous", "absent")
ARMS = ("new", "replay", "continue", "masked")
VISITS = 216
REPEATS = 96
TRAIN_SEED = "controlled-operator-route-v1"


def literal(source):
    """Task-specific rule with the route dictionary supplied by the designer."""
    word = re.findall(r"\b([a-z]+)\(\);", source)
    assert len(word) == 3 and len(set(word)) == 1
    return next(ops.index(word[0]) for ops in ACTIONS if word[0] in ops)


def source(seed, stage, domain, label, index, shift):
    assert domain in (0, 1) and label in (0, 1, 2) and shift in SHIFTS
    assert (stage == "fit" and seed == TRAIN_SEED and 0 <= index < 6) or (
        stage == "extra" and re.fullmatch("[0-9a-f]{40}", seed) and 0 <= index < REPEATS)
    fields = f"{seed}/{stage}/{domain}/{label}/{index}".encode()
    tag = "item_" + hashlib.sha256(fields).hexdigest()[:20]
    region = REGIONS[(label + domain + SHIFTS.index(shift)) % 3]
    comment = "" if shift == "absent" else "// " + " ".join([region] * 6) + "\n"
    action = ACTIONS[domain][label]
    line = " ".join([action + "();"] * 3)
    return comment + "fn " + tag + "() { " + line + " }\n"


def training(domain, masked=False):
    return [(source(TRAIN_SEED, "fit", domain, label, i, "absent" if masked else "aligned"), label)
            for i in range(6) for j in range(3) for label in [(i + j) % 3]]


def later(seed):
    for d in range(2):
        for y in range(3):
            for i in range(REPEATS):
                for shift in SHIFTS:
                    yield d, y, i, shift, source(seed, "extra", d, y, i, shift)


if __name__ == "__main__":
    fit = [x for d in (0, 1) for m in (False, True) for x in training(d, m)]
    assert len({s for s, _ in fit}) == len(fit) == 72
    assert all(literal(s) == y and s.isascii() for s, y in fit)
    print("Training generator checked. No extra panel generated.")
