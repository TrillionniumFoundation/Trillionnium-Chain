"""Independent second-batch review corpus; invokes complete real Rust oracles."""
import random


def relay():
    from hia.tests.test_relay_auth_preflight import RelayAuthPreflightTests, request, fields
    T = RelayAuthPreflightTests
    T.setUpClass()
    t = T("test_seeded_typed_mutations_against_original")
    try:
        rng = random.Random(0xDE08A7)
        points = [0, 1, 8, 14, 31, 127, 128, 132, 134, 159, 161, 0x167f, 0x1681,
                  0x180e, 0x1fff, 0x200b, 0x2027, 0x202a, 0x202e, 0x2030, 0x205e,
                  0x2060, 0x2fff, 0x3001, 0xfeff, 0xfffe, 0xffff, 0x10ffff]
        points += [rng.choice((rng.randrange(0xd800), rng.randrange(0xe000, 0x110000)))
                   for _ in range(160)]
        cases = []
        for point in points:
            s = chr(point)
            for name in ("task_id", "session_id", "nonce"):
                cases.append(request(values=fields(**{name: s + "x" + s})))
        for _ in range(200):
            name = rng.choice(("chain_id", "task_id", "session_id", "from", "to", "nonce", "payload_hash"))
            s = "".join(chr(rng.choice(points)) for _ in range(rng.randrange(1, 8)))
            vals = fields(**{name: s})
            cases.append(request(values=vals, expected_chain=s if name == "chain_id" else "test-chain",
                                 seq=rng.choice((0, 1, 2**64 - 1)), signature="é" * rng.randrange(125, 131)))
        got = t.compare(cases)
        print({"independent_relay_original_cases": len(cases), "native_calls": 2 * len(cases),
               "status_set": sorted(set(got)), "mismatch": False}, flush=True)
    finally:
        T.tearDownClass()
        T.doClassCleanups()


def evolution():
    from hia.tests.test_integer_evolution_binding import IntegerEvolutionBinding, operation, COEFFICIENTS
    T = IntegerEvolutionBinding
    T.setUpClass()
    t = T("test_full_original_producer_for_every_target_rank_and_maximum_operation_budget")
    try:
        rng = random.Random(0xE0B9A7)
        source = []
        for _ in range(24):
            selected = sorted(rng.sample(range(5), rng.randrange(1, 4)))
            ops = [operation(target, rng.choice((1, 2)), a=rng.choice((-27, -11, -1, 1, 13, 29)),
                             b=rng.choice((-5, -1, 1, 7)), row=rng.randrange(3), column=rng.randrange(257))
                   for target in selected]
            if sum(op[1] for op in ops) > 3:
                continue
            coefficients = [rng.randrange(-1000, 1001) for _ in range(COEFFICIENTS)]
            source.append(t.base(ops, coefficients=coefficients, mask=rng.randrange(1, 8),
                                 parent_mask=rng.randrange(1, 8), round_number=rng.getrandbits(64)))
        valid, _ = t.produced(source)
        cases = list(valid)
        for _ in range(420):
            raw = bytearray(rng.choice(valid))
            for _ in range(rng.randrange(1, 4)):
                at = rng.randrange(len(raw))
                raw[at] ^= rng.randrange(1, 256)
            cases.append(bytes(raw))
        for raw in valid:
            cases.extend((raw[:-1], raw + b"\0"))
        expected = t.reference_cases(cases, check=True)
        t.compare(cases, expected=expected)
        print({"independent_evolution_original_cases": len(cases), "native_calls": 2 * len(cases),
               "status_set": sorted({r[0] for r in expected}), "mismatch": False}, flush=True)
    finally:
        T.tearDownClass()
        T.doClassCleanups()


relay()
evolution()
