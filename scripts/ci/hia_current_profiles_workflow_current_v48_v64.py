#!/usr/bin/env python3
"""Additive current V64 coverage without changing the three retained workflows."""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import traceback
import hia_current_workflow_v42 as retained
import hia_current_profiles_current_v48_v64 as profiles

ROOT = Path(__file__).resolve().parents[2]
HELPER = "scripts/ci/hia_current_profiles_workflow_current_v48_v64.py"
WORKFLOW = ".github/workflows/hia-current-profiles-v48-v64.yml"
SOURCE_JOB = "source-and-current-v48-v64-profiles"
CONTROL = "scripts/ci/test_hia_current_profile_retained_controls_v48_v64.py"
CURRENT_CONTROL = "scripts/ci/test_hia_current_profiles_current_v48_v64.py"
HISTORY_PATH = "v42-profile-control-source"
SCHEMA = "trnm.hia-current-workflow-source-coverage.v48-v64"
FROZEN_WORKFLOWS = {
    ".github/workflows/hia-current-profiles-v42.yml": {"bytes": 169465, "git_blob": "f24a11e64f7a24482d66321b61a2a1f96c487be3"},
    ".github/workflows/generation-current-consumers-v42.yml": {"bytes": 17574, "git_blob": "c7b1518b8dad2ab5bd23299b3aa42697576cf925"},
    ".github/workflows/generation-recovery-digests-v47.yml": {"bytes": 18181, "git_blob": "1c36ef8a3fefb321955a19c68b45fbeda74bbd29"},
}
EXTRA_RETAINED_CONTROLS = ("test_hia_exact_ci_graph_v42.py", "test_hia_release_unsigned_full_v4.py")
CURRENT_ROUTE_ARCHIVE_SCHEMA = "trnm.current-profile-retained-archive-capture.v48-v64.v1"
CURRENT_ROUTE_ARCHIVE_INPUTS = {
    "hia/qualification/current-cargo-graph-v49/historical-workflow.yml": {
        "bytes": 4855,
        "git_blob": "dcd8887498d904a71a93f0afed5c7839365c54b2",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "05452ae418b1a9facd15ac484cd99c905e242bbff8e0d5f71c93df0357189e8c"
    },
    "hia/qualification/current-cargo-graph-v49/normalized-graphs.json.gz": {
        "bytes": 279605,
        "git_blob": "99cdcc868c658e5bff8ba9832ef44e62c4b9ae2b",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "6f7755bf9879d285ea389349938cf648c17857d6071401f425db25e5402bfbbb"
    },
    "hia/qualification/current-cargo-graph-v50/historical-workflow.yml": {
        "bytes": 5437,
        "git_blob": "f55bbd890348951e9ad37200d6bb2eba8603ef2f",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "998eee7531d0d070b535dfc251597748795f8cbf6480e3c727abcdba7a03c0f6"
    },
    "hia/qualification/current-cargo-graph-v50/normalized-graphs.json.gz": {
        "bytes": 280282,
        "git_blob": "b6b196bb8ad024859d762a2267d7b0081c8063ba",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "f15cba98281306af74b2eecde180ed4a98cf74396889e245705cdb61eb539eb8"
    },
    "hia/qualification/current-cargo-graph-v50/observation.json": {
        "bytes": 220614,
        "git_blob": "eddb5c9027c7c45298fc51a4416b3afb23c0a5ed",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "201d86d9eaa8d78912bf0588d1943ca4aee8af21d0d0c8c925db24a48add0de5"
    },
    "hia/qualification/current-cargo-graph-v51/historical-workflow.yml": {
        "bytes": 5966,
        "git_blob": "0ffb67ceca6ac5cc01f4c02207960387b235060e",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "1f9a3056c2009e302befd178b3c3ef79d980d2c0a52a9b1c036a13f9215f34da"
    },
    "hia/qualification/current-cargo-graph-v51/normalized-graphs.json.gz": {
        "bytes": 521268,
        "git_blob": "3d1f882962ba7c4372cdcabcc8ea1bbf3a0238f1",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "f0e206c96c1c695d1bfddef722773b57bb086f7d1f9bbe288e3f317d5c64fbc1"
    },
    "hia/qualification/current-cargo-graph-v51/observation.json": {
        "bytes": 187496,
        "git_blob": "9a57fdabd1ccc5d8a2bbe398638de80c15a3ffd9",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "38c39ae4ff0d3f2badbcafbea1f6c3899f94aa288d6bdadb0b6cd39ddb7cb35c"
    },
    "hia/qualification/current-cargo-graph-v52/historical-workflow.yml": {
        "bytes": 6278,
        "git_blob": "a3f2a12440bb0b3cf031e523c217e52148884176",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "72c96d5f0f2348a0f17df5cb9f8e4fa6fb352b8c1f03b7fc22aea57ea4d08854"
    },
    "hia/qualification/current-cargo-graph-v52/normalized-graphs.json.gz": {
        "bytes": 521558,
        "git_blob": "9c97c0fbb196a337eb8df1eecec0318f599dfa06",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "450a04837e448785639e1cc0a1b349f1678155ec1b1c752dbc6ddc86ada18d29"
    },
    "hia/qualification/current-cargo-graph-v52/observation.json": {
        "bytes": 197981,
        "git_blob": "4047685c0ac7e96fa85ef0132d6e963c8f4078c0",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "1b1e47d8cd8ec455dbf90c39374a675bc4680a319bee0422ffd5115821adc253"
    },
    "hia/qualification/current-cargo-graph-v53/historical-workflow.yml": {
        "bytes": 6590,
        "git_blob": "b6c99d560e140887a8ecce6028e60a08832c5ea8",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "4b9498723220451519eb52fba9fec94ea08ba43aa8adb682571708f8aa2b76ed"
    },
    "hia/qualification/current-cargo-graph-v53/normalized-graphs.json.gz": {
        "bytes": 521753,
        "git_blob": "01b855cbfd169933e3f2cdd4fca380c725d8c251",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60"
    },
    "hia/qualification/current-cargo-graph-v53/observation.json": {
        "bytes": 208258,
        "git_blob": "14a0108ac6a9675280d0071e4033635f8030b088",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "5ad0c51443446621ebb3f63fab83d30888ba0b4c1a47b2c30b43f7ee5c07d169"
    },
    "hia/qualification/current-cargo-graph-v54/historical-workflow.yml": {
        "bytes": 6902,
        "git_blob": "473f03d1d898ef12f1da168fc94937083fbca213",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "01e8bf5951dc4068ae73f5f5770741c7dfe76e8bf8c3eb7e89f571107b2f4289"
    },
    "hia/qualification/current-cargo-graph-v54/normalized-graphs.json.gz": {
        "bytes": 521753,
        "git_blob": "01b855cbfd169933e3f2cdd4fca380c725d8c251",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60"
    },
    "hia/qualification/current-cargo-graph-v54/observation.json": {
        "bytes": 209758,
        "git_blob": "c303afd4c1711a1dceb2d501dd8a1b7fafb8b483",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "ae2c3d35c6a9cbefc0d7cdf2224c32a20be8b86a9b4f8cbc12383cc16e105d1c"
    },
    "hia/qualification/current-cargo-graph-v55/historical-workflow.yml": {
        "bytes": 7214,
        "git_blob": "f1ad132f7e8c15b1b7831102f4c51609a83f3dcc",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "78887c6fc443f4acd3aedf0a73633ce25a4bc17a62d988cc59772e2f829d9cae"
    },
    "hia/qualification/current-cargo-graph-v55/normalized-graphs.json.gz": {
        "bytes": 521753,
        "git_blob": "01b855cbfd169933e3f2cdd4fca380c725d8c251",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60"
    },
    "hia/qualification/current-cargo-graph-v55/observation.json": {
        "bytes": 155565,
        "git_blob": "8dd39fcb88d3bffb689078a2e6b442abf83f4397",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "c121b122c2a3cc004a3e92690f8883b940768fd5b297b4efcb2e18411ad06c9b"
    },
    "hia/qualification/current-cargo-graph-v56/historical-workflow.yml": {
        "bytes": 7526,
        "git_blob": "6756e3653fab6812d8a0b9aaee07c3aea826935b",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "c4726ff7802e4b90f2b4d24efb133b64d486c067dea6d606d057b307d361f979"
    },
    "hia/qualification/current-cargo-graph-v56/normalized-graphs.json.gz": {
        "bytes": 521753,
        "git_blob": "01b855cbfd169933e3f2cdd4fca380c725d8c251",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60"
    },
    "hia/qualification/current-cargo-graph-v56/observation.json": {
        "bytes": 155564,
        "git_blob": "57cdadaa67c51a47d54e0cb0dad28993f96f9f74",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "11d061dc71d695fa48e3d4e49a64e8f1325461ded7b9d99f5340660f4edd7f67"
    },
    "hia/qualification/current-cargo-graph-v57-bpro-inert-20261224/observation.json": {
        "bytes": 155547,
        "git_blob": "70e7be04875ee97b63d6d598c1a527defe77bca1",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "2037fb6ae6e655555446b94bb3dabf32e4c397dd078762666b38debb73a86fe1"
    },
    "hia/qualification/current-cargo-graph-v58/normalized-graphs.json.gz": {
        "bytes": 522473,
        "git_blob": "69da575437879948dea0c292eaff994136d03a48",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "523205e4fa1e17bf9ab62832eebdbf4a4a351bb2c247a5a196adef1b9aea317b"
    },
    "hia/qualification/current-cargo-graph-v60/README.md": {
        "bytes": 10893,
        "git_blob": "94765a2af37143bac2035c444079282ef0f12620",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "55bd661e25d06cfda098d1082224d34eae11c430512fe80f751ae674d3a3b189"
    },
    "hia/qualification/current-cargo-graph-v60/historical-v58-dispatcher.yml": {
        "bytes": 3912,
        "git_blob": "f2330b636e170665e4326c453d89c98cd8560371",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "7a3eeb6084b69da7ee5fd5e98c46e45b9d4557ed83cb07e28ff526ed8eddb1da"
    },
    "hia/qualification/current-cargo-graph-v60/normalized-graphs.json.gz": {
        "bytes": 522590,
        "git_blob": "da5c326010f8f94089acff2a24ce740b416c5c2c",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "4337fda36ee76d11473dd44b6183d168e48922ea3981e4ff7d7744885bc8cbbb"
    },
    "hia/qualification/current-cargo-graph-v61/README.md": {
        "bytes": 17809,
        "git_blob": "8548b3368e20a8ea969da2bca084eda782944377",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "29e21e8cc7990ebf89e9d8e54718075ac935fa0fe35681f20d8dac9c688ba281"
    },
    "hia/qualification/current-cargo-graph-v61/historical-v60-dispatcher.yml": {
        "bytes": 4515,
        "git_blob": "b6ab9cd14f72a6e062302a26924ffcb371d1eeb5",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "d7f7302144ed2bba083dc8534cfb51efdb25fe38b92475e7e3c3ddeddcc38722"
    },
    "hia/qualification/current-cargo-graph-v61/normalized-graphs.json.gz": {
        "bytes": 522696,
        "git_blob": "e35b56a359e46b5c97239a2563c1776a52b13af6",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "6584deaf4db697feeb0d95fa46b7a068be1ab525e4ecbac4d53461ed02bf2abd"
    },
    "hia/qualification/current-cargo-graph-v62/historical-v61-dispatcher.yml": {
        "bytes": 5700,
        "git_blob": "73cb281527583ae0066b2339953234abfb9b4080",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "6f5fc794a19d5c34474f477736df8f48150fbe23a379b5c2134274f510cbb6c5"
    },
    "hia/qualification/current-cargo-graph-v62/normalized-graphs.json.gz": {
        "bytes": 522749,
        "git_blob": "4861f280ab20453c865a59dcf2f1b3f2ec6240e2",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "610729f4bd162bbef68fff3e802d3b3699daa1d41e850a6cf50c0516af92e107"
    },
    "hia/qualification/current-cargo-graph-v63/historical-v62-dispatcher.yml": {
        "bytes": 6811,
        "git_blob": "1e3118a2791d0a9ba10efeac47cabe3f740a0a7f",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "4b55ce200465158a5b1e053111b27ce9dd45d8653e9e5cec59e5e3d1f82d5e9f"
    },
    "hia/qualification/current-cargo-graph-v63/normalized-graphs.json.gz": {
        "bytes": 523100,
        "git_blob": "b72a8f497534e03d5539363f0265ab0ae489db74",
        "git_mode": "100644",
        "physical_mode": "0644",
        "sha256": "f02bd44c9d30c043f922d378efb54b4043bf66c9c6d6084ba02b4673ef0b68df"
    }
}
require = retained.require

