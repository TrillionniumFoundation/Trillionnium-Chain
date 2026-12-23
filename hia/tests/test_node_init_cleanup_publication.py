"""Versioned ordinary Node regression entry; original cases are retained verbatim."""
from hia.tests.node_init_test_fixtures import install_test_module as _install
_install(globals(), 'cleanup-publication')

if __name__ == "__main__":
    unittest.main()
