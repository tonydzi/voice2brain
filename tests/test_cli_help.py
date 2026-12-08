import contextlib
import io
import unittest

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
        code, _, err = run_main(transcribe.main, ["missing.m4a"])
        self.assertEqual(code, 2)
        self.assertIn("no such file: missing.m4a", err)


if __name__ == "__main__":
    unittest.main()
