"""Exact AArch64 callable image geometry; semantic qualification is separate."""
import hashlib,struct
IMAGE_BYTES=12288
RX_BYTES=8192
REQUEST=b"WJFARM01"
IMAGE_SHA256='e025f5aeb68050bddb83111dac27100ea6ddb4f4f33de38c6b07f935e0095ca3'
ENTRIES={'open': 232, 'try_lock': 888, 'lock_for_io': 1112, 'check_named': 1500, 'check_named_at': 2008, 'snapshot': 1776, 'release': 1844}
COMPOSITION_ENTRIES={'metadata': 2300, 'checked_close': 2768, 'fatal': 2808}
STATX_STATE_OFFSET=8192
SNAPSHOT_BYTES=128
MAGIC=0x31454c49464a5754

def inspect_image(raw):
 if len(raw)!=IMAGE_BYTES or hashlib.sha256(raw).hexdigest()!=IMAGE_SHA256:
  raise ValueError("Complete AArch64 callable file image differs")
 expected=(b"\x7fELF\x02\x01\x01"+bytes(9),3,183,1,0,64,0,0,64,56,3,0,0,0)
 if struct.unpack_from("<16sHHIQQQIHHHHHH",raw)!=expected:
  raise ValueError("Callable file ELF header differs")
 segments=[struct.unpack_from("<IIQQQQQQ",raw,64+56*i) for i in range(3)]
 if segments!=[(1,5,0,0,0,8192,8192,4096),(1,6,8192,8192,8192,4096,4096,4096),(0x6474E551,6,0,0,0,0,0,16)] or any(raw[8192:]):
  raise ValueError("Separate RX/RW pages or initial shared cache differs")
 return {"format":"ELF64LE","machine":"aarch64","elf_type":"ET_DYN","entry":0,"rx_bytes":8192,"rw_bytes":4096,"stack":"RW","rwx":False,"shared_statx_state_offset":8192,"standalone_executable":False,"instruction_semantics_verified_by_this_check":False}
