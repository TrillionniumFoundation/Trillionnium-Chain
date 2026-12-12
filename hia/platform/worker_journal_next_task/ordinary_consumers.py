"""Ordinary C11/C++17 clients of trusted next-task products; broader gates stay open."""
from pathlib import Path
import argparse
import json
import os
import platform
import shutil

from hia.platform.build import new_output
from hia.platform.worker_journal_next_task import qualify as ordinary, verification
from hia.platform.worker_journal_next_task.build import build
from hia.platform.worker_journal_next_task.original import (
    ROOT, HERE, compile_original, execute, identity, require, save,
)
from hia.tools.ml_dsa_original import check_environment
from hia.platform.worker_journal_next_task import dependency_profile

SCHEMA = 'trnm.worker-journal-next-task-public-consumers.v2'
STATUS = 'ORDINARY_C11_CPP17_CONSUMERS_PASS_DEPENDENCY_GATES_OPEN'
EXTRA_SOURCES = (
    'hia/platform/worker_journal_next_task/ordinary_consumers.py',
    'hia/platform/worker_journal_next_task/qualification/ordinary_consumer.c',
    'hia/tests/test_worker_journal_next_task_consumers.py',
)
PARSERS = ('object', 'maximum', 'sequence', 'nested', 'duplicate', 'missing',
           'wrong-type', 'incomplete', 'large-parser')
TRANSACTIONS = ('missing', 'repeated', 'nested', 'maximum', 'incomplete',
                'at-capacity', 'over-capacity', 'raw-path')
LANGUAGES = (('c11', 'cc', 'c'), ('c++17', 'c++', 'c++'))
OPEN_FLAGS = ('historical_held_gates_changed', 'independent_dynamic_loader_gate_closed',
              'complete_independent_qualification', 'fault_injection',
              'illegal_memory_write_probe', 'whole_worker_native',
              'whole_journal_native', 'rust_retired', 'production_activation',
              'exact_allocator_unwind_parity', 'power_loss_durability_claimed')


def sources():
    names = set(ordinary.source_paths()) | set(EXTRA_SOURCES)
    return {name: identity(ROOT / name) for name in sorted(names)}


def product_paths(directory):
    directory = Path(directory)
    return {'original': directory / 'original/journal-reference.so',
            'native': directory / 'native/owner.so'}


def compile_argv(directory, language, compiler, dialect):
    directory = Path(directory)
    retained = directory / 'source/hia/platform/worker_journal_next_task'
    return [str(compiler), '-x', dialect, '-std=' + language, '-O2',
            '-Wall', '-Wextra', '-Werror', '-pedantic', '-I', str(retained),
            str(retained / 'qualification/ordinary_consumer.c'), '-ldl',
            '-o', str(directory / 'consumers' / language / 'caller')]


def checked_output(raw):
    lines = raw.decode('ascii').splitlines()
    require(len(lines) == 26 and lines[-1] == 'SUMMARY 9 8',
            'Public consumer output is incomplete')
    parser_names, transaction_names, file_names = [], [], []
    for line in lines[:-1]:
        words = line.split()
        require(words and words[0] in ('PARSE', 'NEXT', 'FILE'),
                'Unexpected public consumer record')
        if words[0] == 'FILE':
            require(len(words) == 3, 'Persisted file record is incomplete')
            bytes.fromhex(words[2])
            file_names.append(words[1])
            continue
        require(len(words) == 9, 'Public result record is incomplete')
        numbers = [int(word) for word in words[2:]]
        require(all(0 <= word < 1 << 64 for word in numbers), 'Non-u64 public result')
        expected_magic = int.from_bytes(b'WJSTATE1' if words[0] == 'PARSE' else b'WJNEXT1\0', 'little')
        require(numbers[1] == expected_magic, 'Wrong public result ABI magic')
        (parser_names if words[0] == 'PARSE' else transaction_names).append(words[1])
    require(tuple(parser_names) == PARSERS and tuple(transaction_names) == TRANSACTIONS
            and tuple(file_names) == TRANSACTIONS, 'Public caller case order differs')
    return lines


