"""Exact reviewed shared Once image and source-owned private ABI."""
import hashlib
import struct
from hia.platform.worker_subreaper_shared.authoring.generate_emitter import (
    ENTRY, IMAGE_BYTES, STATE, FROZEN_BYTES, FROZEN_SHA256, FROZEN_SHA256_BY_PROFILE, REQUEST, PUBLISH,
)
from hia.platform.worker_subreaper_install.libc_profile import current_profile

COMPILER_SHA256="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
ASSEMBLY_SHA256="c90e24a78e70510afa6f9c83359a6302b58515feb8e2a952265c780704b83988"
BODY_SHA256="b736e75c15590a92d44e4fda7fb8e17e14fa61284cfd696a15a6013151482183"
BODY_BYTES=1837
IMAGE_SHA256="7ef4070718aa007b761d2fab5297c69fa7ff63b84513f5fe43a670f32b890b73"
IMAGE_SHA256_BY_PROFILE={
    "cleanup-errno":IMAGE_SHA256,
    "construction-errno":"66468218d82f858a54bf44657a3c1a0b51cf64cd1ec348ddd9d5a734913344c3",
}
ENTRIES={"install":ENTRY+0x200,"snapshot":ENTRY+0x600,"release":ENTRY+0x700}
MEMORY=1114112
EMITTER_OBJECT_SHA256='c1b74932e6b34bb0ecbf961e45d5ec84122a8d9396757bf50ae222a510fbd530'
EMITTER_SHARED_SHA256='4bb50e3f60cc64c785a291ee2b0e83937ff47c5c9f2ded26351d1997a402e741'
EMITTER_WIRE_SHA256='f1dfa78af342f78894aa2a41fa3c40a1ea19e25f256dd10a4a9d460b2b893354'
EMITTER_DOCUMENT_SHA256='2f2dc9253575fc39f4793bee0498ef5e14535be65cf767f95fb023b962b24e11'
EMITTER_CORE_SHA256='ca175b59e88ee2ce8e5aa52246ff039778876a9af02fb4051dd3b8d617b625ee'
OWN_FILES=('README.md','adapter_linux_x64.S','authoring/generate_emitter.py','build.py','contract.py',
           'controls.py','emitter.hepta','normal.py','original.py','qualify.py','rust_reference.rs',
           'verification.py','worker_subreaper_shared.h')
BUILD_INPUTS=tuple('platform/worker_subreaper_shared/'+name for name in OWN_FILES)+(
    'components.json','platform/bench/main_build.py','platform/build.py',
    'platform/worker_proc_identity/abi.json','platform/worker_proc_identity/adapter_linux_x64.S',
    'platform/worker_proc_identity/authoring/generate_emitter.py','platform/worker_proc_identity/build.py',
    'platform/worker_proc_identity/emitter.hepta','platform/worker_subreaper_install/README.md',
    'platform/worker_subreaper_install/abi.json','platform/worker_subreaper_install/adapter_linux_x64.S',
    'platform/worker_subreaper_install/authoring/generate_emitter.py','platform/worker_subreaper_install/build.py',
    'platform/worker_subreaper_install/libc_profile.py',
    'platform/worker_subreaper_install/emitter.hepta','qualification/compiler-binding.json',
    'src/codec/json_primitives.hepta','src/worker_agent/audit_metadata_normalize.hepta',
    'src/worker_agent/proc_identity.hepta','tests/native_support.py','toolchain.lock.json','tools/toolchain.py')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def image_sha256(profile=None):
    selected=current_profile()['profile'] if profile is None else profile
    if selected not in IMAGE_SHA256_BY_PROFILE:raise ValueError('Unknown shared-install libc profile')
    return IMAGE_SHA256_BY_PROFILE[selected]


def frozen_sha256(profile=None):
    selected=current_profile()['profile'] if profile is None else profile
    if selected not in FROZEN_SHA256_BY_PROFILE:raise ValueError('Unknown shared-install libc profile')
    return FROZEN_SHA256_BY_PROFILE[selected]


def inspect_image(raw,*,profile=None):
    if len(raw)!=IMAGE_BYTES or digest(raw)!=image_sha256(profile):
        raise ValueError("Complete shared native installation image differs")
    ident=b"\x7fELF\x02\x01\x01"+bytes(9)
    expected=(ident,2,62,1,0x400000+ENTRY,64,0,0,64,56,3,0,0,0)
    if struct.unpack_from("<16sHHIQQQIHHHHHH",raw)!=expected:
        raise ValueError("Shared owner ELF header differs")
    segments=[struct.unpack_from("<IIQQQQQQ",raw,64+56*i) for i in range(3)]
    if segments!=[(1,5,0,0x400000,0x400000,STATE,STATE,4096),
                   (1,6,STATE,0x400000+STATE,0x400000+STATE,4096,4096,4096),
                   (0x6474E551,6,0,0,0,0,0,16)]:
        raise ValueError("Shared owner executable/writable memory split differs")
    if raw[STATE:]!=b"\3"+bytes(4095):
        raise ValueError("Shared Once does not begin at original incomplete state")
    return {"format":"ELF64LE","machine":"x86_64","type":"ET_EXEC","dynamic_linker":False,
            "entry":0x400000+ENTRY,"code_flags":"RX","state_flags":"RW","stack_flags":"RW",
            "writable_offset":STATE,"writable_bytes":4096}
