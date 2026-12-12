"""Complete native task-state transaction and its explicit platform composition."""
from pathlib import Path
import hashlib
import json
import struct
from hia.platform.worker_journal_file import contract as file_contract
from hia.platform.worker_journal_lock import contract as lock_contract
from hia.platform.worker_journal_write import contract as write_contract
from hia.platform.worker_journal_next_task import state_parser

HERE = Path(__file__).resolve().parent
REQUEST = b'WJNOBJ01'
COMPILER_SHA256 = write_contract.COMPILER_SHA256
NEXT_ENTRY = 'trnm_worker_journal_next_task_id_v1'
PARSE_ENTRY = 'trnm_worker_state_parse_v1'
ENTRIES = {NEXT_ENTRY, PARSE_ENTRY}
INTERPRETER = write_contract.INTERPRETER
IMPORTS = write_contract.IMPORTS
OBJECT_IMPORTS = {'__libc_start_main', 'wjw_file_image',
                  'trnm_worker_journal_atomic_write_v1', 'trnm_worker_task_state_hia_v1',
                  'trnm_worker_state_hia_v1'}
ADVANCE_SOURCE_SHA256 = 'c2d98be27ead133f92716cbab7ecb4cc00626e2cc4b3143e5d4423500b38fbd9'
ADVANCE_OBJECT_SHA256 = '637bd44ab83cb0282a91781e87c511b8c4e53ba61b0630dfb793288f97911579'
ADVANCE_RENAMED_SHA256 = 'e9f711abf2585175039f4f90fed593e591adbb8ffcc4889e725899d3317211da'
ADVANCE_TEXT_SHA256 = 'a36a57ea6f09a9bcec4dd5e25d4e41045f3b5b9ab55e547d0fca6cf14ab38578'
FILE_IMAGE_SHA256 = file_contract.IMAGE_SHA256
LOCK_IMAGE_SHA256 = lock_contract.IMAGE_SHA256
NATIVE_FILES = (
    'adapter_linux_x64.S', 'state_parser_linux_x64.S', 'state_parser.py',
    'authoring/generate_state_parser.py',
    'authoring/generate_emitter.py', 'native_profile.json', 'emitter.hepta',
    'build.py', 'contract.py', 'abi.json', 'worker_journal_next_task.h', 'README.md',
    'owned.map', 'owner_sections.ld', 'authoring/parser_sources.json',
)
OWN_FILES = NATIVE_FILES + ('original.py', 'rust_reference.rs', 'observe.py',
                           'qualify.py', 'verification.py',
                           'qualification/parser_cases.py', 'qualification/state_cases.json')
