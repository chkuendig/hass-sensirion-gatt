"""Marketplace packaging and explicit authorization contract."""

import ast
import json
from pathlib import Path
import struct
import unittest

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "sensirion_gadget"


class ReleaseContractTests(unittest.TestCase):
    def test_manifest(self):
        manifest = json.loads((COMPONENT / "manifest.json").read_text())
        metadata = json.loads((ROOT / "hacs.json").read_text())
        self.assertEqual(manifest["domain"], COMPONENT.name)
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+$")
        self.assertTrue(manifest["config_flow"])
        self.assertTrue(metadata["name"])
        self.assertTrue((COMPONENT / "translations/en.json").is_file())

    def test_brand_sizes(self):
        for name, size in (("icon.png", 256), ("icon@2x.png", 512)):
            with self.subTest(name=name):
                data = (COMPONENT / "brand" / name).read_bytes()
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(struct.unpack(">II", data[16:24]), (size, size))

    def test_recalibration_has_no_default_authorization_value(self):
        node = ast.parse((COMPONENT / "__init__.py").read_text())
        fields = [
            n for n in ast.walk(node)
            if isinstance(n, ast.Call) and n.args
            and isinstance(n.args[0], ast.Constant)
            and n.args[0].value == "verification_code"
        ]
        self.assertEqual(len(fields), 1)
        self.assertIsInstance(fields[0].func, ast.Attribute)
        self.assertEqual(fields[0].func.attr, "Required")
        self.assertFalse(any(k.arg == "default" for k in fields[0].keywords))


if __name__ == "__main__":
    unittest.main()
