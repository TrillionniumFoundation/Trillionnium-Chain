"""Independent projection of nine frozen simulation archives. Never exports row data."""
from collections import Counter
from hashlib import sha256
import json
import subprocess

import capacity_v3
import public_inputs_v1 as v1
import public_inputs_v2 as v2
import public_inputs_v3 as v3
from useful_learning_gate import digest, require


UPSTREAM = "5f740c90b025ef09f99259eff1a98fb9332b07d8"
TREE = "d273cb22b920b19a3079dfeaa8a7ca89c58cdf3e"
SOURCE = ("airline", "retail")
AGENTS = ("gpt", "claude", "o4")
EXPECTED = {"airline": 50, "retail": 114, "telecom": 114}
SUMMARY = "7cd3f26ef79281bfcbf5ce51e237ea230e0f0ad2457d0f20de4ba98c89132725"
TELECOM = {
    "claude": "f49e540896fe91ab8631647f02eb777ef6fed5a6ebec545f43e71d0504e227b2",
    "gpt": "8e1793f57a9e216514dbce1f93b44b0592d5904f1c5b97ab711906782107a1f2",
    "o4": "1f46a6f296694bdb3ae203e6b379cdada0b8f17b648a4cf90d6343de1f1fb070",
}
KINDS = (
    "get list find search check look read",
    "change modify update set edit",
    "cancel return exchange remove",
    "book add create send",
    "transfer escalate",
    "calculate compute",
)
CLASS = {word: n for n, verbs in enumerate(KINDS, 1) for word in verbs.split()}


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def commit(obj):
    return sha256(canonical(obj)).hexdigest()


def inventory():
    # V1 has already combined 219 historical entries and 139 additional records.
    denied = set(v1.load())
    for extension in (v2.extension(), v3.extension()):
        for value in extension:
            token = digest(["capacity-v3/prior-identity", value])
            require(token not in denied, "inventory duplicate")
            denied.add(token)
    require(len(denied) == 423, "unexpected historical inventory")
    return denied


def manifests(repo):
    prefix = "research/cell_utility/"
    paths = ("inputs.json", "prefix.py", "moments.py", "hia_online/study_pair.py",
             "transfer_domain/freeze.json", "transfer_domain/freeze.py", "transfer_domain/score.py",
             "transfer_domain/visibility.py", *("transfer_domain/recursive/"+name for name in (
                 "PLAN.md", "INTEGER_PLAN.md", "fit.py", "integer.py", "study.py",
                 "exact_study.py", "integer_results.json")))
    links, objects = {}, {}
    for name in paths:
        raw = subprocess.check_output(["git", "--no-lazy-fetch", "-C", repo, "show", TREE+":"+prefix+name],
                                      timeout=60)
        links[name] = sha256(raw).hexdigest()
        if name.endswith(".json"):
            objects[name.split("/")[-1]] = json.loads(raw)
    require(links["transfer_domain/recursive/integer_results.json"] == SUMMARY, "changed summary")
    return objects, links


def visible(episode, target):
    """Read only assistant-visible structure. Do not use task, teacher or reward as features."""
    actions, kinds, used = [], [], set()
    users = tools = run = calls = 0
    prior = None
    parallel = False
    for m in episode["messages"]:
        role = m["role"]
        if role == "user":
            if m.get("tool_calls"):
                require(target, "unexpected source invocation")
                continue
            users += 1
        elif role == "tool":
            if target:
                require(m.get("requestor") in ("assistant", "user"), "missing recipient")
                if m["requestor"] == "user":
                    continue
            tools += 1
        elif role == "assistant":
            now = m.get("tool_calls") or []
            action = now[0]["name"] if now else ""
            require(type(action) is str and (action != "" or not now), "invalid action")
            n = len(actions)
            if prior in ("user", "tool"):
                last = actions[-1] if actions else ""
                flags = [prior == "tool", not actions, bool(last), parallel,
                         bool(last) and last in actions[:-1], n >= 2 and actions[-2] == last,
                         n >= 2 and bool(actions[-2]), n >= 3 and bool(actions[-3])]
                for value in (n, calls, n-calls, users, tools, run, len(used), calls-len(used)):
                    flags.extend(value >= cut for cut in (1, 2, 3, 5, 9))
                flags.extend(bool(kinds) and kinds[-1] == k for k in range(8))
                flags.extend(k in kinds for k in range(8))
                yield tuple(map(int, (*flags, True))), int(bool(now))
            actions.append(action)
            kinds.append(CLASS.get(action.partition("_")[0], 7) if action else 0)
            if action:
                used.add(action)
                calls += 1
            parallel = len(now) > 1
        else:
            raise ValueError("unknown event")
        run = run+1 if role == "tool" else 0
        prior = role


