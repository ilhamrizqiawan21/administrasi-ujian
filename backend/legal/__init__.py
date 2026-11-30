"""Distribution terms for Ujian Cerdas (LIC-01, ADR-008).

Version 1 is freeware: no activation, no license file and no feature lock.
The EULA text is packaged data (``eula_id.md``) so the app, the installer and
the documentation share one canonical source.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from importlib import resources

DISTRIBUTION = "freeware"
EULA_FILE = "eula_id.md"
EULA_VERSION = "1.0"
# Approved by owner 30 Nov 2026 (LIC-01).
EULA_STATUS = "approved"


@dataclass(frozen=True)
class LegalTerms:
    distribution: str
    eula_version: str
    eula_status: str
    eula_text: str


@lru_cache(maxsize=1)
def load_eula_text() -> str:
    text = resources.files(__package__).joinpath(EULA_FILE).read_text(
        encoding="utf-8"
    )
    if not text.strip():
        raise RuntimeError("EULA text is empty")
    return text


def legal_terms() -> LegalTerms:
    return LegalTerms(
        distribution=DISTRIBUTION,
        eula_version=EULA_VERSION,
        eula_status=EULA_STATUS,
        eula_text=load_eula_text(),
    )
