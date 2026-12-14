SECTIONS
{
  .wja2_read_rx ALIGN(4096) : { KEEP(*(.wja2_read_rx)) }
  .wja2_read_rw ALIGN(4096) : { KEEP(*(.wja2_read_rw)) }
}
INSERT AFTER .text;
ASSERT(SIZEOF(.wja2_read_rx) == 49152, "append v2 reader RX extent changed")
ASSERT(SIZEOF(.wja2_read_rw) == 4096, "append v2 File cache extent changed")
ASSERT(ADDR(.wja2_read_rw) == ADDR(.wja2_read_rx) + 49152, "append v2 File cache moved")
