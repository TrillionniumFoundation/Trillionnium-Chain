/* Exact relative placements of both qualified native owner images. */
SECTIONS
{
  .wjr2_rodata : { KEEP(*(.wjr2_rodata)) }
}
INSERT AFTER .rodata;
SECTIONS
{
  .wjr2_data : { KEEP(*(.wjr2_data)) }
  .wjr2_lock_rx ALIGN(0x1000) : { KEEP(*(.wjr2_lock_rx)) }
  .wjr2_file_rx ALIGN(0x1000) : { KEEP(*(.wjr2_file_rx)) }
  .wjr2_file_rw ALIGN(0x1000) : { KEEP(*(.wjr2_file_rw)) }
  ASSERT(SIZEOF(.wjr2_lock_rx) == 8192, "qualified snapshot lock head changed")
  ASSERT(SIZEOF(.wjr2_file_rx) == 8192, "qualified writer file RX changed")
  ASSERT(SIZEOF(.wjr2_file_rw) == 4096, "qualified writer file RW changed")
  ASSERT(ADDR(.wjr2_file_rx) == ADDR(.wjr2_lock_rx) + 8192, "snapshot lock/file relative RX changed")
  ASSERT(ADDR(.wjr2_file_rw) == ADDR(.wjr2_lock_rx) + 16384, "snapshot lock/file state changed")
  .wjr2_read_rx ALIGN(0x1000) : { KEEP(*(.wjr2_read_rx)) }
  .wjr2_read_rw ALIGN(0x1000) : { KEEP(*(.wjr2_read_rw)) }
  ASSERT(SIZEOF(.wjr2_read_rx) == 49152, "qualified reader RX changed")
  ASSERT(SIZEOF(.wjr2_read_rw) == 4096, "qualified reader RW changed")
  ASSERT(ADDR(.wjr2_read_rw) == ADDR(.wjr2_read_rx) + 49152, "qualified reader relative state changed")
}
INSERT AFTER .data;
