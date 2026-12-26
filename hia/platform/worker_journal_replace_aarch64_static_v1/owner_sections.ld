/* Complete private static CAS placement with the caller's normal CRT entry. */
EXTERN(trnm_worker_journal_replace_v1)
SECTIONS
{
  .wrcas_cas_text ALIGN(0x1000) : { KEEP(*(.wrcas_cas_text)) }
  .wrcas_writer_text ALIGN(8) : { KEEP(*(.wrcas_writer_text)) }
  .wrcas_encode_text ALIGN(16) : { KEEP(*(.wrcas_encode_text)) }
  .wrcas_digest_text ALIGN(8) : { KEEP(*(.wrcas_digest_text)) }
  .wrcas_writer_rodata ALIGN(0x1000) : { KEEP(*(.wrcas_writer_rodata)) }
  .wrcas_writer_data ALIGN(0x1000) : { KEEP(*(.wrcas_writer_data)) }
  .wrcas_cas_wjl_rx ALIGN(0x1000) : { KEEP(*(.wrcas_cas_wjl_rx)) }
  .wrcas_writer_wjf_rx ALIGN(0x1000) : { KEEP(*(.wrcas_writer_wjf_rx)) }
  .wrcas_writer_wjf_rw ALIGN(0x1000) : { KEEP(*(.wrcas_writer_wjf_rw)) }
  .wrcas_writer_wjs_rx ALIGN(0x1000) : { KEEP(*(.wrcas_writer_wjs_rx)) }
  .wrcas_writer_wjs_rw ALIGN(0x1000) : { KEEP(*(.wrcas_writer_wjs_rw)) }
  .wrcas_cas_wjr_read_rx ALIGN(0x1000) : { KEEP(*(.wrcas_cas_wjr_read_rx)) }
  .wrcas_cas_wjr_read_rw ALIGN(0x1000) : { KEEP(*(.wrcas_cas_wjr_read_rw)) }
}
INSERT AFTER .data;

/* Original image geometry retained after private section/symbol renaming. */

ASSERT(DEFINED(trnm_cas_owned_wjr_normal_start), "replace ordinary entry missing")
ASSERT(DEFINED(trnm_worker_journal_replace_v1), "replace public entry missing")
ASSERT(DEFINED(trnm_cas_owned_trnm_worker_journal_atomic_write_v1), "unchanged Writer public entry missing")
ASSERT(DEFINED(trnm_cas_owned_wjw_file_image), "unchanged Writer File base missing")
ASSERT(DEFINED(trnm_cas_owned_wjw_file_state), "unchanged Writer File RW base missing")

ASSERT(SIZEOF(.wrcas_cas_wjl_rx) == 8192, "Lock head size differs")
ASSERT(ADDR(.wrcas_cas_wjl_rx) % 4096 == 0, "Lock head alignment differs")
ASSERT(trnm_cas_owned_wjr_lock_image == ADDR(.wrcas_cas_wjl_rx), "Lock head is not section base")

ASSERT(SIZEOF(.wrcas_writer_wjf_rx) == 8192, "Writer File RX size differs")
ASSERT(SIZEOF(.wrcas_writer_wjf_rw) == 4096, "Writer File RW size differs")
ASSERT(ADDR(.wrcas_writer_wjf_rx) % 4096 == 0, "Writer File RX alignment differs")
ASSERT(ADDR(.wrcas_writer_wjf_rw) % 4096 == 0, "Writer File RW alignment differs")
ASSERT(trnm_cas_owned_wjw_file_image == ADDR(.wrcas_writer_wjf_rx), "Writer File RX base differs")
ASSERT(trnm_cas_owned_wjw_file_state == ADDR(.wrcas_writer_wjf_rw), "Writer File RW base differs")
ASSERT(trnm_cas_owned_wjw_file_image == trnm_cas_owned_wjr_lock_image + 8192, "Lock must share exact adjacent Writer File tail")
ASSERT(trnm_cas_owned_wjw_file_state == trnm_cas_owned_wjw_file_image + 8192, "File RW must be File RX + 8192")

ASSERT(SIZEOF(.wrcas_writer_wjs_rx) == 8192, "Writer stdio RX size differs")
ASSERT(SIZEOF(.wrcas_writer_wjs_rw) == 4096, "Writer stdio RW size differs")
ASSERT(ADDR(.wrcas_writer_wjs_rx) % 4096 == 0, "Writer stdio RX alignment differs")
ASSERT(ADDR(.wrcas_writer_wjs_rw) % 4096 == 0, "Writer stdio RW alignment differs")
ASSERT(ADDR(.wrcas_writer_wjs_rx) == trnm_cas_owned_wjw_file_image + 12288, "stdio RX must be File RX + 12288")
ASSERT(ADDR(.wrcas_writer_wjs_rw) == ADDR(.wrcas_writer_wjs_rx) + 8192, "stdio RW must be stdio RX + 8192")

ASSERT(SIZEOF(.wrcas_cas_wjr_read_rx) == 57344, "Reader RX size differs")
ASSERT(SIZEOF(.wrcas_cas_wjr_read_rw) == 4096, "Reader RW size differs")
ASSERT(ADDR(.wrcas_cas_wjr_read_rx) % 4096 == 0, "Reader RX alignment differs")
ASSERT(ADDR(.wrcas_cas_wjr_read_rw) % 4096 == 0, "Reader RW alignment differs")
ASSERT(trnm_cas_owned_wjr_reader_image == ADDR(.wrcas_cas_wjr_read_rx), "Reader RX base differs")
ASSERT(trnm_cas_owned_wjr_reader_state == ADDR(.wrcas_cas_wjr_read_rw), "Reader RW base differs")
ASSERT(trnm_cas_owned_wjr_reader_state == trnm_cas_owned_wjr_reader_image + 57344, "Reader must retain exact 61440-byte image geometry")
