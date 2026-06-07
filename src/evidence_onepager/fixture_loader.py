from __future__ import annotations

import json
from pathlib import Path

from .models import EvidenceBundle, Fact, Identity, SourceRecord
from .pipeline import build_profile


def profile_from_fixture(path: str | Path):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    identity = Identity(**payload["identity"])
    bundle = EvidenceBundle(
        facts=[Fact(**fact) for fact in payload["facts"]],
        sources=[SourceRecord(**source) for source in payload["sources"]],
        warnings=payload.get("warnings", []),
        website=payload["identity"].get("website"),
        wikipedia_title=payload["identity"].get("wikipedia_title"),
    )
    return build_profile(identity, [bundle])

