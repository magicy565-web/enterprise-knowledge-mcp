from __future__ import annotations

import socket
import struct

from app.core.config import settings


class MalwareDetectedError(RuntimeError):
    pass


class MalwareScannerUnavailable(RuntimeError):
    pass


def scan_bytes(content: bytes) -> str:
    if not settings.clamav_host:
        if settings.clamav_required:
            raise MalwareScannerUnavailable("ClamAV is required but CLAMAV_HOST is not configured")
        return "skipped"

    try:
        with socket.create_connection(
            (settings.clamav_host, settings.clamav_port),
            timeout=settings.clamav_timeout_seconds,
        ) as sock:
            sock.settimeout(settings.clamav_timeout_seconds)
            sock.sendall(b"zINSTREAM\\0")
            for offset in range(0, len(content), 64 * 1024):
                chunk = content[offset : offset + 64 * 1024]
                sock.sendall(struct.pack(">I", len(chunk)))
                sock.sendall(chunk)
            sock.sendall(struct.pack(">I", 0))
            response = bytearray()
            while True:
                part = sock.recv(4096)
                if not part:
                    break
                response.extend(part)
                if b"\\0" in part:
                    break
    except OSError as exc:
        raise MalwareScannerUnavailable(f"ClamAV scan failed: {exc}") from exc

    result = response.decode("utf-8", errors="replace").strip("\\0\\r\\n")
    if result.endswith("OK"):
        return "clean"
    if "FOUND" in result:
        raise MalwareDetectedError("Uploaded file was rejected by malware scanning")
    raise MalwareScannerUnavailable(f"Unexpected ClamAV response: {result[:200]}")