def read(path, domain, expected):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 64*1024**2, "file")
    raw = path.read_bytes()
    asset = sha256(raw).hexdigest()
    require(asset in expected, "archive drift")
    episodes = {}
    for ep in json.loads(raw)["simulations"]:
        task = sha256(f"cell-v1/{domain}/{ep['task_id']}".encode()).hexdigest()
        row = (task, ep["trial"])
        require(row not in episodes, "replayed trial")
        episodes[row] = ep
    tasks = Counter(k for k, _ in episodes)
    require(len(tasks) == EXPECTED[domain] and set(tasks.values()) == {4}, "task or trial inventory")
    return episodes, set(tasks), asset


def collect(source, target, manifest):
    locked = inventory()
    protected = json.loads((capacity_v3.HERE/"public_inputs_v1.json").read_bytes())
    training, transfer, panels, identifiers, assets = [], [], {}, set(), set()
    successful_target = set()
    for domain in EXPECTED:
        telecom = domain == "telecom"
        roster = None
        for agent in AGENTS:
            folder = target if telecom else source
            [path] = folder.glob(agent+"-*_"+domain+"_default_*.json")
            pins = [TELECOM[agent] if telecom else manifest["inputs.json"][path.name]]
            episodes, tasks, asset = read(path, domain, pins)
            require(asset not in assets and roster in (None, tasks), "aliased archive or changed roster")
            assets.add(asset)
            roster = tasks
            labels = sorted(tasks)
            train = set(labels[:len(labels)*2//3])
            test = tasks-train
            if telecom:
                require(tasks == set(protected["telecom_tasks"]), "unknown telecom roster")
            if telecom or agent == "o4":
                panel = panels[agent if telecom else domain] = {k: [] for k in sorted(test)}
            for (k, _), ep in episodes.items():
                if k in train and agent != "o4" and ep["reward_info"]["reward"] == 1:
                    chunk = list(visible(ep, telecom))
                    if telecom and chunk:
                        successful_target.add(k)
                    (transfer if telecom else training).extend(chunk)
                if k in test and (telecom or agent == "o4"):
                    panel[k].extend(visible(ep, telecom))
            if telecom or agent == "o4":
                require(all(panel.values()) and set(panel) == test, "incomplete panel")
            del episodes
        require(roster.isdisjoint(identifiers), "cross-domain identity collision")
        identifiers.update(roster)
    require((len(training), len(transfer), len(successful_target)) == (7725, 3831, 54), "training count")
    require(len(identifiers) == 278 and len(assets) == 9, "source version coverage")
    for key in identifiers | assets:
        require(digest(["capacity-v3/prior-identity", key]) in locked, "unexcluded task or archive")
    require(list(panels) == [*SOURCE, *AGENTS]
            and set(panels["gpt"]) == set(panels["claude"]) == set(panels["o4"]), "unpaired telecom tasks")
    return training, transfer, panels, dict(version_locks=[v1.LOCK, v2.LOCK, v3.LOCK], denied=len(locked),
        asset_count=len(assets), asset_set=commit(sorted(assets)), task_count=len(identifiers),
        unique_test_tasks=len(set().union(*panels.values())), task_panel_positions=sum(map(len, panels.values())),
        source_fit_tasks=109, transfer_fit_tasks=76, transfer_without_rows=22,
        source_fit_rows=len(training), transfer_fit_rows=len(transfer), all_tasks_and_files_excluded=True)
