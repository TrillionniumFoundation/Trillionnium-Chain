"""Validate the twelve-member archive and the actual eleven-member consumer.

The initialization, directory-sync, database and owner readers retain their
original scopes. Mutation controls stay in memory and are never executed.
"""
from __future__ import annotations
import json
from pathlib import PurePosixPath
import re
import struct
from node_init_elf import Elf, COMPILER_SHA, exact_refusal, identity, pin, require

PATH_GROUPS = json.loads(r'''[
  {
    "role": "readlink",
    "platform": "hia/platform/node_readlink_v1",
    "stem": "node_readlink_step",
    "transport": "node_readlink_transport",
    "step_symbol": "trnm_node_readlink_step_hia_v1",
    "public_symbol": "trnm_node_readlink_hia_v1",
    "original_pin": {
      "bytes": 11000,
      "sha256": "1f5db7f05ab2f6fb5826d39211981721656ce3f28401816bd5bdbe7e7f20a8e5"
    },
    "step_pin": {
      "bytes": 11032,
      "sha256": "fd9553b1dea6d507f7816586b81e173dafa95bc307d84e7d53b2b05cde4baecf"
    },
    "transport_pin": {
      "bytes": 1328,
      "sha256": "707e66d5e6b3d9c67845fbe3746c1a8a3cdfb3dd0fd782ccd877dae692491e43"
    },
    "functions": 6,
    "composed_sha256": "cb63208043abb002237e9b921a10d0e5d69cde7236d60d2f925e02e3cfcf88e0",
    "core_sha256": "250b5e8874930b513ceccd715a05379227e5c557b226f1801c38f55210f33706"
  },
  {
    "role": "getcwd",
    "platform": "hia/platform/node_getcwd_v1",
    "stem": "node_getcwd_step",
    "transport": "node_getcwd_transport",
    "step_symbol": "trnm_node_getcwd_step_hia_v1",
    "public_symbol": "trnm_node_getcwd_hia_v1",
    "original_pin": {
      "bytes": 7856,
      "sha256": "74ffee90065f564a5d5df849bb47fc1f2122d4615444adf7a1a134156f51386a"
    },
    "step_pin": {
      "bytes": 7880,
      "sha256": "20ae473bdf19d4a74f6c91421bb3172b219a2b75c53f180b0d199d322e9d8c03"
    },
    "transport_pin": {
      "bytes": 1272,
      "sha256": "4f4884f703d362d7aa0cf6d27605eb2e34cbfb59504e4ec3fe446d212db27b85"
    },
    "functions": 5,
    "composed_sha256": "0199759c609cd493e6a6ac8ad3183367dbe75aab6695ebe10cd87a646cb33289",
    "core_sha256": "e7450089cd8695fa6ce862d4dec09bcff7c247e725609a48ccfbd2ab203b5306"
  },
  {
    "role": "effective_access",
    "platform": "hia/platform/node_effective_access_v1",
    "stem": "node_effective_access_step",
    "transport": "node_effective_access_transport",
    "step_symbol": "trnm_node_effective_access_step_hia_v1",
    "public_symbol": "trnm_node_effective_access_hia_v1",
    "original_pin": {
      "bytes": 13096,
      "sha256": "d01373e6640badc64a218a6f6df80e1881fcff298b4a09b63c0d708fe097efc5"
    },
    "step_pin": {
      "bytes": 13136,
      "sha256": "4fad526c9b220dae43a9315a2dd973c4b15d4458484bf5f6d73f524aae33eab0"
    },
    "transport_pin": {
      "bytes": 1424,
      "sha256": "94c0855838709f1dfe3dc40c1d5aeaae7adc97200db57c8dfbdcc3f0c7c46a04"
    },
    "functions": 6,
    "composed_sha256": "98458f4c8bb93a045c4bc27926e720a107352c8ed53921e3e02721ea44c9f340",
    "core_sha256": "f2600d03a658eee13f72bf1c28fe64e4430f43b78284863c3bc57614ef3f45cc"
  },
  {
    "role": "canonicalize_suffix",
    "platform": "hia/platform/node_canonicalize_suffix_v1",
    "stem": "node_canonicalize_suffix",
    "transport": null,
    "step_symbol": "trnm_node_canonicalize_suffix_hia_v1",
    "public_symbol": "trnm_node_canonicalize_suffix_hia_v1",
    "original_pin": {
      "bytes": 5144,
      "sha256": "4811c46928fe5190c727477a7ff43f63ee964e4b4227cfeb59502a18c21161d2"
    },
    "step_pin": {
      "bytes": 5176,
      "sha256": "2bf0baf67511aca3065efb8aac7c6cb15fe5da55c5eded9182c9751c23127838"
    },
    "transport_pin": null,
    "functions": 3,
    "composed_sha256": "3e502dfa1315c5a0f8beb689b681f037a5bb64940af4e1110e53d5428b08f939",
    "core_sha256": "509f05a9411cbcffead35a52a1edf37831793ce721856dc25b214990fffd2600"
  },
  {
    "role": "canonicalize",
    "platform": "hia/platform/node_canonicalize_v1",
    "stem": "node_canonicalize_step",
    "transport": null,
    "step_symbol": "trnm_node_canonicalize_step_hia_v1",
    "public_symbol": "trnm_node_canonicalize_step_hia_v1",
    "original_pin": {
      "bytes": 72584,
      "sha256": "80ce9231887c299324b11f1a2b5b9744302ed70ccdfc6c6f29010b4088111393"
    },
    "step_pin": {
      "bytes": 72616,
      "sha256": "d688bb5e41d146d7ddd547c91f29351596fe7ca9ba48de674b1724d97ca7abc4"
    },
    "transport_pin": null,
    "functions": 30,
    "composed_sha256": "1aec384f3f8f16d05a7fba261fdfd169a949b0bd4d44b0986c0d362a8771b9e1",
    "core_sha256": "9566cba6ce5eb94f1357abe777c80b89e9c727392bd681761d8d106f9152c863"
  },
  {
    "role": "getcwd_fallback",
    "platform": "hia/platform/node_getcwd_fallback_v1",
    "stem": "node_getcwd_fallback_step",
    "transport": "node_getcwd_fallback_transport",
    "step_symbol": "trnm_node_getcwd_fallback_step_hia_v1",
    "public_symbol": "trnm_node_getcwd_fallback_lstat_dot_v1",
    "public_symbols": [
      "trnm_node_getcwd_fallback_lstat_dot_v1",
      "trnm_node_getcwd_fallback_lstat_root_v1",
      "trnm_node_getcwd_fallback_open_parent_v1",
      "trnm_node_getcwd_fallback_fstat_v1",
      "trnm_node_getcwd_fallback_getfl_v1",
      "trnm_node_getcwd_fallback_setfd_v1",
      "trnm_node_getcwd_fallback_entry_stat_v1",
      "trnm_node_getcwd_fallback_rewind_v1",
      "trnm_node_getcwd_fallback_close_v1"
    ],
    "transport_kind": "syscall_rodata",
    "original_pin": {
      "bytes": 95368,
      "sha256": "88dd1fd7628d42e5ab2f3b56e59964ec0b0c4122ea111e6cb8ceb830a7427c96"
    },
    "step_pin": {
      "bytes": 95400,
      "sha256": "bf611f96c630f7dadcd079267392434b4e2cc36b03825bb770e30f02d8e88d8a"
    },
    "transport_pin": {
      "bytes": 1688,
      "sha256": "6308316b0b3cee5560263b7e1513602817d9909019366a7f1a1486cc5978f7c3"
    },
    "functions": 30,
    "composed_sha256": "257a696f3d2f6b789f5736b5840f09c138d45b80214aa07bf8d583bafa12eb48",
    "core_sha256": "6c306fd7926f840f6bb3476d2f3cd2132848d7c913a2bcbf7ece8a9196c19098"
  },
  {
    "role": "getcwd_entries",
    "bridge_role": "getcwd_fallback",
    "platform": "hia/platform/node_getcwd_entries_v1",
    "stem": "node_getcwd_entries_step",
    "transport": "node_getcwd_entries_transport",
    "step_symbol": "trnm_node_getcwd_entries_step_hia_v1",
    "public_symbol": "trnm_node_getcwd_entries_hia_v1",
    "original_pin": {
      "bytes": 37936,
      "sha256": "3f56ffeb552f0a60ac164b683c43322bf178db68ff37a6d2828c7142a3082ed4"
    },
    "step_pin": {
      "bytes": 37968,
      "sha256": "551ab6d93e747c1f5567cf2453298655b13723a2bef5e6f8bc4c5bada116e8e4"
    },
    "transport_pin": {
      "bytes": 3144,
      "sha256": "ade795b30c15ab09ea8484527354871821cbdb4f279de62595e4004cacd0cdd0"
    },
    "functions": 17,
    "composed_sha256": "01509b0e837e8b09b779a4691ec5e80479c5e7eb28893eb0529b30b494c80807",
    "core_sha256": "a4ae55ab060833bbd1d2a8f4979a04a97d8b6b5d10c8b56689f344cdbfe12130"
  }
]''')
PATH_MEMBERS = tuple(json.loads(r'''["node_readlink_step.o","node_readlink_transport.o","node_getcwd_step.o","node_getcwd_transport.o","node_effective_access_step.o","node_effective_access_transport.o","node_canonicalize_suffix.o","node_canonicalize_step.o","node_getcwd_fallback_step.o","node_getcwd_fallback_transport.o","node_getcwd_entries_step.o","node_getcwd_entries_transport.o"]'''))
PATH_OBJECTS = json.loads(r'''{
  "node_canonicalize_step.o": {
    "defined_symbols": [
      "trnm_node_canonicalize_step_hia_v1"
    ],
    "object": {
      "bytes": 72616,
      "sha256": "d688bb5e41d146d7ddd547c91f29351596fe7ca9ba48de674b1724d97ca7abc4"
    },
    "relocation_sections": {},
    "text": {
      "bytes": 72004,
      "sha256": "7749fb8338d65ad3016ac9415636c55ad0bf5f71e9d6e1aad0aecccba05aeaa9"
    }
  },
  "node_canonicalize_suffix.o": {
    "defined_symbols": [
      "trnm_node_canonicalize_suffix_hia_v1"
    ],
    "object": {
      "bytes": 5176,
      "sha256": "2bf0baf67511aca3065efb8aac7c6cb15fe5da55c5eded9182c9751c23127838"
    },
    "relocation_sections": {},
    "text": {
      "bytes": 4564,
      "sha256": "6b289b4ab54745df86aed8e942f832dae28a69dd43cf13833f410a817da101a6"
    }
  },
  "node_effective_access_step.o": {
    "defined_symbols": [
      "trnm_node_effective_access_step_hia_v1"
    ],
    "object": {
      "bytes": 13136,
      "sha256": "4fad526c9b220dae43a9315a2dd973c4b15d4458484bf5f6d73f524aae33eab0"
    },
    "relocation_sections": {},
    "text": {
      "bytes": 12516,
      "sha256": "c8bb58a3086c8f1208cbd8a14d3b459d60ab60ca0b4fbc093bc159a95976bace"
    }
  },
  "node_effective_access_transport.o": {
    "defined_symbols": [
      "trnm_node_effective_access_hia_v1"
    ],
    "object": {
      "bytes": 1424,
      "sha256": "94c0855838709f1dfe3dc40c1d5aeaae7adc97200db57c8dfbdcc3f0c7c46a04"
    },
    "relocation_sections": {
      ".rela.text": {
        "bytes": 48,
        "sha256": "27ff56a22b15feaec66ecdfc82ab3adfa96d7ed02b5cbd5896987c4fe966b80f"
      }
    },
    "text": {
      "bytes": 506,
      "sha256": "7d19a0fdde8eee0037442d22c6121209546c577024de3b9ef01c30af114ba771"
    }
  },
  "node_getcwd_entries_step.o": {
    "defined_symbols": [
      "trnm_node_getcwd_entries_step_hia_v1"
    ],
    "object": {
      "bytes": 37968,
      "sha256": "551ab6d93e747c1f5567cf2453298655b13723a2bef5e6f8bc4c5bada116e8e4"
    },
    "relocation_sections": {},
    "text": {
      "bytes": 37355,
      "sha256": "177b877a0d1a23d2f3268e7e561fdf1883031efefdc7f63cf73321c580b35010"
    }
  },
  "node_getcwd_entries_transport.o": {
    "defined_symbols": [
      "trnm_node_getcwd_entries_hia_v1"
    ],
    "object": {
      "bytes": 3144,
      "sha256": "ade795b30c15ab09ea8484527354871821cbdb4f279de62595e4004cacd0cdd0"
    },
    "relocation_sections": {
      ".rela.text": {
        "bytes": 24,
        "sha256": "8c47c04d64a7566762ad048617a942527afae3e0b664db56848436b21427b050"
      }
    },
    "text": {
      "bytes": 2258,
      "sha256": "9a8e3bdfa6ca06b50e7cc7406d404025c4314e122859927ef04cfa0b91b4058e"
    }
  },
  "node_getcwd_fallback_step.o": {
    "defined_symbols": [
      "trnm_node_getcwd_fallback_step_hia_v1"
    ],
    "object": {
      "bytes": 95400,
      "sha256": "bf611f96c630f7dadcd079267392434b4e2cc36b03825bb770e30f02d8e88d8a"
    },
    "relocation_sections": {},
    "text": {
      "bytes": 94786,
      "sha256": "533f0051f464ad6ad4a72842b698637bca9b20c023df6875abff4d99c611c091"
    }
  },
  "node_getcwd_fallback_transport.o": {
    "defined_symbols": [
      "trnm_node_getcwd_fallback_close_v1",
      "trnm_node_getcwd_fallback_entry_stat_v1",
      "trnm_node_getcwd_fallback_fstat_v1",
      "trnm_node_getcwd_fallback_getfl_v1",
      "trnm_node_getcwd_fallback_lstat_dot_v1",
      "trnm_node_getcwd_fallback_lstat_root_v1",
      "trnm_node_getcwd_fallback_open_parent_v1",
      "trnm_node_getcwd_fallback_rewind_v1",
      "trnm_node_getcwd_fallback_setfd_v1"
    ],
    "object": {
      "bytes": 1688,
      "sha256": "6308316b0b3cee5560263b7e1513602817d9909019366a7f1a1486cc5978f7c3"
    },
    "relocation_sections": {
      ".rela.text": {
        "bytes": 72,
        "sha256": "931d22655388afc57cc9b3dcc0cc5a044c90853cad2c67b525cfff25f7a550c2"
      }
    },
    "text": {
      "bytes": 157,
      "sha256": "1e7aafe735eaeb0de973d45f47e9e63a3b13c1f5fe613eefda082f5fb5e2d135"
    }
  },
  "node_getcwd_step.o": {
    "defined_symbols": [
      "trnm_node_getcwd_step_hia_v1"
    ],
    "object": {
      "bytes": 7880,
      "sha256": "20ae473bdf19d4a74f6c91421bb3172b219a2b75c53f180b0d199d322e9d8c03"
    },
    "relocation_sections": {},
    "text": {
      "bytes": 7275,
      "sha256": "bea9a0d105ee8e69605bc5846521aec17bcd3a70d7f840454124715282447049"
    }
  },
  "node_getcwd_transport.o": {
    "defined_symbols": [
      "trnm_node_getcwd_hia_v1"
    ],
    "object": {
      "bytes": 1272,
      "sha256": "4f4884f703d362d7aa0cf6d27605eb2e34cbfb59504e4ec3fe446d212db27b85"
    },
    "relocation_sections": {
      ".rela.text": {
        "bytes": 48,
        "sha256": "bdde52dad2e50c9a03e4bfff04ae6590b379f918c8d2f99b731b8b3c54d2f749"
      }
    },
    "text": {
      "bytes": 384,
      "sha256": "bf12130439e58fd19213c2d675da2d371e68c1d21c2143d2d7859e30deed0d43"
    }
  },
  "node_readlink_step.o": {
    "defined_symbols": [
      "trnm_node_readlink_step_hia_v1"
    ],
    "object": {
      "bytes": 11032,
      "sha256": "fd9553b1dea6d507f7816586b81e173dafa95bc307d84e7d53b2b05cde4baecf"
    },
    "relocation_sections": {},
    "text": {
      "bytes": 10418,
      "sha256": "0b8976c87ccd593336f7214a1d62d883b2b25b04dec12ab3752c52fad15bdfa7"
    }
  },
  "node_readlink_transport.o": {
    "defined_symbols": [
      "trnm_node_readlink_hia_v1"
    ],
    "object": {
      "bytes": 1328,
      "sha256": "707e66d5e6b3d9c67845fbe3746c1a8a3cdfb3dd0fd782ccd877dae692491e43"
    },
    "relocation_sections": {
      ".rela.text": {
        "bytes": 48,
        "sha256": "af7721442786ad882712a9d88142f7d61b801cfa630b305d6ffd72ed0f363a71"
      }
    },
    "text": {
      "bytes": 429,
      "sha256": "8903063d7a0989707f2c21bd50ef68cfa380699ab623d4a04f9372b12a92a40e"
    }
  }
}''')
PATH_PUBLIC = tuple(json.loads(r'''["trnm_node_readlink_hia_v1","trnm_node_getcwd_hia_v1","trnm_node_effective_access_hia_v1","trnm_node_canonicalize_suffix_hia_v1","trnm_node_canonicalize_step_hia_v1","trnm_node_getcwd_fallback_lstat_dot_v1","trnm_node_getcwd_fallback_lstat_root_v1","trnm_node_getcwd_fallback_open_parent_v1","trnm_node_getcwd_fallback_fstat_v1","trnm_node_getcwd_fallback_getfl_v1","trnm_node_getcwd_fallback_setfd_v1","trnm_node_getcwd_fallback_entry_stat_v1","trnm_node_getcwd_fallback_rewind_v1","trnm_node_getcwd_fallback_close_v1","trnm_node_getcwd_entries_hia_v1"]'''))
PATH_PRIVATE = tuple(json.loads(r'''["trnm_node_readlink_step_hia_v1","trnm_node_getcwd_step_hia_v1","trnm_node_effective_access_step_hia_v1","trnm_node_getcwd_fallback_step_hia_v1","trnm_node_getcwd_entries_step_hia_v1"]'''))
PATH_CALLS = json.loads(r'''{
  "node_readlink_transport.o": [
    {
      "offset": 70,
      "type": 4,
      "symbol": "trnm_node_readlink_step_hia_v1",
      "addend": -4
    },
    {
      "offset": 267,
      "type": 4,
      "symbol": "trnm_node_readlink_step_hia_v1",
      "addend": -4
    }
  ],
  "node_getcwd_transport.o": [
    {
      "offset": 70,
      "type": 4,
      "symbol": "trnm_node_getcwd_step_hia_v1",
      "addend": -4
    },
    {
      "offset": 251,
      "type": 4,
      "symbol": "trnm_node_getcwd_step_hia_v1",
      "addend": -4
    }
  ],
  "node_effective_access_transport.o": [
    {
      "offset": 51,
      "type": 4,
      "symbol": "trnm_node_effective_access_step_hia_v1",
      "addend": -4
    },
    {
      "offset": 389,
      "type": 4,
      "symbol": "trnm_node_effective_access_step_hia_v1",
      "addend": -4
    }
  ],
  "node_getcwd_entries_transport.o": [
    {
      "offset": 192,
      "type": 4,
      "symbol": "trnm_node_getcwd_entries_step_hia_v1",
      "addend": -4
    }
  ]
}''')
PATH_TRANSPORT_CALLS = json.loads(r'''{
  "effective_access": [
    {
      "addend": -4,
      "offset": 51,
      "relocation": "R_X86_64_PLT32",
      "target": "trnm_node_effective_access_step_hia_v1"
    },
    {
      "addend": -4,
      "offset": 389,
      "relocation": "R_X86_64_PLT32",
      "target": "trnm_node_effective_access_step_hia_v1"
    }
  ],
  "getcwd": [
    {
      "addend": -4,
      "offset": 70,
      "relocation": "R_X86_64_PLT32",
      "target": "trnm_node_getcwd_step_hia_v1"
    },
    {
      "addend": -4,
      "offset": 251,
      "relocation": "R_X86_64_PLT32",
      "target": "trnm_node_getcwd_step_hia_v1"
    }
  ],
  "getcwd_entries": [
    {
      "addend": -4,
      "offset": 192,
      "relocation": "R_X86_64_PLT32",
      "target": "trnm_node_getcwd_entries_step_hia_v1"
    }
  ],
  "readlink": [
    {
      "addend": -4,
      "offset": 70,
      "relocation": "R_X86_64_PLT32",
      "target": "trnm_node_readlink_step_hia_v1"
    },
    {
      "addend": -4,
      "offset": 267,
      "relocation": "R_X86_64_PLT32",
      "target": "trnm_node_readlink_step_hia_v1"
    }
  ]
}''')
PATH_TRANSPORT_RODATA = json.loads(r'''{
  "getcwd_fallback": [
    {
      "addend": -4,
      "offset": 13,
      "relocation": "R_X86_64_PC32",
      "target_bytes_hex": "2e00",
      "target_offset": 0,
      "target_section": ".rodata"
    },
    {
      "addend": -2,
      "offset": 44,
      "relocation": "R_X86_64_PC32",
      "target_bytes_hex": "2f00",
      "target_offset": 2,
      "target_section": ".rodata"
    },
    {
      "addend": 0,
      "offset": 65,
      "relocation": "R_X86_64_PC32",
      "target_bytes_hex": "2e2e00",
      "target_offset": 4,
      "target_section": ".rodata"
    }
  ]
}''')
PATH_ARCHIVE = [254032,"3ce8a7884502a0f330f52782f41626932ad388ec1f375c2f218cba650c12abb8"]
PATH_HEX = [508065,"96cc9aa19bdaf99e348ecf3c0a2d3ba9cd258fdcdabc80181708937c7f134c5d"]
REQUIRED_SOURCES = set(json.loads(r'''[
  "hia/components.json",
  "hia/platform/node_canonicalize_suffix_v1/CONTRACT.md",
  "hia/platform/node_canonicalize_suffix_v1/step.hepta",
  "hia/platform/node_canonicalize_v1/CONTRACT.md",
  "hia/platform/node_canonicalize_v1/step.hepta",
  "hia/platform/node_effective_access_v1/CONTRACT.md",
  "hia/platform/node_effective_access_v1/linux_x64.S",
  "hia/platform/node_effective_access_v1/step.hepta",
  "hia/platform/node_getcwd_entries_v1/linux_x64.S",
  "hia/platform/node_getcwd_entries_v1/step.hepta",
  "hia/platform/node_getcwd_fallback_v1/CONTRACT.md",
  "hia/platform/node_getcwd_fallback_v1/linux_x64.S",
  "hia/platform/node_getcwd_fallback_v1/step.hepta",
  "hia/platform/node_getcwd_v1/CONTRACT.md",
  "hia/platform/node_getcwd_v1/linux_x64.S",
  "hia/platform/node_getcwd_v1/step.hepta",
  "hia/platform/node_init_io_v1/static_build.py",
  "hia/platform/node_initialization_current_v1/source_census.py",
  "hia/platform/node_path_primitives_v1/CONTRACT.md",
  "hia/platform/node_path_primitives_v1/static_build.py",
  "hia/platform/node_readlink_v1/CONTRACT.md",
  "hia/platform/node_readlink_v1/linux_x64.S",
  "hia/platform/node_readlink_v1/step.hepta",
  "hia/tests/c_node_canonicalize_suffix_oracle.c",
  "hia/tests/getcwd_reference/config.h",
  "hia/tests/getcwd_reference/glibc_generic_getcwd.c",
  "hia/tests/getcwd_reference/pathmax.h",
  "hia/tests/rust_node_canonicalize_filesystem.rs",
  "hia/tests/rust_node_canonicalize_step.rs",
  "hia/tests/rust_node_canonicalize_suffix.rs",
  "hia/tests/rust_node_effective_access_filesystem.rs",
  "hia/tests/rust_node_effective_access_step.rs",
  "hia/tests/rust_node_getcwd_fallback_filesystem.rs",
  "hia/tests/rust_node_getcwd_fallback_step.rs",
  "hia/tests/rust_node_getcwd_filesystem.rs",
  "hia/tests/rust_node_getcwd_step.rs",
  "hia/tests/rust_node_readlink_filesystem.rs",
  "hia/tests/rust_node_readlink_step.rs",
  "hia/toolchain.lock.json",
  "hia/tools/toolchain.py",
  "trillionnium/crates/trnm-pon-node/src/store.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/build.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/build_node_path_primitives.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_canonicalize.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_canonicalize_suffix.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_effective_access.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_getcwd.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_getcwd_fallback.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_readlink.rs"
]'''))
PATH_SCHEMA = "trnm.node-path-primitives.static-publication.v1"
RODATA_MEMBER = "node_getcwd_fallback_transport.o"
RODATA = b".\0/\0..\0"
RODATA_PIN = (7, "30d62938eb3ada6a3de11f166c3996afd54e6c558816d915861d01b0e0732749")
NATIVE = "trillionnium/crates/trnm-sqlite-io-boundary/native/"
PATH_MANIFEST_PATH = NATIVE + "node_path_primitives_selfhost.manifest.json"
PATH_HEX_PATH = NATIVE + "node_path_primitives_selfhost.hex"
PATH_BINDING_PATH = NATIVE + "node_path_primitives_binding.rs"
PATH_GENERATED = (PATH_HEX_PATH, PATH_MANIFEST_PATH, PATH_BINDING_PATH)
ALL_GENERATED = {
    NATIVE + name + suffix for name in
    ("node_init_io", "node_directory_sync", "node_db_metadata_statx",
     "node_owner_metadata_statx", "node_path_primitives")
    for suffix in ("_selfhost.hex", "_selfhost.manifest.json", "_binding.rs")
}
PATH_SYMBOLS = PATH_PUBLIC + PATH_PRIVATE
PURE_MEMBERS = {group["stem"] + ".o" for group in PATH_GROUPS}

