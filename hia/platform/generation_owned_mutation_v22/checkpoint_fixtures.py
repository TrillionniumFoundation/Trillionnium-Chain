"""Qualification-only physical databases from immutable original event inputs.

This materializer is not linked into, called by, or a business effect of the
native checkpoint reader or the mutation coordinator.
"""
import hashlib
import json
from pathlib import Path
import sqlite3

HERE = Path(__file__).resolve().parent
META = 'CREATE TABLE native_generation_meta_v2(singleton INTEGER PRIMARY KEY CHECK(singleton=1),configuration BLOB NOT NULL,journal BLOB NOT NULL CHECK(length(journal)=32),sequence INTEGER NOT NULL,root BLOB NOT NULL CHECK(length(root)=32)) STRICT'
EVENTS = 'CREATE TABLE native_generation_events_v2(sequence INTEGER PRIMARY KEY,payload BLOB NOT NULL CHECK(length(payload) BETWEEN 1 AND 16384),root BLOB NOT NULL CHECK(length(root)=32)) STRICT'


def need(value, reason):
    if not value:
        raise ValueError(reason)


def unpack(raw):
    need(172 <= len(raw) <= 1044480, 'Bounded retained original history required')
    rows, at = [], 172
    while at < len(raw):
        need(at + 48 <= len(raw), 'Complete original row header required')
        count = int.from_bytes(raw[at + 40:at + 48], 'little')
        need(1 <= count <= 16384 and at + 48 + count <= len(raw), 'Complete original event required')
        rows.append((int.from_bytes(raw[at:at + 8], 'little'), raw[at + 48:at + 48 + count], raw[at + 8:at + 40]))
        at += 48 + count
    return raw[:32], raw[32:132], int.from_bytes(raw[132:140], 'little'), raw[140:172], rows


def fixtures():
    manifest = json.loads((HERE / 'fixtures/checkpoint-inputs.json').read_bytes())
    result = {}
    for name, expected in manifest['fixtures'].items():
        raw = (HERE / 'fixtures' / name).read_bytes()
        need(len(raw) == expected['bytes'] and hashlib.sha256(raw).hexdigest() == expected['sha256'],
             'Retained original event input changed: ' + name)
        unpack(raw)
        result[name.removeprefix('checkpoint-').removesuffix('.raw')] = raw
    need(set(result) == {'empty', 'prepared', 'two_records', 'cancelled'}, 'Checkpoint fixture roster differs')
    return result


def write_history(path, raw):
    path = Path(path)
    journal, configuration, sequence, root, rows = unpack(raw)
    fresh = not path.exists()
    with sqlite3.connect(path) as connection:
        connection.execute('PRAGMA synchronous=FULL')
        connection.execute('PRAGMA journal_mode=DELETE')
        if fresh:
            connection.execute(META)
            connection.execute(EVENTS)
            connection.execute('PRAGMA application_id=1347307314')
            connection.execute('PRAGMA user_version=2')
        connection.execute('BEGIN IMMEDIATE')
        connection.execute('DELETE FROM native_generation_events_v2')
        connection.execute('DELETE FROM native_generation_meta_v2')
        connection.execute('INSERT INTO native_generation_meta_v2 VALUES(1,?,?,?,?)',
                           (configuration, journal, sequence, root))
        connection.executemany('INSERT INTO native_generation_events_v2 VALUES(?,?,?)', rows)
        connection.commit()


def gcn(raw, path):
    journal, configuration, _, _, _ = unpack(raw)
    # This is the independently configured constructor context, not the answer
    # checkpoint. It depends only on original public configuration/journal input.
    context = hashlib.sha512(b'TRNM/M12/full-generation-recovery/context/v3\0' +
                             len(configuration).to_bytes(8, 'big') + configuration + journal).digest()
    pathname = str(Path(path).resolve()).encode()
    need(1 <= len(pathname) <= 512 and b'\0' not in pathname, 'Bounded fixture path required')
    return b'GCN1' + journal + configuration + bytes(32) + len(pathname).to_bytes(4, 'little') + context + pathname
