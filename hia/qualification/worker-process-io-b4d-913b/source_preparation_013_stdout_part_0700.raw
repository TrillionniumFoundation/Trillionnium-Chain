/* Keep the exact embedded lock/file instruction and cache addresses together. */
SECTIONS {
 .wtl_lock_rx ALIGN(0x1000) : { KEEP(*(.wtl_lock_rx)) }
 .wtl_lock_rw ALIGN(0x1000) : { KEEP(*(.wtl_lock_rw)) }
 ASSERT(SIZEOF(.wtl_lock_rx) == 16384, "lock RX extent changed")
 ASSERT(SIZEOF(.wtl_lock_rw) == 4096, "lock RW extent changed")
 ASSERT(ADDR(.wtl_lock_rw) == ADDR(.wtl_lock_rx) + 16384, "lock state location changed")
}
INSERT AFTER .data;