# The standalone suffix C ABI is a component-test entry. The ordinary resolver
# calls the same complete HIA predicate inside node_canonicalize_step.o.
# Keep all twelve archive members; the executable consumes eleven members.
COMPONENT_ONLY_PATH_MEMBERS = ("node_canonicalize_suffix.o",)
CONSUMER_PATH_MEMBERS = tuple(
    name for name in PATH_MEMBERS if name not in COMPONENT_ONLY_PATH_MEMBERS)
CONSUMER_PATH_SYMBOLS = tuple(
    name for name in PATH_SYMBOLS if name != "trnm_node_canonicalize_suffix_hia_v1")
EMBEDDED_SUFFIX = {
    "member": "node_canonicalize_step.o",
    "component_member": "node_canonicalize_suffix.o",
    "function_offset": 69616,
    "component_function_offset": 2176,
    "function": {"bytes": 2388, "sha256": "b3fa9eb5f7323afb398a7577ed1df6d7f72339b6fd0abeb312b258b4ed5ba0fc"},
    "source_function": {"bytes": 2367, "sha256": "25d58bc4b144285ad9686c8faf26f7f1f4e0f2804fe74a0bfa62c9fc70fdf0bf"},
    "resolver_source_sha256": "1aec384f3f8f16d05a7fba261fdfd169a949b0bd4d44b0986c0d362a8771b9e1",
    "component_source_sha256": "3e502dfa1315c5a0f8beb689b681f037a5bb64940af4e1110e53d5428b08f939",
    "call_path": ("C_ABI_entry", "f0", "rc_readlink", "rc_suffix", "suffix_decide"),
    "calls": (
        {"from": "C_ABI_entry", "to": "f0", "offset": 64, "target": 78},
        {"from": "f0", "to": "rc_readlink", "offset": 3313, "target": 55007},
        {"from": "rc_readlink", "to": "rc_suffix", "offset": 58472, "target": 53861},
        {"from": "rc_suffix", "to": "suffix_decide", "offset": 54644, "target": 69616},
        {"from": "rc_suffix", "to": "suffix_decide", "offset": 54965, "target": 69616},
    ),
}

