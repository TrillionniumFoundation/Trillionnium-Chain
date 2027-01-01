"""Explicit historical shell-leaf fixtures for six retained source-only modules.

The two current leaves have complete fixed identities and six finite reverse
operations. Every earlier inverse, reader, and test remains byte for byte.
These historical observations do not qualify current native implementations.
"""
from __future__ import annotations
from contextlib import contextmanager
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys

SELF = 'hia/tests/worker_shell_historical_views_v1.py'
MAIN = 'trillionnium/crates/trnm-worker-agent/src/main.rs'
LIB = 'trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs'
SCHEMA = 'trnm.worker-shell-historical-source-view.v1'
STAGE = 'shell-leaf-integration-before-clock-and-ingress-v1'
MODULE_STAGES = {'hia.tests.test_worker_shell_integration_inverse': 'shell-leaf-integration-before-clock-and-ingress-v1', 'hia.tests.test_worker_audit_shell_projection': 'shell-leaf-integration-before-clock-and-ingress-v1', 'hia.tests.test_worker_clock_main_original': 'shell-leaf-integration-before-clock-and-ingress-v1', 'hia.tests.test_worker_error_truncate_main_original': 'diagnostic-main-before-clock-v1', 'hia.tests.test_worker_numeric_config_main_original': 'shell-leaf-integration-before-clock-and-ingress-v1', 'hia.tests.test_worker_numeric_config_original': 'shell-leaf-integration-before-clock-and-ingress-v1'}
PINS = {'hia/platform/worker_decisions/qualify.py': {'bytes': 52458, 'sha256': '59a9be6bc342bde2c4be435f2063df38fb2e823e9d2c12a0d25dd9e59b7d8b2d'}, 'hia/platform/worker_decisions/static_build.py': {'bytes': 27629, 'sha256': '1ebe04e593b20201dce6e4bab00db38e8e073182b62bf5f15926421210757fb2'}, 'hia/src/worker_agent/audit_index_validation.hepta': {'bytes': 30017, 'sha256': '572a7a94afd3d0bb2680d49ac6ebdac3a5c76feb77478e12add5a9259d2dc192'}, 'hia/src/worker_agent/audit_lookup.hepta': {'bytes': 7740, 'sha256': '1e03702d0b2e03f1014acb7c6c1851fa8e53f8e44348f7114986489988a3c5db'}, 'hia/src/worker_agent/audit_path_format.hepta': {'bytes': 3880, 'sha256': 'c43d3c6b327d5b33113f561720faef6a5919f0e0098b5e1cb797eb5237c34919'}, 'hia/src/worker_agent/audit_provenance.hepta': {'bytes': 263511, 'sha256': '07bd99a4eea8f6f3f15342341d26d550d9b395f7f985e05550887f6b6b25785b'}, 'hia/src/worker_agent/audit_query_layout.hepta': {'bytes': 14847, 'sha256': '2729b4e683385661a07955a8d9e69ddbb64d3230109071200a691de5c34cafae'}, 'hia/src/worker_agent/audit_query_layout_measure.hepta': {'bytes': 350, 'sha256': '7e45342806f89bf42aa011a92e2f698c0995b36bf8c08349159e556a4c3fc0af'}, 'hia/src/worker_agent/audit_query_offsets.hepta': {'bytes': 6949, 'sha256': '4a196683e7ff9f1df160ef3a930a0f0fbf64514b1b983cd10818c00791705c47'}, 'hia/src/worker_agent/audit_query_row.hepta': {'bytes': 3640, 'sha256': 'ac0110a7711133cf3275cf31a04793f330b7bb9fbe401d10771925bedaa059ac'}, 'hia/src/worker_agent/audit_query_row_measure.hepta': {'bytes': 2424, 'sha256': 'f20c187214f620c4bb3d6eb2efefb61218666f2dc6bbd9fe68b71b641aa821c1'}, 'hia/src/worker_agent/shell_program.hepta': {'bytes': 9852, 'sha256': 'f5922868394b3d7cdefa142c79b994583a360992d46e98c558f356f5cbbdc3a6'}, 'hia/src/worker_agent/shell_program_classification.hepta': {'bytes': 5672, 'sha256': '9d4be2a21b580ff3c386f588719dfb0329c17149007cd70841fd0df88885fd3f'}, 'hia/tests/rust_worker_shell_profiles_coexist.rs': {'bytes': 1472, 'sha256': '3f71d874e764591085dab6c969ac614764447c6dbf2f0fdc99a84a94f2e2d8d2'}, 'hia/tests/rust_worker_shell_program_boundary.rs': {'bytes': 2339, 'sha256': '163cdae046ec9ec452c1540d455d877ee75565a31fd9cb6caa8d7005dc7001ae'}, 'hia/tests/rust_worker_shell_program_native.rs': {'bytes': 5833, 'sha256': 'cbedc9e0bfd8ee6bd133e8290d2b5cdc75777cb6968a045c3eaf32bbd09a15b2'}, 'hia/tests/test_worker_audit_shell_projection.py': {'bytes': 2780, 'sha256': '01c5329c262bea4e09b30e317d8f9db967f19adc312d7eded7fe06b455c29c31'}, 'hia/tests/test_worker_clock_main_original.py': {'bytes': 5917, 'sha256': '1c12bb817a84422dada78714892ad921b87edfb4b6958cf599321e272768f387'}, 'hia/tests/test_worker_error_truncate_main_original.py': {'bytes': 4034, 'sha256': '4f18352aa71156de079e294ef95ee675f4518d8a03cf56bf0acbfdd070fb1ca1'}, 'hia/tests/test_worker_numeric_config_main_original.py': {'bytes': 9853, 'sha256': '1f6b59d591fe8b4df2c2a01537bda0b750f73649e6bcddc87378420270dcedd5'}, 'hia/tests/test_worker_numeric_config_original.py': {'bytes': 1676, 'sha256': '48a524b2be8ca53952b798f749e9ce8504efbf46596c6ff93102048199f77051'}, 'hia/tests/test_worker_shell_integration_inverse.py': {'bytes': 1525, 'sha256': '469dd68e176b6d9e23109f128cb5dbb82583d6104b09c4e64ccf016d0c9ebcc0'}, 'hia/tests/test_worker_shell_program.py': {'bytes': 8577, 'sha256': 'b6e55cb4e8c07c4483864b720c0c0a89fb765594433ec86f6cb4ef39be6e44d7'}, 'hia/tests/worker_active_error_truncate_original.py': {'bytes': 11006, 'sha256': '11ddfc5e5b6b9f7d69f68fffb841389db19093583cb2675f790461d73b71c193'}, 'hia/tests/worker_active_retry_original.py': {'bytes': 13209, 'sha256': 'ae399563a29b82d5fe638279abd0adc1d0ef100d499e565f1174a44e2213aa89'}, 'hia/tests/worker_audit_fourteenth_parent_original.py': {'bytes': 92921, 'sha256': 'ecf8f70cbbeaae04ed3b54fe74c180c650fb29231e672ebfd9ac0501e5794855'}, 'hia/tests/worker_audit_original.py': {'bytes': 94914, 'sha256': '60f20521b2080a771fc76bf4380132cb143991eac02e587345672d3b6d2ba3d5'}, 'hia/tests/worker_audit_shell_projection.py': {'bytes': 10325, 'sha256': 'bd9635b35ff6c0d27e0211292e0a0c517f1087f9b29ead1c067d9747b3f3afe0'}, 'hia/tests/worker_audit_shell_projection_before_byte_extent.py': {'bytes': 7267, 'sha256': 'cb7e6be4a8e5df72a2d537d34ec9ab0dc09f0157c2837f185399502979b0d598'}, 'hia/tests/worker_audit_shell_projection_before_journal.py': {'bytes': 6677, 'sha256': '54f7ed134256d7d2adc26dc1d422056373aa384b68aef38beaabd7b7bf1efb26'}, 'hia/tests/worker_audit_shell_projection_before_leaf.py': {'bytes': 9597, 'sha256': '8b6a47916dcac01e2fb48f9db3959aa8f9badafdde4ea919c38fa1a49a135997'}, 'hia/tests/worker_audit_shell_projection_before_line_break_and_blank.py': {'bytes': 7880, 'sha256': '1248a275e4daf8a732edc460b15dfc5b810391159abe732b558f79727eb882d8'}, 'hia/tests/worker_audit_shell_projection_before_read_framing.py': {'bytes': 8972, 'sha256': '65012729b73964f706fb77b1d815d6f01822b81cea429885c9817e933279967a'}, 'hia/tests/worker_audit_verified_fourteenth_parent_before_leaf.py': {'bytes': 17634, 'sha256': '81eb12addc2d872d93f959d18fcd0a7e1ede99ffe77a6c0c9e4b10cc07ea8653'}, 'hia/tests/worker_clock_main_original.py': {'bytes': 3764, 'sha256': 'c6b4484263e3ad4f29af59935532e94598fec48d2e51e33b42a7141d7103f9ae'}, 'hia/tests/worker_error_truncate_main_original.py': {'bytes': 2842, 'sha256': '603a599a9e9ccfebec1b2758904ace4b1706354de780d734f7d0c497521869eb'}, 'hia/tests/worker_numeric_config_main_original.py': {'bytes': 2794, 'sha256': '60946feebd463d6889e4ac3a604d66c13f8c063a31cb105a3f28c0642186970e'}, 'hia/tests/worker_numeric_config_original.py': {'bytes': 12981, 'sha256': 'e7aa9f635fa4d339baa44f097508dfc7c0349d81e4eff5cb7b01bf60e17850eb'}, 'hia/tests/worker_retry_main_original.py': {'bytes': 16242, 'sha256': '5765d2ccdbdebc06221a370540188a273256b2082e060f0363d3880ede7ead20'}, 'hia/tests/worker_shell_integration_inverse.json': {'bytes': 18621, 'sha256': '53d62a04a81f3fd9e82253c45a50b664564913bd51def9b8fc4e99b523daab4f'}, 'hia/tests/worker_shell_integration_inverse.py': {'bytes': 2877, 'sha256': '6398db83cda046c6090fcf8bbc2dd351a7e24d4fd4917ccc144ecff009fd78c1'}, 'hia/tests/worker_shell_program_selected.rs': {'bytes': 1294, 'sha256': '99c755a1d994004681f32f589a89e64e1f7b140ad050ce7c08072ae2948c1876'}, 'trillionnium/crates/trnm-worker-agent/src/audit.rs': {'bytes': 158708, 'sha256': '271d82088fa1fd2f48fe6adb6258699311ea1d8f8d4b7a47007d252bdd5d5051'}, 'trillionnium/crates/trnm-worker-agent/src/command_runtime_parse.rs': {'bytes': 1271, 'sha256': '1e71661e37996bec208bedf9c538ff657e109295cc326e0a2d19ddf5a9ab018d'}, 'trillionnium/crates/trnm-worker-agent/src/llm_runtime_exec.rs': {'bytes': 3055, 'sha256': 'e2987844b9f91d8fdd279dc05e5a42111f75ed7abd7adbe82e572c8bf4d9efb1'}, 'trillionnium/crates/trnm-worker-agent/src/main.rs': {'bytes': 80037, 'sha256': '1b0a416638d9858a7f2f92bee67fbd595c68bcfa0a495b1af838c9db9c14e18d'}, 'trillionnium/crates/trnm-worker-agent/src/tests_numeric_config.rs': {'bytes': 4989, 'sha256': '4ddcab60d5bb0d7f0a884df9343ee3b98dfb487f8373974d1449b3c5a5624c16'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_index_validation.rs': {'bytes': 9418, 'sha256': '363f871659d6be61494789b265f2493b1ddb766a73fb0947b0c470b8ee05ac88'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_lookup.rs': {'bytes': 5688, 'sha256': '7a82fcfe730b119fd81ab9b47c165dfcac85aaf3c12e373e30d17b9659637af5'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_path_format.rs': {'bytes': 1818, 'sha256': 'db20372e857b5893f8603fd7dce58a0aca6a871e983ac4d1826eb9eb78896b37'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_provenance.rs': {'bytes': 5834, 'sha256': '0a6833998e2523c6eb73c2bf511d7f91b933f9bfc226622bc10c61c7f996ee70'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query.rs': {'bytes': 14948, 'sha256': '0b036958ca33489dc33cfa23fd7b15e5a7a7bfec86984c1db83bfc2596816339'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query_offsets.rs': {'bytes': 7830, 'sha256': '48e28a8cd3d9a0e1489bbb4761a99e02d6daa49c2a66b3a42938228abdba51f9'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs': {'bytes': 6206, 'sha256': 'bbe4320733698d7da6083c63bb40b79992b3d82cb112bdb13f81aad609f81261'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/shell_program.rs': {'bytes': 1678, 'sha256': '60879fcf46953df8448915d2cc421342320e7002af6b99d1eb09ce0ce4c3ac6e'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/shell_program_leaf.rs': {'bytes': 1889, 'sha256': '972eb545d7e6d51f379f429d188fa948b4986c0cd6e2050893038cf869ba3f00'}}
READERS = ('hia.tests.worker_active_retry_original', 'hia.tests.worker_active_error_truncate_original', 'hia.tests.worker_shell_integration_inverse', 'hia.tests.worker_audit_shell_projection', 'hia.tests.worker_numeric_config_original', 'hia.tests.worker_retry_main_original', 'hia.tests.worker_clock_main_original', 'hia.tests.worker_error_truncate_main_original', 'hia.tests.worker_numeric_config_main_original', 'hia.tests.worker_audit_original')
METHODS = {'hia.tests.test_worker_shell_integration_inverse': ['hia.tests.test_worker_shell_integration_inverse.WorkerShellIntegrationInverse.test_complete_current_sources_recover_exact_predecessor', 'hia.tests.test_worker_shell_integration_inverse.WorkerShellIntegrationInverse.test_existing_exact_original_chain_stays_active', 'hia.tests.test_worker_shell_integration_inverse.WorkerShellIntegrationInverse.test_stale_and_mutated_current_sources_are_rejected'], 'hia.tests.test_worker_audit_shell_projection': ['hia.tests.test_worker_audit_shell_projection.WorkerAuditShellProjection.test_current_binding_and_exact_fourteenth_parent', 'hia.tests.test_worker_audit_shell_projection.WorkerAuditShellProjection.test_current_capture_rejects_mutated_support_and_aliases', 'hia.tests.test_worker_audit_shell_projection.WorkerAuditShellProjection.test_old_or_mutated_bytes_never_bind_as_current', 'hia.tests.test_worker_audit_shell_projection.WorkerAuditShellProjection.test_unrecognized_projection_never_accepts_input'], 'hia.tests.test_worker_clock_main_original': ['hia.tests.test_worker_clock_main_original.WorkerClockMainOriginalTests.test_complete_previous_and_original_pins_remain_unchanged', 'hia.tests.test_worker_clock_main_original.WorkerClockMainOriginalTests.test_main_symlink_and_hardlink_aliases_are_refused', 'hia.tests.test_worker_clock_main_original.WorkerClockMainOriginalTests.test_older_retry_and_diagnostic_changes_are_not_laundered', 'hia.tests.test_worker_clock_main_original.WorkerClockMainOriginalTests.test_prior_main_and_historical_main_return_verbatim_at_their_layers', 'hia.tests.test_worker_clock_main_original.WorkerClockMainOriginalTests.test_retained_clock_is_the_exact_original_body', 'hia.tests.test_worker_clock_main_original.WorkerClockMainOriginalTests.test_retained_declaration_cannot_be_duplicated', 'hia.tests.test_worker_clock_main_original.WorkerClockMainOriginalTests.test_selected_call_and_profile_order_are_exact', 'hia.tests.test_worker_clock_main_original.WorkerClockMainOriginalTests.test_selected_import_header_is_not_normalized_or_discarded', 'hia.tests.test_worker_clock_main_original.WorkerClockMainOriginalTests.test_tail_and_other_callers_remain_in_the_complete_source_pin', 'hia.tests.test_worker_clock_main_original.WorkerClockMainOriginalTests.test_test_module_cannot_be_missing_or_duplicated'], 'hia.tests.test_worker_error_truncate_main_original': ['hia.tests.test_worker_error_truncate_main_original.WorkerDiagnosticMainOriginalTests.test_both_complete_prior_source_hashes_are_preserved', 'hia.tests.test_worker_error_truncate_main_original.WorkerDiagnosticMainOriginalTests.test_duplicate_retained_declaration_is_refused', 'hia.tests.test_worker_error_truncate_main_original.WorkerDiagnosticMainOriginalTests.test_each_active_diagnostic_caller_is_bound', 'hia.tests.test_worker_error_truncate_main_original.WorkerDiagnosticMainOriginalTests.test_missing_and_duplicate_test_module_are_refused', 'hia.tests.test_worker_error_truncate_main_original.WorkerDiagnosticMainOriginalTests.test_original_body_cannot_be_substituted', 'hia.tests.test_worker_error_truncate_main_original.WorkerDiagnosticMainOriginalTests.test_previous_sources_are_returned_verbatim', 'hia.tests.test_worker_error_truncate_main_original.WorkerDiagnosticMainOriginalTests.test_selected_dispatch_region_is_exactly_bound', 'hia.tests.test_worker_error_truncate_main_original.WorkerDiagnosticMainOriginalTests.test_unrelated_source_cannot_be_laundered_by_composition'], 'hia.tests.test_worker_numeric_config_main_original': ['hia.tests.test_worker_numeric_config_main_original.WorkerNumericConfigMainOriginal.test_actual_transaction_caller_copy_allows_only_explicit_renames', 'hia.tests.test_worker_numeric_config_main_original.WorkerNumericConfigMainOriginal.test_current_composition_refuses_every_retained_numeric_mutation', 'hia.tests.test_worker_numeric_config_main_original.WorkerNumericConfigMainOriginal.test_current_transition_composes_with_the_exact_numeric_predecessor', 'hia.tests.test_worker_numeric_config_main_original.WorkerNumericConfigMainOriginal.test_duplicate_retained_resolver_is_refused', 'hia.tests.test_worker_numeric_config_main_original.WorkerNumericConfigMainOriginal.test_exact_eighth_and_original_main_pins_are_preserved', 'hia.tests.test_worker_numeric_config_main_original.WorkerNumericConfigMainOriginal.test_retained_normalization_and_default_rules_cannot_change', 'hia.tests.test_worker_numeric_config_main_original.WorkerNumericConfigMainOriginal.test_retained_resolvers_cannot_reach_selected_wrappers', 'hia.tests.test_worker_numeric_config_main_original.WorkerNumericConfigMainOriginal.test_selected_dispatch_cannot_change_or_add_a_rust_fallback', 'hia.tests.test_worker_numeric_config_main_original.WorkerNumericConfigMainOriginal.test_selection_boundaries_and_module_are_not_optional', 'hia.tests.test_worker_numeric_config_main_original.WorkerNumericConfigMainOriginal.test_unrelated_prior_consumers_are_not_laundered'], 'hia.tests.test_worker_numeric_config_original': ['hia.tests.test_worker_numeric_config_original.WorkerNumericConfigOriginal.test_admitted_current_main_preserves_all_eight_declarations', 'hia.tests.test_worker_numeric_config_original.WorkerNumericConfigOriginal.test_changed_normalization_is_refused', 'hia.tests.test_worker_numeric_config_original.WorkerNumericConfigOriginal.test_duplicate_reference_declaration_is_refused', 'hia.tests.test_worker_numeric_config_original.WorkerNumericConfigOriginal.test_native_sibling_substitution_is_refused', 'hia.tests.test_worker_numeric_config_original.WorkerNumericConfigOriginal.test_unrelated_unadmitted_complete_main_drift_is_refused']}
HISTORICAL = {'trillionnium/crates/trnm-worker-agent/src/main.rs': {'bytes': 79720, 'sha256': 'b29b64f8cbc42fa5b163c02989d0c7f8c7bf264d34d55ffd82b2df69852fe4ef'}, 'trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs': {'bytes': 6051, 'sha256': 'ecbd6844186225c8cc757d16e1e7dc0db8f2a75dc7915c46ec572c3a5c2db9cd'}}
TRANSFORMATIONS = {'trillionnium/crates/trnm-worker-agent/src/main.rs': [{'before': {'bytes': 80037, 'sha256': '1b0a416638d9858a7f2f92bee67fbd595c68bcfa0a495b1af838c9db9c14e18d'}, 'after': {'bytes': 79964, 'sha256': '3b3e68601126ac6d9ebda8ff492a20873612c2d9a06914135e9e23faa2fd375d'}, 'current': '#[cfg(worker_ingress_snapshot_v1_hia)]\nmod ingress_snapshot_consumer_v1;\n', 'historical': '', 'count': 1, 'offsets': [511]}, {'before': {'bytes': 79964, 'sha256': '3b3e68601126ac6d9ebda8ff492a20873612c2d9a06914135e9e23faa2fd375d'}, 'after': {'bytes': 79812, 'sha256': 'f7d2ffcb136305d4e0ab7e563c120010a3d41e01800c8c54766be8e0e2b99c91'}, 'current': '#[cfg(worker_ingress_snapshot_v1_hia)]\npub(crate) use ingress_snapshot_consumer_v1::load_ingress_snapshot;\n\n#[cfg(not(worker_ingress_snapshot_v1_hia))]\n', 'historical': '', 'count': 1, 'offsets': [11348]}, {'before': {'bytes': 79812, 'sha256': 'f7d2ffcb136305d4e0ab7e563c120010a3d41e01800c8c54766be8e0e2b99c91'}, 'after': {'bytes': 79766, 'sha256': 'e0eb1855dc97ea41bc0d2b2ce68f5b304b337a2d87cf05c7635cb9df1831503b'}, 'current': '#[cfg(any(not(any(worker_decisions_hia, worker_clock_hia)), test))]', 'historical': '#[cfg(any(not(worker_decisions_hia), test))]', 'count': 2, 'offsets': [158, 8150]}, {'before': {'bytes': 79766, 'sha256': 'e0eb1855dc97ea41bc0d2b2ce68f5b304b337a2d87cf05c7635cb9df1831503b'}, 'after': {'bytes': 79743, 'sha256': 'c34c673446140e1d2fe9389bbef2d086a4611e61892992266bfdcda985a04b63'}, 'current': '#[cfg(any(worker_decisions_hia, worker_clock_hia))]', 'historical': '#[cfg(worker_decisions_hia)]', 'count': 1, 'offsets': [7904]}, {'before': {'bytes': 79743, 'sha256': 'c34c673446140e1d2fe9389bbef2d086a4611e61892992266bfdcda985a04b63'}, 'after': {'bytes': 79720, 'sha256': 'b29b64f8cbc42fa5b163c02989d0c7f8c7bf264d34d55ffd82b2df69852fe4ef'}, 'current': '#[cfg(not(any(worker_decisions_hia, worker_clock_hia)))]', 'historical': '#[cfg(not(worker_decisions_hia))]', 'count': 1, 'offsets': [8006]}], 'trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs': [{'before': {'bytes': 6206, 'sha256': 'bbe4320733698d7da6083c63bb40b79992b3d82cb112bdb13f81aad609f81261'}, 'after': {'bytes': 6051, 'sha256': 'ecbd6844186225c8cc757d16e1e7dc0db8f2a75dc7915c46ec572c3a5c2db9cd'}, 'current': '#[cfg(worker_ingress_snapshot_v1_hia)]\n#[path = "../../../../hia/platform/worker_journal_ingress_snapshot_v3/rust_boundary.rs"]\npub mod ingress_snapshot;\n\n', 'historical': '', 'count': 1, 'offsets': [1866]}]}
ORIGINAL_MAIN = {'bytes': 70819, 'sha256': '479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d'}
FIELDS = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_uid', 'st_gid')
_LOADED = Path(__file__).read_bytes()


def need(value, message):
    if not value:
        raise ValueError(message)



def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}



def directory(value):
    path = Path(value)
    need(path.is_absolute() and ".." not in path.parts, "Noncanonical shell view directory")
    try:
        for entry in (path, *path.parents):
            need(stat.S_ISDIR(entry.lstat().st_mode), "Aliased shell view directory")
    except OSError as error:
        raise ValueError("Missing shell view directory") from error
    return path



def read(root, name):
    root = directory(root)
    need(type(name) is str and Path(name).as_posix() == name and not name.startswith("/")
         and all(part not in ("", ".", "..") for part in name.split("/"))
         and not any(c in name for c in "\\\r\n\0"), "Noncanonical shell view source")
    path = root / name
    directory(path.parent)
    try:
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "Aliased shell view file")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as stream:
            opened = os.fstat(stream.fileno())
            raw = stream.read()
            after = os.fstat(stream.fileno())
        named = path.lstat()
        directory(path.parent)
        physical = [getattr(before, field) for field in FIELDS]
        need(all([getattr(value, field) for field in FIELDS] == physical
                 for value in (opened, after, named)) and len(raw) == before.st_size,
             "Shell view source changed during read")
        return raw, {**identity(raw), "physical": physical}
    except OSError as error:
        raise ValueError("Unreadable shell view source: " + name) from error



def canonical_record(record):
    need(type(record) is dict and set(record) == {"bytes", "sha256", "physical"},
         "Malformed shell view file record")
    need(type(record["bytes"]) is int and record["bytes"] >= 0
         and type(record["sha256"]) is str and len(record["sha256"]) == 64
         and all(c in "0123456789abcdef" for c in record["sha256"]),
         "Malformed shell view content identity")
    physical = record["physical"]
    need(type(physical) is list and len(physical) == 9
         and all(type(value) is int for value in physical)
         and stat.S_ISREG(physical[2]) and physical[3] == 1
         and physical[4] == record["bytes"], "Malformed shell view physical identity")



def source_capture(root):
    root = directory(root)
    need(Path(__file__).absolute() == root / SELF,
         "Shell view helper belongs to another root")
    values, observations = {}, {}
    for name in sorted((*PINS, SELF)):
        raw, observed = read(root, name)
        need(stat.S_IMODE(observed["physical"][2]) == 0o644,
             "Shell source mode differs: " + name)
        if name == SELF:
            need(raw == _LOADED, "Executing shell view helper differs")
        else:
            need(identity(raw) == PINS[name], "Frozen shell source differs: " + name)
        values[name], observations[name] = raw, observed
    return values, observations


def project(name, raw):
    """Apply only the complete current-to-leaf relation for the two named files."""
    need(type(name) is str and name in TRANSFORMATIONS and type(raw) is bytes,
         "Unlisted current shell leaf")
    need(identity(raw) == PINS[name], "Complete current shell leaf differs: " + name)
    original = raw
    for operation in TRANSFORMATIONS[name]:
        current = operation["current"].encode("utf-8")
        previous = operation["historical"].encode("utf-8")
        count = operation["count"]
        need(identity(raw) == operation["before"] and raw.count(current) == count,
             "Finite current shell region differs: " + name)
        offsets, offset = [], 0
        for _ in range(count):
            position = raw.index(current, offset)
            offsets.append(position)
            offset = position + len(current)
        need(offsets == operation["offsets"], "Finite shell region position differs")
        raw = raw.replace(current, previous, count)
        need(identity(raw) == operation["after"], "Complete finite shell afterimage differs")
    need(identity(raw) == HISTORICAL[name], "Complete historical shell leaf differs")
    restored = raw
    for operation in reversed(TRANSFORMATIONS[name]):
        current = operation["current"].encode("utf-8")
        previous = operation["historical"].encode("utf-8")
        need(identity(restored) == operation["after"], "Historical shell inverse input differs")
        for index in reversed(range(operation["count"])):
            start = operation["offsets"][index] + index * (len(previous) - len(current))
            need(restored[start:start + len(previous)] == previous,
                 "Historical shell inverse segment differs")
            restored = restored[:start] + current + restored[start + len(previous):]
        need(identity(restored) == operation["before"], "Complete shell inverse differs")
    need(restored == original, "Current shell leaf was not exactly reconstructed")
    return raw


def stages(root):
    """Run the original source readers on explicitly recovered bytes only."""
    root = directory(root)
    values, before = source_capture(root)
    loaded = {}
    for name in READERS:
        module = importlib.import_module(name)
        path = name.replace(".", "/") + ".py"
        need(Path(module.__file__).absolute() == root / path,
             "Historical shell reader loaded from another root")
        loaded[name.rsplit(".", 1)[1]] = module
    projected = {name: project(name, values[name]) for name in (MAIN, LIB)}
    leaf = loaded["worker_shell_integration_inverse"]
    contract = leaf.contract(root)
    need(contract["schema"] == "trnm.worker-shell-leaf-integration-inverse.v1"
         and contract["predecessor_commit"] == leaf.PREDECESSOR,
         "Original shell leaf contract differs")
    earlier = {}
    for name in leaf.SOURCES:
        raw = projected.get(name, values[name])
        need(identity(raw) == contract["sources"][name]["current"],
             "Historical shell leaf roster differs")
        earlier[name] = identity(leaf.inverse(name, raw))
        need(earlier[name] == contract["sources"][name]["previous"],
             "Original shell leaf inverse differs")
    for name, expected in contract["support"].items():
        need(identity(values[name]) == expected, "Retained shell leaf support differs")
    shell = loaded["worker_audit_shell_projection"]
    parents = {name: identity(shell.inverse(name, projected.get(name, values[name])))
               for name in shell.ROWS}
    need(all(parents[name] == {"bytes": shell.ROWS[name][1][0],
                               "sha256": shell.ROWS[name][1][1]} for name in parents),
         "Original fourteenth shell source inverse differs")
    original = loaded["worker_retry_main_original"].recover_original_worker_main(projected[MAIN])
    need(identity(original) == ORIGINAL_MAIN, "Complete original Worker main differs")
    clock_main = loaded["worker_numeric_config_main_original"].recover_clock_worker_main(projected[MAIN])
    diagnostic = loaded["worker_clock_main_original"].recover_previous_worker_main(clock_main)
    need(identity(diagnostic) == {"bytes": 76007, "sha256": "285748d9e78721ce93c5111d8419dd37c6d7b894fe3c1aa64eb22f637de27ea9"},
         "Complete historical diagnostic main differs")
    relation = {"current_leaves": {name: PINS[name] for name in (MAIN, LIB)},
                "historical_leaves": dict(HISTORICAL), "finite_operations": TRANSFORMATIONS,
                "retained_leaf_predecessor": leaf.PREDECESSOR,
                "retained_leaf_outputs": earlier, "retained_fourteenth_outputs": parents,
                "complete_original_main": identity(original),
                "historical_clock_main": identity(clock_main),
                "historical_diagnostic_main": identity(diagnostic),
                "original_reader_bytes_unchanged": True,
                "functional_equivalence_claim": False,
                "native_entries_executed_by_source_reader": False}
    need(source_capture(root)[1] == before, "Current shell source interval changed")
    by_stage = {STAGE: projected, "diagnostic-main-before-clock-v1":
                {MAIN: diagnostic, LIB: projected[LIB]}}
    return by_stage, relation, before, values


def selected_stage(module):
    need(type(module) is str and module in MODULE_STAGES,
         "Unlisted shell historical test module")
    return MODULE_STAGES[module]


def view_names(module):
    selected_stage(module)
    all_tests = {name.replace(".", "/") + ".py" for name in MODULE_STAGES}
    return sorted((set(PINS) - all_tests) | {module.replace(".", "/") + ".py"})


def prepare(root, output, module):
    """Create one exact historical fixture without compiling or executing tests."""
    root = directory(root)
    stage = selected_stage(module)
    output = Path(output)
    directory(output.parent)
    need(output.is_absolute() and ".." not in output.parts
         and not output.is_relative_to(root) and not root.is_relative_to(output)
         and not output.exists() and not output.is_symlink(),
         "Shell view output must be fresh and outside current source")
    by_stage, relation, before, values = stages(root)
    projected = by_stage[stage]
    output.mkdir(mode=0o700)
    view = output / "source"
    view.mkdir(mode=0o700)
    observed = {}
    for name in view_names(module):
        raw = projected.get(name, values[name])
        target = view / name
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with target.open("xb") as stream:
            stream.write(raw)
        os.chmod(target, 0o644)
        captured, observed[name] = read(view, name)
        need(captured == raw, "Historical shell copy differs")
    need(source_capture(root)[1] == before, "Current shell source changed during preparation")
    result = {"schema": SCHEMA, "module": module, "stage": stage, "root": str(root),
              "view": str(view), "current_sources": before, "view_sources": observed,
              "source_relation": relation, "original_method_ids": METHODS[module],
              "original_test_bytes_unchanged": True, "original_reader_bytes_unchanged": True,
              "test_execution_observed": False, "current_native_qualified": False,
              "whole_worker_qualified": False}
    with (output / "source-view.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    verify(result, root=root, module=module)
    return result


def verify(record, *, root, module):
    """Independently check current source and exact historical full identities."""
    root = directory(root)
    stage = selected_stage(module)
    need(type(record) is dict and set(record) == {
        "schema", "module", "stage", "root", "view", "current_sources", "view_sources",
        "source_relation", "original_method_ids", "original_test_bytes_unchanged",
        "original_reader_bytes_unchanged", "test_execution_observed",
        "current_native_qualified", "whole_worker_qualified"}, "Malformed historical shell view")
    need(record["schema"] == SCHEMA and record["module"] == module
         and type(record["stage"]) is str and record["stage"] == stage
         and record["root"] == str(root)
         and record["original_method_ids"] == METHODS[module]
         and record["original_test_bytes_unchanged"] is True
         and record["original_reader_bytes_unchanged"] is True
         and record["test_execution_observed"] is False
         and record["current_native_qualified"] is False
         and record["whole_worker_qualified"] is False, "Historical shell view claim differs")
    by_stage, relation, current, values = stages(root)
    projected = by_stage[stage]
    need(type(record["current_sources"]) is dict and set(record["current_sources"]) == set(current),
         "Historical shell inputs differ")
    for value in record["current_sources"].values():
        canonical_record(value)
    need(record["current_sources"] == current and record["source_relation"] == relation
         and json.dumps(record["source_relation"], sort_keys=True, allow_nan=False)
         == json.dumps(relation, sort_keys=True, allow_nan=False),
         "Current-to-historical shell binding differs")
    need(type(record["view"]) is str, "Invalid historical shell view path")
    view = directory(record["view"])
    need(not view.is_relative_to(root) and not root.is_relative_to(view),
         "Historical shell fixture aliases current source")
    expected = view_names(module)
    names = []
    for path in view.rglob("*"):
        mode = path.lstat().st_mode
        need(stat.S_ISDIR(mode) or stat.S_ISREG(mode), "Aliased historical shell entry")
        if stat.S_ISREG(mode):
            names.append(path.relative_to(view).as_posix())
    need(sorted(names) == expected and type(record["view_sources"]) is dict
         and sorted(record["view_sources"]) == expected, "Historical shell source roster differs")
    for name in expected:
        canonical_record(record["view_sources"][name])
        raw, observed = read(view, name)
        wanted = projected.get(name, values[name])
        need(stat.S_IMODE(observed["physical"][2]) == 0o644
             and raw == wanted and observed == record["view_sources"][name],
             "Historical shell bytes or full identity changed: " + name)
    need(source_capture(root)[1] == current, "Current source changed during historical shell verification")
    return record


@contextmanager
def activate(record, *, root, module):
    """Temporarily load only the named original readers and original test module."""
    need(sys.dont_write_bytecode and not sys.flags.optimize,
         "Historical shell execution requires -B and unoptimized Python")
    verify(record, root=root, module=module)
    package = importlib.import_module("hia.tests")
    names = (*READERS, module)
    absent = object()
    saved_modules = {name: sys.modules.get(name, absent) for name in names}
    saved_attributes = {name: getattr(package, name.rsplit(".", 1)[1], absent) for name in names}
    view = directory(record["view"])
    try:
        for name in names:
            sys.modules.pop(name, None)
            attribute = name.rsplit(".", 1)[1]
            if hasattr(package, attribute):
                delattr(package, attribute)
        for name in names:
            path = view / (name.replace(".", "/") + ".py")
            raw, observed = read(view, name.replace(".", "/") + ".py")
            need(observed == record["view_sources"][name.replace(".", "/") + ".py"],
                 "Historical source changed before loading")
            spec = importlib.util.spec_from_file_location(name, path)
            need(spec is not None and spec.loader is not None, "Historical source cannot load")
            loaded = importlib.util.module_from_spec(spec)
            sys.modules[name] = loaded
            setattr(package, name.rsplit(".", 1)[1], loaded)
            exec(compile(raw, str(path), "exec", dont_inherit=True), loaded.__dict__)
            need(Path(loaded.__file__).absolute() == path, "Historical module path differs")
        yield sys.modules[module]
    finally:
        for name in reversed(names):
            old = saved_modules[name]
            if old is absent:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old
            attribute = name.rsplit(".", 1)[1]
            old = saved_attributes[name]
            if old is absent:
                if hasattr(package, attribute):
                    delattr(package, attribute)
            else:
                setattr(package, attribute, old)
        verify(record, root=root, module=module)
