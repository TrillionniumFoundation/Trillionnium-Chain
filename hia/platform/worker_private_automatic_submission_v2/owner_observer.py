"""Test-only routing of the frozen complete-operation observer to the v2 ABI."""
from pathlib import Path
from hia.platform.worker_private_automatic_submission import build as v1
from .generate_owner import replace_once

CAPTURE = """
        if (auto_word(result, 312) != 0) return 0;
        if (*status == ((UINT64_C(3) << 32) | 9)) {
            uint64_t address = auto_word(result, 280), mapped = auto_word(result, 288);
            uint64_t bytes = auto_word(result, 296), tag = auto_word(result, 304);
            if (!address || mapped < 320 || bytes < 320 || bytes > mapped ||
                tag != UINT64_C(0x32304e574f444157)) return 0;
            const unsigned char *diagnostic = (const unsigned char *)(uintptr_t)address;
            if (auto_word(diagnostic, 0) != UINT64_C(0x3230305344524157) ||
                auto_word(diagnostic, 8) != bytes) return 0;
            FILE *retained = fopen("../owned-diagnostic.raw", "wb");
            if (!retained) return 0;
            int okay = fwrite(result, 1, 320, retained) == 320 &&
                       fwrite(diagnostic, 1, (size_t)bytes, retained) == bytes;
            if (fclose(retained) != 0 || !okay) return 0;
        } else {
            for (size_t at = 280; at < 312; ++at) if (result[at]) return 0;
        }
        if (owner->release(result) != 0 || owner->release(result) != 0) return 0;
        for (size_t at = 280; at < 320; ++at) if (result[at]) return 0;
        /* Normalize only the observed transport version after checking the
         * actual v2 result, retaining the diagnostic, and executing release.
         * This allows the unchanged v1 semantic/file observer to compare the
         * same full original function. No production output is substituted. */
        auto_put(result, 0, UINT64_C(0x31304f5455415057));
        auto_put(result, 8, 1);
"""


def write(directory):
    directory = Path(directory)
    source = (v1.HERE / "qualification/caller_common.h").read_text()
    source = replace_once(source, "    automatic_native_fn native;\n",
                          "    automatic_native_fn native;\n"
                          "    uint64_t (*release)(unsigned char *);\n")
    source = replace_once(source, '"trnm_worker_private_automatic_submission_v1"',
                          '"trnm_worker_private_automatic_submission_v2"')
    source = replace_once(source,
        "    if (strcmp(kind, \"native\") == 0) memcpy(&owner->native, &symbol, sizeof(owner->native));\n",
        """    if (strcmp(kind, "native") == 0) {
        memcpy(&owner->native, &symbol, sizeof(owner->native));
        void *release = dlsym(owner->manual.library, "trnm_worker_private_automatic_diagnostic_release_v2");
        if (release == NULL) return 0;
        memcpy(&owner->release, &release, sizeof(owner->release));
    }
""")
    source = replace_once(source,
        "auto_word(result, 0) != UINT64_C(0x31304f5455415057) || auto_word(result, 8) != 1",
        "auto_word(result, 0) != UINT64_C(0x32304f5455415057) || auto_word(result, 8) != 2")
    source = replace_once(source,
        "        for (size_t at = 280; at < 320; ++at) if (result[at]) return 0;\n", CAPTURE)
    (directory / "caller_common.h").write_text(source)
    for name in ("caller.c", "reuse_client.c", "thread_client.c"):
        (directory / name).write_bytes((v1.HERE / "qualification" / name).read_bytes())
    return directory / "caller.c"