BUILD_INPUTS = tuple(dict.fromkeys(
    tuple('platform/worker_journal_next_task/' + name for name in NATIVE_FILES)
    + lock_contract.BUILD_INPUTS + write_contract.BUILD_INPUTS
    + tuple(state_parser.INPUTS) + ('components.json',)
    + ('src/worker_agent/task_state_advance.hepta',
       'platform/worker_task_state_static/native/selfhost.hex',
       'platform/worker_task_state_static/src/lib.rs')
))
ROOT_INPUTS = file_contract.ROOT_INPUTS + (
    'AGENTS.md', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md',
    'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs',
    'trillionnium/crates/trnm-worker-agent/src/main.rs',
    'trillionnium/Cargo.lock', 'rust-toolchain.toml',
)
DEPENDENCY_GATES = {
    'writer_independent_dynamic_loader_readback': 'OPEN',
    'lock_global_integration': 'NOT_CLAIMED',
    'whole_worker_retirement': 'NOT_CLAIMED',
    'c11_cpp17_consumers': 'NOT_EXECUTED_AUTO_REVIEW_HOLD',
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


elf = write_contract.elf


def profile():
    result = json.loads((HERE / 'native_profile.json').read_bytes())
    require(result['schema'] == 'trnm.worker-journal-next-task-authoring.v1'
            and result['lock_image_sha256'] == LOCK_IMAGE_SHA256
            and result['business_qualification_claimed'] is False,
            'Next-task source profile/scope differs')
    require(set(result['assembly']) == {'adapter_linux_x64.S', 'state_parser_linux_x64.S'},
            'Only transaction syscalls and public parser ABI bridge belong in the ISA roster')
    for name, expected in result['assembly'].items():
        require(digest((HERE / name).read_bytes()) == expected, 'Reviewed native source changed: ' + name)
    return result


def inspect_object(raw):
    selected = profile()
    require({'bytes': len(raw), 'sha256': digest(raw)} == selected['object'],
            'HIA-emitted next-task object differs from reviewed complete source')
    header, sections, symbols, _ = elf(raw)
    require(header[1] == 1 and header[5] == 0 and header[10] == 0, 'Next-task object must be ET_REL')
    syms = symbols('.symtab')
    undefined = {row['name'] for row in syms if row['section'] == 0 and row['name']}
    defined = {row['name'] for row in syms if row['section'] and row['info'] >> 4 == 1}
    require(undefined == OBJECT_IMPORTS and defined == {'_start', 'wjn_lock_image', *ENTRIES},
            'Next-task object import/export roster differs')
    head = sections['.wjl_rx']
    require(head['bytes'] == 8192 and head['flags'] == 6, 'Complete unchanged lock head is required')
    from hia.platform.worker_journal_lock.authoring.generate_emitter import reference
    lock_image, _ = reference()
    require(head['data'] == lock_image[:8192], 'Next-task lock head differs from frozen source')
    return {'format': 'ELF64LE', 'machine': 'x86_64', 'type': 'ET_REL',
            'imports': sorted(undefined), 'defined_global': sorted(defined),
            'lock_head_sha256': digest(head['data'])}


def verify_renamed_object(before, after, old, new):
    h0, s0, sy0, _ = elf(before)
    h1, s1, sy1, _ = elf(after)
    require(h0[1] == h1[1] == 1 and set(s0) == set(s1), 'Renamed object section roster differs')
    original, renamed = sy0('.symtab'), sy1('.symtab')
    require(sum(row['name'] == old for row in original) == 1 and not any(row['name'] == new for row in original),
            'Native symbol rename source is ambiguous')
    expected = [{**row, 'name': new if row['name'] == old else row['name']} for row in original]
    require(renamed == expected, 'Native object renaming changed another symbol/offset')
    section_names0 = {row['index']: name for name, row in s0.items()}
    section_names1 = {row['index']: name for name, row in s1.items()}
    for name in s0:
        require(all(s0[name][field] == s1[name][field] for field in
                    ('type', 'flags', 'address', 'alignment', 'entry_bytes')),
                'Native renaming changed section structure: ' + name)
        require(section_names0.get(s0[name]['link']) == section_names1.get(s1[name]['link']),
                'Native renaming changed linked-section identity: ' + name)
        info0 = struct.unpack_from('<I', before, h0[6] + s0[name]['index'] * 64 + 44)[0]
        info1 = struct.unpack_from('<I', after, h1[6] + s1[name]['index'] * 64 + 44)[0]
        require((section_names0.get(info0) == section_names1.get(info1)) if s0[name]['type'] in (4, 9)
                else info0 == info1, 'Native renaming changed section auxiliary identity: ' + name)
        if name not in ('.symtab', '.strtab', '.shstrtab'):
            require(s0[name]['data'] == s1[name]['data'], 'Native renaming changed instructions/constants/relocations')
    return {'old': old, 'new': new, 'source_sha256': digest(before), 'renamed_sha256': digest(after),
            'all_instruction_constant_relocation_bytes_unchanged': True}


def inspect_linked(raw, kind):
    require(kind in ('shared', 'normal'), 'Unknown next-task linked profile')
    header, sections, symbols, string = elf(raw)
    require(header[1] == (3 if kind == 'shared' else 2), 'Next-task ELF type differs')
    require(header[9] == 56 and header[5] + header[10] * 56 <= len(raw), 'Next-task program headers differ')
    programs = [struct.unpack_from('<IIQQQQQQ', raw, header[5] + 56 * i) for i in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    require(loads and all(row[1] in (4, 5, 6) and row[2] + row[5] <= len(raw) and row[5] <= row[6]
                         for row in loads), 'Next-task load permissions/extents differ')
    require([row[1] for row in programs if row[0] == 0x6474e551] == [6], 'Non-executable native stack required')
    relro = [row for row in programs if row[0] == 0x6474e552]
    require(len(relro) == 1 and relro[0][1] == 4, 'Actual GNU RELRO required')
    interpreters = [raw[row[2]:row[2] + row[5]] for row in programs if row[0] == 3]
    require(interpreters == ([] if kind == 'shared' else [INTERPRETER.encode() + b'\0']),
            'Explicit libc/system-loader boundary differs')
    head, rx, rw = (sections[name] for name in ('.wjl_rx', '.wjf_rx', '.wjf_rw'))
    require((head['bytes'], head['flags'], rx['bytes'], rx['flags'], rw['bytes'], rw['flags'])
            == (8192, 6, 8192, 6, 4096, 3)
            and head['address'] % 4096 == 0 and rx['address'] == head['address'] + 8192
            and rw['address'] == head['address'] + 16384,
            'Lock/writer must use one unchanged file image and actual shared statx cache')
    for section, flags in ((head, 5), (rx, 5), (rw, 6)):
        require(any(row[1] == flags and row[3] <= section['address']
                    and section['address'] + section['bytes'] <= row[3] + row[6]
                    and section['offset'] - row[2] == section['address'] - row[3] for row in loads),
                'Composite native section is not mapped with required permissions')
    lock_image = head['data'] + rx['data'] + rw['data']
    lock_contract.inspect_image(lock_image)
    file_contract.inspect_image(rx['data'] + rw['data'])
    # The genuine HIA parser object has no relocations. Its complete text is
    # therefore bound byte-for-byte inside each final ordinary artifact.
    parser_symbols = [row for row in symbols('.symtab') if row['name'] == 'trnm_worker_state_hia_v1']
    require(len(parser_symbols) == 1, 'Actual linked genuine HIA parser entry is absent/ambiguous')
    parser_symbol = parser_symbols[0]
    parser_section = next((row for row in sections.values() if row['index'] == parser_symbol['section']), None)
    require(parser_section is not None and parser_section['flags'] == 6,
            'Linked genuine parser is not executable read-only text')
    parser_offset = parser_symbol['value'] - parser_section['address']
    require(0 <= parser_offset and parser_offset + state_parser.TEXT_BYTES <= parser_section['bytes']
            and digest(parser_section['data'][parser_offset:parser_offset+state_parser.TEXT_BYTES]) == state_parser.TEXT_SHA256,
            'Actual final artifact does not contain the complete genuine HIA parser text')
    syms = symbols('.dynsym')
    undefined = {row['name'] for row in syms if row['section'] == 0 and row['name']}
    exports = {row['name'] for row in syms if row['section'] and row['info'] >> 4 == 1}
    require(undefined == IMPORTS and exports == (ENTRIES if kind == 'shared' else set()),
            'Native dynamic imports/exports differ')
    dynamic = sections['.dynamic']['data']
    require(len(dynamic) % 16 == 0, 'Native dynamic table shape differs')
    entries = list(struct.iter_unpack('<QQ', dynamic))
    needed = [string(sections['.dynstr']['data'], value) for tag, value in entries if tag == 1]
    require(needed == ['libc.so.6'] and not any(tag in (15, 22, 29) for tag, _ in entries),
            'Native platform dependency/search path/text relocation differs')
    require(any(tag == 30 and value & 8 for tag, value in entries)
            and any(tag == 0x6ffffffb and value & 1 for tag, value in entries),
            'Actual eager platform binding required')
    require(not any(tag in (12, 13, 25, 26) and value for tag, value in entries),
            'Hidden dynamic constructor/destructor prohibited')
    seen = []
    for section in sections.values():
        if section['type'] not in (4, 9):
            continue
        require(section['type'] == 4 and section['entry_bytes'] == 24, 'Unexpected native relocation encoding')
        for address, info, addend in struct.iter_unpack('<QQq', section['data']):
            index, typ = info >> 32, info & 0xffffffff
            require(index < len(syms) and typ == 7 and addend == 0
                    and relro[0][3] <= address and address + 8 <= relro[0][3] + relro[0][6],
                    'Native platform call is not bound in RELRO storage')
            seen.append(syms[index]['name'])
    require(sorted(seen) == sorted(IMPORTS), 'Actual platform relocation roster differs')
    return {'format': 'ELF64LE', 'machine': 'x86_64', 'type': 'ET_DYN' if kind == 'shared' else 'ET_EXEC',
            'imports': sorted(undefined), 'exports': sorted(exports), 'needed': needed,
            'interpreter': None if kind == 'shared' else INTERPRETER, 'gnu_relro': True,
            'bind_now': True, 'rwx': False, 'lock_image_sha256': digest(lock_image),
            'file_image_sha256': digest(rx['data'] + rw['data']),
            'lock_rx_address': head['address'], 'file_rx_address': rx['address'],
            'shared_statx_address': rw['address'],
            'state_parser_text_sha256': state_parser.TEXT_SHA256,
            'state_parser_entry_address': parser_symbol['value'],
            'instruction_semantics_verified_by_this_check': False}
