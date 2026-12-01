"""Section lookup for the policy wording and claims manual."""

import re
from functools import lru_cache
from typing import Literal

from backend.storage import DATA_PATH

Document = Literal["policy", "manual"]
VERSIONS = {"policy": "2026.1", "manual": "2026.2"}


@lru_cache(maxsize=2)
def sections(document: Document) -> dict[str, dict[str, str]]:
    """Index numbered sections from a business reference."""
    filename = {"policy": "policy_wording.md", "manual": "claims_manual.md"}[document]
    source = (DATA_PATH / filename).read_text(encoding="utf-8")
    parts = re.split(r"^## (\d+)\. (.+)$", source, flags=re.MULTILINE)
    return {
        number: {
            "section": number,
            "title": title,
            "version": VERSIONS[document],
            "text": body.strip(),
        }
        for number, title, body in zip(
            parts[1::3], parts[2::3], parts[3::3], strict=True
        )
    }


def catalog(document: Document, query: str) -> list[dict[str, str]]:
    """Return matching headings without exposing full sections."""
    words = re.findall(r"\w+", query.lower())
    return [
        {key: value for key, value in section.items() if key != "text"}
        for section in sections(document).values()
        if all(
            word in f"{section['title']} {section['text']}".lower() for word in words
        )
    ]
