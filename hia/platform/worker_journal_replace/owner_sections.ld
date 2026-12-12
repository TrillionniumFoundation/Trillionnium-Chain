/* Exact relative placements of both qualified native owner images. */
SECTIONS
{
  .wjl_rx ALIGN(0x1000) : { KEEP(*(.wjl_rx)) }
  .wjf_rx ALIGN(0x1000) : { KEEP(*(.wjf_rx)) }
  .wjf_rw ALIGN(0x1000) : { KEEP(*(.wjf_rw)) }
  ASSERT(SIZEOF(.wjl_rx) == 8192, "qualified snapshot lock head changed")
  ASSERT(SIZEOF(.wjf_rx) == 8192, "qualified writer file RX changed")
  ASSERT(SIZEOF(.wjf_rw) == 4096, "qualified writer file RW changed")
  ASSERT(ADDR(.wjf_rx) == ADDR(.wjl_rx) + 8192, "snapshot lock/file relative RX changed")
  ASSERT(ADDR(.wjf_rw) == ADDR(.wjl_rx) + 16384, "snapshot lock/file state changed")
  .wjr_read_rx ALIGN(0x1000) : { KEEP(*(.wjr_read_rx)) }
  .wjr_read_rw ALIGN(0x1000) : { KEEP(*(.wjr_read_rw)) }
  ASSERT(SIZEOF(.wjr_read_rx) == 49152, "qualified reader RX changed")
  ASSERT(SIZEOF(.wjr_read_rw) == 4096, "qualified reader RW changed")
  ASSERT(ADDR(.wjr_read_rw) == ADDR(.wjr_read_rx) + 49152, "qualified reader relative state changed")
}
INSERT AFTER .data;