def path_members(raw):
    require(raw.startswith(b"!<arch>\n"), "invalid static archive")
    cursor, names, result, order = 8, b"", {}, []
    while cursor < len(raw):
        require(cursor + 60 <= len(raw), "truncated archive header")
        header = raw[cursor:cursor + 60]
        require(header[58:60] == b"\x60\n", "invalid archive header trailer")
        try:
            size = int(header[48:58].strip())
            name = header[:16].rstrip().decode("ascii")
        except (ValueError, UnicodeDecodeError) as error:
            raise ValueError("invalid archive member header") from error
        require(size >= 0 and cursor + 60 + size <= len(raw), "archive member exceeds extent")
        body = raw[cursor + 60:cursor + 60 + size]
        cursor += 60 + size
        if cursor & 1:
            require(cursor < len(raw) and raw[cursor:cursor + 1] == b"\n", "invalid archive padding")
            cursor += 1
        if name == "/":
            continue
        if name == "//":
            require(not names, "duplicate archive filename table")
            names = body
            continue
        if name.startswith("/") and name[1:].isdigit():
            off = int(name[1:])
            require(off < len(names), "archive filename index exceeds table")
            end = names.find(b"/\n", off)
            require(end >= 0, "unterminated archive filename")
            name = names[off:end].decode("ascii")
        elif name.endswith("/"):
            name = name[:-1]
        require(name in PATH_MEMBERS and name not in result, "unexpected or duplicate archive member")
        result[name] = body
        order.append(name)
    require(cursor == len(raw) and tuple(order) == PATH_MEMBERS, "archive member roster differs")
    return result

