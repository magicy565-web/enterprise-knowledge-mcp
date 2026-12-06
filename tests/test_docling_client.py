from unittest.mock import MagicMock

import httpx
import pytest

from app.services.docling_client import DoclingClient, DoclingConversionError


def _client_response(payload, status_code=200):
    request = httpx.Request("POST", "http://docling:5001/v1/convert/file")
    return httpx.Response(status_code, request=request, json=payload)


def test_docling_client_uses_supported_sync_file_endpoint(monkeypatch):
    response = _client_response(
        {
            "document": {
                "filename": "catalog.pdf",
                "md_content": "# Catalog",
                "json_content": {"schema_name": "DoclingDocument"},
            },
            "status": "success",
        }
    )
    fake = MagicMock()
    fake.__enter__.return_value = fake
    fake.post.return_value = response
    client_kwargs = {}

    def client_factory(**kwargs):
        client_kwargs.update(kwargs)
        return fake

    monkeypatch.setattr("app.services.docling_client.httpx.Client", client_factory)
    monkeypatch.setattr("app.services.docling_client.settings.docling_serve_url", "http://docling:5001")
    monkeypatch.setattr("app.services.docling_client.settings.docling_serve_api_key", "test-key")

    payload = DoclingClient().convert_file("catalog.pdf", b"%PDF-1.7", "application/pdf")

    assert payload["document"]["md_content"] == "# Catalog"
    args, kwargs = fake.post.call_args
    assert args[0] == "http://docling:5001/v1/convert/file"
    request = httpx.Request("POST", args[0], files=kwargs["files"], data=kwargs["data"])
    wire = request.read()
    assert 'multipart/form-data' in request.headers['content-type']
    assert b'name="target_type"\r\n\r\ninbody' in wire
    assert wire.count(b'name="to_formats"') == 2
    assert b'name="to_formats"\r\n\r\nmd' in wire
    assert b'name="to_formats"\r\n\r\njson' in wire
    assert b"%PDF-1.7" in wire
    assert client_kwargs["headers"] == {"X-Api-Key": "test-key"}


def test_docling_client_marks_bad_request_as_permanent(monkeypatch):
    response = _client_response({"detail": "unsupported input"}, status_code=422)
    fake = MagicMock()
    fake.__enter__.return_value = fake
    fake.post.return_value = response
    monkeypatch.setattr("app.services.docling_client.httpx.Client", lambda **kwargs: fake)

    with pytest.raises(DoclingConversionError, match="HTTP 422"):
        DoclingClient().convert_file("catalog.pdf", b"%PDF-1.7", "application/pdf")


def test_docling_client_keeps_rate_limit_retryable(monkeypatch):
    response = _client_response({"detail": "busy"}, status_code=429)
    fake = MagicMock()
    fake.__enter__.return_value = fake
    fake.post.return_value = response
    monkeypatch.setattr("app.services.docling_client.httpx.Client", lambda **kwargs: fake)

    with pytest.raises(httpx.HTTPStatusError):
        DoclingClient().convert_file("catalog.pdf", b"%PDF-1.7", "application/pdf")


def test_docling_client_rejects_non_document_response(monkeypatch):
    response = _client_response({"status": "success"})
    fake = MagicMock()
    fake.__enter__.return_value = fake
    fake.post.return_value = response
    monkeypatch.setattr("app.services.docling_client.httpx.Client", lambda **kwargs: fake)

    with pytest.raises(DoclingConversionError, match="document object"):
        DoclingClient().convert_file("catalog.pdf", b"%PDF-1.7", "application/pdf")
