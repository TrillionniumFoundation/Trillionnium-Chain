/* Preserve the immutable file image's bound code/state relative offsets. */
SECTIONS {
 .wpm_file_rx ALIGN(0x1000) : { KEEP(*(.wpm_file_rx)) }
 .wpm_file_rw ALIGN(0x1000) : { KEEP(*(.wpm_file_rw)) }
 ASSERT(SIZEOF(.wpm_file_rx) == 8192, "file RX extent changed")
 ASSERT(SIZEOF(.wpm_file_rw) == 4096, "file RW extent changed")
 ASSERT(ADDR(.wpm_file_rw) == ADDR(.wpm_file_rx) + 8192, "file state location changed")
}
INSERT AFTER .data;