def local_rodata_relocations(parsed):
    text = parsed.section(".text")
    rodata = parsed.section(".rodata")
    pin(parsed.bytes(rodata), RODATA_PIN, "path primitives local pathname constants differ")
    require(parsed.bytes(rodata) == RODATA and rodata["flags"] == 2,
            "path primitives local pathname storage differs")
    expected = [dict(offset=row["offset"], type=2, symbol="", addend=row["addend"])
                for row in PATH_TRANSPORT_RODATA["getcwd_fallback"]]
    require(parsed.relocations(text) == expected, "path primitives local PC32 relocations differ")
    section = parsed.section(".rela.text")
    require(section["info"] == text["index"] and section["link"] in parsed.tables
            and section["entsize"] == 24 and section["size"] == 72,
            "path primitives local relocation table differs")
    table = parsed.tables[section["link"]]
    for index, row in enumerate(expected):
        offset, info, addend = struct.unpack_from("<QQq", parsed.raw, section["offset"] + index * 24)
        require(info >> 32 < len(table), "path primitives local symbol index differs")
        symbol = table[info >> 32]
        require(symbol["name"] == "" and symbol["info"] == 3 and symbol["other"] == 0
                and symbol["section"] == rodata["index"] and symbol["value"] == 0
                and symbol["size"] == 0 and offset + 4 <= text["size"],
                "path primitives local relocation symbol differs")
    return expected

