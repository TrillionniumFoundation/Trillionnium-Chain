"""Read original phase process clocks; no new business or resource qualification."""
from __future__ import annotations

import re

BOUNDARIES = (
    'before_setup', 'before_service_spawn', 'after_workers_and_service_join',
    'after_state_and_observation_readback',
)


def require(value: bool, error: str) -> None:
    if not value:
        raise ValueError(error)


def number(value: object) -> int:
    require(type(value) is int and 0 <= value <= (1 << 64) - 1, 'PHASE_COST_NUMBER')
    return value


def read_phase_process_cost(raw: dict) -> dict:
    require(type(raw) is dict
            and raw.get('schema') == 'public-v3-confirmation-phase-process-cost-v1'
            and raw.get('cpu_clock') == 'CLOCK_PROCESS_CPUTIME_ID'
            and number(raw.get('process_id')) > 0, 'PHASE_COST_SCHEMA')
    require(raw.get('business_acceptance_authority') is False
            and raw.get('physical_network_bytes') is None
            and raw.get('energy_joules') is None, 'PHASE_COST_AUTHORITY')
    samples = raw.get('samples')
    require(type(samples) is list and len(samples) == 4
            and all(type(row) is dict for row in samples), 'PHASE_COST_SAMPLES')
    require([row.get('boundary') for row in samples] == list(BOUNDARIES),
            'PHASE_COST_BOUNDARIES')
    walls = [number(row.get('elapsed_ns')) for row in samples]
    require(walls[0] == 0 and walls == sorted(walls), 'PHASE_COST_WALL')
    cpus = [row.get('process_cpu_counter_ns') for row in samples]
    for cpu in cpus:
        if cpu is not None:
            number(cpu)

    def check_interval(row: dict, start: int, end: int) -> None:
        require(type(row) is dict and row.get('from') == BOUNDARIES[start]
                and row.get('to') == BOUNDARIES[end]
                and number(row.get('wall_ns')) == walls[end] - walls[start],
                'PHASE_COST_INTERVAL')
        before, after = cpus[start], cpus[end]
        expected = None if before is None or after is None or after < before else after - before
        state = ('clock_unavailable' if before is None or after is None
                 else 'counter_rewind' if after < before else 'observed')
        # bool is not a valid measured zero or one.
        require(row.get('process_cpu_ns') is None or type(row['process_cpu_ns']) is int,
                'PHASE_COST_CPU_TYPE')
        require(row.get('process_cpu_ns') == expected and row.get('cpu_state') == state,
                'PHASE_COST_CPU_DELTA')

    intervals = raw.get('intervals')
    require(type(intervals) is list and len(intervals) == 3, 'PHASE_COST_INTERVALS')
    for index, row in enumerate(intervals):
        check_interval(row, index, index + 1)
    check_interval(raw.get('whole_phase'), 0, 3)

    snapshots = []
    for key in ('retained_files_before', 'retained_files_after'):
        row = raw.get(key)
        require(type(row) is dict, 'PHASE_COST_DISK')
        if row.get('state') in ('observed', 'absent'):
            number(row.get('regular_files'))
            number(row.get('logical_file_bytes'))
            require(row.get('error') is None, 'PHASE_COST_DISK_ERROR')
            if row['state'] == 'absent':
                require(row['regular_files'] == row['logical_file_bytes'] == 0,
                        'PHASE_COST_ABSENT_DISK')
            snapshots.append(row['logical_file_bytes'])
        else:
            require(row.get('state') == 'unavailable'
                    and row.get('regular_files') is None
                    and row.get('logical_file_bytes') is None
                    and type(row.get('error')) is str and bool(row['error']),
                    'PHASE_COST_UNKNOWN_DISK')
            snapshots.append(None)
    growth = (None if None in snapshots else snapshots[1] - snapshots[0])
    return {
        'schema': 'public-v3-confirmation-phase-process-cost-read-v1',
        'process_id': raw['process_id'], 'samples': samples,
        'intervals': intervals, 'whole_phase': raw['whole_phase'],
        'retained_files_before': raw['retained_files_before'],
        'retained_files_after': raw['retained_files_after'],
        'retained_logical_file_growth_bytes': growth,
        'exact_original_window_cpu_ns': None,
        'physical_disk_io_bytes': None, 'physical_network_bytes': None,
        'energy_joules': None, 'business_acceptance_authority': False,
        'scope': 'all native test-process threads across setup, traffic, failures, retries, joined shutdown and readback; '
                 'nested actor/dispatch/Host CPU must not be added; no allocation to a successful transaction or exact 4s window; '
                 'excludes child processes, cost-record serialization and final report write; '
                 'retained regular-file lengths are signed before/after growth, not physical disk I/O or peak storage; '
                 'missing and reversed clocks remain unknown',
    }


