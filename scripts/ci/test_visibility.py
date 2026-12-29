"""Small, positive integer oracles. No network calls, secrets or dependencies."""
from itertools import combinations_with_replacement
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from visibility import clock_offset, import_brackets, require, visibility


def span(a, b, accept, lo, hi):
    return dict(call=[a, b], accepted=accept, decode=[lo, lo], encode=[hi, hi])


def exercise():
    trials = placements = 0
    # Two service intervals on one caller epoch, with independent serial lanes.
    for starts in combinations_with_replacement(range(6), 2):
        for ends in combinations_with_replacement(range(6), 2):
            if any(a > b for a, b in zip(starts, ends)):
                continue
            events = [span(i, 4+i, a, a, b) for i, (a, b) in enumerate(zip(starts, ends))]
            fits = [z for z in range(6)
                    if all(i+z <= a <= b <= 4+i+z for i, (a, b) in enumerate(zip(starts, ends)))]
            if fits:
                require(clock_offset([[events[0]], [events[1]]]) == [min(fits), max(fits)], 'epoch')
                trials += 1
    for t, u in combinations_with_replacement(range(2, 9), 2):
        for a, b in combinations_with_replacement(range(10), 2):
            if b < u:
                continue
            submit = dict(span(0, 9, 1, 1, 9), commit=[1, 2], result=[t, u])
            head = dict(span(0, 9, 0, a, b), generation=1)
            v = visibility([submit], [head])['by_publication'][0]
            possibilities = [(r, h) for r in range(t, u+1) for h in range(a, b+1) if h >= u]
            for label, out in [('activation_to_sample', [h-r for r, h in possibilities]),
                               ('commit_end_to_sample', [h-2 for r, h in possibilities]),
                               ('activation_to_reply', [9-r for r, h in possibilities])]:
                require(v[label] == [min(out), max(out)], label)
            placements += len(possibilities)
    pair = [dict(span(i, i+3, i, i, i+3), commit=[i, i+1], result=[i+2, i+3]) for i in (0, 4)]
    heads = [dict(span(2, 9, 2, 4, 9), generation=2)]
    rows = visibility(pair, heads)['by_publication']
    require([x['first_generation'] for x in rows] == [2, 2], 'successor read')
    require(rows[1]['sample_bracket'] == [7, 9], 'same owner')
    pg = dict(call=[100, 126], local_import=[2, 23], commit=[10, 13], result=[14, 20])
    require(import_brackets(pg, False)['activation'] is None, 'prefix only')
    require(import_brackets(pg, True)['activation'] == [114, 123], 'complete')
    return dict(offset_cases=trials, placements=placements, successor_cases=1, imports=2)


def test_visibility():
    exercise()


if __name__ == '__main__':
    print(exercise())