def verify_frozen_workflows(root=ROOT):
    for name, expected in FROZEN_WORKFLOWS.items():
        raw, mode = profiles.regular(root, name)
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(len(raw) == expected["bytes"] and blob == expected["git_blob"] and stat.S_IMODE(mode) == 0o644,
                "A retained workflow changed: " + name)

def retained_controls():
    module = importlib.import_module("test_hia_current_profile_retained_controls_v48_v64")
    require(Path(module.__file__).resolve(strict=True) == ROOT / CONTROL,
            "Retained controls belong to another producer")
    return module

def native_job_roster(root=ROOT):
    catalog = retained.reviewed_catalog(root)
    result = {}
    coverage = []
    for row in catalog["workflows"]:
        for name in retained.historical.jobs(retained.historical.archive(root, row))[1]:
            profile = retained.original_profile(row, name)
            coverage.append((row["path"], name, profile))
            if profile not in ("current-consumers-v42", profiles.SEPARATE_PUBLIC_PROFILE["id"]):
                require(name not in result, "A native job was duplicated")
                result[name] = profile
    require(tuple(coverage) == retained.OBLIGATIONS and len(result) == 26
            and len(set(result.values())) == 24, "The original job denominator changed")
    return result

def native_deadlines(body):
    return re.findall(r"(?m)^    timeout-minutes: [0-9]+\n", body)

