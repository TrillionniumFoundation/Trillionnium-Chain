/* Retain the unchanged snapshot-v3 reader and its single writable cache. */
SECTIONS
{
  .wis3_read_rx ALIGN(0x1000) : { KEEP(*(.wis3_read_rx)) }
  .wis3_read_rw ALIGN(0x1000) : { KEEP(*(.wis3_read_rw)) }
  ASSERT(SIZEOF(.wis3_read_rx) == 49152, "ingress-v3 reader RX extent changed")
  ASSERT(SIZEOF(.wis3_read_rw) == 4096, "ingress-v3 reader RW extent changed")
  ASSERT(ADDR(.wis3_read_rw) == ADDR(.wis3_read_rx) + 49152,
         "ingress-v3 reader relative RW location changed")
}
INSERT AFTER .data;
