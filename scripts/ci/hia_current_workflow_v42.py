#!/usr/bin/env python3
"""Check explicit current coverage and genuine historical workflow source scopes.

This is source admission only. It neither executes native programs nor joins
historical results into current qualification. Each native job remains a
separate actual execution, with its own current receipt namespace.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import traceback

import hia_current_profile_v42 as source
import hia_workflow_source_scope_v42 as historical

ROOT = Path(__file__).resolve().parents[2]
HELPER = "scripts/ci/hia_current_workflow_v42.py"
WORKFLOW = ".github/workflows/hia-current-profiles-v42.yml"
CONSUMER_WORKFLOW = ".github/workflows/generation-current-consumers-v42.yml"
DIGEST_WORKFLOW = ".github/workflows/generation-recovery-digests-v47.yml"
ROUTING_HISTORY_HEAD = "5be21c02d969765a145caaab166ee73652d455fa"
ROUTING_HISTORY_ROOT = ".github/workflow-history/current-routing-v48/"
CONSUMER_ARCHIVE = historical.ARCHIVE_ROOT + "generation-current-consumers-v42-initial.yml"
CHECKOUT = historical.CHECKOUT
SOURCE_JOB = "source-and-archive-current-v42"
SOURCE_CHECK = "python3 -B " + HELPER
SCHEMA = "trnm.hia-current-workflow-source-coverage.v42"
CONTROL_FILES = (
    "test_hia_workflow_source_scope_v42.py",
    "test_hia_current_profiles_v42.py",
    "test_hia_current_execution_scope_v49.py",
    "test_hia_generation_current_consumers_v49.py",
    "test_hia_generation_current_join_v49.py",
    "test_hia_generation_current_observation_v49.py",
    "test_hia_current_profile_common_v49.py",
    "test_generation_witness_owned_transport_current_v49.py",
    "test_hia_worker_current_graph_v42.py",
    "test_worker_current_graph_v49.py",
    "test_hia_release_unsigned_current_v49.py",
    "test_hia_original_observer_inputs_current_v49.py",
    "test_generation_witness_optimized_native_stack_current_v49.py",
)
# Filled from the reviewed immutable archive blobs, not inferred from whichever
# jobs happen to remain in the active workflow.
REVIEWED_SCOPES = {'.github/workflows/generation-checked-bulk-consumer-v37.yml': ['523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b',
                                                                '9437836036ded4354db225e411d3e274493d84d0',
                                                                ['generation-checked-bulk-consumer-v37']],
 '.github/workflows/generation-checkpoint-v22.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                     'cbe8aaf2712dee7ff02651d4aca88bac9434bf69',
                                                     ['generation-checkpoint-v22']],
 '.github/workflows/generation-current-consumers-v40.yml': ['f8b26a32b3767600c15be1167bf76b5dc7eb4a04',
                                                            '00911dbd90538672966dc9943be5e2aace3224bd',
                                                            ['current-consumers-v42']],
 '.github/workflows/generation-dispatch-consumer-v40.yml': ['f8b26a32b3767600c15be1167bf76b5dc7eb4a04',
                                                            'fbee077f9ea1c6c69a599b83ec84d4f83a07b1fc',
                                                            ['current-consumers-v42']],
 '.github/workflows/generation-native-current-v14.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                         '437f7310a17d615860f85c316735cf431d33d202',
                                                         ['generation-native-current-v14']],
 '.github/workflows/generation-native-mutation-v29.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                          'f3e3b26ac5588906a84932d7ac718176115b19f9',
                                                          ['generation-native-mutation-v29']],
 '.github/workflows/generation-optimized-native-mutation-v31.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                                    'd8f87338045e461078b325263c4a1e484d186e7d',
                                                                    ['generation-optimized-native-mutation-v31']],
 '.github/workflows/generation-physical-result-v23.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                          '09345613abb4828ce345b77e58b49b79ad8fc36c',
                                                          ['generation-physical-result-v23']],
 '.github/workflows/generation-sqlite-fenced-prepare-v21.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                                '3485652b52950ed711a51ba93cfa45254d84b713',
                                                                ['generation-sqlite-fenced-prepare-v21']],
 '.github/workflows/generation-sqlite-readback-owned-witness-v18.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                                        '0ac54b259215a6b737b63824e41b28aedaf331e7',
                                                                        ['generation-sqlite-readback-owned-witness-v18']],
 '.github/workflows/generation-sqlite-readback-recoverable-owner-v20.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                                            'dc39007e011514b7dc28b9e0bab2e02e14679949',
                                                                            ['generation-sqlite-readback-recoverable-owner-v20']],
 '.github/workflows/generation-streaming-bulk-fold-v34.yml': ['523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b',
                                                              '0b23b779ba7483270964eebc19ce6e4caec85921',
                                                              ['generation-streaming-bulk-fold-v34']],
 '.github/workflows/generation-streaming-local-mutation-v33.yml': ['523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b',
                                                                   '38006d3013badfcd3bd78b55487f1eabfe77c4b8',
                                                                   ['generation-streaming-local-mutation-v33']],
 '.github/workflows/generation-streaming-prepare-v32.yml': ['523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b',
                                                            'ca74ea51e330e1af465618b8f8ff6d430a775614',
                                                            ['generation-streaming-prepare-v32']],
 '.github/workflows/generation-verify-consumer-v39.yml': ['523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b',
                                                          '0022bee1e47ba54e9d2fb99ef164de3128363311',
                                                          ['generation-verify-consumer-v39']],
 '.github/workflows/generation-witness-binding-v15.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                          '14d94cbc03d66b707d2c709caa32762456cef667',
                                                          ['generation-witness-binding-v15']],
 '.github/workflows/generation-witness-constructor-v17.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                              '88f4395e97942623e8c9d76973d7ff585968e5c3',
                                                              ['generation-witness-constructor-v17']],
 '.github/workflows/generation-witness-linux-io-v26.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                           '16043e4e9b9c538844a2b1b3d092c2fa0f6d88e3',
                                                           ['generation-witness-linux-io-v26']],
 '.github/workflows/generation-witness-native-stack-v27.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                               'ec03d5693c4033fb194088c5312a64458290a883',
                                                               ['generation-witness-native-stack-v27']],
 '.github/workflows/generation-witness-optimized-native-stack-v30.yml': ['523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b',
                                                                         '793cf507272b4334ab7c7878509ace1f2f2ce6ac',
                                                                         ['generation-witness-optimized-native-stack-v30']],
 '.github/workflows/generation-witness-owned-transport-v25.yml': ['523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b',
                                                                  '0063dadaafe00cc8701c062a3b203e83f4b40332',
                                                                  ['generation-witness-owned-transport-v25']],
 '.github/workflows/generation-witness-request-v16.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                          '8983b47b551767bd6905b4f0e38d36965748214b',
                                                          ['generation-witness-request-v16']],
 '.github/workflows/pq-sign-matrix-cache-v24.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                    'a060f9a073428fcd0a420042a0240d8cae382939',
                                                    ['pq-sign-matrix-cache-v24']],
 '.github/workflows/release-unsigned-source-pair-v3.yml': ['523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b',
                                                           '837e1486b1b524d6c8ada5b84f6746dcf4446caa',
                                                           ['release-unsigned-current-v6']],
 '.github/workflows/worker-persisted-v9-qualification.yml': ['a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c',
                                                             'e710fe2e4841ae16dd06823483d7dccd19100c53',
                                                             ['worker-current-v42',
                                                              'release-unsigned-current-v6']],
 '.github/workflows/generation-current-consumers-v41.yml': ['c8f1837dd06584ad3b6d4924588386e6e50cc87a',
                                                            'ff42e97605a71f2029fafebc1c3dd277a6e65fbc',
                                                            ['current-consumers-v42']]}
OBLIGATIONS = (('.github/workflows/generation-checked-bulk-consumer-v37.yml',
  'native-generation-checked-bulk-v37',
  'generation-checked-bulk-consumer-v37'),
 ('.github/workflows/generation-checkpoint-v22.yml',
  'physical-generation-checkpoint-v22',
  'generation-checkpoint-v22'),
 ('.github/workflows/generation-current-consumers-v40.yml',
  'current-complete-generation-v40',
  'current-consumers-v42'),
 ('.github/workflows/generation-dispatch-consumer-v40.yml',
  'current-complete-dispatch-v40',
  'current-consumers-v42'),
 ('.github/workflows/generation-native-current-v14.yml',
  'normal-native-composition-v14',
  'generation-native-current-v14'),
 ('.github/workflows/generation-native-mutation-v29.yml',
  'native-generation-mutation-v29',
  'generation-native-mutation-v29'),
 ('.github/workflows/generation-optimized-native-mutation-v31.yml',
  'native-generation-mutation-v31',
  'generation-optimized-native-mutation-v31'),
 ('.github/workflows/generation-physical-result-v23.yml',
  'native-typed-result-v23',
  'generation-physical-result-v23'),
 ('.github/workflows/generation-sqlite-fenced-prepare-v21.yml',
  'physical-recovery-fence-v21',
  'generation-sqlite-fenced-prepare-v21'),
 ('.github/workflows/generation-sqlite-readback-owned-witness-v18.yml',
  'normal-generation-owned-readback-v18',
  'generation-sqlite-readback-owned-witness-v18'),
 ('.github/workflows/generation-sqlite-readback-recoverable-owner-v20.yml',
  'recoverable-constructor-ownership-v20',
  'generation-sqlite-readback-recoverable-owner-v20'),
 ('.github/workflows/generation-streaming-bulk-fold-v34.yml',
  'native-generation-bulk-fold-v34',
  'generation-streaming-bulk-fold-v34'),
 ('.github/workflows/generation-streaming-local-mutation-v33.yml',
  'native-generation-local-mutation-v33',
  'generation-streaming-local-mutation-v33'),
 ('.github/workflows/generation-streaming-prepare-v32.yml',
  'native-generation-prepare-v32',
  'generation-streaming-prepare-v32'),
 ('.github/workflows/generation-verify-consumer-v39.yml',
  'native-generation-verify-v39',
  'generation-verify-consumer-v39'),
 ('.github/workflows/generation-witness-binding-v15.yml',
  'normal-generation-binding-v15',
  'generation-witness-binding-v15'),
 ('.github/workflows/generation-witness-constructor-v17.yml',
  'normal-generation-constructor-v17',
  'generation-witness-constructor-v17'),
 ('.github/workflows/generation-witness-linux-io-v26.yml',
  'native-linux-io-v26',
  'generation-witness-linux-io-v26'),
 ('.github/workflows/generation-witness-native-stack-v27.yml',
  'native-witness-stack-v27',
  'generation-witness-native-stack-v27'),
 ('.github/workflows/generation-witness-optimized-native-stack-v30.yml',
  'native-witness-stack-v30',
  'generation-witness-optimized-native-stack-v30'),
 ('.github/workflows/generation-witness-owned-transport-v25.yml',
  'owned-typed-witness-v25',
  'generation-witness-owned-transport-v25'),
 ('.github/workflows/generation-witness-request-v16.yml',
  'normal-native-request-v16',
  'generation-witness-request-v16'),
 ('.github/workflows/pq-sign-matrix-cache-v24.yml', 'pq-sign-matrix-cache-v24', 'pq-sign-matrix-cache-v24'),
 ('.github/workflows/release-unsigned-source-pair-v3.yml',
  'current-release-unsigned-current-graph-v4',
  'release-unsigned-current-v6'),
 ('.github/workflows/worker-persisted-v9-qualification.yml',
  'complete-worker-current-graph-v10',
  'worker-current-v42'),
 ('.github/workflows/worker-persisted-v9-qualification.yml',
  'complete-release-unsigned-v2',
  'release-unsigned-current-v6'),
 ('.github/workflows/generation-current-consumers-v41.yml',
  'current-complete-generation-v41',
  'current-consumers-v42'),
 ('.github/workflows/generation-current-consumers-v41.yml',
  'current-complete-generation-v41-join',
  'current-consumers-v42'))
CONSUMER_ARCHIVE_IDENTITY = {'bytes': 12474, 'sha256': '85ecf4ef1b129d79a3357f499d4c89399432129ac7d0e41f3511ef6006126340'}


def require(condition, message):
    source.require(condition, message)


def replace_once(text, old, new, reason):
    require(text.count(old) == 1, reason)
    return text.replace(old, new, 1)


WITNESS_V2_WORKFLOW = ".github/workflows/generation-witness-owned-transport-current-v2.yml"
WITNESS_V3_PROFILE = "generation-witness-owned-transport-current-v3"
REVIEWED_SCOPES[WITNESS_V2_WORKFLOW] = [
    "b84fd5dd5900bd563c07e77cd8cc80a9c752bd04",
    "9d160bae552a27388fe30b8fb1f27f96b1a58ed8", [WITNESS_V3_PROFILE]]
OBLIGATIONS = (*OBLIGATIONS,
    (WITNESS_V2_WORKFLOW, "current-owned-typed-witness-v2", WITNESS_V3_PROFILE))


WORKER_V11_WORKFLOW = ".github/workflows/worker-current-graph-v11.yml"
WORKER_V12_PROFILE = "worker-current-v12"
REVIEWED_SCOPES[WORKER_V11_WORKFLOW] = [
    "8eafe632e77abc78cd74b3a7b92bc56de27a3c82",
    "50dcfea9ebc40391a8757ac47bd0d4c1da08055e", [WORKER_V12_PROFILE]]
OBLIGATIONS = (*OBLIGATIONS,
    (WORKER_V11_WORKFLOW, "complete-worker-current-v41", WORKER_V12_PROFILE))


RELEASE_V5_WORKFLOW = ".github/workflows/release-unsigned-current-graph-v5.yml"
RELEASE_V6_PROFILE = "release-unsigned-current-v6"
REVIEWED_SCOPES[RELEASE_V5_WORKFLOW] = [
    "dca41bf0a11451e7e19f01f49708eae26124713a",
    "94f1aad08ef7cdab34f9cf9477d1e937bc84f195", [RELEASE_V6_PROFILE]]
OBLIGATIONS = (*OBLIGATIONS,
    (RELEASE_V5_WORKFLOW, "current-release-unsigned-current-graph-v5", RELEASE_V6_PROFILE))


def reviewed_catalog(root=ROOT):
    observed = historical.catalog(root)
    expected_paths = list(REVIEWED_SCOPES)
    require([row["path"] for row in observed["workflows"]] == expected_paths,
            "The complete reviewed historical workflow roster or order changed")
    for row in observed["workflows"]:
        expected = REVIEWED_SCOPES[row["path"]]
        require([row.get("historical_head"), row.get("historical_blob"),
                 row.get("current_profiles")] == expected,
                "Historical source authority or current replacement coverage changed")
        raw = historical.archive(root, row)
        for name in historical.jobs(raw)[1]:
            historical.job_scope(root, row, name, raw)
    require(type(observed.get("profiles")) is dict
            and set(observed["profiles"]) == {profile for _, _, profile in OBLIGATIONS},
            "Every retained profile needs an explicit current replacement")
    require(observed["profiles"]["current-consumers-v42"] == {
        "current_driver": "scripts/ci/run_generation_current_consumers_v49.py",
        "current_workflow": CONSUMER_WORKFLOW,
        "scope": "31-current-complete-original-profile-library-contexts-five-selected-coordinators-and-common-readback-checkpoint-g47-recovery-digests-v49",
        "execution_scope": "scripts/ci/hia_current_execution_scope_v49.json",
        "additional_current_workflow": DIGEST_WORKFLOW},
        "A scoped or older consumer route cannot replace complete current coverage")
    for name, profile in observed["profiles"].items():
        if name != "current-consumers-v42":
            require(type(profile) is dict and profile.get("current_workflow") == WORKFLOW
                    and profile.get("require_original_native_profile_and_commands") is True,
                    "The actual complete current native workflow must execute each profile")
    return observed


def current_source_step(*, phase):
    require(phase in ("before", "after"), "Unknown current source interval")
    guard = "        if: always()\n" if phase == "after" else ""
    return ("      - name: " + ("Admit" if phase == "before" else "Recheck")
            + " explicit current and historical source coverage\n" + guard
            + "        run: |\n"
            + "          set -euo pipefail\n"
            + "          " + SOURCE_CHECK + " --expected-head \"$EXPECTED_HEAD\" \\\n"
            + "            --phase " + phase + " --output \"$EVIDENCE/source-scope-" + phase + ".json\"\n")


def original_profile(row, name):
    matches = [profile for path, job, profile in OBLIGATIONS
               if path == row["path"] and job == name]
    require(len(matches) == 1 and matches[0] in row["current_profiles"],
            "An original job has no unique explicit current coverage")
    return matches[0]


def current_cargo_routes(text, root=ROOT):
    migration = source.cargo_v49_migration(root)
    for before, after in migration["workflow_replacements"]:
        text = text.replace(before, after)
    return text


def previous_cargo_routes(text, root=ROOT):
    """Reverse reviewed source-path edits for the unchanged native-job digest."""
    migration = source.cargo_v49_migration(root)
    excluded = set(migration["workflow_inverse_exclusions"])
    for before, after in reversed(migration["workflow_replacements"]):
        if before not in excluded:
            text = text.replace(after, before)
    return text


def current_job(root, catalog, row, name, body):
    """Preserve the complete native job; change only the admitted source route."""
    profile = original_profile(row, name)
    require(profile != "current-consumers-v42", "Complete consumers use their own 31-context route")
    spec = catalog["profiles"][profile]
    source.source_relation(profile, root)
    require("    needs:" not in body and body.count("    steps:\n") == 1,
            "Retained native job dependencies changed")
    body = replace_once(body, "    runs-on: ", "    needs: " + SOURCE_JOB + "\n    runs-on: ",
                        "A retained native job needs its original host")
    # The inputs.v8 reader validates the actual current source and graph. No old
    # metadata, receipt, source snapshot or reader globals are projected.
    input_pattern = (r"scripts/ci/hia_exact_ci_inputs(?:_v41)?\.py" if row["path"] == RELEASE_V5_WORKFLOW
                     else r"scripts/ci/hia_exact_ci_inputs_v41\.py" if profile in (WITNESS_V3_PROFILE, WORKER_V12_PROFILE)
                     else r"scripts/ci/hia_exact_ci_inputs(?:_v32)?\.py")
    body, changes = re.subn(
        input_pattern,
        "scripts/ci/hia_exact_ci_inputs_v42.py", body)
    require(changes >= 2, "The original input preparation and failure archive are required")
    retained = ("scripts/ci/hia_release_unsigned_full_v5.py" if row["path"] == RELEASE_V5_WORKFLOW
                else spec["retained_driver"])
    if name == "complete-release-unsigned-v2":
        # V6 preserves the full V2 native suite through its pinned suite engine,
        # and executes the actual current crate as an additional source domain.
        retained = "scripts/ci/hia_release_unsigned_full_v2.py"
    body = replace_once(body, retained, spec["current_driver"],
                        "The original native profile invocation changed")
    replacements = {
        "scripts/ci/test_hia_current_graph_compat_v37.py --graph-documents":
            "scripts/ci/test_hia_exact_ci_graph_v42.py",
        "scripts/ci/test_generation_witness_optimized_native_stack_current_v1.py":
            "scripts/ci/test_generation_witness_optimized_native_stack_current_v42.py",
        "scripts/ci/test_hia_release_unsigned_full_v4.py":
            "scripts/ci/test_hia_release_unsigned_current_v6.py",
    }
    for old, new in replacements.items():
        if old in body and row["path"] != RELEASE_V5_WORKFLOW:
            body = replace_once(body, old, new, "An original source-control entry is ambiguous")
    if row["path"] == RELEASE_V5_WORKFLOW:
        for old, new in (("scripts/ci/test_hia_exact_ci_graph_v41.py", "scripts/ci/test_hia_exact_ci_graph_v42.py"),
                         ("scripts/ci/test_hia_release_unsigned_full_v5.py", "scripts/ci/test_hia_release_unsigned_current_v6.py")):
            body = replace_once(body, old, new, "The public V5 Release current admission changed")
    if profile == WITNESS_V3_PROFILE:
        for old, new in (
                ("scripts/ci/test_hia_exact_ci_graph_v41.py", "scripts/ci/test_hia_exact_ci_graph_v42.py"),
                ("scripts/ci/test_generation_witness_owned_transport_current_v2.py",
                 "scripts/ci/test_generation_witness_owned_transport_current_v3.py"),
                ("TRNM_V41_GRAPH_TEST_BASELINE", "TRNM_V42_GRAPH_TEST_BASELINE"),
                ("Verify exact V41 graph and unchanged original Witness admission controls",
                 "Verify exact V42 graph and unchanged original Witness admission controls")):
            body = replace_once(body, old, new, "The separate Witness current source admission changed")
    if profile == WORKER_V12_PROFILE:
        for old, new in (
                ("scripts/ci/test_hia_exact_ci_graph_v41.py", "scripts/ci/test_hia_exact_ci_graph_v42.py"),
                ("scripts/ci/test_worker_current_graph_v11.py", "scripts/ci/test_worker_current_graph_v12.py"),
                ("Check the V41 documents and new Worker source relation",
                 "Check the V42 documents and V12 Worker source relation"),
                ("Prepare original Rust registry and Hepta fixed point under exact V41 inputs",
                 "Prepare original Rust registry and Hepta fixed point under exact V42 inputs")):
            body = replace_once(body, old, new, "The separate V12 Worker current source admission changed")
    # Use a complete current producer checkout. Existing donor/reference
    # checkouts remain byte-for-byte identical, including their immutable refs.
    starts = list(re.finditer(r"(?m)^      - name: .+\n", body))
    producer = [i for i, step in enumerate(starts)
                if "          path: chain\n" in body[
                    step.start():starts[i + 1].start() if i + 1 < len(starts) else len(body)]]
    require(len(producer) == 1, "One actual current producer checkout is required")
    index = producer[0]
    begin, end = starts[index].start(), starts[index + 1].start()
    checkout = body[begin:end]
    sparse = re.search(r"(?ms)^          sparse-checkout-cone-mode: false\n"
                       r"          sparse-checkout: \|\n(?:            .*\n)+$", checkout)
    require(sparse is not None, "The reviewed producer checkout materialization differs")
    checkout = checkout[:sparse.start()]
    body = body[:begin] + checkout + body[end:]
    # The source-scope receipt is distinct from the native receipt; a PASS here
    # always says native execution was not performed by this source checker.
    entry = re.search(r"(?m)^      - name: (?:Prepare|Validate complete|Verify complete|Check the V42 documents).+\n", body)
    require(entry is not None, "Retained native input entry is missing")
    body = body[:entry.start()] + current_source_step(phase="before") + body[entry.start():]
    packaging = re.search(r"(?m)^      - name: (?:Package|Archive|Retain|Upload).+\n", body)
    require(packaging is not None, "Every current result must retain its original failure archive")
    body = body[:packaging.start()] + current_source_step(phase="after") + body[packaging.start():]
    body = re.sub(r"(?m)^(          name: )", r"\1current-v42-", body)
    return current_cargo_routes(body, root)


def source_job():
    controls = "".join(
        "          python3 -B scripts/ci/" + name + " -v > \"$EVIDENCE/" + name[:-3]
        + ".stdout.raw\" 2> \"$EVIDENCE/" + name[:-3] + ".stderr.raw\"\n"
        for name in CONTROL_FILES)
    return (
        "  " + SOURCE_JOB + ":\n"
        "    if: github.repository == 'TrillionniumFoundation/Trillionnium-Chain' && github.ref == 'refs/heads/feature/chain-hia-native'\n"
        "    runs-on: ubuntu-24.04\n"
        "    timeout-minutes: 30\n"
        "    defaults:\n"
        "      run:\n"
        "        shell: bash\n"
        "        working-directory: chain\n"
        "    env:\n"
        "      EXPECTED_HEAD: ${{ github.sha }}\n"
        "      PYTHONDONTWRITEBYTECODE: \"1\"\n"
        "    steps:\n"
        "      - name: Bind current source evidence after runner allocation\n"
        "        working-directory: ${{ github.workspace }}\n"
        "        run: |\n"
        "          set -euo pipefail\n"
        "          printf 'EVIDENCE=%s/current-v42-source-%s-%s\\n' \"$RUNNER_TEMP\" \"$GITHUB_RUN_ID\" \"$GITHUB_RUN_ATTEMPT\" >> \"$GITHUB_ENV\"\n"
        "      - name: Checkout the complete current source and genuine historical objects\n"
        "        uses: " + CHECKOUT + "\n"
        "        with:\n"
        "          ref: ${{ env.EXPECTED_HEAD }}\n"
        "          path: chain\n"
        "          fetch-depth: 0\n"
        "          persist-credentials: false\n"
        "      - name: Admit complete source routes and actual historical Git blobs\n"
        "        run: |\n"
        "          set -euo pipefail\n"
        "          mkdir -m 700 \"$EVIDENCE\"\n"
        "          bash scripts/project-preflight.sh --audit\n"
        "          " + SOURCE_CHECK + " --expected-head \"$EXPECTED_HEAD\" --phase before --output \"$EVIDENCE/source-scope-before.json\"\n"
        "      - name: Refuse incomplete coverage and source-domain projection\n"
        "        run: |\n"
        "          set -euo pipefail\n" + controls
        + "          python3 -B scripts/ci/test_hia_exact_ci_graph_v49.py -v --result \"$EVIDENCE/current-graph-documents.json\" > \"$EVIDENCE/current-graph-documents.stdout.raw\" 2> \"$EVIDENCE/current-graph-documents.stderr.raw\"\n"
        "      - name: Check the original complete repository gate on this current checkout\n"
        "        run: |\n"
        "          set -euo pipefail\n"
        "          python3 -B scripts/ci/check_repository.py > \"$EVIDENCE/original-repository.stdout.raw\" 2> \"$EVIDENCE/original-repository.stderr.raw\"\n"
        + current_source_step(phase="after")
        + "      - name: Retain all source gate successes and failures\n"
        "        if: always()\n"
        "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
        "        with:\n"
        "          name: current-v42-source-${{ env.EXPECTED_HEAD }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
        "          path: ${{ env.EVIDENCE }}\n"
        "          if-no-files-found: error\n"
        "          retention-days: 14\n")


def current_workflow(root=ROOT):
    catalog = reviewed_catalog(root)
    bodies, coverage = [], []
    for row in catalog["workflows"]:
        _, retained = historical.jobs(historical.archive(root, row))
        for name, body in retained.items():
            profile = original_profile(row, name)
            coverage.append((row["path"], name, profile))
            if profile != "current-consumers-v42":
                bodies.append(current_job(root, catalog, row, name, body))
    require(tuple(coverage) == OBLIGATIONS and len(bodies) == 27,
            "Every one of the 31 original jobs must retain its explicit current coverage")
    header = (
        "name: Current V49 complete retained native profiles with G47 digests\n"
        "# Historical workflow bytes and execution stay in their fixed source domains.\n"
        "# This route preserves every native obligation; both current V49 consumer routes run all 31 contexts.\n"
        "on:\n"
        "  workflow_dispatch:\n"
        "  push:\n"
        "    branches: [feature/chain-hia-native]\n"
        "permissions:\n"
        "  contents: read\n"
        "concurrency:\n"
        "  group: hia-current-profiles-v42-${{ github.sha }}\n"
        "  cancel-in-progress: false\n"
        "jobs:\n")
    raw = (header + source_job() + "".join(bodies)).encode()
    require(len(raw) < 490_000, "The complete current workflow exceeds its actual workflow size budget")
    historical.validate_job_env_contexts(raw)
    return raw


def current_consumers(root=ROOT):
    raw = source.regular(root, CONSUMER_ARCHIVE)[0]
    require(source.identity(raw) == CONSUMER_ARCHIVE_IDENTITY,
            "The original complete V42 consumer workflow source changed")
    text = raw.decode()
    # The current V49 reader admits the unchanged four axes plus G47 digests.
    # Original commands, profiles and deadlines retain their exact arguments;
    # evidence names move together to the distinct current execution domain.
    for old, new in (("scripts/ci/run_generation_current_consumers_v42.py",
                      "scripts/ci/run_generation_current_consumers_v49.py"),
                     ("scripts/ci/join_generation_current_consumers_v42.py",
                      "scripts/ci/join_generation_current_consumers_v49.py")):
        text = replace_once(text, "python3 -B " + old, "python3 -B " + new,
                            "The complete consumer execution entry changed")
    text = text.replace("gc42-", "gc49-")
    text = text.replace("generation-current-consumers-v42-", "generation-current-consumers-v49-")
    text = replace_once(text, "name: HIA V42 complete verify dispatch payment settlement combinations\n",
                        "name: HIA current V49 complete combinations with G47 recovery digests\n",
                        "The complete consumer workflow display name changed")
    text = replace_once(text, "no V42 native qualification", "no V49 native qualification",
                        "Checkout failure evidence lost its current namespace")
    # Run the complete route on every current-branch push, including all of the
    # paths that formerly triggered the 29 separate workflows.
    event = re.search(r"(?ms)^on:\n.*?(?=^[A-Za-z_])", text)
    require(event is not None and "    paths:\n" in event[0],
            "Original current consumer trigger scope changed")
    text = text[:event.start()] + "on:\n  workflow_dispatch:\n  push:\n    branches: [feature/chain-hia-native]\n" + text[event.end():]
    header, bodies = historical.jobs(text.encode())
    require(set(bodies) == {"current-complete-generation-v42", "current-complete-generation-v42-join"},
            "Complete current consumer group/join jobs changed")
    group = bodies["current-complete-generation-v42"]
    point = re.search(r"(?m)^      - name: Prepare .+\n", group)
    require(point is not None, "Current groups need the original actual input preparation")
    group = group[:point.start()] + current_source_step(phase="before") + group[point.start():]
    point = re.search(r"(?m)^      - name: (?:Package|Archive|Retain|Upload).+\n", group)
    require(point is not None, "All actual current group evidence must be preserved")
    group = group[:point.start()] + current_source_step(phase="after") + group[point.start():]
    bodies["current-complete-generation-v42"] = group
    return current_cargo_routes(header + "jobs:\n" + "".join(bodies.values()), root).encode()



def routing_history(root=ROOT, *, actual_git=False):
    """Keep exact published routing bytes separate from the current entry points."""
    raw = source.regular(root, source.ROUTING_HISTORY)[0]
    require(source.identity(raw)["sha256"] == source.ROUTING_HISTORY_SHA256,
            "The reviewed current-routing history manifest changed")
    manifest = json.loads(raw)
    require(manifest.get("schema") == "trnm.hia-current-routing-history.v48"
            and manifest.get("historical_head") == ROUTING_HISTORY_HEAD
            and manifest.get("historical_execution_qualifies_current") is False
            and type(manifest.get("files")) is dict and len(manifest["files"]) == 10,
            "Current routing cannot redefine its published predecessor")
    require(tuple(row["archive"] for row in manifest["files"].values()) == source.ROUTING_HISTORY_FILES,
            "The complete prior current routing source roster changed")
    for original, record in manifest["files"].items():
        require(record["archive"] == ROUTING_HISTORY_ROOT + original,
                "Historical routing source was redirected")
        archived = source.regular(root, record["archive"])[0]
        require(source.identity(archived) == {key: record[key] for key in ("bytes", "sha256")}
                and historical.blob(archived) == record["git_blob"],
                "A prior current routing source no longer has its exact published bytes")
        if actual_git:
            require(historical.git(root, "show", ROUTING_HISTORY_HEAD + ":" + original) == archived,
                    "Historical routing archive differs from the actual published Git object")
    return manifest


def current_digests(root=ROOT):
    """Render the third current entry without changing its G47 production ABI."""
    manifest = routing_history(root)
    original = source.regular(root, manifest["files"][DIGEST_WORKFLOW]["archive"])[0]
    text = original.decode()
    replacements = (
        ("name: HIA V47 recovery digests and complete current consumers\n",
         "name: HIA current V49 complete consumers with G47 recovery digests\n", 1),
        ("scripts/ci/run_generation_current_consumers_v47.py", "scripts/ci/run_generation_current_consumers_v49.py", 1),
        ("scripts/ci/join_generation_current_consumers_v47.py", "scripts/ci/join_generation_current_consumers_v49.py", 1),
        ("scripts/ci/test_hia_current_execution_scope_v47.py", "scripts/ci/test_hia_current_execution_scope_v49.py", 2),
        ("the frozen V47 source and test roster", "the current V49 source and G47 test roster", 2),
        ("v47-source-controls", "v49-source-controls", 4),
        ("no V47 native qualification", "no V49 native qualification", 1),
        ("gc47-", "gc49-", 10),
        ("generation-recovery-digests-v47-", "generation-recovery-digests-current-v49-", 5),
    )
    for old, new, count in replacements:
        require(text.count(old) == count, "The reviewed third current workflow relation changed: " + old)
        text = text.replace(old, new)
    header, bodies = historical.jobs(text.encode())
    require(set(bodies) == {"current-recovery-digests-v47", "current-recovery-digests-v47-join"},
            "The original G47 workflow group and join job obligations changed")
    group = bodies["current-recovery-digests-v47"]
    point = re.search(r"(?m)^      - name: Prepare .+\n", group)
    require(point is not None, "G47 current groups lost their actual V42 input preparation")
    group = group[:point.start()] + current_source_step(phase="before") + group[point.start():]
    point = re.search(r"(?m)^      - name: Package .+\n", group)
    require(point is not None, "G47 current groups lost retained failure evidence")
    group = group[:point.start()] + current_source_step(phase="after") + group[point.start():]
    bodies["current-recovery-digests-v47"] = group
    return current_cargo_routes(header + "jobs:\n" + "".join(bodies.values()), root).encode()



def current_source_migration(root=ROOT, *, actual_git=False):
    """Check the explicit V49 source migration without executing a native workload."""
    import hia_current_execution_scope_v49 as execution_scope
    require(Path(execution_scope.__file__).resolve(strict=True)
            == ROOT / "scripts/ci/hia_current_execution_scope_v49.py",
            "Current migration reader belongs to another source root")
    value = execution_scope.document(root)
    history = execution_scope.historical_routing(value, root)
    migration = execution_scope.component_registration_migration(value, root)
    require(source.identity(source.regular(root, source.V49_ROUTING_HISTORY)[0])["sha256"]
            == source.V49_ROUTING_HISTORY_SHA256,
            "The complete V48 routing-history archive changed")
    if actual_git:
        for original, archive in history["aliases"].items():
            require(historical.git(root, "show", history["head"] + ":" + original)
                    == source.regular(root, archive)[0],
                    "V48 routing archive differs from its genuine published Git object")
        previous = migration["previous_registry"]
        require(historical.git(root, "show", previous["head"] + ":" + previous["path"])
                == source.regular(root, previous["archive"])[0],
                "Previous complete registry differs from its genuine published Git object")
    cargo = source.cargo_v49_internal_sources(root)
    for kind in ("profiles", "controls", "components", "internal_components"):
        for row in cargo[kind].values():
            name = row.get("base_current_driver", row.get("retained_driver"))
            wanted = row.get("base_current_identity", row.get("retained_identity"))
            raw = source.regular(root, name)[0]
            require(source.identity(raw) == wanted, "A genuine prior Cargo route changed")
            if actual_git:
                require(raw == historical.git(root, "show", cargo["baseline_head"] + ":" + name),
                        "A prior Cargo route is not its authentic published Git blob")
    return migration


def validate(root=ROOT, *, actual_git=False):
    root = Path(root).resolve(strict=True)
    catalog = reviewed_catalog(root)
    routing_history(root, actual_git=actual_git)
    current_source_migration(root, actual_git=actual_git)
    for name in (WORKFLOW, CONSUMER_WORKFLOW, DIGEST_WORKFLOW, *(row["path"] for row in catalog["workflows"])):
        historical.validate_job_env_contexts(source.regular(root, name)[0])
    require(source.regular(root, WORKFLOW)[0] == current_workflow(root),
            "Current workflow dropped or altered a retained native obligation")
    require(source.regular(root, CONSUMER_WORKFLOW)[0] == current_consumers(root),
            "Current source migration changed the full 31-context native route")
    require(source.regular(root, DIGEST_WORKFLOW)[0] == current_digests(root),
            "Current G47 digest route differs from its complete V49 execution relation")
    scopes = []
    for row in catalog["workflows"]:
        raw = historical.archive(root, row)
        require(source.regular(root, row["path"])[0] == historical.historical_workflow(raw, row, root),
                "Historical wrapper changes more than its explicit fixed-source scope")
        for job in historical.jobs(raw)[1]:
            selected, original = historical.job_scope(root, row, job, raw)
            if actual_git:
                require(historical.git(root, "show", selected["historical_head"] + ":" + row["path"]) == original,
                        "Archived workflow does not equal its genuine historical Git source")
                if "historical_rust_tree" in selected:
                    require(historical.git(root, "rev-parse", selected["historical_head"] + ":trillionnium").decode().strip()
                            == selected["historical_rust_tree"],
                            "The V2 source scope does not have its original frozen Rust tree")
            scopes.append({"workflow": row["path"], "job": job, **selected,
                           "current_profile": original_profile(row, job)})
    return {"historical_workflows": 29, "original_jobs": len(scopes),
            "current_native_jobs": 27, "current_native_profiles": 25,
            "separate_current_consumer_contexts": 31,
            "active_current_workflows": [WORKFLOW, CONSUMER_WORKFLOW, DIGEST_WORKFLOW],
            "current_execution_namespace": "v49", "production_recovery_digest_namespace": "v47",
            "actual_historical_git_bytes_checked": actual_git,
            "original_job_scopes": scopes}


def source_names(root=ROOT):
    catalog = reviewed_catalog(root)
    names = [HELPER, historical.HELPER, source.HELPER, source.CATALOG, source.RELATIONS,
             WORKFLOW, CONSUMER_WORKFLOW, DIGEST_WORKFLOW, CONSUMER_ARCHIVE,
             source.ROUTING_HISTORY, *source.ROUTING_HISTORY_FILES,
             "scripts/ci/README-hia-current-source-routing-v42.md",
             *("scripts/ci/" + name for name in CONTROL_FILES)]
    for profile, spec in catalog["profiles"].items():
        if "retained_driver" in spec:
            names.extend(source.source_files(profile, root))
    for row in catalog["workflows"]:
        names.extend((row["path"], row["archive"]))
        names.extend(item["archive"] for item in row.get("historical_job_scopes", {}).values())
    return tuple(dict.fromkeys(names))


def snapshot(root, head):
    require(root == ROOT and type(head) is str and re.fullmatch(r"[0-9a-f]{40}", head)
            and historical.git(root, "rev-parse", "HEAD").decode().strip() == head,
            "Current source coverage requires the genuine triggering Git head")
    require(not historical.git(root, "status", "--porcelain", "--untracked-files=all"),
            "Actual current source has local changes")
    coverage = validate(root, actual_git=True)
    files = {name: source.identity(source.tracked(root, head, name)) for name in source_names(root)}
    return {"head": head, "tree": historical.git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
            "coverage": coverage, "sources": files,
            "python": {"path": str(Path(sys.executable).resolve(strict=True)),
                       **source.identity(Path(sys.executable).resolve(strict=True).read_bytes())}}


def previous_scope(before, after):
    require(type(before) is dict and before.get("schema") == SCHEMA
            and before.get("status") == "PASS" and before.get("phase") == "before"
            and type(before.get("source")) is dict
            and json.dumps(before["source"], sort_keys=True, allow_nan=False)
                == json.dumps(after, sort_keys=True, allow_nan=False)
            and all(before.get(key) is False for key in (
                "native_execution_performed", "historical_results_qualify_current",
                "current_native_profiles_qualified", "current_31_contexts_qualified",
                "whole_chain_native", "production_activation")),
            "Current source coverage interval changed or promoted source checks")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--phase", choices=("before", "after"), required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    require(not output.exists() and not output.is_relative_to(ROOT), "Fresh external source evidence required")
    report = {"schema": SCHEMA, "status": "FAIL", "phase": args.phase,
              "native_execution_performed": False, "historical_results_qualify_current": False,
              "current_native_profiles_qualified": False, "current_31_contexts_qualified": False,
              "whole_chain_native": False, "production_activation": False}
    try:
        report["source"] = snapshot(ROOT, args.expected_head)
        if args.phase == "after":
            before = json.loads(output.with_name("source-scope-before.json").read_bytes())
            previous_scope(before, report["source"])
        report["status"] = "PASS"
    except BaseException as error:
        report["failure"] = repr(error)
        report["traceback"] = traceback.format_exc()
    finally:
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    print(json.dumps({key: report[key] for key in ("schema", "status", "phase", "native_execution_performed")}))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
