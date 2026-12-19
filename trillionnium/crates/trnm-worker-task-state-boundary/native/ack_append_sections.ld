/* Preserve qualified reader/file RIP-relative code and shared state. */
SECTIONS
{
  .wja_read_rx ALIGN(0x1000) : { KEEP(*(.wja_read_rx)) }
  .wja_read_rw ALIGN(0x1000) : { KEEP(*(.wja_read_rw)) }
  ASSERT(SIZEOF(.wja_read_rx) == 49152, "qualified reader RX extent changed")
  ASSERT(SIZEOF(.wja_read_rw) == 4096, "qualified reader RW extent changed")
  ASSERT(ADDR(.wja_read_rw) == ADDR(.wja_read_rx) + 49152,
         "qualified reader relative RW location changed")
}
INSERT AFTER .data;