def steps(body):
    starts = list(re.finditer(r"(?m)^      - name: .+\n", body))
    return [body[m.start():starts[i+1].start() if i+1 < len(starts) else len(body)]
            for i, m in enumerate(starts)]

def checkout_path(step):
    match = re.search(r"(?m)^          path: ([^\n]+)\n", step)
    return match.group(1) if match else None

def donor_checkouts(body):
    return [step for step in steps(body) if "        uses: actions/checkout@" in step
            and checkout_path(step) != "chain"
            and not (checkout_path(step) or "").startswith(HISTORY_PATH + "/")]

def validate_checkout_placement(body):
    checked = [step for step in steps(body) if "        uses: actions/checkout@" in step]
    current = [step for step in checked if checkout_path(step) == "chain"]
    require(len(current) == 1 and "sparse-checkout" not in current[0],
            "One complete current chain checkout is required")
    specs = retained_controls().CHECKOUTS
    for step in checked:
        name = checkout_path(step)
        require(name != "chain/" + HISTORY_PATH and not (name or "").startswith("chain/" + HISTORY_PATH + "/"),
                "Historical controls cannot be placed inside the current producer")
        if (name or "").startswith(HISTORY_PATH + "/"):
            alias = name[len(HISTORY_PATH)+1:]
            require(alias in specs and "sparse-checkout" not in step
                    and "          fetch-depth: 0\n" in step
                    and "          ref: " + specs[alias]["head"] + "\n" in step,
                    "Historical source must be a complete immutable sibling checkout")
            require(body.index(current[0]) < body.index(step),
                    "Historical checkout must follow the complete current checkout")
            consumers = [i for i in (body.find(CONTROL),) if i >= 0]
            require(not consumers or body.index(step) < min(consumers),
                    "Historical source was placed after its first consumer")

