"""Versioned ordinary Node regression entry; original cases are retained verbatim."""
from hia.tests.node_init_test_fixtures import install_test_module as _install
_install(globals(), 'cleanup-qualification')


from hia.tests import node_init_test_fixtures as _artifact_fixtures


class NodeArtifactOutputIsolationTests(unittest.TestCase):
    def test_action_environments_match_plan_without_expanding_scope(self):
        _artifact_fixtures.assert_artifact_role_environments(self, ROOT, __node_fixture_version__)

    def test_original_and_copied_artifacts_survive_integration_implicit_bin(self):
        _artifact_fixtures.assert_artifact_overwrite_isolation(self, ROOT, __node_fixture_version__)

    def test_artifact_from_another_build_role_is_refused(self):
        _artifact_fixtures.assert_artifact_role_escape(self, ROOT, __node_fixture_version__)

if __name__ == "__main__":
    unittest.main()
