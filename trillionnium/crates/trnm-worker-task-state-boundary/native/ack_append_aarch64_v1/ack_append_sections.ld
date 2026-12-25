/* Preserve qualified reader/file RIP-relative code and shared state. */
SECTIONS
{
  .wja_append_rx ALIGN(0x1000) :
  {
    KEEP(*:append-shared.o(.text))
    KEEP(*append-shared.o(.text))
  }
  .wja_read_rx ALIGN(0x1000) : { KEEP(*(.wja_read_rx)) }
  .wja_read_rw ALIGN(0x1000) : { KEEP(*(.wja_read_rw)) }
  ASSERT(SIZEOF(.wja_append_rx) == 2936, "qualified append RX extent changed")
  ASSERT(ADDR(.wja_read_rw) >= ADDR(.wja_append_rx) + 0xa88 &&
         ADDR(.wja_read_rw) - (ADDR(.wja_append_rx) + 0xa88) < 0x100000,
         "qualified append ADR state displacement exceeds its exact range")
  ASSERT(SIZEOF(.wja_read_rx) == 57344, "qualified reader RX extent changed")
  ASSERT(SIZEOF(.wja_read_rw) == 4096, "qualified reader RW extent changed")
  ASSERT(ADDR(.wja_read_rw) == ADDR(.wja_read_rx) + 57344,
         "qualified reader relative RW location changed")
}
INSERT AFTER .data;
