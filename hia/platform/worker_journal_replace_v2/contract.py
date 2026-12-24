"""Exact native snapshot replacement composition and its retained boundaries."""
from pathlib import Path
import hashlib
import struct
from hia.platform.worker_journal_read import contract as reader_contract
from hia.platform.worker_journal_lock import contract as lock_contract
from hia.platform.worker_journal_write import contract as writer_contract
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_ingress_snapshot_v3 import contract as failed_reader

HERE = Path(__file__).resolve().parent
REQUEST = b"WJRPIMG2"
ENTRY = "trnm_worker_journal_replace_v2"
READER_SHA256 = failed_reader.READER_SHA256
LOCK_SHA256 = "9b203eaccfdbbd4e60bca40043b0bbf5eeca68b523819c46dd5bdcd07ede79c1"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
ENCODER_SHA256 = "fe0f00f2b4897a12961b550246a35a3fb9207e074484f59dfd908b7242ed374e"
DIGEST_SHA256 = "8dcb64fbb26a3a8bb3ee052b5fd830718608fa795f5eb706cde5840f9505a9ad"
MAGIC = 0x00324c50524a5754
NORMAL_MAGIC = 0x00324e504c524a57
PUBLIC = tuple(sorted((ENTRY, *("trnm_worker_journal_replace_utf8_" + name + "_v2"
                               for name in ("view", "context", "release")))))
RESULT_BYTES = 80
HEADER = struct.Struct("<4Q")
RESPONSE = struct.Struct("<12Q")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


elf = writer_contract.elf


def images(reader, lock):
    failed_reader.reader(reader)
    require(lock_contract.IMAGE_SHA256 == LOCK_SHA256 and digest(lock) == LOCK_SHA256,
            "Exact snapshot lock changed; replacement needs new qualification")
    lock_contract.inspect_image(lock)
    require(reader[reader_contract.FILE_IMAGE_AT:] == lock[8192:],
            "Reader and lock must embed the same qualified file owner")


def offsets():
    names = {
        "wjr_snapshot_lock": ("wjr_lock_image", lock_contract.ENTRIES["lock_snapshot"]),
        "wjr_snapshot_release": ("wjr_lock_image", lock_contract.ENTRIES["release"]),
        "wjr_read_raw": ("wjr_reader_image", reader_contract.ENTRIES["read_raw"]),
        "wjr_read_view": ("wjr_reader_image", reader_contract.ENTRIES["view"]),
        "wjr_read_release": ("wjr_reader_image", reader_contract.ENTRIES["release"]),
        "wjr_file_init": ("wjw_file_image", 7400),
        "wjr_file_stdin": ("wjw_file_image", 7912),
        "wjr_file_stdout": ("wjw_file_image", 6120),
    }
    return "".join(f".set {name},{image}+{offset}\n" for name, (image, offset) in names.items())


def holes(raw):
    header, sections, _, _ = elf(raw)
    require(header[1] == 1, "Replacement constructor must emit ET_REL")
    result = []
    for name, size, source in ((".wjl_rx",8192,0),
                               (".wjr_read_rx",49152,8192),
                               (".wjr_read_rw",4096,57344)):
        row = sections[name]
        require(row["bytes"] == size and row["offset"] % 8 == 0,
                "Replacement embedded owner extent/alignment changed")
        result.append((row["offset"], size, source))
    return result


def inspect_linked(raw, reader, lock, kind):
    images(reader, lock)
    header, sections, symbols, string = elf(raw)
    require(header[1] == (3 if kind == "shared" else 2), "Replacement native product kind differs")
    require(header[9] == 56 and header[5]+header[10]*56 <= len(raw), "Native program table differs")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5]+index*56) for index in range(header[10])]
    loads = [row for row in segments if row[0] == 1]
    require(loads and all(row[1] in (4,5,6) and row[2]+row[5] <= len(raw)
                         and row[5] <= row[6] for row in loads), "Native mapping permissions/extents differ")
    require([row[1] for row in segments if row[0] == 0x6474e551] == [6], "Native stack must be RW")
    relro = [row for row in segments if row[0] == 0x6474e552]
    require(len(relro) == 1 and relro[0][1] == 4, "Actual GNU RELRO required")
    interpreters = [raw[row[2]:row[2]+row[5]] for row in segments if row[0] == 3]
    require(interpreters == ([] if kind == "shared" else [writer_contract.INTERPRETER.encode()+b"\0"]),
            "Explicit system-loader boundary differs")
    groups = ((('.wjl_rx',8192,6),('.wjf_rx',8192,6),('.wjf_rw',4096,3)),
              (('.wjr_read_rx',49152,6),('.wjr_read_rw',4096,3)))
    observed = []
    for group in groups:
        combined, start, offset = b"", None, 0
        for name, size, flags in group:
            row = sections[name]
            if start is None:
                start = row['address']
            require(row['bytes'] == size and row['flags'] == flags and start % 4096 == 0
                    and row['address'] == start+offset, "Native owner relative placement differs")
            permissions = 5 if flags == 6 else 6
            require(any(segment[1] == permissions and segment[3] <= row['address']
                        and row['address']+row['bytes'] <= segment[3]+segment[6]
                        and row['offset']-segment[2] == row['address']-segment[3] for segment in loads),
                    "Native owner page permissions differ")
            combined += row['data']; offset += size
        observed.append(combined)
    require(observed == [lock,reader], "Linking changed an exact qualified owner byte")
    syms = symbols('.dynsym')
    imports = {row['name'] for row in syms if row['section'] == 0 and row['name']}
    exports = {row['name'] for row in syms if row['section'] and row['info'] >> 4 == 1}
    require(imports == writer_contract.IMPORTS and exports == (set(PUBLIC) if kind == 'shared' else set()),
            "Replacement imports/exports differ")
    entries = list(struct.iter_unpack('<QQ', sections['.dynamic']['data']))
    needed = [string(sections['.dynstr']['data'], value) for tag, value in entries if tag == 1]
    require(needed == ['libc.so.6'] and not any(tag in (15,22,29) for tag,_ in entries),
            "Unexpected platform dependency/search path/text relocation")
    require(any(tag == 30 and value & 8 for tag,value in entries)
            and any(tag == 0x6ffffffb and value & 1 for tag,value in entries), "Actual eager binding required")
    require(not any(tag in (12,13,25,26) and value for tag,value in entries),
            "Unaccounted dynamic initialization prohibited")
    seen = []
    for row in sections.values():
        if row['type'] not in (4,9):
            continue
        require(row['type'] == 4 and row['entry_bytes'] == 24, "Unexpected dynamic relocation encoding")
        for address, info, addend in struct.iter_unpack('<QQq', row['data']):
            index, typ = info >> 32, info & 0xffffffff
            require(index < len(syms) and typ == 7 and addend == 0
                    and relro[0][3] <= address and address+8 <= relro[0][3]+relro[0][6],
                    "Platform relocation not in RELRO storage")
            seen.append(syms[index]['name'])
    require(sorted(seen) == sorted(writer_contract.IMPORTS), "Platform relocation roster differs")
    return {'type':kind,'rwx':False,'stack':'RW','gnu_relro':True,'bind_now':True,
            'reader_sha256':digest(reader),'lock_sha256':digest(lock),
            'imports':sorted(imports),'exports':sorted(exports),'needed':needed,
            'instruction_semantics_verified_by_this_check':False}