def validate(directory):
    directory = Path(directory).resolve()
    proof = verification.read_json(directory / 'qualification.json')
    require(proof['schema'] == SCHEMA and proof['status'] == STATUS
            and proof['dependency_profile'] == dependency_profile.profile()
            and proof['ordinary_trusted_products_only'] is True
            and proof['c11_cpp17_consumers_executed'] is True
            and all(proof[name] is False for name in OPEN_FLAGS)
            and proof['dependency_gates'] == ordinary.contract.DEPENDENCY_GATES,
            'Ordinary public calls were promoted to an unexecuted broader gate')
    current = sources()
    require(proof['source_before'] == proof['source_after'] == current,
            'Public consumer source closure changed')
    for name, expected in current.items():
        require(identity(directory / 'source' / name) == expected,
                'Retained public consumer source differs: ' + name)
    require(proof['retained'] == ordinary.retained_files(directory),
            'Public consumer raw evidence differs')
    native = verification.native(directory / 'native')
    original = verification.original(directory / 'original')
    products = product_paths(directory)
    require(proof['products'] == {name: identity(path) for name, path in products.items()},
            'Public consumer product identities differ')
    commands, outputs = [], {}
    for language, _, dialect in LANGUAGES:
        lane = directory / 'consumers' / language
        compiler = Path(proof['compilers'][language]['path'])
        require(compiler.is_absolute() and compiler.is_file()
                and identity(compiler) == proof['compilers'][language]['identity'],
                'Actual C/C++ compiler changed')
        for stem, argv in (('version', [str(compiler), '--version']),
                           ('compile', compile_argv(directory, language, compiler, dialect))):
            receipt = verification.command(lane, stem)
            require(receipt['argv'] == argv and receipt['cwd'] == str(ROOT)
                    and receipt['exit_code'] == 0 and receipt['timed_out'] is False
                    and not (lane / (stem + '.stderr.raw')).read_bytes()
                    and not (lane / (stem + '.stdin.raw')).read_bytes(),
                    'Public compiler command evidence differs')
            if stem == 'compile':
                require(not (lane / (stem + '.stdout.raw')).read_bytes(),
                        'Unexpected C/C++ compilation output')
            else:
                require(bool((lane / 'version.stdout.raw').read_bytes()),
                        'Actual C/C++ version output omitted')
            commands.append(receipt)
        require(identity(lane / 'caller') == proof['callers'][language],
                'Public consumer executable differs')
        for backend, product in products.items():
            work = lane / backend / 'work'
            receipt = verification.command(lane / backend, 'process')
            require(receipt['argv'] == [str(lane / 'caller'), backend, str(product)]
                    and receipt['cwd'] == str(work)
                    and receipt['timeout_seconds'] == 60
                    and receipt['exit_code'] == 0 and receipt['timed_out'] is False
                    and not (lane / backend / 'process.stderr.raw').read_bytes()
                    and not (lane / backend / 'process.stdin.raw').read_bytes(),
                    'Public caller execution evidence differs')
            output = checked_output((lane / backend / 'process.stdout.raw').read_bytes())
            files = {line.split()[1]: bytes.fromhex(line.split()[2])
                     for line in output if line.startswith('FILE ')}
            require((work / 'inputs/state').read_bytes() == files['over-capacity']
                    and (work / 'inputs' / os.fsdecode(b'raw-\xff-state')).read_bytes() == files['raw-path'],
                    'Actual final public consumer fixture differs')
            outputs[language + '/' + backend] = output
            commands.append(receipt)
        require(outputs[language + '/original'] == outputs[language + '/native'],
                'Actual original/native public ABI observations differ')
    require(outputs['c11/native'] == outputs['c++17/native'],
            'C11/C++17 public ABI observations differ')
    require(proof['commands'] == commands
            and proof['actual_consumers'] == 4
            and proof['parser_cases_per_consumer'] == len(PARSERS)
            and proof['transaction_cases_per_consumer'] == len(TRANSACTIONS)
            and proof['actual_calls'] == 4 * (len(PARSERS) + len(TRANSACTIONS)),
            'Public consumer counts or command roster differ')
    return {'status': STATUS, 'sources': len(current), 'native': native, 'original': original,
            'actual_consumers': 4, 'actual_calls': 68,
            'parser_cases_per_consumer': len(PARSERS),
            'transaction_cases_per_consumer': len(TRANSACTIONS),
            'ordinary_trusted_products_only': True, 'c11_cpp17_consumers_executed': True,
            'dependency_gates': ordinary.contract.DEPENDENCY_GATES,
            **{name: False for name in OPEN_FLAGS}}