def validate_path_archive(encoded, manifest, expected_sources=None):
    require(isinstance(manifest, dict) and manifest.get("schema") == PATH_SCHEMA
            and manifest.get("status") == "EMITTED_NOT_EXECUTED",
            "path primitives publication state differs")
    require(manifest.get("target") == "x86_64-linux-gnu"
            and manifest.get("profile") == "selfhost"
            and manifest.get("compiler") == {"bytes": 673903, "sha256": COMPILER_SHA},
            "path primitives publication target or compiler differs")
    require(manifest.get("source_interval_unchanged") is True
            and manifest.get("minimum_caller_binding_present") is True
            and manifest.get("native_io_executed_by_this_build") is False
            and manifest.get("whole_node_qualified") is False
            and manifest.get("production_activation") is False,
            "path primitives publication scope differs")
    require(manifest.get("member_order") == list(PATH_MEMBERS)
            and set(manifest.get("archive_members", {})) == set(PATH_MEMBERS)
            and manifest.get("public_symbols") == list(PATH_PUBLIC)
            and manifest.get("private_step_symbols") == list(PATH_PRIVATE),
            "path primitives publication member or symbol roster differs")
    require(manifest.get("transport_calls") == PATH_TRANSPORT_CALLS
            and manifest.get("transport_rodata") == PATH_TRANSPORT_RODATA,
            "path primitives publication relocation contract differs")
    require(re.fullmatch(rb"[0-9a-f]+\n", encoded) is not None,
            "path primitives archive hex framing differs")
    try:
        archive = bytes.fromhex(encoded[:-1].decode("ascii"))
    except (ValueError, UnicodeDecodeError) as error:
        raise ValueError("path primitives archive hex encoding differs") from error
    require(encoded == archive.hex().encode("ascii") + b"\n",
            "path primitives archive hex is not canonical")
    pin(encoded, PATH_HEX, "reviewed path primitives archive hex differs")
    pin(archive, PATH_ARCHIVE, "reviewed path primitives archive bytes differ")
    require(identity(archive) == manifest.get("archive")
            and identity(encoded) == manifest.get("archive_hex"),
            "path primitives archive manifest identity differs")
    members = path_members(archive)
    for name, body in members.items():
        expected = PATH_OBJECTS[name]
        pin(body, (expected["object"]["bytes"], expected["object"]["sha256"]),
            "reviewed path primitives object differs: " + name)
        parsed = Elf(body)
        require(parsed.kind == 1, "path primitives archive member is not ET_REL")
        text = parsed.section(".text")
        require(identity(parsed.bytes(text)) == expected["text"],
                "reviewed path primitives object text differs: " + name)
        allocated = {section["name"] for section in parsed.sections
                     if section["size"] and section["flags"] & 2}
        require(allocated == ({".text", ".rodata"} if name == RODATA_MEMBER else {".text"}),
                "path primitives object contains unexpected allocated section")
        actual = {symbol["name"] for symbol in parsed.symbols
                  if symbol["section"] != 0 and symbol["info"] >> 4 in (1, 2)}
        undefined = {symbol["name"] for symbol in parsed.symbols
                     if symbol["section"] == 0 and symbol["info"] >> 4 in (1, 2)}
        group = next(group for group in PATH_GROUPS
                     if name in (group["stem"] + ".o", (group["transport"] or "") + ".o"))
        imports = {group["step_symbol"]} if group["transport"] and name == group["transport"] + ".o" else set()
        require(actual == set(expected["defined_symbols"]) and undefined == imports,
                "path primitives object symbol closure differs")
        require(manifest["archive_members"][name] == expected,
                "path primitives object manifest differs")
        relocations = {section["name"]: identity(parsed.bytes(section)) for section in parsed.sections
                       if section["type"] in (4, 9) and section["size"]}
        require(relocations == expected["relocation_sections"],
                "path primitives relocation section binding differs")
        if name == RODATA_MEMBER:
            local_rodata_relocations(parsed)
        else:
            require(parsed.relocations(text) == PATH_CALLS.get(name, []),
                    "path primitives HIA call relocation contract differs")
        if name in PURE_MEMBERS:
            require(not relocations, "path primitives HIA object gained an external relocation")
    sources = source_bindings(manifest)
    if expected_sources is not None:
        require(sources == expected_sources,
                "path primitives publication does not bind the complete actual input map")
    builds = manifest.get("build_records")
    require(isinstance(builds, dict) and set(builds) == {group["role"] for group in PATH_GROUPS},
            "path primitives build record roster differs")
    for group in PATH_GROUPS:
        row = builds[group["role"]]
        original = group["original_pin"]
        require(row.get("original") == original and row.get("renamed") == group["step_pin"]
                and row.get("export") == group["step_symbol"]
                and row.get("functions") == group["functions"],
                "path primitives HIA build record differs: " + group["role"])
        if group["transport"]:
            require(row.get("transport") == group["transport_pin"],
                    "path primitives transport build record differs")
        else:
            require("transport" not in row, "pure path primitive gained a transport")
        receipt = row.get("receipt", {})
        require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
                and receipt.get("ok") is True and receipt.get("kind") == "object"
                and receipt.get("status") == "native_emitted_not_executed"
                and receipt.get("exports") == ["f0"]
                and receipt.get("compiler_sha256") == COMPILER_SHA
                and receipt.get("artifact_bytes") == original["bytes"]
                and receipt.get("artifact_sha256") == original["sha256"]
                and receipt.get("object_sha256") == original["sha256"],
                "path primitives original emission receipt differs: " + group["role"])
        require(receipt.get("claims") == {
                    "direct_machine_code": True, "external_linker_used": False,
                    "fallback_used": False, "python_emitter_used": False,
                    "self_hosted": True, "whole_native_delivery_qualified": False},
                "path primitives emission claim scope differs")
        inputs = (group["platform"] + "/step.hepta", "hia/components.json")
        chain = receipt.get("chain_migration", {})
        require(chain.get("backend") == "selfhost"
                and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
                and chain.get("toolchain_revision") == "f33d8da316de8fdf27b504371f1a5310997ff548"
                and chain.get("hosted_build_driver") is True and chain.get("whole_chain_native") is False
                and chain.get("source_sha256") == sources[inputs[0]]["sha256"]
                and chain.get("composed_source_sha256") == group["composed_sha256"]
                and chain.get("core_sha256") == group["core_sha256"]
                and chain.get("inputs") == [
                    {"path": name.removeprefix("hia/"), "sha256": sources[name]["sha256"]}
                    for name in inputs],
                "path primitives emission does not bind its complete current source closure")
    return archive, members

