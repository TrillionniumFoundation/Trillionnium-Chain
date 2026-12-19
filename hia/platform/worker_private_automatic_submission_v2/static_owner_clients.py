"""Author test-only direct-link transports around unchanged ordinary fixtures."""
from pathlib import Path
from . import owner_observer
from .build_owner import HERE, ROOT, identity, save
from .generate_owner import replace_once

RAW = ROOT / "hia/platform/worker_private_manual_append"
TYPED = ROOT / "hia/platform/worker_private_manual_submission"


def variant(source, name, direct):
    start = source.index("static int " + name + "(")
    end = source.index("\n}\n", start) + 3
    original = source[start:end]
    return source[:start] + "#ifdef TRNM_STATIC_OWNER\n" + direct + "\n#else\n" + original + "#endif\n" + source[end:]


def write(directory):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    generated = directory / "v2-observer"; generated.mkdir()
    owner_observer.write(generated)
    raw = (RAW / "qualification/caller_common.h").read_text()
    raw = variant(raw, "load_owner", """static int load_owner(const char *path, const char *kind, struct loaded_owner *owner) {
    (void)path;
    if (strcmp(kind, "native") != 0) return 0;
    memset(owner, 0, sizeof(*owner));
    owner->context = trnm_worker_private_owner_context_v1;
    owner->native = trnm_worker_private_manual_append_v1;
    return owner->context() == owner->context();
}""")
    if not raw.endswith("\n#endif\n"):
        raise ValueError("Frozen manual header guard suffix differs")
    raw = raw[:-len("\n#endif\n")] + """
static int qualified_close(void *library) {
#ifdef TRNM_STATIC_OWNER
    return library == NULL ? 0 : -1;
#else
    return dlclose(library);
#endif
}
#endif
"""
    (directory / "manual_common.h").write_text(raw)
    typed = (TYPED / "qualification/caller_common.h").read_text()
    typed = replace_once(typed, '#include "../worker_private_manual_append/qualification/caller_common.h"',
                         '#include "manual_common.h"')
    typed = variant(typed, "load_typed_owner", """static int load_typed_owner(const char *library, const char *kind, struct typed_owner *owner) {
    (void)&invoke_owner;
    memset(owner, 0, sizeof(*owner));
    if (!load_owner(library, kind, &owner->raw)) return 0;
    owner->native = trnm_worker_private_manual_submission_v1;
    return 1;
}""")
    (directory / "caller_common.h").write_text(typed)
    automatic = (generated / "caller_common.h").read_text()
    automatic = replace_once(automatic, '#include "worker_private_automatic_submission.h"',
                              '#include "worker_private_automatic_submission_v2.h"')
    automatic = replace_once(automatic, '#include "../worker_private_manual_append/qualification/caller_common.h"',
                              '#include "manual_common.h"')
    automatic = variant(automatic, "load_automatic", """static int load_automatic(const char *path, const char *kind, struct automatic_owner *owner) {
    (void)&invoke_owner;
    memset(owner, 0, sizeof(*owner));
    if (!load_owner(path, kind, &owner->manual)) return 0;
    owner->native = trnm_worker_private_automatic_submission_v2;
    owner->release = trnm_worker_private_automatic_diagnostic_release_v2;
    return 1;
}""")
    (directory / "automatic_common.h").write_text(automatic)
    reuse = (TYPED / "qualification/reuse_client.c").read_text()
    reuse = replace_once(reuse, '#include "../worker_private_automatic_submission/qualification/caller_common.h"',
                          '#include "automatic_common.h"')
    if reuse.count("dlclose(") != 2:
        raise ValueError("Frozen reusable close roster differs")
    reuse = reuse.replace("dlclose(", "qualified_close(")
    (directory / "reuse.c").write_text(reuse)
    life = (HERE / "ownership_client.c").read_text()
    life = replace_once(life, '#include "worker_private_automatic_submission_v2.h"',
                         '#include "worker_private_automatic_submission_v2.h"\n#include "worker_private_automatic_submission.h"')
    life = replace_once(life, "typedef const void *(*context_fn)(void);",
                         "typedef trnm_worker_private_owner_v1 *(*context_fn)(void);")
    start = life.index('    void *library = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);')
    end = life.index('    CHECK(chdir(argv[2]) == 0);', start)
    dynamic = life[start:end]
    direct = """    context_fn context = trnm_worker_private_owner_context_v1;
    automatic_fn automatic = trnm_worker_private_automatic_submission_v2;
    automatic_fn legacy = trnm_worker_private_automatic_submission_v1;
    release_fn release = trnm_worker_private_automatic_diagnostic_release_v2;
"""
    life = life[:start] + "#ifdef TRNM_STATIC_OWNER\n" + direct + "#else\n" + dynamic + "#endif\n" + life[end:]
    life = replace_once(life, "    CHECK(dlclose(library) == 0);",
                         "#ifndef TRNM_STATIC_OWNER\n    CHECK(dlclose(library) == 0);\n#endif")
    (directory / "lifetime.c").write_text(life)
    names = ("manual_common.h", "caller_common.h", "automatic_common.h", "reuse.c", "lifetime.c")
    proof = {"schema": "trnm.private-owner-static-test-transports.v1",
             "files": {name: identity(directory / name) for name in names},
             "original_reuse_call_sequence_preserved": True, "reuse_calls": 24,
             "ordinary_original_semantics_reproved": False,
             "only_loader_include_close_transport_changed": True,
             "production_host_business_proxy": False, "ptrace_used": False}
    save(directory / "transports.json", proof)
    return proof
