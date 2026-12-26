"""Independent finite schedule oracle and measured accounting, with no native build."""
from hashlib import sha256
import json
from statistics import median

from launch import HERE, check, inputs

PATTERNS = ("L", "R", "both", "journal", "sink")
FIVE = {7: "L", 8: "R", 10: "both", 13: "journal", 16: "sink"}
PHASES = ("start", "review", "pair", "journal", "sink", "ack", "shutdown")


def total(h):
    return max(0, h-6)*256


def oracle(stops):
    """Derive allowed frontier from the cut label alone, independently of stored state."""
    events = []
    start = [0]*5
    for h in range(1, 17):
        which = stops.get(h)
        quantity = total(h)-total(h-1)
        owners = 0
        progress = False
        effect = False
        if which:
            owners = {"L": 1, "R": 2, "both": 3, "journal": 3, "sink": 3}[which]
            progress = which in ("journal", "sink")
            effect = which == "sink"
            end = [h-int(which == "R"), h-int(which == "L"), h-1+progress,
                   h-1, total(h-1+effect)]
            events.append([h, owners, owners, int(progress), quantity*effect, 0, 0])
            yield f"{which}{h}", start, end, events
            start = end
            events = []
        events.append([h, 3, 3 ^ owners, int(not progress),
                       quantity*int(not effect), quantity*effect, 1])
    final = [16]*4+[2560]
    yield "finish", start, final, events
    yield "inspect", final, final, []


def compare(trial, stops, prefixes):
    sessions = trial["episodes"]
    expected = list(oracle(stops))
    check(len(sessions) == len(expected), "all restarts")
    for episode, (label, begin, end, events) in zip(sessions, expected):
        check(episode["stop"] == label and episode["start"] == begin and episode["end"] == end,
              "frontier")
        check(episode["events"] == events, "per-owner dispatch, application, progress and delivery")
        signature = episode["start_body_sha256"]
        check(len(signature) == 64 and len(bytes.fromhex(signature)) == 32, "receipt digest")
        check(prefixes.setdefault(begin[-1], signature) == signature, "consistent prefix")
        stages = episode["ns"]
        check(set(stages) == set(PHASES), "measurement phases")
        check(all(type(t) is int and t>=0
                  for t in (*stages.values(), episode["wall_ns"], episode["child_ns"])), "clocks")
        check(episode["wall_ns"] >= sum(stages.values()) > 0 and episode["child_ns"] > 0,
              "wall time coverage")
        check((stages["pair"] > 0) == bool(events), "measured dispatch")
        check((stages["ack"] > 0) == any(e[-1] for e in events), "measured ACK")
    events = [e for x in sessions for e in x["events"]]
    for owner in (1, 2):
        check([e[0] for e in events if e[2] & owner] == list(range(1, 17)), "one application")
    check(sum(e[4] for e in events) == 2560 and sum(e[3] for e in events) ==
          sum(e[6] for e in events) == 16, "distinct service")
    metrics = {k: sum(s["ns"][k] for s in sessions[:-1]) for k in PHASES}
    metrics.update(wall=sum(s["wall_ns"] for s in sessions[:-1]),
                   child=sum(s["child_ns"] for s in sessions[:-1]), audit=sessions[-1]["wall_ns"])
    metrics["outside"] = metrics["wall"]-sum(metrics[k] for k in PHASES)
    metrics["native_observations"] = [sum(256 for h, mask, *_ in events if h>6 and mask & bit)
                                      for bit in (1, 2)]
    metrics["journal_rereads"] = sum(total(x["start"][2]) for x in sessions[:-1])
    metrics["sink_rereads"] = sum(x["start"][4] for x in sessions[:-1])
    metrics["retry_matches"] = sum(e[5] for e in events)
    return metrics


def validate(raw):
    lines = list(map(json.loads, raw.splitlines()))
    check(len(lines) == 10, "campaign size")
    index = lines[0]["index"]
    prior = json.loads((HERE.parent/"history_prefetch/trace-256.json").read_bytes())
    check(index["blocks"] == [list(pair) for pair in zip(prior["ids"], prior["sizes"])]
          and len(index["blocks"]) == 16, "identical history")
    check(index["genesis"] == "4f85a14cb3f2754e38cc9989f2897b667f0ff0efef8f54c858750254fb92b0ff",
          "development genesis")
    prefixes = {0: sha256(b"").hexdigest()}
    pairs, all_heights = [], {}
    for i, line in enumerate(lines[1:5], 1):
        check(line["pair"] == i and len(line["trials"]) == 2, "matched trials")
        clean, interrupted = line["trials"][::1 if i%2 else -1]
        pairs.append((compare(clean, {}, prefixes), compare(interrupted, FIVE, prefixes)))
    for label, row in zip(PATTERNS, lines[5:]):
        check(row["pattern"] == label, "height sweep")
        all_heights[label] = compare(row["trial"], dict.fromkeys(range(1, 17), label), prefixes)
    check(sorted(prefixes) == list(range(0, 2561, 256)) and len(set(prefixes.values())) == 11,
          "all receipt boundaries")
    return dict(prefixes=prefixes, pairs=pairs, each=all_heights)


def summary(data):
    pairs = data["pairs"]
    out = {}
    for idx, name in enumerate(("clean", "five_cuts")):
        group = [p[idx] for p in pairs]
        clocks = (*PHASES, "wall", "child", "outside", "audit")
        ms = {k: round(median(g[k] for g in group)/1e6, 3) for k in clocks}
        out[name] = dict(median_ms=ms, **{k: v for k, v in group[0].items() if k not in clocks})
    out["wall_ratio"] = round(median(b["wall"]/a["wall"] for a,b in pairs), 4)
    out["extra_ms_by_pair"] = [round((b["wall"]-a["wall"])/1e6, 3) for a,b in pairs]
    out["mean_added_ms"] = {
        k: round(sum(b[k]-a[k] for a,b in pairs)/(1e6*len(pairs)), 3)
        for k in (*PHASES, "outside", "wall")
    }
    out["every_height_wall_ms"] = {k: round(m["wall"]/1e6, 3) for k,m in data["each"].items()}
    out["digest"] = data["prefixes"][2560]
    return out


if __name__ == "__main__":
    print(json.dumps(summary(validate(inputs()[0])), indent=2))
