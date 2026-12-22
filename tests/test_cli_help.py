import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _brain import ingest, search

import transcribe


def run_main(main, argv):
    out, err = io.StringIO(), io.StringIO()
    code = None
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class CliHelpTest(unittest.TestCase):
    def test_ingest_help_prints_usage_and_exits_cleanly(self):
        code, out, _ = run_main(ingest.main, ["--help"])
        self.assertIsNone(code)
        self.assertIn("Usage:", out)

    def test_search_help_prints_usage_instead_of_searching(self):
        code, out, _ = run_main(search.main, ["--help"])
        self.assertIsNone(code)
        self.assertIn("Usage:", out)

    def test_transcribe_help_prints_usage_and_exits_cleanly(self):
        code, out, _ = run_main(transcribe.main, ["-h"])
        self.assertIsNone(code)
        self.assertIn("Usage:", out)

    def test_ingest_missing_file_exits_2_and_names_it(self):
        code, _, err = run_main(ingest.main, ["missing.txt"])
        self.assertEqual(code, 2)
        self.assertIn("no such file: missing.txt", err)

    def test_transcribe_missing_file_exits_2_before_loading_a_model(self):
        # If main() reached the engine, the patched loader would raise instead of exiting 2.
        with mock.patch.object(transcribe, "transcribe", side_effect=AssertionError("engine reached")):
            code, _, err = run_main(transcribe.main, ["missing.m4a"])
        self.assertEqual(code, 2)
        self.assertIn("no such file: missing.m4a", err)

    def test_transcribe_missing_file_with_mistyped_extension_exits_2(self):
        # A typo in the extension must be reported as missing, not skipped as "not audio".
        with mock.patch.object(transcribe, "transcribe", side_effect=AssertionError("engine reached")):
            code, _, err = run_main(transcribe.main, ["missing.m4"])
        self.assertEqual(code, 2)
        self.assertIn("no such file: missing.m4", err)
        self.assertNotIn("skip (not audio)", err)

    def test_transcribe_existing_non_audio_file_is_still_skipped(self):
        with tempfile.TemporaryDirectory(prefix="v2b-cli-") as tmp:
            note = Path(tmp) / "notes.txt"
            note.write_text("not audio", encoding="utf-8")
            with mock.patch.object(transcribe, "transcribe", side_effect=AssertionError("engine reached")):
                code, _, err = run_main(transcribe.main, [str(note)])
        self.assertIsNone(code)
        self.assertIn("skip (not audio)", err)

    def test_transcribe_checks_every_path_before_the_first_transcription(self):
        with tempfile.TemporaryDirectory(prefix="v2b-cli-") as tmp:
            real = Path(tmp) / "real.m4a"
            real.write_bytes(b"")
            with mock.patch.object(transcribe, "transcribe", side_effect=AssertionError("engine reached")):
                code, _, err = run_main(transcribe.main, [str(real), "missing.m4"])
            self.assertEqual(code, 2)
            self.assertFalse(real.with_suffix(".txt").exists())
        self.assertIn("no such file: missing.m4", err)


if __name__ == "__main__":
    unittest.main()
