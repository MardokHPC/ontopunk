"""Unit tests for anchor syntax, hashing and symbol resolution (core.anchors)."""

from __future__ import annotations

import hashlib
import unittest

from ontopunk.core import anchors


class HashTests(unittest.TestCase):
    def test_hash_is_sha256_prefix_over_lf_normalized_bytes(self):
        data = b"first line\nsecond line\n"
        expected = hashlib.sha256(data).hexdigest()[:12]
        self.assertEqual(anchors.hash_bytes(data), expected)
        self.assertRegex(anchors.hash_bytes(data), r"^[0-9a-f]{12}$")

    def test_crlf_and_lf_hash_equal(self):
        lf = b"def f():\n    return 1\n"
        crlf = lf.replace(b"\n", b"\r\n")
        self.assertEqual(anchors.hash_bytes(lf), anchors.hash_bytes(crlf))
        self.assertEqual(anchors.normalize_lf(crlf), lf)

    def test_lone_cr_not_normalized(self):
        lf = b"a\nb\n"
        lone = b"a\rb\n"
        self.assertNotEqual(anchors.hash_bytes(lf), anchors.hash_bytes(lone))


class AnchorGrammarTests(unittest.TestCase):
    def test_valid_anchors(self):
        cases = [
            ("src/a.py", "src/a.py", None),
            ("src/a.py#Name", "src/a.py", "Name"),
            ("src/a.py#Outer.inner", "src/a.py", "Outer.inner"),
            ("docs/my file.md", "docs/my file.md", None),
            ("src/_private.py#_helper", "src/_private.py", "_helper"),
            ("README.md", "README.md", None),
            ("src/a=b.py#x", "src/a=b.py", "x"),
        ]
        for text, path, symbol in cases:
            with self.subTest(text=text):
                parsed = anchors.parse_anchor(text)
                self.assertEqual(parsed.text, text)
                self.assertEqual(parsed.path, path)
                self.assertEqual(parsed.symbol, symbol)

    def test_invalid_anchors_and_reasons(self):
        cases = [
            ("/abs.py", "leading slash"),
            ("../up.py", "dot segment"),
            ("src/./a.py", "dot segment"),
            ("src\\a.py", "backslash"),
            ("C" + ":/src/a.py", "colon in path"),
            ("src//a.py", "empty path segment"),
            ("src/a.py/", "empty path segment"),
            ("#Name", "empty path"),
            ("src/a.py#", "empty symbol"),
            ("src/a.py#1bad", "invalid symbol"),
            ("src/a.py#a-b", "invalid symbol"),
            ("src/a.py#A.B.C", "invalid symbol"),
            ("src/a.py#A..B", "invalid symbol"),
            ("src/a.py#A#B", "invalid symbol"),
            ("src/a.py#.A", "invalid symbol"),
            ("src/a.py#A.", "invalid symbol"),
            ("", "empty anchor"),
        ]
        for text, reason in cases:
            with self.subTest(text=text):
                with self.assertRaises(ValueError) as raised:
                    anchors.parse_anchor(text)
                self.assertIn(reason, str(raised.exception))

    def test_control_character_rejected(self):
        with self.assertRaises(ValueError) as raised:
            anchors.parse_anchor("src/a\tb.py")
        self.assertIn("control character", str(raised.exception))
        with self.assertRaises(ValueError):
            anchors.parse_anchor("src/a\x01b.py")


class SymbolResolutionTests(unittest.TestCase):
    MODULE = (
        "import os\n"
        "\n"
        "TOP = 1\n"
        "PAIR = OTHER = 2\n"
        "TYPED: int = 3\n"
        "\n"
        "class Outer:\n"
        "    LIMIT = 10\n"
        "    LABEL: str = 'x'\n"
        "\n"
        "    class Inner:\n"
        "        def deep(self):\n"
        "            return 1\n"
        "\n"
        "    def method(self):\n"
        "        local_name = 1\n"
        "        return local_name\n"
        "\n"
        "    async def fetch(self):\n"
        "        return 1\n"
        "\n"
        "def module_function():\n"
        "    return 2\n"
        "\n"
        "async def async_function():\n"
        "    return 3\n"
    )

    def resolves(self, symbol, text=None, path="src/mod.py"):
        data = (text if text is not None else self.MODULE).encode("utf-8")
        return anchors.symbol_resolves(path, data, symbol)

    def test_python_ast_resolution(self):
        self.assertTrue(self.resolves("module_function"))
        self.assertTrue(self.resolves("async_function"))
        self.assertTrue(self.resolves("Outer"))
        self.assertTrue(self.resolves("Outer.method"))
        self.assertTrue(self.resolves("Outer.fetch"))
        self.assertTrue(self.resolves("Outer.Inner"))
        self.assertTrue(self.resolves("Outer.LIMIT"))
        self.assertTrue(self.resolves("Outer.LABEL"))
        self.assertTrue(self.resolves("TOP"))
        self.assertTrue(self.resolves("PAIR"))
        self.assertTrue(self.resolves("OTHER"))
        self.assertTrue(self.resolves("TYPED"))

    def test_python_ast_rejects_absent_and_wrong_level(self):
        self.assertFalse(self.resolves("missing"))
        self.assertFalse(self.resolves("Outer.missing"))
        self.assertFalse(self.resolves("module_function.inner"))
        self.assertFalse(self.resolves("Outer.local_name"))
        self.assertFalse(self.resolves("Inner.deep"))
        self.assertTrue(self.resolves("Outer.Inner.deep"))
        self.assertFalse(self.resolves("os"))
        self.assertFalse(self.resolves("Outer.Inner.method"))

    def test_python_names_in_comments_or_strings_do_not_resolve(self):
        text = "def real():\n    return 1\n\n# fake_name in a comment\nTEXT = 'other_name'\n"
        self.assertTrue(self.resolves("real", text=text))
        self.assertFalse(self.resolves("fake_name", text=text))
        self.assertFalse(self.resolves("other_name", text=text))

    def test_syntax_error_falls_back_to_word_boundary(self):
        broken = "def broken(:\n    # keep my_name here\n    x = other_name\n"
        self.assertTrue(self.resolves("my_name", text=broken))
        self.assertTrue(self.resolves("Outer.other_name", text=broken))
        self.assertFalse(self.resolves("my", text=broken))
        self.assertFalse(self.resolves("name", text=broken))

    def test_word_boundary_fallback_for_other_languages(self):
        text = "// apply refund\nconst apply = 1;\nfunction applyExtra() {}\n"
        self.assertTrue(self.resolves("apply", text=text, path="src/x.js"))
        self.assertTrue(self.resolves("Ledger.apply", text=text, path="src/x.js"))
        self.assertTrue(self.resolves("applyExtra", text=text, path="src/x.ts"))
        self.assertFalse(self.resolves("applyE", text=text, path="src/x.js"))
        self.assertFalse(self.resolves("missing", text=text, path="src/x.go"))
        self.assertFalse(self.resolves("app", text=text, path="src/x.js"))

    def test_non_utf8_binary_never_resolves_symbol(self):
        data = b"\xff\xfe\x00apply\x00"
        self.assertFalse(anchors.symbol_resolves("src/blob.bin", data, "apply"))
        self.assertFalse(anchors.symbol_resolves("src/blob.py", data, "apply"))

    def test_python_null_byte_falls_back(self):
        data = b"def broken(:\x00\nname_here = 1\n"
        self.assertTrue(anchors.symbol_resolves("src/mod.py", data, "name_here"))


if __name__ == "__main__":
    unittest.main()