def with_historical_checkouts(body, control_names):
    controls = retained_controls()
    aliases = controls.required_checkouts(control_names)
    if not aliases:
        validate_checkout_placement(body)
        return body
    blocks = []
    for alias in aliases:
        spec = controls.CHECKOUTS[alias]
        require(re.fullmatch(r"[a-z0-9-]+", alias) is not None
                and re.fullmatch(r"[0-9a-f]{40}", spec["head"]) is not None
                and re.fullmatch(r"[0-9a-f]{40}", spec["tree"]) is not None,
                "A historical checkout lacks its complete reviewed Git identity")
        blocks.append("      - name: Checkout complete retained control source " + alias + "\n"
            "        uses: " + retained.CHECKOUT + "\n"
            "        with:\n"
            "          ref: " + spec["head"] + "\n"
            "          path: " + HISTORY_PATH + "/" + alias + "\n"
            "          fetch-depth: 0\n"
            "          persist-credentials: false\n")
    producer = [step for step in steps(body) if "        uses: actions/checkout@" in step
                and checkout_path(step) == "chain"]
    require(len(producer) == 1 and body.count(producer[0]) == 1, "Current checkout is ambiguous")
    body = body.replace(producer[0], producer[0] + "".join(blocks))
    validate_checkout_placement(body)
    return body

