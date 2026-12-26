/* Preserve original reader/File AArch64 PC-relative code and shared state. */
SECTIONS
{
  .wjt_read_rx ALIGN(0x1000) : { KEEP(*(.wjt_read_rx)) }
  .wjt_read_rw ALIGN(0x1000) : { KEEP(*(.wjt_read_rw)) }
  ASSERT(SIZEOF(.wjt_read_rx) == 57344, "qualified reader RX extent changed")
  ASSERT(SIZEOF(.wjt_read_rw) == 4096, "qualified reader RW extent changed")
  ASSERT(ADDR(.wjt_read_rw) == ADDR(.wjt_read_rx) + 57344,
         "qualified reader relative RW location changed")
}
INSERT AFTER .data;
