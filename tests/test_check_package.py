"""What the release may publish: this extension plus the pro/ folder, and nothing else changed."""
import json
import os
import sys
import tempfile
import unittest
import zipfile

VSCODE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vscode")
sys.path.insert(0, os.path.join(VSCODE, "scripts"))

import check_package  # noqa: E402


class CheckPackageTest(unittest.TestCase):
    def check(self, changes=None):
        with open(os.path.join(VSCODE, "package.json"), "rb") as f:
            manifest = json.loads(f.read().decode("utf-8"))
        with open(os.path.join(VSCODE, "media", "siren.svg"), "rb") as f:
            icon = f.read()
        files = {"package.json": json.dumps(manifest), "media/siren.svg": icon, "pro/out/extension.js": "//"}
        files.update(changes or {})
        with tempfile.TemporaryDirectory() as folder:
            package = os.path.join(folder, "siren.vsix")
            with zipfile.ZipFile(package, "w") as vsix:
                for name, content in files.items():
                    if content is not None:
                        vsix.writestr("extension/" + name, content)
            return list(check_package.problems(package))

    def test_this_extension_plus_siren_pro(self):
        self.assertEqual(self.check(), [])

    def test_a_changed_or_unknown_file_is_refused(self):
        self.assertEqual(len(self.check({"media/siren.svg": "<svg/>"})), 1)
        self.assertEqual(len(self.check({"out/other.js": "//"})), 1)

    def test_another_version_or_no_siren_pro_is_refused(self):
        self.assertEqual(len(self.check({"pro/out/extension.js": None})), 1)
        other = json.dumps({"name": "siren", "publisher": "alebona", "version": "0.0.1", "main": "./out/extension.js"})
        self.assertEqual(len(self.check({"package.json": other})), 1)


if __name__ == "__main__":
    unittest.main()