def route_retained_controls(body):
    names = []
    for name in retained_controls().ROUTED_CONTROLS:
        old = "python3 -B scripts/ci/" + name
        count = body.count(old)
        if not count:
            continue
        require(count == 1, "An original control invocation is ambiguous: " + name)
        names.append(name)
        new = ("python3 -B " + CONTROL + " --control " + name
               + " --historical-root \"$GITHUB_WORKSPACE/" + HISTORY_PATH + "\""
               + " --output \"$EVIDENCE/retained-" + name[:-3] + "\" --")
        body = body.replace(old, new)
    return body, names

def transform_job(body, profile, row):
    old_body = body
    if profile == "generation-witness-owned-transport-v25":
        # Preserve the original fresh mkdir and every native command. Only the
        # added source guard moves inside the original block after that mkdir.
        guard = retained.current_source_step(phase="before")
        mkdir = '          mkdir -m 700 "$EVIDENCE"\n'
        require(body.count(guard) == body.count(mkdir) == 1
                and body.index(guard) < body.index(mkdir),
                "The reviewed V25 source-guard placement changed")
        commands = guard.split("        run: |\n", 1)[1]
        commands = commands.removeprefix("          set -euo pipefail\n")
        body = body.replace(guard, "")
        body = body.replace(mkdir, mkdir + commands)
    substitutions = (
        ("    needs: " + retained.SOURCE_JOB + "\n", "    needs: " + SOURCE_JOB + "\n", 1),
        ("scripts/ci/hia_exact_ci_inputs_v42.py", "scripts/ci/hia_exact_ci_inputs_current_v48_v64.py", None),
        (row["retained_driver"], row["current_driver"], 1),
        (retained.HELPER, HELPER, 2),
        ("current-v42-", "current-v48-v64-", None),
    )
    for old, new, count in substitutions:
        found = body.count(old)
        require(found == count if count is not None else found > 0,
                "A reviewed native source substitution changed: " + old)
        body = body.replace(old, new)
    body, names = route_retained_controls(body)
    body = with_historical_checkouts(body, names)
    require(native_deadlines(body) == native_deadlines(old_body)
            and donor_checkouts(body) == donor_checkouts(old_body),
            "Original native deadline or donor checkout changed")
    require(row["current_driver"] in body and row["retained_driver"] not in body,
            "Native execution did not reach the current adapter")
    return body

def source_job():
    body = retained.source_job()
    body = body.replace("  " + retained.SOURCE_JOB + ":\n", "  " + SOURCE_JOB + ":\n", 1)
    body = body.replace(retained.HELPER, HELPER)
    body = body.replace("current-v42-", "current-v48-v64-")
    hydration = ('          python3 -B scripts/ci/hia_current_inputs_workflow_v48_v63.py'
        ' --hydrate-historical-git --expected-head "$EXPECTED_HEAD"'
        ' --output "$EVIDENCE/historical-git-source.json"\n')
    require(body.count(hydration) == 1, "Original historical Git materialization was lost")
    body = body.replace(hydration, hydration +
        '          python3 -B scripts/ci/hia_current_source_successor_v64.py'
        ' --hydrate-source-git --expected-head "$EXPECTED_HEAD"'
        ' --output "$EVIDENCE/current-source-successor-git.json"\n')
    body, names = route_retained_controls(body)
    require(set(names) == set(retained_controls().ROUTED_CONTROLS),
            "The concrete retained current-refusal roster changed")
    for name in retained.CONTROL_FILES:
        marker = (" --control " + name + " ") if name in names else ("python3 -B scripts/ci/" + name + " -v")
        require(body.count(marker) == 1, "An original source-control invocation was lost: " + name)
    marker = "      - name: Check the original complete repository gate on this current checkout\n"
    require(body.count(marker) == 1, "Original complete repository gate disappeared")
    controls = (
        "      - name: Check all additive current source relations and exact Release admission\n"
        "        run: |\n"
        "          set -euo pipefail\n"
        "          python3 -B " + CURRENT_CONTROL + ' -v > "$EVIDENCE/additive-current-controls.stdout.raw"'
        ' 2> "$EVIDENCE/additive-current-controls.stderr.raw"\n'
        '          python3 -B scripts/ci/test_hia_release_unsigned_current_v64.py -v'
        ' > "$EVIDENCE/current-release-controls.stdout.raw" 2> "$EVIDENCE/current-release-controls.stderr.raw"\n')
    body = body.replace(marker, controls + marker)
    return with_historical_checkouts(body, names)

