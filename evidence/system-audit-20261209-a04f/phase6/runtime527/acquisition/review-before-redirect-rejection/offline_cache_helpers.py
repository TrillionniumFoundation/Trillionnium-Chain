"""Reviewed helper source embedded into the new native offline runner."""

def checked_regular_sha256(path, expected_bytes):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != expected_bytes:
            raise RuntimeError('cache member type, link count or size differs')
        hashed = hashlib.sha256()
        actual = 0
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            while actual < expected_bytes:
                block = stream.read(min(1024 * 1024, expected_bytes - actual))
                if not block:
                    break
                actual += len(block)
                hashed.update(block)
            if stream.read(1):
                raise RuntimeError('cache member grew during read')
        after = os.fstat(descriptor)
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        if actual != expected_bytes or any(getattr(before, key) != getattr(after, key) for key in fields):
            raise RuntimeError('cache member descriptor changed during read')
        return hashed.hexdigest()
    finally:
        os.close(descriptor)


def install_cache_from_archive(capsule):
    global CACHE_EXPECTED
    bootstrap = dict(name='pip', version='26.3', filename='pip-26.3-py3-none-any.whl', bytes=1950951,
        sha256='f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13')
    records = capsule['expected_wheels'] + [bootstrap]
    expected = {entry['filename']: entry for entry in records}
    if len(records) != 47 or len(expected) != 47 or sum(x['bytes'] for x in records) != 254272932:
        raise RuntimeError('offline cache must contain the exact 46 wheels plus fixed pip')
    expected_zip_bytes = 254272932 + sum(76 + 2 * len(name.encode('ascii')) for name in expected) + 22
    if CACHE_BYTES != expected_zip_bytes:
        raise RuntimeError('cache ZIP byte count differs from deterministic stored archive shape')
    for parent in (CACHE_ARCHIVE.parent, CACHE_ARCHIVE.parent.parent):
        if parent.is_symlink() or not parent.is_dir():
            raise RuntimeError('cache archive parent changed type')
    observed_sha = checked_regular_sha256(CACHE_ARCHIVE, CACHE_BYTES)
    if observed_sha != CACHE_SHA256:
        raise RuntimeError('received cache archive differs from acquired archive SHA256')
    wheelhouse = ROOT / 'wheelhouse'
    wheelhouse.mkdir(mode=0o700)
    CACHE_EXPECTED = expected
    observations = []
    with zipfile.ZipFile(CACHE_ARCHIVE, 'r', allowZip64=False) as archive:
        members = archive.infolist()
        if archive.comment or len(members) != 47 or {x.filename for x in members} != set(expected):
            raise RuntimeError('archive member roster differs from the exact cache')
        for member in members:
            item = expected[member.filename]
            mode = member.external_attr >> 16
            if (member.is_dir() or member.compress_type != zipfile.ZIP_STORED or member.extra or
                member.comment or member.flag_bits or member.create_system != 3 or
                not stat.S_ISREG(mode) or (mode & 0o7777) != 0o600 or
                member.file_size != item['bytes'] or member.compress_size != item['bytes']):
                raise RuntimeError('cache ZIP member is not the expected plain stored wheel')
            target = wheelhouse / member.filename
            actual = 0
            hashed = hashlib.sha256()
            with archive.open(member, 'r') as source, target.open('xb') as destination:
                while actual < item['bytes']:
                    block = source.read(min(1024 * 1024, item['bytes'] - actual))
                    if not block:
                        break
                    actual += len(block)
                    hashed.update(block)
                    destination.write(block)
                if source.read(1):
                    raise RuntimeError('cache ZIP member has excess bytes')
                destination.flush()
                os.fsync(destination.fileno())
            if actual != item['bytes'] or hashed.hexdigest() != item['sha256']:
                raise RuntimeError('independent complete cached wheel verification failed: ' + item['name'])
            observations.append(dict(name=item['name'], filename=member.filename, bytes=actual,
                sha256=hashed.hexdigest(), independently_verified=True))
    receipt = dict(schema='trnm-runtime527-offline-cache-validation-v1', archive_path=str(CACHE_ARCHIVE),
        archive_bytes=CACHE_BYTES, archive_sha256=observed_sha, member_count=47,
        model_wheel_count=46, payload_bytes=254272932, source='received-local-cache-only',
        all_payloads_independently_rehashed=True, files=observations)
    store('cache-extraction-validation.json', receipt)
    return bootstrap


def final_cache_integrity():
    observations = []
    wheelhouse = ROOT / 'wheelhouse'
    for name, entry in CACHE_EXPECTED.items():
        record = dict(filename=name, expected_bytes=entry['bytes'], expected_sha256=entry['sha256'])
        try:
            if wheelhouse.is_symlink() or not wheelhouse.is_dir():
                raise RuntimeError('wheelhouse changed type')
            record['actual_sha256'] = checked_regular_sha256(wheelhouse / name, entry['bytes'])
            record['matched'] = record['actual_sha256'] == entry['sha256']
        except Exception as error:
            record.update(matched=False, error_type=type(error).__name__, error=str(error))
        observations.append(record)
    return dict(expected_count=47, checked_count=len(observations),
        all_matched=len(observations) == 47 and all(x['matched'] for x in observations), files=observations,
        scope='complete cached payload bytes reread at completion; not continuous host attestation')
