"""Verify what a user gets when they open the single-file editor."""

import base64
import gzip
import json
import re
import unittest
from hashlib import sha256

from tintline.color import Role
from tintline.precision import bundle_script, portable_precision


class PrecisionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = portable_precision()

    def test_current_self_contained_build(self):
        self.assertTrue(self.html == portable_precision())
        self.assertLess(len(self.html.encode()), 230_000)
        self.assertNotIn('autocomplete="off"', self.html)
        self.assertEqual(self.html.count("data:font/woff2;base64,"), 1)
        self.assertIn("SIL OPEN FONT LICENSE", self.html)
        self.assertIn("@lezer/javascript", self.html)
        self.assertIn("MIT License", self.html)
        self.assertNotIn("<link ", self.html)
        self.assertNotIn("<script src=", self.html)
        self.assertNotIn('src="http', self.html)
        self.assertNotIn("__SCRIPT__", self.html)

    def test_only_controller_script_allowed(self):
        scripts = re.findall(r"<script>(.*?)</script>", self.html, flags=re.DOTALL)
        self.assertEqual(len(scripts), 1)
        digest = base64.b64encode(sha256(scripts[0].encode()).digest()).decode()
        self.assertIn(f"script-src 'sha256-{digest}';", self.html)
        self.assertIn("default-src 'none'", self.html)
        self.assertIn("worker-src blob:", self.html)
        self.assertNotIn("unsafe-eval", self.html)
        self.assertLess(len(scripts[0].encode()), 10_000)
        self.assertNotIn("import.meta", scripts[0])

    def test_native_editor_uses_the_export_palette(self):
        for role in Role:
            name = role.name.lower()
            self.assertIn(
                f"textarea::highlight(tl-{name}){{color:var(--tl-{name})}}", self.html
            )

    def test_examples_are_inert_and_cover_each_language(self):
        match = re.search(
            r'<script id="examples" type="application/json">([^<]+)</script>', self.html
        )
        self.assertIsNotNone(match)
        data = json.loads(match[1])
        languages = re.findall(
            r'<option value="([^"]+)"', self.html.split("</select>")[0]
        )
        self.assertEqual(list(data["samples"]), languages)
        self.assertEqual([row[0] for row in data["checks"]], languages)
        self.assertIn("<List<Stop>", data["samples"]["tsx"])

    def test_worker_program_round_trip(self):
        worker = re.search(
            r'<script id="engine" type="application/octet-stream">([^<]+)</script>',
            self.html,
        )
        self.assertIsNotNone(worker)
        packed = base64.b64decode(worker[1], validate=True)
        self.assertLess(len(packed), 100_000)
        self.assertNotIn(b"import.meta", gzip.decompress(packed))
        # Header with no filename, zero timestamp, maximum compression and neutral OS.
        self.assertEqual(packed[:10], bytes.fromhex("1f8b08000000000002ff"))
        self.assertTrue(
            gzip.decompress(packed) == bundle_script("precision-worker").encode()
        )
