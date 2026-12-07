from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import season29_mega_master_calibration as calibration


class CalibrationOutputTests(unittest.TestCase):
    def assert_output_refused(self, output):
        stderr = StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as error:
            calibration.main(["--out", str(output)])
        self.assertEqual(error.exception.code, 2)
        self.assertIn(f"output already exists: {output}", stderr.getvalue())
        self.assertIn("--overwrite", stderr.getvalue())

    def test_existing_output_requires_explicit_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.json"
            output.write_bytes(b"original report")
            with patch.object(calibration, "evaluate", return_value={"result": 1}) as evaluate:
                self.assert_output_refused(output)
                evaluate.assert_not_called()
                self.assertEqual(output.read_bytes(), b"original report")

                calibration.main(["--out", str(output), "--overwrite"])
                evaluate.assert_called_once()
                self.assertEqual(output.read_bytes(), b'{\n  "result": 1\n}\n')

    def test_output_created_during_evaluation_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.json"

            def evaluate(**kwargs):
                output.write_bytes(b"concurrent report")
                return {"result": 1}

            with patch.object(calibration, "evaluate", side_effect=evaluate):
                self.assert_output_refused(output)
            self.assertEqual(output.read_bytes(), b"concurrent report")
