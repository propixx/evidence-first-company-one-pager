from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any


UNVERIFIABLE = "Not verifiable from available sources."


@dataclass(slots=True)
class SourceRecord:
    id: str
    title: str
    url: str
    source_type: str
    retrieved_at: str
    excerpt: str
    publisher: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class Fact:
    key: str
    label: str
    value: str
    source_ids: list[str]
    confidence: float = 0.0
    status: str = "supported"
    conflict_values: list[str] = field(default_factory=list)
    category: str = "core"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class Identity:
    requested_name: str
    resolved_name: str
    website: str | None = None
    wikidata_id: str | None = None
    wikipedia_title: str | None = None
    resolution_method: str = ""
    candidates: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class EvidenceBundle:
    facts: list[Fact] = field(default_factory=list)
    sources: list[SourceRecord] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    website: str | None = None
    wikipedia_title: str | None = None


@dataclass(slots=True)
class CompanyProfile:
    input_name: str
    resolved_name: str
    website: str | None
    facts: list[Fact]
    sources: list[SourceRecord]
    unsupported_fields: list[str]
    warnings: list[str]
    coverage_score: int
    generated_at: str = field(
        default_factory=lambda: datetime.now(UTC).replace(microsecond=0).isoformat()
    )

    def fact(self, key: str) -> Fact | None:
        return next((fact for fact in self.facts if fact.key == key), None)

    def facts_in(self, category: str) -> list[Fact]:
        return [fact for fact in self.facts if fact.category == category]

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_name": self.input_name,
            "resolved_name": self.resolved_name,
            "website": self.website,
            "facts": [fact.to_dict() for fact in self.facts],
            "sources": [source.to_dict() for source in self.sources],
            "unsupported_fields": self.unsupported_fields,
            "warnings": self.warnings,
            "coverage_score": self.coverage_score,
            "generated_at": self.generated_at,
        }