def source_bindings(manifest):
    sources = manifest.get("sources")
    require(isinstance(sources, dict) and REQUIRED_SOURCES <= set(sources)
            and not ALL_GENERATED.intersection(sources),
            "path primitives source roster is incomplete or cyclic")
    for name, value in sources.items():
        require(isinstance(name, str) and name
                and not PurePosixPath(name).is_absolute()
                and PurePosixPath(name).as_posix() == name
                and ".." not in PurePosixPath(name).parts
                and isinstance(value, dict) and set(value) == {"bytes", "sha256"}
                and type(value["bytes"]) is int and value["bytes"] >= 0
                and isinstance(value["sha256"], str)
                and re.fullmatch("[0-9a-f]{64}", value["sha256"]) is not None,
                "path primitives source binding shape differs")
    return dict(sources)


def render_binding(manifest_raw):
    manifest = json.loads(manifest_raw)
    sources = source_bindings(manifest)
    values = {
        "COMPILER_SHA256": manifest["compiler"]["sha256"],
        "MANIFEST_BYTES": len(manifest_raw),
        "MANIFEST_SHA256": identity(manifest_raw)["sha256"],
        "ARCHIVE_BYTES": manifest["archive"]["bytes"],
        "ARCHIVE_SHA256": manifest["archive"]["sha256"],
        "ARCHIVE_HEX_BYTES": manifest["archive_hex"]["bytes"],
        "ARCHIVE_HEX_SHA256": manifest["archive_hex"]["sha256"],
    }
    lines = ["// Generated from the actual path primitives static build.\n"]
    for name, value in values.items():
        typ = "usize" if isinstance(value, int) else "&str"
        literal = str(value) if isinstance(value, int) else json.dumps(value)
        line = "pub const %s: %s = %s;" % (name, typ, literal)
        if len(line) > 100:
            line = "pub const %s: %s =\n    %s;" % (name, typ, literal)
        lines.append(line + "\n")
    lines.append("pub const SOURCES: &[(&str, usize, &str)] = &[\n")
    for name, value in sorted(sources.items()):
        lines.append("    (\n        %s,\n        %d,\n        %s,\n    ),\n" %
                     (json.dumps(name), value["bytes"], json.dumps(value["sha256"])))
    lines.append("];\n")
    return "".join(lines).encode("utf-8")



def bind_cargo_archive(event, raw_output, mode, target_root, archive, manifest,
                       evidence, searches, regular):
    """Bind the fifth archive to the original, unmodified Cargo event and stdout."""
    library = "trnm_node_path_primitives_hia_" + manifest["archive"]["sha256"][:16]
    links = [item for item in event.get("linked_libs", [])
             if "trnm_node_path_primitives_hia_" in item]
    prefix = "cargo:rustc-link-lib=static=trnm_node_path_primitives_hia_"
    output = raw_output.decode("utf-8").splitlines()
    lines = [line for line in output if line.startswith(prefix)]
    require(mode in ("default", "selected"), "unknown path primitives Cargo mode")
    if mode == "default":
        require(not links and not lines,
                "default build selected path primitives native archive")
        return {"native_selection_absent": True}
    require(links == ["static=" + library]
            and lines == ["cargo:rustc-link-lib=static=" + library],
            "path primitives selected library or raw build stdout differs")
    from pathlib import Path
    candidates = []
    for search in searches:
        path = Path(search.removeprefix("native="))
        require(path.is_absolute() and path.resolve() == path
                and path.is_relative_to(target_root),
                "path primitives link search leaves dedicated target")
        candidate = path / ("lib" + library + ".a")
        if candidate.exists():
            candidate = regular(candidate)
            if candidate not in candidates:
                candidates.append(candidate)
    require(len(candidates) == 1,
            "path primitives linked archive is missing or duplicated")
    raw = candidates[0].read_bytes()
    require(raw == archive, "actual linked path primitives archive differs")
    copied = evidence / "linked-path-primitives-native.a"
    copied.write_bytes(raw)
    return {"library": library, "archive": {
        "path": str(candidates[0]), "captured_path": str(copied), **identity(raw)}}



def loaded_region(linked, start, wanted, flags, label):
    segments = [segment for segment in linked.segments
                if segment["type"] == 1 and segment["vaddr"] <= start
                and start + len(wanted) <= segment["vaddr"] + segment["filesz"]]
    require(len(segments) == 1 and segments[0]["flags"] == flags,
            "path primitives region lacks one complete load mapping: " + label)
    segment = segments[0]
    mapped = segment["offset"] + start - segment["vaddr"]
    require(linked.raw[mapped:mapped + len(wanted)] == wanted,
            "path primitives actual PT_LOAD bytes differ: " + label)
    return segment, mapped

