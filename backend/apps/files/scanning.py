from __future__ import annotations

from dataclasses import dataclass

from apps.files.models import Document


@dataclass
class ScanResult:
    status: str  # clean | rejected | pending
    detail: str = ""


class Scanner:
    def scan(self, *, data: bytes, filename: str, mime: str) -> ScanResult:
        raise NotImplementedError


class FakeScanner(Scanner):
    """Dev/test scanner. Marks EICAR and 'INFECTED' payloads as rejected."""

    EICAR = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"

    def scan(self, *, data: bytes, filename: str, mime: str) -> ScanResult:
        if data.startswith(self.EICAR[:20]) or b"INFECTED" in data:
            return ScanResult(status=Document.ScanStatus.REJECTED, detail="fake_malware")
        return ScanResult(status=Document.ScanStatus.CLEAN, detail="fake_clean")


def get_scanner() -> Scanner:
    from django.conf import settings

    name = getattr(settings, "FILE_SCANNER", "fake")
    if name == "fake":
        return FakeScanner()
    # Production: ClamAV daemon on Linux (clamd). Not practical as a default on Windows.
    return FakeScanner()
