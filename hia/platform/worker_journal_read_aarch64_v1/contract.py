"""Exact ARM callable reader image; complete semantic qualification is separate."""
import hashlib,struct
from hia.platform.worker_journal_file_aarch64_v1 import contract as file_contract
IMAGE_BYTES=61440
RX_BYTES=57344
REQUEST=b"WJRARM01"
MAGIC=0x31444145524a5754
SNAPSHOT_BYTES=128
DATA_AT=4096
RESULT_BYTES=67117056
EMPTY_RESULT_BYTES=8192
MAX_BYTES=64*1024*1024
MAX_RECORDS=100000
READ_CHUNK_BYTES=65536
VALIDATOR_IMAGE_AT=8192
VALIDATOR_TEXT_BYTES=33712
VALIDATOR_ENTRY=32396
VALIDATOR_TEXT_SHA256="d48c7d6df4ac714f580aa4966bfbef187244731a08ac2adaa5b02c7ddc450c19"
VALIDATOR_SOURCE_SHA256="a362756aa832dfee6ec8d09f3fbf4d432c72caba720b13087348f075fd47a72f"
VALIDATOR_CORE_SHA256="753388e1cde7e369cd39b78eaa6e20f92d2a57fab76b916b1b1f9129acd1bcd4"
VALIDATOR_OBJECT_SHA256="fd9073b66460f5a1a3a688993c156c0dcfabeaa9bb7efc33a398f18fcb6b5068"
FILE_IMAGE_AT=49152
FILE_IMAGE_SHA256="e025f5aeb68050bddb83111dac27100ea6ddb4f4f33de38c6b07f935e0095ca3"
IMAGE_SHA256="3e295e2881988f1ca8dab60afca139adb7a9406cb5dab523c30b3ca2f0e36e83"
ASSEMBLY_SHA256="dc927cfdd8e68b4d37a8480b4421e878cbb9236c34a1f89a03cd3457d9cab961"
FILLED_BODY_BYTES=48920
FILLED_BODY_SHA256="108485f4b0d8328f73f0bd63c0d01d498917f79728ff330675ec57d58f42800a"
ABORT_ENTRY=3692
ENTRIES={"read_raw":232,"read_locked":1256,"read_fd":2536,"snapshot":2792,
         "view":3048,"copy_chunk":3304,"release":3560}
FILE_ENTRIES={name:FILE_IMAGE_AT+value for name,value in file_contract.ENTRIES.items()}
FILE_COMPOSITION_ENTRIES={name:FILE_IMAGE_AT+value for name,value in file_contract.COMPOSITION_ENTRIES.items()}
FILE_METADATA_ENTRY=FILE_COMPOSITION_ENTRIES["metadata"]
STATX_STATE_OFFSET=RX_BYTES

def digest(raw):
 return hashlib.sha256(raw).hexdigest()

def inspect_image(raw):
 if (len(raw),digest(raw))!=(IMAGE_BYTES,IMAGE_SHA256):
  raise ValueError("Complete independently authored ARM journal reader differs")
 expected=(b"\x7fELF\x02\x01\x01"+bytes(9),3,183,1,0,64,0,0,64,56,3,0,0,0)
 if struct.unpack_from("<16sHHIQQQIHHHHHH",raw)!=expected:
  raise ValueError("Callable AArch64 reader ELF header differs")
 segments=[struct.unpack_from("<IIQQQQQQ",raw,64+56*i) for i in range(3)]
 if segments!=[(1,5,0,0,0,RX_BYTES,RX_BYTES,4096),
               (1,6,RX_BYTES,RX_BYTES,RX_BYTES,4096,4096,4096),
               (0x6474E551,6,0,0,0,0,0,16)] or any(raw[RX_BYTES:]):
  raise ValueError("Reader RX/RW pages, non-executable stack or shared cache differs")
 code=raw[VALIDATOR_IMAGE_AT:VALIDATOR_IMAGE_AT+VALIDATOR_TEXT_BYTES]
 if digest(code)!=VALIDATOR_TEXT_SHA256 or any(raw[VALIDATOR_IMAGE_AT+VALIDATOR_TEXT_BYTES:FILE_IMAGE_AT]):
  raise ValueError("Complete linked original HIA validator or reserved bytes differ")
 dependency=raw[FILE_IMAGE_AT:]
 if digest(dependency)!=FILE_IMAGE_SHA256:
  raise ValueError("Embedded published File image differs")
 file_contract.inspect_image(dependency)
 return {"format":"ELF64LE","machine":"aarch64","type":"ET_DYN","entry":0,
         "rx_bytes":RX_BYTES,"rw_bytes":4096,"stack_flags":"RW","rwx":False,
         "statx_state_offset":RX_BYTES,"file_image_offset":FILE_IMAGE_AT,
         "validator_text_offset":VALIDATOR_IMAGE_AT,"validator_text_bytes":VALIDATOR_TEXT_BYTES,
         "standalone_executable":False,"instruction_semantics_verified_by_this_check":False}

validate_image=inspect_image