def compact_process_cost_diagnostic(result: dict) -> dict:
    """Expose existing business failures in CI logs without changing any gate.

    The workflow owns source, binary and retained-report binding before marking
    readback observed. This is a bounded projection of that completed readback,
    not another validator, execution receipt or acceptance decision. Incomplete
    readback must not expose a partial observation as an established result.
    """
    require(type(result) is dict and result.get('schema') ==
            'trnm-original-confirmation-process-cost-diagnostic-v1',
            'PROCESS_COST_DIAGNOSTIC_SCHEMA')
    state = result.get('state')
    require(state in ('observed', 'disabled_observed', 'unavailable'),
            'PROCESS_COST_DIAGNOSTIC_STATE')

    def text(value):
        require(value is None or type(value) is str, 'PROCESS_COST_DIAGNOSTIC_TEXT')
        return value[:256] if value is not None else None

    def errors(value):
        if value is None:
            return {'values': None, 'total': None, 'omitted': None, 'shortened': None}
        require(type(value) is list and all(type(item) is str for item in value),
                'PROCESS_COST_DIAGNOSTIC_ERRORS')
        return {'values': [text(item) for item in value[:8]], 'total': len(value),
                'omitted': max(0, len(value) - 8),
                'shortened': sum(len(item) > 256 for item in value[:8])}

    passed = result.get('original_native_passed')
    require(passed is None or type(passed) is bool, 'PROCESS_COST_DIAGNOSTIC_PASSED')
    out = {
        'schema': 'trnm-original-confirmation-process-cost-log-v1',
        'state': state, 'error': text(result.get('error')),
        'original_native_passed': passed,
        'original_native_failures': errors(result.get('original_native_failures')),
        'original_native_child_exit': result.get('original_native_child_exit'),
        'original_controller_exit': result.get('original_controller_exit'),
        'source_commit': None, 'source_tree': None, 'report_sha256': None,
        'original_gate_validated': None, 'original_gate_validation_error': None,
        'phases': [], 'business_acceptance_authority': False,
        'diagnostic_text_is_typed_error': False,
        'scope': 'bounded log projection of original readback; readback success does not '
                 'mean original campaign or business success; original artifacts retain all bytes; '
                 'separate hosted jobs do not establish the effect of the observation switch',
    }
    for key in ('original_native_child_exit', 'original_controller_exit'):
        require(out[key] is None or type(out[key]) is int, 'PROCESS_COST_DIAGNOSTIC_EXIT')
    if state == 'unavailable':
        return out
    require(out['error'] is None and type(passed) is bool,
            'PROCESS_COST_DIAGNOSTIC_INCOMPLETE')
    source, observation = result.get('source'), result.get('original_observation')
    require(type(source) is dict and type(observation) is dict
            and observation.get('schema') == 'trnm-original-confirmation-observation-v2',
            'PROCESS_COST_DIAGNOSTIC_OBSERVATION')
    require(all(type(source.get(key)) is str
                and re.fullmatch('[0-9a-f]{40}', source[key]) for key in ('commit', 'tree'))
            and source['commit'] == result.get('expected_source'),
            'PROCESS_COST_DIAGNOSTIC_SOURCE')
    digest = result.get('report_sha256')
    require(type(digest) is str and re.fullmatch('[0-9a-f]{64}', digest)
            and observation.get('sha256') == digest, 'PROCESS_COST_DIAGNOSTIC_REPORT')
    require(type(observation.get('original_gate_validated')) is bool,
            'PROCESS_COST_DIAGNOSTIC_GATE')
    out.update(source_commit=source['commit'], source_tree=source['tree'],
               report_sha256=digest,
               original_gate_validated=observation['original_gate_validated'],
               original_gate_validation_error=text(observation.get('original_gate_validation_error')))
    phases = observation.get('phases')
    require(type(phases) is list and len(phases) == 2, 'PROCESS_COST_DIAGNOSTIC_PHASES')
    for phase, mode in zip(phases, ('attack-free-baseline', 'from-zero-pressure')):
        require(type(phase) is dict and phase.get('mode') == mode
                and number(phase.get('window_ns')) == 4_000_000_000,
                'PROCESS_COST_DIAGNOSTIC_WINDOW')
        business = phase.get('business')
        require(type(business) is dict and type(business.get('required_signed_transactions')) is int
                and business['required_signed_transactions'] == 1,
                'PROCESS_COST_DIAGNOSTIC_DENOMINATOR')
        confirmed = business.get('reported_independently_confirmed_in_window')
        require(confirmed is None or (type(confirmed) is int and confirmed in (0, 1)),
                'PROCESS_COST_DIAGNOSTIC_CONFIRMED')
        unknown, unconfirmed = business.get('unknown'), business.get('unconfirmed')
        require(type(unknown) is int and unknown == int(confirmed is None)
                and (unconfirmed is None if confirmed is None else
                     type(unconfirmed) is int and unconfirmed == 1 - confirmed),
                'PROCESS_COST_DIAGNOSTIC_DENOMINATOR')
        item = {'mode': mode, 'original_window_ns': phase['window_ns'],
                'required_signed_transactions': 1, 'confirmed_in_window': confirmed,
                'unconfirmed': unconfirmed, 'unknown': unknown,
                'observed_success_latency_ns': business.get('observed_success_latency_ns'),
                'reported_finite_business_target_met': business.get('reported_finite_business_target_met'),
                'verification_errors': errors(phase.get('verification_errors'))}
        latency = item['observed_success_latency_ns']
        require(latency is None or (type(latency) is int and 0 <= latency < phase['window_ns']),
                'PROCESS_COST_DIAGNOSTIC_LATENCY')
        require(confirmed == 1 or latency is None, 'PROCESS_COST_DIAGNOSTIC_LATENCY')
        require(item['reported_finite_business_target_met'] is None
                or type(item['reported_finite_business_target_met']) is bool,
                'PROCESS_COST_DIAGNOSTIC_FINITE_TARGET')
        for name, success_key, maximum in (('signed_submit_ack', 'successful_in_original_window', 64),
                                            ('history_response', 'successful_in_original_window', 16),
                                            ('independent_page_replay', 'accepted_in_original_window', 16)):
            calls = phase.get(name)
            if calls is None:
                item[name] = None
                continue
            require(type(calls) is dict, 'PROCESS_COST_DIAGNOSTIC_CALLS')
            attempted, successful, failed = (number(calls.get(key)) for key in
                                             ('attempts', success_key, 'failed_or_late'))
            require(attempted <= maximum and successful + failed == attempted,
                    'PROCESS_COST_DIAGNOSTIC_CALL_DENOMINATOR')
            item[name] = {'attempts': attempted, success_key: successful, 'failed_or_late': failed}
            if name == 'independent_page_replay':
                last = calls.get('last_bound_timing')
                item['last_replay'] = None
                if type(last) is dict and last.get('status') == 'bound':
                    intervals = last.get('intervals')
                    require(type(intervals) is dict and type(last.get('replay_accepted')) is bool,
                            'PROCESS_COST_DIAGNOSTIC_REPLAY')
                    item['last_replay'] = {
                        'history_call_index': number(last.get('history_call_index')),
                        'replay_accepted': last['replay_accepted'],
                        'replay_error': text(last.get('replay_error')),
                        **{key: number(intervals.get(key)) for key in (
                            'replay_wall_ns', 'window_remaining_at_replay_start_ns',
                            'replay_end_over_original_window_ns')},
                    }
        out['phases'].append(item)
    return out
