/* Candidate assertion/entry fragment for the final link, NOT a complete script.
 * Merge into a complete script that places the named output sections in this
 * order and supplies separate non-WX PT_LOAD permissions. Do not rely on
 * orphan section placement. The frozen Writer object is not rewritten.
 */
ENTRY(wjr_normal_start)

ASSERT(DEFINED(wjr_normal_start), "replace ordinary entry missing")
ASSERT(DEFINED(trnm_worker_journal_replace_v1), "replace public entry missing")
ASSERT(DEFINED(trnm_worker_journal_atomic_write_v1), "unchanged Writer public entry missing")
ASSERT(DEFINED(wjw_file_image), "unchanged Writer File base missing")
ASSERT(DEFINED(wjw_file_state), "unchanged Writer File RW base missing")

ASSERT(SIZEOF(.wjl_rx) == 8192, "Lock head size differs")
ASSERT(ADDR(.wjl_rx) % 4096 == 0, "Lock head alignment differs")
ASSERT(wjr_lock_image == ADDR(.wjl_rx), "Lock head is not section base")

ASSERT(SIZEOF(.wjf_rx) == 8192, "Writer File RX size differs")
ASSERT(SIZEOF(.wjf_rw) == 4096, "Writer File RW size differs")
ASSERT(ADDR(.wjf_rx) % 4096 == 0, "Writer File RX alignment differs")
ASSERT(ADDR(.wjf_rw) % 4096 == 0, "Writer File RW alignment differs")
ASSERT(wjw_file_image == ADDR(.wjf_rx), "Writer File RX base differs")
ASSERT(wjw_file_state == ADDR(.wjf_rw), "Writer File RW base differs")
ASSERT(wjw_file_image == wjr_lock_image + 8192, "Lock must share exact adjacent Writer File tail")
ASSERT(wjw_file_state == wjw_file_image + 8192, "File RW must be File RX + 8192")

ASSERT(SIZEOF(.wjs_rx) == 8192, "Writer stdio RX size differs")
ASSERT(SIZEOF(.wjs_rw) == 4096, "Writer stdio RW size differs")
ASSERT(ADDR(.wjs_rx) % 4096 == 0, "Writer stdio RX alignment differs")
ASSERT(ADDR(.wjs_rw) % 4096 == 0, "Writer stdio RW alignment differs")
ASSERT(ADDR(.wjs_rx) == wjw_file_image + 12288, "stdio RX must be File RX + 12288")
ASSERT(ADDR(.wjs_rw) == ADDR(.wjs_rx) + 8192, "stdio RW must be stdio RX + 8192")

ASSERT(SIZEOF(.wjr_read_rx) == 57344, "Reader RX size differs")
ASSERT(SIZEOF(.wjr_read_rw) == 4096, "Reader RW size differs")
ASSERT(ADDR(.wjr_read_rx) % 4096 == 0, "Reader RX alignment differs")
ASSERT(ADDR(.wjr_read_rw) % 4096 == 0, "Reader RW alignment differs")
ASSERT(wjr_reader_image == ADDR(.wjr_read_rx), "Reader RX base differs")
ASSERT(wjr_reader_state == ADDR(.wjr_read_rw), "Reader RW base differs")
ASSERT(wjr_reader_state == wjr_reader_image + 57344, "Reader must retain exact 61440-byte image geometry")
