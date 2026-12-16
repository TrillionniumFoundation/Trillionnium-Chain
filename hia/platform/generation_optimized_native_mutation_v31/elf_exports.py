"""Read the final public function roster from ELF bytes, independently of nm logs.

Machine instructions and relocation targets remain the linked-object reader's job.
Assembler functions may legitimately have STT_NOTYPE or a zero symbol size.
Their dynamic entries must still match the unstripped static definitions used by
that reader, including when it only recognizes STT_FUNC metadata.
"""
import struct


def _need(condition, message):
    if not condition:
        raise ValueError(message)


def _symbols(raw, sections, table, label):
    _need(table[9] == 24 and table[5] >= 24 and table[5] % 24 == 0
          and table[6] < len(sections), 'Malformed ELF ' + label + ' symbol table')
    strings = sections[table[6]]
    _need(strings[1] == 3 and strings[5] > 0,
          label + ' symbols must link their actual ELF string table')
    names = raw[strings[4]:strings[4] + strings[5]]
    _need(names[0] == 0 and names[-1] == 0, 'Malformed ELF ' + label + ' string table')
    _need(raw[table[4]:table[4] + 24] == bytes(24),
          'ELF ' + label + ' symbol zero must be undefined and empty')
    for offset in range(table[4] + 24, table[4] + table[5], 24):
        name_at, info, other, index, address, size = struct.unpack_from('<IBBHQQ', raw, offset)
        _need(name_at < len(names), label + ' symbol name is outside its string table')
        end = names.find(b'\0', name_at)
        _need(end >= name_at, label + ' symbol name is not terminated')
        try:
            name = names[name_at:end].decode('ascii')
        except UnicodeDecodeError as error:
            raise ValueError(label + ' symbol name is not ASCII') from error
        yield name, info, other, index, address, size


def public_exports(raw, expected):
    """Return the exact sorted public ABI, or reject malformed/different ELF data."""
    wanted = tuple(expected)
    _need(all(isinstance(name, str) and name for name in wanted),
          'Expected public export names must be nonempty strings')
    _need(len(set(wanted)) == len(wanted), 'Expected public export names repeat')
    _need(len(raw) >= 64 and raw[:7] == b'\x7fELF\x02\x01\x01',
          'Public exports require ELF64 little-endian bytes')
    header = struct.unpack_from('<16sHHIQQQIHHHHHH', raw)
    _need(header[1:4] == (3, 62, 1) and header[8] == 64,
          'Public exports require an x86-64 shared ELF image')
    _need(header[11] == 64 and header[12] > 0 and header[6] >= 64
          and header[6] + 64 * header[12] <= len(raw),
          'Public export section table is outside the image')
    sections = [struct.unpack_from('<IIQQQQIIQQ', raw, header[6] + 64 * index)
                for index in range(header[12])]
    for section in sections:
        _need(section[1] == 8 or section[4] <= len(raw)
              and section[5] <= len(raw) - section[4],
              'Public export section data is outside the image')
    tables = [section for section in sections if section[1] == 11]
    _need(len(tables) == 1, 'Exactly one actual ELF dynamic symbol table is required')
    exports = {}
    for name, info, other, index, address, size in _symbols(raw, sections, tables[0], 'dynamic'):
        binding, kind, visibility = info >> 4, info & 15, other & 3
        if index == 0 or binding == 0 or visibility in (1, 2):
            continue
        _need(name and name not in exports, 'Empty or duplicate public dynamic symbol: ' + name)
        _need(binding in (1, 2) and kind in (0, 2),
              'Public dynamic export is not an admitted function: ' + name)
        _need(index < len(sections), 'Public dynamic function has no ordinary section: ' + name)
        section = sections[index]
        _need(section[1] == 1 and section[2] & 6 == 6,
              'Public dynamic function is outside executable allocated data: ' + name)
        _need(section[3] <= address < section[3] + section[5]
              and size <= section[3] + section[5] - address,
              'Public dynamic function range is outside its section: ' + name)
        exports[name] = (index, address, size)
    actual = sorted(exports)
    _need(actual == sorted(wanted),
          'Actual ELF public exports differ; missing=' + repr(sorted(set(wanted) - set(actual)))
          + ', extra=' + repr(sorted(set(actual) - set(wanted))))
    static_tables = [section for section in sections if section[1] == 2]
    _need(len(static_tables) == 1, 'Exactly one actual ELF static symbol table is required')
    definitions = {name: [] for name in exports}
    for name, info, other, index, address, size in _symbols(raw, sections, static_tables[0], 'static'):
        if name in definitions and index and info >> 4:
            definitions[name].append((info, other, index, address, size))
    for name, dynamic in exports.items():
        _need(len(definitions[name]) == 1,
              'Exactly one same-name static public definition is required: ' + name)
        info, other, index, address, size = definitions[name][0]
        _need(info >> 4 in (1, 2) and info & 15 in (0, 2) and other & 3 in (0, 3),
              'Static public definition is not an admitted function: ' + name)
        _need((index, address, size) == dynamic,
              'Dynamic and static public function section, address or size differ: ' + name)
    return actual
