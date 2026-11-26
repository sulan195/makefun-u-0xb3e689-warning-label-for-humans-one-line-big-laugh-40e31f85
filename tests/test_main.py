# SPDX-License-Identifier: MIT
"""Tests for the warning-label entry (main.py).

Covers the gate (1-160 UTF-8 chars, not whitespace-only), the exact
output bytes (no trailing newline), determinism, the output-dir
contract, and the 10 edge cases from Fase 2.
"""

import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import main as entry


class TestLine(unittest.TestCase):
    def test_line_length(self):
        self.assertEqual(len(entry.LINE), 86)
        self.assertLessEqual(len(entry.LINE), entry.MAX_CHARS)

    def test_line_is_ascii_single_line(self):
        self.assertTrue(entry.LINE.isascii())
        self.assertNotIn("\n", entry.LINE)
        self.assertNotIn("\r", entry.LINE)

    def test_line_on_subject(self):
        self.assertTrue(entry.LINE.startswith('WARNING: Do not whisper "quick question"'))
        self.assertIn("4:58 PM", entry.LINE)
        self.assertIn("Monday's 9 AM meeting", entry.LINE)
        self.assertTrue(entry.LINE.endswith("meeting."))
        self.assertNotIn("!", entry.LINE)  # deadpan label, no exclamation marks
        self.assertEqual(len(entry.LINE.encode("utf-8")), 86)


class TestValidate(unittest.TestCase):
    def test_accepts_line(self):
        entry.validate(entry.LINE)

    def test_accepts_one_char(self):
        entry.validate("x")

    def test_accepts_exactly_160(self):
        entry.validate("a" * 160)

    def test_accepts_non_ascii_utf8(self):
        entry.validate("café — ünïcode ✓")

    def test_rejects_empty(self):
        with self.assertRaises(ValueError):
            entry.validate("")

    def test_rejects_whitespace_only(self):
        for bad in ("   ", "\t", " \t "):
            with self.assertRaises(ValueError, msg=repr(bad)):
                entry.validate(bad)

    def test_rejects_over_160(self):
        with self.assertRaises(ValueError):
            entry.validate("a" * 161)

    def test_rejects_internal_newline(self):
        with self.assertRaises(ValueError):
            entry.validate("one\ntwo")

    def test_rejects_carriage_return(self):
        with self.assertRaises(ValueError):
            entry.validate("one\rtwo")

    def test_rejects_control_char(self):
        with self.assertRaises(ValueError):
            entry.validate("bell\x07rings")

    def test_rejects_c1_control(self):
        with self.assertRaises(ValueError):
            entry.validate("next\u0085line")

    def test_rejects_zero_width_space(self):
        with self.assertRaises(ValueError):
            entry.validate("zero\u200bwidth")

    def test_rejects_bom(self):
        with self.assertRaises(ValueError):
            entry.validate("\ufefflabel")

    def test_rejects_lone_surrogate(self):
        with self.assertRaises(ValueError):
            entry.validate("bad\ud800line")

    def test_rejects_braille_blank(self):
        with self.assertRaises(ValueError):
            entry.validate("blank\u2800filler")

    def test_rejects_hangul_filler(self):
        with self.assertRaises(ValueError):
            entry.validate("blank\u3164filler")

    def test_rejects_noncharacter(self):
        with self.assertRaises(ValueError):
            entry.validate("bad\uffffline")

    def test_rejects_private_use(self):
        with self.assertRaises(ValueError):
            entry.validate("bad\ue000line")

    def test_rejects_leading_trailing_space(self):
        for bad in (" padded", "padded ", " padded "):
            with self.assertRaises(ValueError, msg=repr(bad)):
                entry.validate(bad)

    def test_rejects_line_separator(self):
        with self.assertRaises(ValueError):
            entry.validate("one\u2028two")

    def test_rejects_vertical_tab(self):
        with self.assertRaises(ValueError):
            entry.validate("one\x0btwo")


