/* Preserve original reader/File AArch64 PC-relative code and shared state. */
SECTIONS
{
  .wis3_read_rx ALIGN(0x1000) : { KEEP(*(.wis3_read_rx)) }
  .wis3_read_rw ALIGN(0x1000) : { KEEP(*(.wis3_read_rw)) }
  ASSERT(SIZEOF(.wis3_read_rx) == 57344, "qualified reader RX extent changed")
  ASSERT(SIZEOF(.wis3_read_rw) == 4096, "qualified reader RW extent changed")
  ASSERT(ADDR(.wis3_read_rw) == ADDR(.wis3_read_rx) + 57344,
         "qualified reader relative RW location changed")
}
INSERT AFTER .data;
