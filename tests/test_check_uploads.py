"""Behavior checks; fixtures contain no applicant data."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

try:
    from pypdf import PdfWriter
except ImportError:
    PdfWriter = None


SCRIPT = Path(__file__).resolve().parents[1] / "skills/canada-visitor-visa/scripts/check_uploads.py"


class UploadPreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.uploads = self.root / "uploads"
        self.uploads.mkdir()

    def run_check(self, *args, without_site=False):
        command = [sys.executable]
        if without_site:
            command.append("-S")
        result = subprocess.run(
            [*command, str(SCRIPT), str(self.uploads), *args],
            capture_output=True, text=True,
        )
        report = json.loads(result.stdout) if result.stdout.startswith("{") else None
        return result, report

    def test_cap_boundary_and_one_byte_over(self):
        (self.uploads / "example.doc").write_bytes(b"size fixture")
        result, report = self.run_check("--max-bytes", "12")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(report["files"][0]["bytes"], 12)
        result, report = self.run_check("--max-bytes", "11")
        self.assertEqual(result.returncode, 1)
        self.assertIn("exceeds_supplied_size_limit", report["files"][0]["errors"])

    def test_missing_account_limit_is_incomplete(self):
        (self.uploads / "example.doc").write_bytes(b"fixture")
        result, report = self.run_check()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(report["technical_check_status"], "incomplete")

    def test_zip_is_not_an_upload_document(self):
        with zipfile.ZipFile(self.uploads / "all.zip", "w") as archive:
            archive.writestr("example.txt", "fixture")
        result, report = self.run_check("--max-bytes", "4000000")
        self.assertEqual(result.returncode, 1)
        self.assertIn("extension_not_in_supplied_allowlist", report["files"][0]["errors"])

    def test_empty_file_fails(self):
        (self.uploads / "empty.pdf").touch()
        result, report = self.run_check("--max-bytes", "4000000")
        self.assertEqual(result.returncode, 1)
        self.assertIn("empty_file", report["files"][0]["errors"])

    def test_report_cannot_modify_original_directory(self):
        (self.uploads / "example.doc").write_bytes(b"fixture")
        output = self.uploads / "report.json"
        result, _ = self.run_check("--max-bytes", "4000000", "--json-out", str(output))
        self.assertEqual(result.returncode, 2)
        self.assertFalse(output.exists())

    def test_nested_files_are_not_silently_claimed_checked(self):
        (self.uploads / "nested").mkdir()
        (self.uploads / "example.doc").write_bytes(b"fixture")
        result, report = self.run_check("--max-bytes", "4000000")
        self.assertEqual(result.returncode, 2)
        self.assertIn("subdirectories_not_inspected", report["incomplete_checks"])

    @unittest.skipUnless(PdfWriter, "pypdf is optional")
    def test_corrupt_pdf_fails(self):
        (self.uploads / "broken.pdf").write_bytes(b"%PDF-1.7\ninvalid\n")
        result, report = self.run_check("--max-bytes", "4000000")
        self.assertEqual(result.returncode, 1)
        self.assertIn("pdf_structure_read_failed", report["files"][0]["errors"])

    @unittest.skipUnless(PdfWriter, "pypdf is optional")
    def test_permission_protected_pdf_opens_and_stays_unchanged(self):
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        writer.encrypt(user_password="", owner_password="fixture-owner")
        pdf = self.uploads / "permission-protected.pdf"
        writer.write(pdf)
        before = hashlib.sha256(pdf.read_bytes()).hexdigest()
        result, report = self.run_check("--max-bytes", "4000000")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(report["files"][0]["encrypted"])
        self.assertTrue(report["files"][0]["opens_without_password"])
        self.assertEqual(hashlib.sha256(pdf.read_bytes()).hexdigest(), before)

    @unittest.skipUnless(PdfWriter, "pypdf is optional")
    def test_open_password_is_distinguished(self):
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        writer.encrypt(user_password="fixture-open-password", owner_password="fixture-owner")
        writer.write(self.uploads / "password-required.pdf")
        result, report = self.run_check("--max-bytes", "4000000")
        self.assertEqual(result.returncode, 1)
        self.assertIn("pdf_open_password_required", report["files"][0]["errors"])

    @unittest.skipUnless(PdfWriter, "pypdf is optional")
    def test_missing_pdf_library_is_not_a_false_pass(self):
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        writer.write(self.uploads / "example.pdf")
        result, report = self.run_check("--max-bytes", "4000000", without_site=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(report["files"][0]["pdf_structure_note"], "pypdf_not_installed")


if __name__ == "__main__":
    unittest.main()
