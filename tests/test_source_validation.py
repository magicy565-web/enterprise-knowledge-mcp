import pytest

from app.services.source_service import (
    UploadTooLargeError,
    UploadValidationError,
    validate_upload,
)


def test_valid_pdf_is_accepted():
    filename, content_type = validate_upload(
        "catalog.pdf",
        "application/pdf",
        b"%PDF-1.7\nexample",
    )
    assert filename == "catalog.pdf"
    assert content_type == "application/pdf"


def test_pdf_extension_with_wrong_signature_is_rejected():
    with pytest.raises(UploadValidationError, match="signature"):
        validate_upload("catalog.pdf", "application/pdf", b"not a pdf")


def test_unsupported_extension_is_rejected():
    with pytest.raises(UploadValidationError, match="not supported"):
        validate_upload("payload.exe", "application/octet-stream", b"MZ")


def test_oversized_upload_is_rejected(monkeypatch):
    monkeypatch.setattr("app.services.source_service.settings.max_upload_bytes", 4)
    with pytest.raises(UploadTooLargeError):
        validate_upload("catalog.txt", "text/plain", b"12345")


def test_path_components_are_removed_from_filename():
    filename, _ = validate_upload(
        "../../catalog.pdf",
        "application/pdf",
        b"%PDF-1.7\nexample",
    )
    assert filename == "catalog.pdf"