class TestOutput(unittest.TestCase):
    def test_writes_exact_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, MAKEFUN_OUTPUT_DIR=tmp)
            proc = subprocess.run(
                [sys.executable, "main.py"],
                cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                env=env, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout, "")
            with open(os.path.join(tmp, "entry.txt"), "rb") as handle:
                raw = handle.read()
            self.assertEqual(raw, entry.LINE.encode("utf-8"))
            self.assertFalse(raw.endswith(b"\n"))

    def test_deterministic_two_runs(self):
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            for tmp in (tmp1, tmp2):
                env = dict(os.environ, MAKEFUN_OUTPUT_DIR=tmp)
                proc = subprocess.run(
                    [sys.executable, "main.py"], cwd=root,
                    env=env, capture_output=True, text=True,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(os.path.join(tmp1, "entry.txt"), "rb") as handle:
                first = handle.read()
            with open(os.path.join(tmp2, "entry.txt"), "rb") as handle:
                second = handle.read()
            self.assertEqual(first, second)

    def test_creates_missing_output_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            nested = os.path.join(tmp, "a", "b")
            env = dict(os.environ, MAKEFUN_OUTPUT_DIR=nested)
            proc = subprocess.run(
                [sys.executable, "main.py"],
                cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                env=env, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(os.path.isfile(os.path.join(nested, "entry.txt")))

    def test_empty_output_dir_env_falls_back(self):
        old = os.environ.get("MAKEFUN_OUTPUT_DIR")
        try:
            os.environ["MAKEFUN_OUTPUT_DIR"] = ""
            self.assertEqual(entry.output_dir(), "/output")
        finally:
            if old is None:
                os.environ.pop("MAKEFUN_OUTPUT_DIR", None)
            else:
                os.environ["MAKEFUN_OUTPUT_DIR"] = old

    def test_whitespace_output_dir_env_falls_back(self):
        old = os.environ.get("MAKEFUN_OUTPUT_DIR")
        try:
            os.environ["MAKEFUN_OUTPUT_DIR"] = "   "
            self.assertEqual(entry.output_dir(), "/output")
        finally:
            if old is None:
                os.environ.pop("MAKEFUN_OUTPUT_DIR", None)
            else:
                os.environ["MAKEFUN_OUTPUT_DIR"] = old

    def test_overwrite_shrinks_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "entry.txt")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("x" * 200)
            env = dict(os.environ, MAKEFUN_OUTPUT_DIR=tmp)
            proc = subprocess.run(
                [sys.executable, "main.py"],
                cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                env=env, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(path, "rb") as handle:
                raw = handle.read()
            self.assertEqual(raw, entry.LINE.encode("utf-8"))
            self.assertEqual(len(raw), 86)

    def test_no_temp_files_left(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, MAKEFUN_OUTPUT_DIR=tmp)
            proc = subprocess.run(
                [sys.executable, "main.py"],
                cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                env=env, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(os.listdir(tmp), ["entry.txt"])

    def test_failed_write_leaves_no_partial_file(self):
        import unittest.mock as mock

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("builtins.open", side_effect=OSError("simulated disk failure")):
                with mock.patch.dict(os.environ, {"MAKEFUN_OUTPUT_DIR": tmp}):
                    self.assertEqual(entry.main(), 1)
            self.assertEqual(os.listdir(tmp), [])

    def test_entry_is_world_readable(self):
        # Regression test for the round-1 run_completes rejection: the
        # atomic-write version left entry.txt at mode 0600 (mkstemp),
        # unreadable to the grader's scorer running as another user.
        import stat

        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, MAKEFUN_OUTPUT_DIR=tmp)
            proc = subprocess.run(
                [sys.executable, "main.py"],
                cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                env=env, capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            mode = stat.S_IMODE(os.stat(os.path.join(tmp, "entry.txt")).st_mode)
            self.assertEqual(mode, 0o644)
            self.assertTrue(mode & stat.S_IRGRP)
            self.assertTrue(mode & stat.S_IROTH)


if __name__ == "__main__":
    unittest.main()