def current_workflow(root=ROOT):
    verify_frozen_workflows(root)
    relations = profiles.reviewed_relations(root, require_complete=True)
    old = retained.current_workflow(root)
    header, jobs = retained.historical.jobs(old)
    roster = native_job_roster(root)
    require(set(jobs) == {retained.SOURCE_JOB, *roster, "native-typed-result-v23"},
            "The complete retained 27-job workflow differs")
    header = header.replace("name: Current V48 complete retained native profiles with G47 digests\n",
        "name: Current V48 V64 additive retained native profiles\n", 1)
    header = header.replace("group: hia-current-profiles-v42-", "group: hia-current-profiles-v48-v64-", 1)
    body = source_job() + "".join(
        transform_job(jobs[name], profile, relations["profiles"][profile])
        for name, profile in roster.items())
    raw = (header + "jobs:\n" + body).encode()
    require(len(raw) < 490000, "The complete current workflow exceeds its original byte budget")
    retained.historical.validate_job_env_contexts(raw)
    return raw

def validate(root=ROOT, *, actual_git=False):
    root = Path(root).resolve(strict=True)
    verify_frozen_workflows(root)
    old = retained.validate(root, actual_git=actual_git)
    value = profiles.reviewed_relations(root, require_complete=True)
    for profile in value["profiles"]:
        profiles.source_relation(profile, root)
    require(profiles.regular(root, WORKFLOW)[0] == current_workflow(root),
            "Current workflow changed a complete original native obligation")
    retained.historical.validate_job_env_contexts(profiles.regular(root, WORKFLOW)[0])
    return {"current_native_jobs": 26, "current_native_profiles": 24,
        "original_native_jobs": 27, "separate_public_native_jobs": 1,
        "separate_public_profile": profiles.SEPARATE_PUBLIC_PROFILE,
        "separate_current_consumer_contexts": 31, "old_three_workflows_modified": False,
        "retained_coverage": old, "historical_results_qualify_current": False,
        "native_execution_performed": False, "whole_chain_qualified": False}

def source_names(root=ROOT):
    catalog = retained.reviewed_catalog(root)
    names = [HELPER, CONTROL, CURRENT_CONTROL, WORKFLOW, retained.HELPER,
             retained.historical.HELPER, profiles.previous.HELPER, profiles.previous.CATALOG,
             profiles.previous.RELATIONS, *FROZEN_WORKFLOWS, retained.CONSUMER_ARCHIVE,
             profiles.previous.ROUTING_HISTORY, *profiles.previous.ROUTING_HISTORY_FILES,
             "scripts/ci/README-hia-current-source-routing-v42.md",
             *("scripts/ci/" + n for n in (*retained.CONTROL_FILES, *EXTRA_RETAINED_CONTROLS)),
             *profiles.COMMON_SOURCES, *retained.current_inputs.SOURCE_NAMES]
    for name, spec in catalog["profiles"].items():
        if "retained_driver" in spec:
            names.extend(profiles.previous.source_files(name, root))
    for name in profiles.reviewed_relations(root, require_complete=True)["profiles"]:
        names.extend(profiles.source_files(name, root))
    for row in catalog["workflows"]:
        names.extend((row["path"], row["archive"]))
        names.extend(v["archive"] for v in row.get("historical_job_scopes", {}).values())
    return tuple(dict.fromkeys(names))

def git(root, *args):
    import subprocess
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(["git", "--no-replace-objects", *args],
        cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)