def qualify(output):
    check_environment(ROOT, os.environ)
    dependency_profile.require_current_locks(ROOT)
    directory = new_output(Path(output)).resolve()
    before = sources()
    for name in before:
        target = directory / 'source' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    build(directory / 'native')
    compile_original(directory / 'original')
    products = product_paths(directory)
    product_ids = {name: identity(path) for name, path in products.items()}
    commands, compilers, callers = [], {}, {}
    for language, executable, dialect in LANGUAGES:
        found = shutil.which(executable)
        require(found is not None, 'C/C++ consumer compiler is unavailable: ' + executable)
        compiler = Path(found).resolve(strict=True)
        lane = directory / 'consumers' / language
        lane.mkdir(parents=True)
        compilers[language] = {'path': str(compiler), 'identity': identity(compiler)}
        for stem, argv in (('version', [compiler, '--version']),
                           ('compile', compile_argv(directory, language, compiler, dialect))):
            receipt, stdout, stderr = execute(argv, lane, stem, timeout=60)
            require(receipt['exit_code'] == 0 and receipt['timed_out'] is False and not stderr
                    and (bool(stdout) if stem == 'version' else not stdout),
                    'Public consumer compilation failed: ' + language + '/' + stem)
            commands.append(receipt)
        callers[language] = identity(lane / 'caller')
        for backend, product in products.items():
            work = lane / backend / 'work'
            work.mkdir(parents=True)
            receipt, stdout, stderr = execute([lane / 'caller', backend, product],
                lane / backend, 'process', cwd=work, timeout=60)
            require(receipt['exit_code'] == 0 and receipt['timed_out'] is False and not stderr,
                    'Ordinary public consumer failed: ' + language + '/' + backend)
            checked_output(stdout)
            commands.append(receipt)
    after = sources()
    require(before == after, 'Public consumer sources changed during qualification')
    require(product_ids == {name: identity(path) for name, path in products.items()},
            'Actual trusted products changed during public calls')
    proof = {'schema': SCHEMA, 'status': STATUS, 'dependency_profile': dependency_profile.profile(), 'source_before': before, 'source_after': after,
             'commands': commands, 'compilers': compilers, 'callers': callers,
             'products': product_ids, 'actual_consumers': 4, 'actual_calls': 68,
             'parser_cases_per_consumer': len(PARSERS),
             'transaction_cases_per_consumer': len(TRANSACTIONS),
             'runtime': {'libc': list(platform.libc_ver()), 'machine': platform.machine()},
             'ordinary_trusted_products_only': True, 'c11_cpp17_consumers_executed': True,
             'dependency_gates': ordinary.contract.DEPENDENCY_GATES,
             **{name: False for name in OPEN_FLAGS},
             'retained': ordinary.retained_files(directory)}
    save(directory / 'qualification.json', proof)
    checked = validate(directory)
    save(directory / 'readback.json', checked)
    return checked


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--output', type=Path)
    choice.add_argument('--validate', type=Path)
    args = parser.parse_args()
    print(json.dumps(qualify(args.output) if args.output is not None else validate(args.validate),
                     sort_keys=True))
