#!/usr/bin/env python3
"""Read-only technical preflight of one local IRCC upload directory.

Size caps are inclusive and supplied by the caller from the real account.
This checks local bytes, not server uploads, Adobe validation or eligibility.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None


def positive_integer(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be a positive byte count")
    return number


def inspect_file(path: Path, allowed: set[str], max_bytes: int | None) -> dict:
    item = {"filename": path.name, "errors": []}
    if path.is_symlink():
        item["errors"].append("symbolic_link_requires_review")
        return item
    try:
        item["bytes"] = path.stat().st_size
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            header = stream.read(8)
            digest.update(header)
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        item["sha256"] = digest.hexdigest()
        if item["bytes"] == 0:
            item["errors"].append("empty_file")
        if max_bytes is not None and item["bytes"] > max_bytes:
            item["errors"].append("exceeds_supplied_size_limit")
        if path.suffix.lower() not in allowed:
            item["errors"].append("extension_not_in_supplied_allowlist")
        if path.suffix.lower() == ".pdf":
            if not header.startswith(b"%PDF-"):
                item["errors"].append("missing_pdf_header")
                item["pdf_structure_checked"] = False
            elif PdfReader is None:
                item["pdf_structure_checked"] = False
                item["pdf_structure_note"] = "pypdf_not_installed"
            else:
                try:
                    reader = PdfReader(path, strict=False)
                    item["encrypted"] = reader.is_encrypted
                    opens_without_password = not reader.is_encrypted or bool(reader.decrypt(""))
                    item["opens_without_password"] = opens_without_password
                    if not opens_without_password:
                        item["pdf_structure_checked"] = False
                        item["errors"].append("pdf_open_password_required")
                    else:
                        root = reader.trailer["/Root"]
                        acro_ref = root.get("/AcroForm")
                        acro = acro_ref.get_object() if acro_ref else {}
                        item["xfa_present"] = bool(acro.get("/XFA"))
                        item["static_pdf_page_count"] = len(reader.pages)
                        item["acroform_field_count"] = len(reader.get_fields() or {})
                        item["pdf_structure_checked"] = True
                        if item["xfa_present"]:
                            item["review_note"] = (
                                "Static page count may not reflect displayed XFA pages; "
                                "check the actual form in desktop Adobe Reader."
                            )
                except Exception as error:
                    item["pdf_structure_checked"] = False
                    item["errors"].append("pdf_structure_read_failed")
                    item["pdf_error_type"] = type(error).__name__
    except OSError as error:
        item["errors"].append("file_read_failed")
        item["read_error_type"] = type(error).__name__
    return item


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--max-bytes", type=positive_integer, help="inclusive cap from the actual account")
    parser.add_argument(
        "--allowed-ext", default=".pdf,.jpg,.png,.doc,.tiff",
        help="comma-separated actual account extensions; default is the 2026-12 Secure Account snapshot",
    )
    parser.add_argument("--json-out", type=Path, help="optional local report, outside original uploads")
    args = parser.parse_args()
    directory = args.directory.expanduser().resolve()
    if not directory.is_dir():
        parser.error("directory does not exist or is not a directory")
    allowed = {ext.strip().lower() for ext in args.allowed_ext.split(",") if ext.strip()}
    if not allowed or any(not ext.startswith(".") for ext in allowed):
        parser.error("--allowed-ext must contain extensions such as .pdf,.jpg")
    metadata = {".md", ".json", ".sha256", ".txt"}
    files, ignored, subdirectories = [], [], []
    for path in sorted(directory.iterdir()):
        if path.name == ".DS_Store":
            ignored.append(path.name)
        elif path.is_symlink():
            files.append(inspect_file(path, allowed, args.max_bytes))
        elif path.is_dir():
            subdirectories.append(path.name)
        elif path.suffix.lower() in metadata:
            ignored.append(path.name)
        elif path.is_file():
            files.append(inspect_file(path, allowed, args.max_bytes))
    incomplete = []
    if args.max_bytes is None:
        incomplete.append("actual_account_size_limit_not_supplied")
    if subdirectories:
        incomplete.append("subdirectories_not_inspected")
    if any(item.get("pdf_structure_note") == "pypdf_not_installed" for item in files):
        incomplete.append("pdf_structure_not_checked_without_pypdf")
    errors = sum(len(item["errors"]) for item in files)
    if not files:
        incomplete.append("no_upload_candidates_found")
    status = "failed" if errors else ("incomplete" if incomplete else "no_detected_technical_errors")
    report = {
        "scope": "local_technical_preflight_only",
        "directory": str(directory),
        "technical_check_status": status,
        "max_bytes_inclusive": args.max_bytes,
        "allowed_extensions": sorted(allowed),
        "file_count": len(files),
        "error_count": errors,
        "incomplete_checks": incomplete,
        "ignored_local_metadata": ignored,
        "skipped_subdirectories": subdirectories,
        "files": files,
        "requires_separate_review": [
            "actual_account_checklist_and_upload_state",
            "document_content_translation_photo_and_signatures",
            "desktop_Adobe_validation_of_applicable_forms",
        ],
    }
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.json_out:
        destination = args.json_out.expanduser().resolve()
        if destination.suffix.lower() != ".json":
            parser.error("--json-out must end in .json")
        if destination.is_relative_to(directory):
            parser.error("save the report outside the original upload directory")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return 1 if errors else (2 if incomplete else 0)


if __name__ == "__main__":
    raise SystemExit(main())
