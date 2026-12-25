import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from doctor import inspect, libraries, vulkan


class Steam(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.apps = self.root / "steamapps"
        self.apps.mkdir()

    def test_duplicate(self):
        (self.apps / "libraryfolders.vdf").write_text(
            f'"path" "{self.root}"\n"path" "/other drive"'
        )
        self.assertEqual(
            list(libraries([self.root, self.root])), [self.root, Path("/other drive")]
        )

    def test_missing(self):
        self.assertEqual(inspect([self.root], "4")[-1]["level"], "WARN")

    def test_prefix(self):
        (self.apps / "appmanifest_4.acf").write_text('"installdir" "Example"')
        (self.apps / "common/Example").mkdir(parents=True)
        prefix = self.apps / "compatdata/4/pfx"
        (prefix / "drive_c").mkdir(parents=True)
        self.assertEqual(inspect([self.root], "4")[-1]["level"], "WARN")
        (prefix / "system.reg").touch()
        self.assertEqual(inspect([self.root], "4")[-1]["level"], "OK")

    @patch("doctor.subprocess.run")
    def test_software(self, run):
        run.return_value.returncode = 0
        run.return_value.stdout = "deviceName = llvmpipe"
        self.assertEqual(vulkan()[0], "WARN")
