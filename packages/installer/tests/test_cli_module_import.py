import subprocess
import sys
import unittest
from pathlib import Path


class CliModuleImportTests(unittest.TestCase):
    def test_cli_test_module_imports_without_extra_pythonpath(self):
        repo_root = Path(__file__).resolve().parents[3]
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "import importlib; importlib.import_module('packages.installer.tests.test_cli')",
            ],
            capture_output=True,
            text=True,
            cwd=repo_root,
        )

        self.assertEqual(result.returncode, 0, msg=result.stderr or result.stdout)


if __name__ == "__main__":
    unittest.main()
