"""Rebuild each exact stdout, re-run the original gates and match both arms."""
import argparse
import json
from pathlib import Path

from pair_engine import HERE, ORDER, check, compact, d, profile_change, q, vp
from rejected import STEP, restore
import engine_witness
import owner_check

PLAN = "a739ec70f449a864fe2ce46bd93608446fd867905d40f653fbf2166d97d77e96"


def capture(work, dest, stage):
    src = work / stage
    dest.mkdir(exist_ok=False, parents=True)
    (dest / "medium.json").write_bytes((src / "medium.json").read_bytes())
    inventory = (src / "profiles.json").read_bytes()
    check(b'"/' not in inventory and len(inventory) < 120_000, "portable build inventory")
    (dest / "profiles.z64").write_bytes(vp.v.prior.encode(inventory))
    for arm in ORDER[stage]:
        folder = src / arm
        raw = (folder / "job-0.json").read_bytes()
        check(b'"/' not in raw, "portable output")
        for f in ("receipt", "usage"):
            data = (folder / (f + ".json")).read_bytes()
            check(b'"/' not in data, "portable measurements")
            (dest / f"{arm}-{f}.json").write_bytes(data)
        for k in range(0, len(raw), STEP):
            encoded = vp.v.prior.encode(raw[k:k+STEP])
            (dest / f"{arm}-{k//STEP:02d}.z64").write_bytes(encoded)
        check(restore(dest, arm) == raw, "byte-preserving assembly")
    check(all(f.stat().st_size < 50_000 for f in dest.iterdir()), "small files")


def medium_observation(m, stage, repeat=True):
    order = ORDER[stage][::-1] if repeat else ORDER[stage]
    check(m["stage"] == stage and m["filesystem"] == "tmpfs" and
          m["order"] == order and m["interval_ns"] == 1_000_000_000, "schedule")
    check([r["arm"] for r in m["runs"]] == order, "paired order")
    for entry in m["runs"]:
        check(entry["exit"] == 0 and entry["sampled_kib"] and
              all(0 < k < 3 * 1024**2 for k in entry["sampled_kib"]), "job and space limit")
    return max(max(e["sampled_kib"]) for e in m["runs"])


def gate(a, b):
    def owner(x):
        return sum(x["phases_ns"][k] for k in ("admission", "activation"))
    return dict(owner_5pct=100 * owner(b) <= 95 * owner(a),
                cpu_3pct=100 * b["process_cpu_ns"] <= 97 * a["process_cpu_ns"])


def identity(x, comparison):
    check(vp.p.same(x) == vp.p.same(comparison), "exact decisions and receipts")
    check(vp.series(x, 1) == vp.series(comparison, 1), "all callbacks, meters and pool snapshots")


def inspect(folder, stage, repeat=True):
    check(vp.digest((HERE / "PLAN.md").read_bytes()) == PLAN, "decision rule")
    check(vp.digest((HERE / "CARGO.md").read_bytes()) ==
          "b869b7cba3ead35b2df2f6f2365110b5eeb993205d02b67d313169d98dc03c7e", "native decision")
    check(vp.digest((HERE / "HOLDOUT.md").read_bytes()) ==
          "0b54e8bf8afd5501280076d9675678bbb8dfba6c9e5c7ec9a610b2c2b0782ea2", "held-out questions")
    refusal = vp.v.prior.packed(HERE / "rejected.json")
    check(refusal["stopped"] and refusal["performance_cases"] == 0 and
          refusal["diagnostic"][0].endswith("UNQUALIFIED: external native build override CC"),
          "prior refusal preserved")
    m = vp.v.prior.packed(folder / "medium.json")
    size = medium_observation(m, stage, repeat)
    inv = json.loads(vp.v.prior.decode((folder / "profiles.z64").read_bytes()))
    cfg = inv["inventories"]
    changes = profile_change(cfg["base"], cfg["opt"])
    review = engine_witness.review(inv["native"], vp.a.previous.valid)
    owner_check.verify(vp.v.prior.packed(HERE / "owner.json"), inv)
    ref = "smoke" if stage == "smoke" else "middle_free"
    _, prior, _ = vp.h.recover(vp.h.HERE / "observations", ref)
    sources = {}
    results = {}
    wait4 = {}
    for arm in ORDER[stage]:
        meta = vp.v.prior.packed(folder / f"{arm}-receipt.json")
        use = vp.v.prior.packed(folder / f"{arm}-usage.json")
        raw = restore(folder, arm)
        check(meta["build"]["cargo_json"] == inv["streams"][arm], "linked stream")
        d.wait4(use, meta)
        x = vp.case(stage + "_native", raw, meta)["joining"]
        check(vp.p.same(x) == vp.p.same(prior), "held-out fixture")
        sources[arm] = (x, meta)
        results[arm] = q.costs.totals(x, meta)
        wait4[arm] = use["maximum_kib"]
    identity(sources["base"][0], sources["opt"][0])
    check(all(sources["base"][1]["build"][k] != sources["opt"][1]["build"][k]
              for k in ("binary", "cargo_json")), "distinct builds")
    panels = q.lease_counts.panels(sources)
    check(panels["base"] == panels["opt"], "exact progress conservation")
    a, b = results["base"], results["opt"]
    out = dict(stage=stage, order=m["order"], max_storage_sample_kib=size,
               profile_targets=len(cfg["base"]), changes=changes, sqlite=review,
               wait4_peak_kib=wait4, counts=panels["base"], control=a, optimized=b,
               effect=q.costs.effect(a, b))
    if stage == "smoke":
        out["gate"] = gate(a, b)
    else:
        out["panels"] = {name: q.chunks(x) for name, (x, meta) in sources.items()}
    return out


def proof(stage, src=None, repeat=True):
    parent = HERE / "recheck" if repeat else HERE
    if repeat:
        check(vp.digest((HERE / "RECHECK.md").read_bytes()) ==
              "41bce0f4ebecd73e98ad33cd53711dddae61e957f726a9284073496b1987cdd2", "single replication")
    folder = parent / stage
    if stage == "dense":
        first = proof("smoke", repeat=repeat)
        check(any(first["gate"].values()), "smoke prerequisite")
    if src is not None:
        capture(src, folder, stage)
    result = inspect(folder, stage, repeat)
    if stage == "dense":
        check((folder / "profiles.z64").read_bytes() ==
              (parent / "smoke/profiles.z64").read_bytes(), "exact build reuse")
        for arm in ORDER[stage]:
            file = f"{arm}-receipt.json"
            p = vp.v.prior.packed
            check(p(folder / file)["build"]["linked"] == p(parent / "smoke" / file)["build"]["linked"],
                  "identical linked libraries across stages")
    body = compact(result)
    pin = parent / (stage + ".json")
    if src is not None:
        check(not pin.exists(), "fresh summary")
        pin.write_bytes(body)
    check(body == pin.read_bytes(), "recomputed summary")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("stage", choices=list(ORDER))
    cli.add_argument("--capture", type=Path)
    cli.add_argument("--initial", action="store_true")
    args = cli.parse_args()
    data = proof(args.stage, args.capture, not args.initial)
    print(data["stage"], data.get("gate"), data["effect"])
