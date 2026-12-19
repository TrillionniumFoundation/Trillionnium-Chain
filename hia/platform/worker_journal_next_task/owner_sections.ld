/* Preserve the unchanged full lock image and the writer's shared file image. */
SECTIONS
{
  .wjl_rx ALIGN(0x1000) : { KEEP(*(.wjl_rx)) }
  .wjf_rx ALIGN(0x1000) : { KEEP(*(.wjf_rx)) }
  .wjf_rw ALIGN(0x1000) : { KEEP(*(.wjf_rw)) }
  ASSERT(SIZEOF(.wjl_rx) == 8192, "qualified lock head extent changed")
  ASSERT(SIZEOF(.wjf_rx) == 8192, "qualified file RX extent changed")
  ASSERT(SIZEOF(.wjf_rw) == 4096, "qualified file RW extent changed")
  ASSERT(ADDR(.wjf_rx) == ADDR(.wjl_rx) + 8192,
         "lock and writer must use one common file image")
  ASSERT(ADDR(.wjf_rw) == ADDR(.wjl_rx) + 16384,
         "lock and writer must share the original statx cache byte")
}
INSERT AFTER .data;
