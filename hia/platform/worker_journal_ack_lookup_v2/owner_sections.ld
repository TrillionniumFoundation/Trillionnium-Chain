SECTIONS
{
  .wjlk2_read_rx ALIGN(4096) : { KEEP(*(.wjlk2_read_rx)) }
  .wjlk2_read_rw ALIGN(4096) : { KEEP(*(.wjlk2_read_rw)) }
}
INSERT AFTER .text;
ASSERT(SIZEOF(.wjlk2_read_rx) == 49152, "lookup reader RX extent changed")
ASSERT(SIZEOF(.wjlk2_read_rw) == 4096, "lookup File cache extent changed")
ASSERT(ADDR(.wjlk2_read_rw) == ADDR(.wjlk2_read_rx) + 49152, "lookup File cache moved")
