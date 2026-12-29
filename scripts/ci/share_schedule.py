"""Exact offline scheduling of two distinct shares per stripe across three roles."""

import argparse
import json
from pathlib import Path

_BITS = (1, 2, 4)
_NS = 1_000_000_000


def _integer(item, name, minimum=0, maximum=None):
    value = item.get(name)
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f"invalid {name}")
    return value


def _validate(data):
    if not isinstance(data, dict):
        raise ValueError("expected an object")
    links = data.get("links")
    stripes = data.get("stripes")
    if not isinstance(links, list) or len(links) != 3:
        raise ValueError("expected three links")
    if not isinstance(stripes, list) or not 1 <= len(stripes) <= 10:
        raise ValueError("expected one to ten stripes")
    for link in links:
        if not isinstance(link, dict) or not isinstance(link.get("domain"), str):
            raise ValueError("expected a link with a domain string")
        _integer(link, "bytes_per_second", 1)
        _integer(link, "start_ns")
    for stripe in stripes:
        if not isinstance(stripe, dict):
            raise ValueError("expected a stripe object")
        _integer(stripe, "placed", maximum=7)
        _integer(stripe, "cached", maximum=7)
        _integer(stripe, "share_bytes", 1)
    return links, stripes, _integer(data, "live", maximum=7), _integer(data, "control_bytes")


def _placement(links, stripes, live):
    def readable(mask):
        return all((stripe["placed"] & mask).bit_count() >= 2 for stripe in stripes)

    domains = {}
    for bit, link in zip(_BITS, links):
        name = link["domain"]
        domains[name] = domains.get(name, 0) | bit
    without = {name: readable(7 ^ bits) for name, bits in domains.items()}
    return {
        "all_online": readable(7),
        "current": readable(live),
        "without_domain": without,
        "live_without_domain": {name: readable(live & ~bits) for name, bits in domains.items()},
        "survives_one_domain": all(without.values()),
    }


def _choices(stripe, live):
    cached = stripe["cached"]
    need = max(0, 2 - cached.bit_count())
    available = live & stripe["placed"] & ~cached
    return [m for m in range(8) if m.bit_count() == need and m & available == m]


def _loads(stripes, options):
    # Equal payloads have identical continuations. Keep only the first prefix by value.
    states = {(0, 0, 0): ()}
    for stripe, masks in zip(stripes, options):
        size = stripe["share_bytes"]
        following = {}
        for amounts, prefix in states.items():
            for mask in masks:
                loads = tuple(b + (size if mask & bit else 0) for b, bit in zip(amounts, _BITS))
                path = prefix + (mask,)
                if loads not in following or path < following[loads]:
                    following[loads] = path
        states = following
    return states


def _end(link, payload, control):
    if not payload:
        return 0
    rate = link["bytes_per_second"]
    return link["start_ns"] + ((payload + control) * _NS + rate - 1) // rate


def solve(data):
    """Return the optimal request masks and cache-independent placement checks."""
    links, stripes, live, control = _validate(data)
    placement = _placement(links, stripes, live)
    options = [_choices(s, live) for s in stripes]
    missing = [i for i, masks in enumerate(options) if not masks]
    if missing:
        return {
            "feasible": False,
            "missing_stripes": missing,
            "finish_ns": None,
            "logical_bytes": None,
            "role_requests": [0, 0, 0],
            "stripe_roles": [],
            "role_payload_bytes": None,
            "role_finish_ns": None,
            "placement": placement,
        }

    def rank(item):
        loads, path = item
        finish = max(_end(link, b, control) for link, b in zip(links, loads))
        return finish, sum(b > 0 for b in loads), path

    loads, path = min(_loads(stripes, options).items(), key=rank)
    finish = [_end(link, b, control) for link, b in zip(links, loads)]
    requests = [sum(1 << i for i, mask in enumerate(path) if bit & mask) for bit in _BITS]
    return {
        "feasible": True,
        "missing_stripes": [],
        "finish_ns": max(finish),
        "logical_bytes": sum(loads) + control * sum(b > 0 for b in loads),
        "role_requests": requests,
        "stripe_roles": list(path),
        "role_payload_bytes": list(loads),
        "role_finish_ns": finish,
        "placement": placement,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Local JSON file with public scheduling inputs")
    args = parser.parse_args(argv)
    print(json.dumps(solve(json.loads(args.input.read_text(encoding="utf-8"))), sort_keys=True))


if __name__ == "__main__":
    main()