def embedded_suffix_binding(raw, members, objects):
    """Bind the complete predicate and the real entry-to-predicate CALL path."""
    contract = EMBEDDED_SUFFIX
    require(tuple(members) == PATH_MEMBERS
            and tuple(row["member"] for row in objects) == CONSUMER_PATH_MEMBERS,
            "embedded suffix archive or consumer roster differs")
    resolver_group = next(group for group in PATH_GROUPS if group["role"] == "canonicalize")
    component_group = next(group for group in PATH_GROUPS if group["role"] == "canonicalize_suffix")
    require(resolver_group["composed_sha256"] == contract["resolver_source_sha256"]
            and component_group["composed_sha256"] == contract["component_source_sha256"],
            "embedded suffix complete source identities differ")
    parsed = {}
    for name in (contract["member"], contract["component_member"]):
        expected = PATH_OBJECTS[name]["object"]
        pin(members[name], (expected["bytes"], expected["sha256"]),
            "reviewed path primitives object differs: " + name)
        obj = Elf(members[name])
        section = obj.section(".text")
        require(obj.relocations(section) == [],
                "embedded suffix pure object has relocations")
        parsed[name] = obj.bytes(section)
    resolver_text = parsed[contract["member"]]
    component_text = parsed[contract["component_member"]]
    predicate = component_text[contract["component_function_offset"]:]
    require(identity(predicate) == contract["function"]
            and len(resolver_text) == 72004
            and resolver_text[contract["function_offset"]:] == predicate,
            "complete embedded suffix function differs from its standalone component")
    row = next(row for row in objects if row["member"] == contract["member"])
    linked = Elf(raw)
    base = row["address"]
    predicate_address = base + contract["function_offset"]
    segment, file_offset = loaded_region(
        linked, predicate_address, predicate, 5, "complete embedded suffix predicate")
    require(raw[file_offset:file_offset + len(predicate)] == predicate,
            "complete embedded suffix loaded bytes differ")
    calls = []
    for call in contract["calls"]:
        offset = call["offset"]
        wanted = resolver_text[offset:offset + 5]
        require(len(wanted) == 5 and wanted[0] == 0xe8
                and offset + 5 + struct.unpack_from("<i", wanted, 1)[0] == call["target"],
                "embedded suffix original reachable CALL differs")
        actual_offset = row["file_offset"] + offset
        actual = raw[actual_offset:actual_offset + 5]
        require(len(actual) == 5 and actual[0] == 0xe8
                and actual == wanted
                and base + offset + 5 + struct.unpack_from("<i", actual, 1)[0]
                    == base + call["target"],
                "embedded suffix actual reachable CALL differs")
        call_segment, call_file_offset = loaded_region(
            linked, base + offset, wanted, 5, "embedded suffix reachable CALL")
        require(call_file_offset == actual_offset,
                "embedded suffix reachable CALL mapping differs")
        calls.append({**call, "address": base + offset,
                      "resolved_target": base + call["target"],
                      "file_offset": actual_offset, "segment": call_segment})
    require(len(calls) == 5
            and tuple((row["from"], row["to"]) for row in calls) == (
                ("C_ABI_entry", "f0"), ("f0", "rc_readlink"),
                ("rc_readlink", "rc_suffix"), ("rc_suffix", "suffix_decide"),
                ("rc_suffix", "suffix_decide")),
            "embedded suffix reachable call path differs")
    return {
        "schema": "trnm.node-path-primitives.embedded-suffix-binding.v1",
        "member": contract["member"],
        "component_member": contract["component_member"],
        "complete_function": identity(predicate),
        "source_function": contract["source_function"],
        "resolver_source_sha256": contract["resolver_source_sha256"],
        "component_source_sha256": contract["component_source_sha256"],
        "complete_function_equal_component": True,
        "standalone_component_entry_loaded": False,
        "function_offset": contract["function_offset"],
        "component_function_offset": contract["component_function_offset"],
        "address": predicate_address, "file_offset": file_offset,
        "segment": segment, "call_path": list(contract["call_path"]), "calls": calls,
    }

def inspect_path_elf(raw, members, mode):
    require(mode in ("default", "selected"), "unknown path primitives artifact role")
    require(tuple(members) == PATH_MEMBERS, "complete path primitives inspection roster differs")
    linked = Elf(raw)
    require(linked.kind in (2, 3), "path primitives artifact is not executable ELF")
    names = {symbol["name"] for symbol in linked.symbols}
    if mode == "default":
        require(not names.intersection(PATH_SYMBOLS),
                "default ELF contains path-primitives HIA symbols")
        return {"mode": mode, "native_entries_absent": True, "elf": identity(raw)}
    require("trnm_node_canonicalize_suffix_hia_v1" not in names,
            "standalone component suffix entry unexpectedly loaded in ordinary consumer")
    selected_symbols = {name: linked.symbol(name) for name in CONSUMER_PATH_SYMBOLS}
    target = linked.section(".text")
    require(target["flags"] & 4 and not target["flags"] & 1,
            "path primitives text section is not executable read-only")
    rows = []
    for name in CONSUMER_PATH_MEMBERS:
        expected = PATH_OBJECTS[name]
        pin(members[name], (expected["object"]["bytes"], expected["object"]["sha256"]),
            "reviewed path primitives object differs: " + name)
        obj = Elf(members[name])
        text = obj.section(".text")
        group = next(group for group in PATH_GROUPS
                     if name in (group["stem"] + ".o", (group["transport"] or "") + ".o"))
        anchor = group["step_symbol"] if name in PURE_MEMBERS else group["public_symbol"]
        original = obj.symbol(anchor)
        selected = selected_symbols[anchor]
        require(original["section"] == text["index"] and 0 <= original["value"] < text["size"]
                and selected["section"] == target["index"],
                "path primitives entry section or offset differs")
        start = selected["value"] - original["value"]
        symbol_offsets = []
        for symbol_name in expected["defined_symbols"]:
            source_symbol = obj.symbol(symbol_name)
            target_symbol = selected_symbols[symbol_name]
            require(source_symbol["section"] == text["index"]
                    and target_symbol["section"] == target["index"]
                    and source_symbol["info"] & 15 == target_symbol["info"] & 15 == 2
                    and target_symbol["value"] == start + source_symbol["value"],
                    "path primitives exported entry offset differs: " + symbol_name)
            symbol_offsets.append({"name":symbol_name,"object_offset":source_symbol["value"],
                                   "linked_address":target_symbol["value"]})
        wanted = bytearray(obj.bytes(text))
        relocations = obj.relocations(text)
        rodata_record = None
        if name == RODATA_MEMBER:
            require(relocations == local_rodata_relocations(obj),
                    "path primitives local relocation contract differs")
        else:
            require(relocations == PATH_CALLS.get(name, []),
                    "path primitives HIA call relocation contract differs")
            for relocation in relocations:
                offset = relocation["offset"]
                require(wanted[offset - 1] == 0xe8, "path primitives transport CALL opcode differs")
                destination = selected_symbols[relocation["symbol"]]["value"]
                displacement = destination - 4 - (start + offset)
                require(-(1 << 31) <= displacement < (1 << 31),
                        "path primitives transport CALL exceeds signed rel32")
                struct.pack_into("<i", wanted, offset, displacement)
                relocation["resolved_target"] = destination
        require(target["address"] <= start
                and start + len(wanted) <= target["address"] + target["size"],
                "path primitives text exceeds linked executable section")
        offset = target["offset"] + start - target["address"]
        if name == RODATA_MEMBER:
            references = PATH_TRANSPORT_RODATA["getcwd_fallback"]
            targets = [start + row["offset"] + struct.unpack_from("<i", raw, offset + row["offset"])[0]
                       - row["addend"] for row in references]
            require(len(set(targets)) == 1, "path primitives local PC32 targets differ")
            rodata_start = targets[0]
            target_rodata = linked.section(".rodata")
            require(target_rodata["flags"] & 2 and not target_rodata["flags"] & (1 | 4)
                    and target_rodata["address"] <= rodata_start
                    and rodata_start + len(RODATA) <= target_rodata["address"] + target_rodata["size"],
                    "path primitives local pathname data leaves read-only section")
            rodata_offset = target_rodata["offset"] + rodata_start - target_rodata["address"]
            require(raw[rodata_offset:rodata_offset + len(RODATA)] == RODATA,
                    "path primitives linked pathname constants differ")
            rodata_segment, rodata_mapped = loaded_region(linked, rodata_start, RODATA, 4, "local pathname constants")
            rodata_record = {"address":rodata_start,"file_offset":rodata_offset,
                             "mapped_file_offset":rodata_mapped,"complete_data":identity(RODATA),
                             "segment":rodata_segment,"references":[]}
            for row in references:
                displacement = rodata_start + row["addend"] - (start + row["offset"])
                require(-(1 << 31) <= displacement < (1 << 31),
                        "path primitives local pathname reference exceeds signed rel32")
                struct.pack_into("<i", wanted, row["offset"], displacement)
                target_bytes = bytes.fromhex(row["target_bytes_hex"])
                require(row["target_offset"] == row["addend"] + 4
                        and raw[rodata_offset + row["target_offset"]:
                                rodata_offset + row["target_offset"] + len(target_bytes)] == target_bytes,
                        "path primitives local pathname target differs")
                rodata_record["references"].append({**row,"section_address":rodata_start,
                                                   "resolved_target":rodata_start + row["target_offset"]})
        require(raw[offset:offset + len(wanted)] == wanted,
                "path primitives native text differs: " + name)
        segment, mapped = loaded_region(linked, start, wanted, 5, name)
        rows.append({"member":name,"anchor":anchor,"address":start,"file_offset":offset,
                     "mapped_file_offset":mapped,"complete_text":identity(bytes(wanted)),
                     "segment":segment,"relocations":relocations,
                     "symbol_offsets":symbol_offsets,"local_rodata":rodata_record})
    require(tuple(row["member"] for row in rows) == CONSUMER_PATH_MEMBERS,
            "complete path primitives consumer inspection roster differs")
    embedded = embedded_suffix_binding(raw, members, rows)
    return {"mode":mode,"elf":identity(raw),"objects":rows,
            "archive_member_count":len(PATH_MEMBERS),"loaded_member_count":len(rows),
            "component_only_members":list(COMPONENT_ONLY_PATH_MEMBERS),
            "embedded_suffix":embedded}

