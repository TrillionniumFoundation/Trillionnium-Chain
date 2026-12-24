def ms24_cached_sample(w: mutbuf, rho: u64, row: u64, column: u64) -> u64:
    if row >= 6:
        return 1
    if column >= 5:
        return 1
    index = row * 5 + column
    present = kf_load64(w, usize(162048))
    bit = 1 << index
    if (present & bit) != 0:
        return 0
    code = mk_sample_a(w, rho, row, column)
    if code != 0:
        return code
    copied = mk_copy_work(w, 3072, 131328 + index * 1024, 1024)
    if copied != 0:
        return copied
    kf_store64(w, usize(162048), present | bit)
    return 0
