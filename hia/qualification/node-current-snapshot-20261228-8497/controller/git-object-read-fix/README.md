# Immutable Git object reads in the new current Node controller

This two-file delta explicitly sets GIT_NO_REPLACE_OBJECTS=1 in the new successor's shared Git environment. Both recursive tree reads and streaming blob reads use that environment. This prevents a local replace ref from substituting a descendant tree while the root tree identifier stays unchanged.

The new regression constructs a real isolated bare Git repository, original and replacement blobs, two descendant trees, and a parent tree. Ordinary reads demonstrate that actual tree and blob replacements take effect. The controller must still return the original recursive tree listing and original committed blob bytes, even with a caller GIT_NO_REPLACE_OBJECTS=0. The test verifies that the replacement refs remain intact, proving that reads did not delete or mutate repository state.

All 13 focused controls passed. The previous controller is recovered byte-for-byte by reversing one exact environment line. The previous twelve test methods and every other byte of that test module remain unchanged after removing the one new function. The old 4fa modules, original source pins, full 44+20 command roster and product bodies, and the 52 retained historical tests remain untouched. This change does not claim native execution or whole Node qualification. The actual 52-test historical proof from the prior handoff remains an independent historical result; it was not rerun for this environment-only fix.

Both delivered files are 0644. Source.diff and the manifest give the full reviewed delta, complete source identities, before pins, and test evidence. The unchanged controller README remains in the earlier three-file handoff.