def path_mutation_controls(raw, members):
    baseline = inspect_path_elf(raw, members, "selected")
    parsed = Elf(raw)
    records = []
    by_member = {row["member"]: row for row in baseline["objects"]}
    for row in baseline["objects"]:
        changed = bytearray(raw)
        offset = row["file_offset"]
        changed[offset] ^= 1
        result = exact_refusal(
            lambda data=bytes(changed): inspect_path_elf(data, members, "selected"),
            "path primitives native text differs: " + row["member"])
        records.append({"name":"complete-text-" + row["member"],
                        "mutation_offset":offset,"mutant":identity(bytes(changed)),**result})
    for name, calls in PATH_CALLS.items():
        for call in calls:
            changed = bytearray(raw)
            offset = by_member[name]["file_offset"] + call["offset"]
            changed[offset] ^= 1
            result = exact_refusal(
                lambda data=bytes(changed): inspect_path_elf(data, members, "selected"),
                "path primitives native text differs: " + name)
            records.append({"name":"resolved-call-" + name + "-" + str(call["offset"]),
                            "mutation_offset":offset,"mutant":identity(bytes(changed)),**result})
    local = by_member[RODATA_MEMBER]["local_rodata"]
    for reference in local["references"]:
        changed = bytearray(raw)
        offset = by_member[RODATA_MEMBER]["file_offset"] + reference["offset"]
        changed[offset] ^= 1
        result = exact_refusal(
            lambda data=bytes(changed): inspect_path_elf(data, members, "selected"),
            "path primitives local PC32 targets differ")
        records.append({"name":"local-PC32-" + str(reference["offset"]),
                        "mutation_offset":offset,"mutant":identity(bytes(changed)),**result})
    changed = bytearray(raw)
    offset = local["file_offset"]
    changed[offset] ^= 1
    result = exact_refusal(
        lambda: inspect_path_elf(bytes(changed), members, "selected"),
        "path primitives linked pathname constants differ")
    records.append({"name":"complete-local-pathname-constants","mutation_offset":offset,
                    "mutant":identity(bytes(changed)),**result})
    symtab = parsed.section(".symtab")
    for name in CONSUMER_PATH_SYMBOLS:
        symbol = parsed.symbol(name)
        changed = bytearray(raw)
        offset = symtab["offset"] + 24 * symbol["index"]
        struct.pack_into("<I", changed, offset, 0)
        result = exact_refusal(
            lambda data=bytes(changed): inspect_path_elf(data, members, "selected"),
            "ELF symbol missing or duplicated: " + name)
        records.append({"name":"missing-" + name,"mutation_offset":offset,
                        "mutant":identity(bytes(changed)),**result})
    result = exact_refusal(lambda: inspect_path_elf(raw, members, "default"),
                           "default ELF contains path-primitives HIA symbols")
    records.append({"name":"selected-path-primitives-elf-as-default",**result})
    mapping_cases = [
        (baseline["objects"][0]["segment"], baseline["objects"][0]["member"]),
        (local["segment"], "local pathname constants"),
    ]
    for segment, label in mapping_cases:
        changed = bytearray(raw)
        delta = 1 if segment["offset"] + segment["filesz"] + 1 <= len(raw) else -1
        require(segment["offset"] + delta >= 0, "cannot construct path primitives PT_LOAD control")
        offset = segment["header_offset"] + 8
        struct.pack_into("<Q", changed, offset, segment["offset"] + delta)
        result = exact_refusal(
            lambda data=bytes(changed): inspect_path_elf(data, members, "selected"),
            "path primitives actual PT_LOAD bytes differ: " + label)
        records.append({"name":"actual-PT_LOAD-" + label.replace(" ", "-"),
                        "mutation_offset":offset,"mutant":identity(bytes(changed)),**result})
    embedded = baseline["embedded_suffix"]
    for name, offset in (
        ("embedded-suffix-complete-predicate", embedded["file_offset"]),
        ("embedded-suffix-reachable-call", embedded["calls"][-1]["file_offset"] + 1),
    ):
        changed = bytearray(raw)
        changed[offset] ^= 1
        result = exact_refusal(
            lambda data=bytes(changed): inspect_path_elf(data, members, "selected"),
            "path primitives native text differs: node_canonicalize_step.o")
        records.append({"name": name, "mutation_offset": offset,
                        "mutant": identity(bytes(changed)), **result})
    require(len(records) == 46 and len({row["name"] for row in records}) == 46,
            "path primitives ELF negative-control roster differs")
    return {"schema":"trnm.node-initialization-current.path-primitives-elf-controls.v1",
            "status":"PASS","cases":records,"mutants_executed":0,
            "archive_member_count":12,"loaded_member_count":11,
            "embedded_suffix_reachable_call_controls":2,
            "original_elf_unchanged":identity(raw)}
