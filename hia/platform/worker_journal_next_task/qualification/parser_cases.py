"""Retained raw state inputs and reproducible syntax/number boundary corpus.

Only the original Rust derive decides expected results. This module constructs
inputs and never interprets them as a replacement JSON semantic oracle.
"""
from pathlib import Path
import hashlib
import json
import random

STATE_CASES_SHA256 = '63709d9e0bbc9471d876636a39edcff4787d3425d440bffff9bb1cf1b4f674cc'


def retained():
    raw = Path(__file__).with_name('state_cases.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != STATE_CASES_SHA256:
        raise ValueError('Retained original state input corpus changed')
    rows = json.loads(raw)
    if len(rows) != 1164 or len({row['name'] for row in rows}) != 1164:
        raise ValueError('Complete retained parser input roster required')
    result = []
    for row in rows:
        data = bytes.fromhex(row['input_hex'])
        if row['bytes'] != len(data):
            raise ValueError('Retained raw parser input length differs')
        result.append(('retained-' + row['name'], data))
    return result


def extended():
    inputs = {}


    def add(label, value):
        inputs.setdefault(value, label)


    tokens = [b'null', b'true', b'false', b'-0', b'-1', b'0', b'1', b'01', b'-', b'1.',
              b'1e', b'1e+', b'1e-', b'1e9999999999999999', b'0e9999999999999999',
              b'1e-9999999999999999', b'18446744073709551615', b'18446744073709551616',
              b'1.7976931348623157e308', b'1.7976931348623159e308', b'2.2250738585072014e-308',
              b'"x"', b'"\\u0041"', b'"\\ud800"', b'"\\udc00"', b'"\\ud800\\udfff"',
              b'"\xff\\uZZZZ"', b'"\xff\\q"', b'"\xffx"', b'"\\u00"', b'"\\u000q"',
              b'"a\n"', b'"\xe2\x82\xac"', b'[]', b'{}', b'[1,]', b'{"x":1,}',
              b'[[[]]]', b'{"a":[0,{"b":"\\ud800"}]}']
    for i, token in enumerate(tokens):
        for j, raw in enumerate((token, b'[' + token + b']', b'{"last_task_id":' + token + b'}',
                                b'{"x":' + token + b',"last_task_id":7}',
                                b'{"last_task_id":7,"x":' + token + b'}')):
            for end in range(len(raw) + 1):
                add('truncation-%d-%d-%d' % (i, j, end), raw[:end])
            for tail in (b'\n', b'\r\t ', b'0', b',', b'}', b'\xff'):
                add('suffix-%d-%d-%s' % (i, j, tail.hex()), raw + tail)

    # Every byte at several independently meaningful syntax and string positions.
    templates = [(b'{', b':0,"last_task_id":1}'), (b'{"', b'":0,"last_task_id":1}'),
                 (b'{"x":"', b'","last_task_id":1}'), (b'{"last_task_id":', b'}'),
                 (b'{"last_task_id":"', b'"}'), (b'{"x":{"', b'":0},"last_task_id":1}')]
    for position, (left, right) in enumerate(templates):
        for byte in range(256):
            add('byte-%d-%d' % (position, byte), left + bytes([byte]) + right)

    rng = random.Random(0x4A4E54534B)
    alphabet = b'{}[],:"\\nulltruefalse0123456789.eE+- \t\r\n' + bytes(range(0, 256, 17))
    for i in range(20000):
        raw = bytes(rng.choice(alphabet) for _ in range(rng.randrange(0, 100)))
        mode = i % 4
        if mode == 1:
            raw = b'{"last_task_id":' + raw + b'}'
        elif mode == 2:
            raw = b'{"x":' + raw + b',"last_task_id":7}'
        elif mode == 3:
            raw = b'{"last_task_id":7,"last_task_id"' + raw + b'}'
        add('deterministic-grammar-%d' % i, raw)

    # Float range transitions and mantissa truncation exercise the exact default
    # serde number algorithm rather than a generic host-language JSON decoder.
    for i in range(4000):
        digits = ''.join(str(rng.randrange(10)) for _ in range(rng.randrange(1, 85))).lstrip('0') or '0'
        split = rng.randrange(1, len(digits) + 1)
        number = digits[:split] + ('.' + digits[split:] if split < len(digits) else '')
        if i % 2:
            number = '-' + number
        number += rng.choice(('e', 'E')) + str(rng.choice((308, 309, -308, -309, -324, -325,
                                                        2147483647, 2147483648, -2147483648,
                                                        rng.randrange(-360, 361))))
        add('numeric-%d' % i, b'{"last_task_id":' + number.encode() + b'}')

    if len(inputs) != 28382:
        raise ValueError('Deterministic extended input roster changed')
    return [('extended-' + label, raw) for raw, label in inputs.items()]
