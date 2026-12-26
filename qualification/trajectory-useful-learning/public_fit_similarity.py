"""Retrospective shingle overlap using only the original 324-file public corpus."""
from collections import Counter, defaultdict
import json

import public_fit_window_archive as history
from public_fit_window import pieces
from public_native_fit import SOURCE, identity, require


THRESHOLDS = (50, 80, 95)
PARTS = ("evaluation_a", "evaluation_b", "consumer")


def shingles(words):
    # Five consecutive normalized words. Sets ignore repetitions inside a snippet.
    return frozenset(zip(words, words[1:], words[2:], words[3:], words[4:]))


def intersections(left, right):
    inverted = defaultdict(list)
    for j, words in enumerate(right):
        for token in words:
            inverted[token].append(j)
    for i, words in enumerate(left):
        shares = Counter(j for token in words for j in inverted.get(token, ()))
        for j, common in shares.items():
            total = len(words) + len(right[j]) - common
            yield i, j, common, total


def compare(rows, known):
    known_sets = [shingles(words) for _, words, _ in known]
    sets = [shingles(words) for _, words, _ in rows]
    thresholds = {level: set() for level in THRESHOLDS}
    matches = Counter()
    for i, j, shared, union in intersections(sets, known_sets):
        for level in THRESHOLDS:
            if 100 * shared >= level * union:
                thresholds[level].add(i)
                matches[level] += 1
    old_words = {words for _, words, _ in known}
    old_features = {features for _, _, features in known}
    old_ids = {i for i, (_, _, features) in enumerate(rows) if features in old_features}
    return dict(rows=len(rows), files=len({p for p, _, _ in rows}),
                no_five_word_window=sum(not s for s in sets),
                exact_words=sum(words in old_words for _, words, _ in rows),
                exact_features=len(old_ids),
                shingle_sets={str(level): dict(pairs=matches[level], rows=len(selected),
                                      files=len({rows[i][0] for i in selected}),
                                      beyond_exact_features=len(selected-old_ids),
                                      union_with_exact_features=len(selected|old_ids))
                              for level, selected in thresholds.items()})


def run():
    source = history.refs.snapshot(*history.refs.trees(SOURCE))
    require(len(source) == 324, "old scope")
    selected = history.selected()
    visited = set()
    rows = defaultdict(list)
    seen = 0
    for path, (oid, _) in sorted(source.items()):
        body = history.raw.git(path)
        require(history.w.blob(body) == oid, "unexpected old file")
        for key, text, words, vector in pieces(SOURCE, path, body):
            seen += 1
            if key not in selected:
                continue
            entry = selected[key]
            require(entry["file"] == path and entry["x"] == list(vector) and key not in visited
                    and identity(text.encode()) == entry["source_content_sha256"], "source drift")
            visited.add(key)
            rows[entry["split"]].append((path, words, vector))
    require(visited == set(selected) and seen == 2946, "incomplete corpus")
    known = rows["train"] + rows["calibration"]
    require(len({p for split in rows for p, _, _ in rows[split]})
            == sum(len({p for p, _, _ in part}) for part in rows.values()), "path overlap")
    observed = {part: compare(rows[part], known) for part in PARTS}
    require([observed[name]["exact_features"] for name in PARTS] == [9, 6, 6], "old overlap")
    return dict(schema="existing-corpus-token-overlap-v1", source=SOURCE, prior_files=len(source),
                pieces=seen, after_exact_content=len(selected), train_and_calibration=len(known),
                known_without_window=sum(not shingles(words) for _, words, _ in known),
                observations=observed, threshold_percentages=THRESHOLDS, width=5,
                new_files_opened=0, new_predictions=0, authority=False, payment=False)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