def capture_current_route_archives(root, head, captured, actual):
    """Bind the exact retained archives outside the unchanged active-source map."""
    require(type(captured) is dict and type(actual) is dict
            and type(actual.get("sources")) is dict,
            "Current route archive capture needs the complete actual source maps")
    declarations = CURRENT_ROUTE_ARCHIVE_INPUTS
    require(type(declarations) is dict and len(declarations) == 35
            and set(captured) - set(actual["sources"]) == set(declarations)
            and not set(declarations).intersection(actual["sources"]),
            "The exact current route archive domain changed")
    require(all(actual["sources"].get(name) == profiles.identity(raw)
                for name, raw in captured.items() if name not in declarations),
            "A current route source escaped the actual complete producer capture")
    sources, bindings, modes = {}, {}, {}
    for name, expected in declarations.items():
        require(type(expected) is dict and set(expected) == {
                    "bytes", "sha256", "git_blob", "git_mode", "physical_mode"}
                and type(expected["bytes"]) is int and expected["bytes"] > 0
                and type(expected["sha256"]) is str
                and re.fullmatch(r"[0-9a-f]{64}", expected["sha256"])
                and type(expected["git_blob"]) is str
                and re.fullmatch(r"[0-9a-f]{40}", expected["git_blob"])
                and expected["git_mode"] == "100644"
                and expected["physical_mode"] == "0644",
                "An exact current route archive declaration changed")
        raw, mode = profiles.regular(root, name)
        expected_pin = {key: expected[key] for key in ("bytes", "sha256")}
        observed_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                                    usedforsecurity=False).hexdigest()
        require(stat.S_ISREG(mode) and stat.S_IMODE(mode) == 0o644
                and profiles.identity(raw) == expected_pin
                and observed_blob == expected["git_blob"]
                and profiles.tracked(root, head, name) == raw == captured[name],
                "A current route archive differs from its exact genuine HEAD bytes or mode: " + name)
        sources[name] = expected_pin
        bindings[name] = {"git_blob": observed_blob, "git_mode": "100644"}
        modes[name] = "0644"
    return {"schema": CURRENT_ROUTE_ARCHIVE_SCHEMA,
            "source_count": len(sources), "sources": sources,
            "git_bindings": bindings, "physical_modes": modes,
            "all_archives_match_genuine_head": True,
            "retained_capture_fields_modified": False}

def snapshot(root, head):
    root = Path(root).resolve(strict=True)
    require(root == ROOT and type(head) is str and re.fullmatch(r"[0-9a-f]{40}", head)
            and git(root, "rev-parse", "HEAD").decode().strip() == head,
            "Current source coverage requires the genuine triggering head")
    require(not git(root, "status", "--porcelain", "--untracked-files=all"),
            "Actual current source has local changes")
    coverage = validate(root, actual_git=True)
    names = source_names(root)
    captured = {name: profiles.tracked(root, head, name) for name in names}
    reader = profiles.compat.load_reader(root, head)
    actual = reader.source_snapshot(root, head)
    identities = {name: profiles.identity(raw) for name, raw in captured.items()}
    archives = capture_current_route_archives(root, head, captured, actual)
    require(captured == {name: profiles.tracked(root, head, name) for name in names}
            and git(root, "rev-parse", "HEAD").decode().strip() == head
            and not git(root, "status", "--porcelain", "--untracked-files=all"),
            "Current route source or Git context changed during admission")
    python = Path(sys.executable).resolve(strict=True)
    return {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
            "coverage": coverage, "sources": identities, "actual_complete_capture": actual,
            "retained_archive_capture": archives,
            "python": {"path": str(python), **profiles.identity(python.read_bytes())}}

def previous_scope(before, current):
    require(type(before) is dict and before.get("schema") == SCHEMA
            and before.get("phase") == "before" and before.get("status") == "PASS_SOURCE"
            and before.get("native_execution_performed") is False
            and before.get("historical_results_qualify_current") is False
            and before.get("whole_chain_native") is False
            and before.get("production_activation") is False
            and before.get("source") == current,
            "Missing or changed complete current source interval")

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--phase", choices=("before", "after"), required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    output = args.output.absolute()
    require(not output.exists() and not output.is_symlink()
            and not output.resolve().is_relative_to(ROOT),
            "Fresh external source evidence is required")
    report = {"schema": SCHEMA, "status": "FAIL", "phase": args.phase,
              "native_execution_performed": False, "historical_results_qualify_current": False,
              "current_native_profiles_qualified": False, "current_31_contexts_qualified": False,
              "whole_chain_native": False, "production_activation": False}
    try:
        report["source"] = snapshot(ROOT, args.expected_head)
        if args.phase == "after":
            before = profiles.strict_json(output.with_name("source-scope-before.json").read_bytes())
            previous_scope(before, report["source"])
        report["status"] = "PASS_SOURCE"
    except BaseException as error:
        report["failure"] = repr(error)
        report["traceback"] = traceback.format_exc()
    finally:
        output.parent.mkdir(parents=True, exist_ok=True)
        require(output.parent.resolve(strict=True) == output.parent, "Linked evidence parent")
        raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
        fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({key: report[key] for key in ("schema", "status", "phase", "native_execution_performed")}))
    return 0 if report["status"] == "PASS_SOURCE" else 1

if __name__ == "__main__":
    raise SystemExit(main())
