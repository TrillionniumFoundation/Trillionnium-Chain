/* Preserve all qualified file-image RIP-relative offsets across the two
 * distinct permission regions. The usual native linker script owns the rest. */
SECTIONS
{
  .wjf_rx ALIGN(0x1000) : { KEEP(*(.wjf_rx)) }
  .wjf_rw ALIGN(0x1000) : { KEEP(*(.wjf_rw)) }
  ASSERT(SIZEOF(.wjf_rx) == 8192, "qualified journal RX extent changed")
  ASSERT(SIZEOF(.wjf_rw) == 4096, "qualified journal RW extent changed")
  ASSERT(ADDR(.wjf_rw) == ADDR(.wjf_rx) + 8192,
         "qualified journal relative RW location changed")
}
INSERT AFTER .data;
