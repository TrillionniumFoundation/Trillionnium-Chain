"""Exact AArch64 callable journal-lock image; semantic qualification is separate."""
import hashlib,struct
from hia.platform.worker_journal_file_aarch64_v1 import contract as file_contract
IMAGE_BYTES=20480
RX_BYTES=16384
REQUEST=b"WJLARM01"
IMAGE_SHA256='a6067e5a2165f8cc3ec4540861a7338b1ff631fef9ec7ab097e3b4faa6fa9d28'
ENTRIES={'try_lock_path': 232, 'lock_snapshot': 1000, 'snapshot': 2280, 'release': 2664}
MAGIC=0x314b434f4c4a5754
STATX_STATE_OFFSET=16384
SNAPSHOT_BYTES=96
FILE_IMAGE_AT=8192
FILE_IMAGE_SHA256='e025f5aeb68050bddb83111dac27100ea6ddb4f4f33de38c6b07f935e0095ca3'

def inspect_image(raw):
 if len(raw)!=IMAGE_BYTES or hashlib.sha256(raw).hexdigest()!=IMAGE_SHA256:
  raise ValueError("Complete AArch64 callable journal-lock image differs")
 expected=(b"\x7fELF\x02\x01\x01"+bytes(9),3,183,1,0,64,0,0,64,56,3,0,0,0)
 if struct.unpack_from("<16sHHIQQQIHHHHHH",raw)!=expected:
  raise ValueError("Callable journal-lock ELF header differs")
 segments=[struct.unpack_from("<IIQQQQQQ",raw,64+56*i) for i in range(3)]
 if segments!=[(1,5,0,0,0,16384,16384,4096),(1,6,16384,16384,16384,4096,4096,4096),(0x6474E551,6,0,0,0,0,0,16)] or any(raw[16384:]):
  raise ValueError("Separate RX/RW pages or initial shared cache differs")
 embedded=file_contract.inspect_image(raw[FILE_IMAGE_AT:])
 if hashlib.sha256(raw[FILE_IMAGE_AT:]).hexdigest()!=FILE_IMAGE_SHA256:
  raise ValueError("Qualified embedded file image changed")
 if FILE_IMAGE_AT+embedded["shared_statx_state_offset"]!=STATX_STATE_OFFSET:
  raise ValueError("Following directory metadata must share the file statx state")
 return {"format":"ELF64LE","machine":"aarch64","elf_type":"ET_DYN","entry":0,"rx_bytes":16384,"rw_bytes":4096,"stack":"RW","rwx":False,"shared_statx_state_offset":16384,"file_image_offset":8192,"file_image_sha256":FILE_IMAGE_SHA256,"directory_metadata_follows_symlinks":True,"standalone_executable":False,"instruction_semantics_verified_by_this_check":False}
validate_image=inspect_image
